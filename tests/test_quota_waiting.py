"""隔离配额等待、连接测试和仍在收尾的 SDK 请求。"""
import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import pytest

from llm_client import FatalAPIError, RequestCancelledError, StreamInterruptedError, _usage_snapshot
from server.api import configs
from server.errors import ApiError
from server.quota import QuotaService
from server.state import AppState
from test_production_quota import client, policy, result


@pytest.fixture
def quota(tmp_path):
    service = QuotaService(tmp_path)
    service.save_policies(policy(concurrency=1, budgets=[]))
    try:
        yield service
    finally:
        service.close()


def reserve(service, name, ctx=None, cancel=None):
    cfg = client(service, None).config
    return service.acquire(cfg, ctx or {}, cancel, name, 'generation', 1000,
                           lambda: _usage_snapshot(cfg, cfg.model))


def probe(service, monkeypatch):
    from openai.resources.chat.completions import Completions

    sent = []
    monkeypatch.setattr(Completions, 'create', lambda *a, **kw: sent.append(kw) or result())
    state = object.__new__(AppState)
    state.quota = service
    state.price_reader = lambda *_: lambda *_: {'price': None}
    state._on_api_log = None
    req = configs.ConfigIn(name='mock-channel', model='mock', provider='custom',
                           api_base='http://127.0.0.1:1/v1', api_key='offline',
                           max_context=6000, max_tokens=1000)
    return state, req, sent


async def wait_queue(service, count):
    async with asyncio.timeout(4):
        while service.policies()['waiting'] != count:
            await asyncio.sleep(.01)


async def test_cancel_queued_test_never_sends(quota, monkeypatch):
    state, req, sent = probe(quota, monkeypatch)
    held = reserve(quota, 'hold')
    held.mark_sent()
    task = asyncio.create_task(configs.test_config(req, state))
    try:
        await wait_queue(quota, 1)
        task.cancel()
        await asyncio.wait({task}, timeout=.5)
    finally:
        held.finish()
        await asyncio.gather(task, return_exceptions=True)
    assert task.cancelled()
    await wait_queue(quota, 0)
    assert not sent and quota.ledger()['total'] == 1


async def test_probe_queue_has_deadline(quota, monkeypatch):
    state, req, sent = probe(quota, monkeypatch)
    monkeypatch.setattr('llm_client.TEST_CONNECTION_TIMEOUT', .25)
    held = reserve(quota, 'hold')
    task = asyncio.create_task(configs.test_config(req, state))
    try:
        await asyncio.wait({task}, timeout=1)
        assert task.done()
        with pytest.raises(ApiError):
            task.result()
        await wait_queue(quota, 0)
    finally:
        held.finish()
        await asyncio.gather(task, return_exceptions=True)
    assert not sent


async def test_queued_probes_leave_default_pool_available(quota, monkeypatch):
    state, req, sent = probe(quota, monkeypatch)
    loop = asyncio.get_running_loop()
    loop.set_default_executor(ThreadPoolExecutor(max_workers=2))
    held = reserve(quota, 'hold')
    tasks = [asyncio.create_task(configs.test_config(req, state)) for _ in range(2)]
    try:
        await wait_queue(quota, 2)
        read = asyncio.create_task(state.run_sync(lambda: 42))
        await asyncio.wait({read}, timeout=.5)
        assert read.done() and read.result() == 42
    finally:
        held.finish()
        await asyncio.gather(*tasks)
    assert len(sent) == 2


def _timeout_when_blocked(llm, started: threading.Event):
    # 模拟 SDK 到达预定阻塞点后再推进 200ms，触发 150ms 首包或空闲超时。
    # 额度登记和线程调度不消耗测试时钟，外层 Event 和 Future 仍用真实时间限界。
    llm._clock = lambda: 1.2 if started.is_set() else 1.0


@pytest.mark.parametrize('native', [False, True])
@pytest.mark.parametrize('timeout', [False, True])
def test_abort_returns_before_sdk_releases_slot(quota, native, timeout):
    from test_anthropic_client import _adapter

    started, release, cancel, cleaned = (threading.Event() for _ in range(4))

    class LateStream:
        def __enter__(self):
            started.set()
            assert release.wait(5)
            return self

        def __exit__(self, *args):
            cleaned.set()

        def close(self):
            if not native:
                cleaned.set()

    llm = client(quota, lambda **kw: LateStream().__enter__())
    if timeout:
        _timeout_when_blocked(llm, started)
    if native:
        llm.config.provider = 'anthropic'
        llm.config.api_base = 'https://api.anthropic.com'
        llm.config.model = 'claude-haiku-5-5'
        llm.client = _adapter()
        llm.client._client.messages.stream = lambda **kw: LateStream()
    with ThreadPoolExecutor() as pool:
        work = pool.submit(llm.chat_completion, [dict(role='user', content='test')],
                           first_token_timeout=.15 if timeout else 10, cancel_event=cancel)
        try:
            assert started.wait(3)
            if not timeout:
                cancel.set()
            with pytest.raises(StreamInterruptedError if timeout else RequestCancelledError):
                work.result(timeout=1)
            assert quota.policies()['active'] == 1
            assert quota.ledger()['items'][0]['status'] == 'sending'
        finally:
            release.set()
        assert cleaned.wait(2)
        with quota._cv:
            assert quota._cv.wait_for(lambda: not quota._active, 2)
        row, = quota.ledger()['items']
        assert row['status'] == 'pending' and row['reserved'] == '0.7'


def test_waiters_share_idle_ledger_reads(quota, monkeypatch):
    held = reserve(quota, 'hold')
    held.mark_sent()
    original = quota._db
    reads, checks, sleeps = [], [], []
    cancel = threading.Event()
    ready = threading.Event()

    def guard(ids):
        checks.append(threading.get_ident())
        if len(set(checks)) == 12:
            ready.set()

    @contextmanager
    def db(write=False):
        reads.append(write)
        with original(write) as conn:
            yield conn

    monkeypatch.setattr(quota, '_db', db)
    wait = quota._cv.wait

    def sleep(timeout=None):
        sleeps.append(timeout)
        return wait(timeout)

    monkeypatch.setattr(quota._cv, 'wait', sleep)
    ctx = {'batch_guard': guard}
    with ThreadPoolExecutor(max_workers=12) as pool:
        tasks = [pool.submit(reserve, quota, str(i), ctx, cancel) for i in range(12)]
        try:
            assert ready.wait(3)
            # 观测一个完整的空等窗口，排除初次登记的开销。
            baseline = len(reads), len(checks), len(sleeps)
            assert not cancel.wait(1.05)
            assert len(reads) - baseline[0] <= 3
            assert len(checks) - baseline[1] <= 1
            # 取消检查也共享一次定时唤醒，包含整队被唤醒一次的余量。
            assert len(sleeps) - baseline[2] <= 36
        finally:
            cancel.set()
            held.finish()
        for task in tasks:
            with pytest.raises(RequestCancelledError):
                task.result(2)
    assert quota.ledger()['total'] == 1


def test_revocation_removes_every_stale_waiter(quota):
    held = reserve(quota, 'hold')
    waiting = [threading.Event() for _ in range(3)]
    cancel = threading.Event()
    with ThreadPoolExecutor() as pool:
        tasks = [pool.submit(reserve, quota, str(i), {'quality_guard': ev.set}, cancel)
                 for i, ev in enumerate(waiting)]
        try:
            assert all(ev.wait(2) for ev in waiting)
            quota.invalidate('mock-channel')
            for task in tasks:
                with pytest.raises(FatalAPIError, match='失效'):
                    task.result(timeout=.6)
        finally:
            cancel.set()
            held.finish()
    assert quota.policies()['waiting'] == 0


async def test_probe_dispatch_does_not_take_ledger_lock_on_event_loop(quota):
    loop = asyncio.get_running_loop()
    entered, release = threading.Event(), threading.Event()

    def hold_lock():
        with quota._cv:
            entered.set()
            return release.wait(2)

    held = loop.run_in_executor(None, hold_lock)
    try:
        assert await asyncio.to_thread(entered.wait, 1)
        # 如果事件循环在调度测试时同步等待账本锁，则回调无法执行。
        loop.call_soon(release.set)
        assert await quota.run_probe(lambda: 42) == 42
    finally:
        release.set()
    assert await held


async def test_closed_service_does_not_start_another_probe(quota):
    quota.close()
    response = await quota.run_probe(lambda: pytest.fail('closed service started a worker'))
    assert not response['success']


def test_abandoned_sdk_error_releases_slot_only_after_shutdown(quota):
    started, release, cancel = (threading.Event() for _ in range(3))

    def send(**kwargs):
        started.set()
        assert release.wait(5)
        raise ConnectionError('late')

    with ThreadPoolExecutor() as pool:
        work = pool.submit(client(quota, send).chat_completion, [], cancel_event=cancel)
        try:
            assert started.wait(3)
            cancel.set()
            with pytest.raises(RequestCancelledError):
                work.result(1)
            quota.close()
            assert quota.policies()['active'] == 1
            assert quota._lock_file is not None
        finally:
            release.set()
        with quota._cv:
            assert quota._cv.wait_for(lambda: not quota._active, 2)
            assert quota._lock_file is None
    row, = quota.ledger()['items']
    assert row['status'] == 'pending' and row['actual'] is None


def test_wait_deadline_precedes_external_rescan(quota):
    from datetime import datetime, timedelta

    held = reserve(quota, 'hold')
    try:
        ctx = {'deadline': time.monotonic() + 10, 'stop_at': datetime.now() + timedelta(seconds=.15)}
        with pytest.raises(RequestCancelledError, match='截止'):
            reserve(quota, 'waiting', ctx)
        assert datetime.now() < ctx['stop_at'] + timedelta(seconds=.5)
    finally:
        held.finish()
    assert quota.ledger()['total'] == 1


def test_peer_release_and_local_cooldown_wake_without_new_requests(quota, tmp_path):
    other = QuotaService(tmp_path)
    held = reserve(other, 'external')
    held.mark_sent()
    ready = threading.Event()
    cancel = threading.Event()
    with ThreadPoolExecutor() as pool:
        work = pool.submit(reserve, quota, 'waiting', {'quality_guard': ready.set}, cancel)
        try:
            assert ready.wait(2)
            held.finish()
            permit = work.result(3)
            permit.mark_sent()
            start = time.monotonic()
            permit.finish(cooldown=.15)
            next_permit = reserve(quota, 'cooldown', {'deadline': start + .8})
            next_permit.finish()
            assert time.monotonic() - start >= .14
        finally:
            cancel.set()
            held.finish()
            other.close()


def test_aborted_before_transport_releases_unsent_after_guard(quota, monkeypatch):
    from server.quota import Permit

    blocked, release, cancel = (threading.Event() for _ in range(3))
    sent = []
    original = Permit.mark_sent

    def mark_sent(permit):
        blocked.set()
        assert release.wait(5)
        original(permit)

    monkeypatch.setattr(Permit, 'mark_sent', mark_sent)
    llm = client(quota, lambda **kw: sent.append(kw) or result())
    with ThreadPoolExecutor() as pool:
        work = pool.submit(llm.chat_completion, [], cancel_event=cancel)
        try:
            assert blocked.wait(3)
            cancel.set()
            with pytest.raises(RequestCancelledError):
                work.result(1)
            assert quota.policies()['active'] == 1
        finally:
            release.set()
        with quota._cv:
            assert quota._cv.wait_for(lambda: not quota._active, 2)
    assert not sent
    row, = quota.ledger()['items']
    assert row['status'] == 'released' and row['actual'] is None


def wait_finished(quota):
    with quota._cv:
        assert quota._cv.wait_for(lambda: not quota._active, 3)
    row, = quota.ledger()['items']
    return row


@pytest.mark.parametrize('mode', ['cancel', 'first'])
def test_abort_does_not_close_just_returned_response_on_caller(quota, monkeypatch, mode):
    from llm_client import _ABORT_HANDLE_CTX
    from server.quota import Permit

    started, aborted, closing, release, cancel = (threading.Event() for _ in range(5))
    caller, closers, sends, finishes = [], [], [], []
    original = Permit.finish

    def finish(self, *args, **kwargs):
        finishes.append(threading.get_ident())
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Permit, 'finish', finish)

    class Response:
        def __iter__(self):
            raise AssertionError('不能消费已中止的响应')

        def close(self):
            closers.append(threading.get_ident())
            closing.set()
            release.wait(5)

    def send(**kwargs):
        sends.append(threading.get_ident())
        _ABORT_HANDLE_CTX.get().register_closer(aborted.set)
        started.set()
        assert aborted.wait(3)
        return Response()

    llm = client(quota, send)
    if mode == 'first':
        _timeout_when_blocked(llm, started)

    def call():
        caller.append(threading.get_ident())
        return llm.chat_completion([], cancel_event=cancel,
                                   first_token_timeout=.15 if mode == 'first' else 10)

    with ThreadPoolExecutor() as pool:
        work = pool.submit(call)
        try:
            assert started.wait(3)
            if mode == 'cancel':
                cancel.set()
            assert closing.wait(3)
            assert closers != caller
            with pytest.raises(RequestCancelledError if mode == 'cancel' else StreamInterruptedError) as exc:
                work.result(1)
            if mode == 'first':
                assert exc.value.phase == 'first_token'
            assert not finishes and quota.policies()['active'] == 1
            assert quota.ledger()['items'][0]['status'] == 'sending'
        finally:
            release.set()
    row = wait_finished(quota)
    assert row['status'] == 'pending' and row['actual'] is None
    assert len(sends) == len(closers) == len(finishes) == 1
    assert finishes != caller


@pytest.mark.parametrize('native', [False, True])
@pytest.mark.parametrize('mode', ['cancel', 'first', 'idle'])
def test_blocked_iterator_outlives_frontend_without_publishing_late_content(quota, native, mode):
    from test_anthropic_client import _adapter
    started, release, closed = (threading.Event() for _ in range(3))
    cancel = threading.Event()
    activity, calls = [], []

    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            closed.set()

        def close(self):
            pass  # 模拟无法唤醒底层读取的 SDK

        def __iter__(self):
            try:
                if mode == 'idle':
                    if native:
                        yield dict(type='content_block_start', index=0, content_block=dict(type='text', text=''))
                        yield dict(type='content_block_delta', index=0, delta=dict(type='text_delta', text='early'))
                    else:
                        yield dict(choices=[dict(delta=dict(content='early'))])
                started.set()
                assert release.wait(5)
                if native:
                    yield dict(type='content_block_delta', index=0, delta=dict(type='text_delta', text='late'))
                else:
                    yield dict(choices=[dict(delta=dict(content='late'))])
                calls.append('extra read')
            finally:
                if not native:
                    closed.set()

    def send(**kwargs):
        calls.append('send')
        return Stream()

    llm = client(quota, send)
    if mode in ('first', 'idle'):
        _timeout_when_blocked(llm, started)
    if native:
        llm.config.provider = 'anthropic'
        llm.config.api_base = 'https://api.anthropic.com'
        llm.client = _adapter()
        llm.client._client.messages.stream = send
    with ThreadPoolExecutor() as pool:
        work = pool.submit(llm.chat_completion, [dict(role='user', content='test')],
                           first_token_timeout=.15 if mode == 'first' else 10,
                           idle_timeout=.15 if mode == 'idle' else 10,
                           cancel_event=cancel, on_activity=activity.append)
        try:
            assert started.wait(3)
            if mode == 'cancel':
                cancel.set()
            with pytest.raises(RequestCancelledError if mode == 'cancel' else StreamInterruptedError) as exc:
                work.result(1)
            if mode != 'cancel':
                assert exc.value.phase == ('idle' if mode == 'idle' else 'first_token')
            assert quota.policies()['active'] == 1
            assert not closed.is_set()
            before = list(activity)
        finally:
            release.set()
    assert wait_finished(quota)['status'] == 'pending'
    assert closed.is_set() and activity == before and calls == ['send']


@pytest.mark.parametrize('outcome', ['full', 'partial', '429', 'chunk', 'terminal_chunk',
                                     'iterator_429', 'native', 'native_delta'])
def test_late_response_accounts_without_retry(quota, outcome):
    import httpx
    import openai
    release, started = threading.Event(), threading.Event()
    calls = []

    def late(**kwargs):
        calls.append('send')
        started.set()
        assert release.wait(5)
        if outcome in ('429', 'iterator_429'):
            response = httpx.Response(429, headers={'Retry-After':'23'},
                                      request=httpx.Request('POST', 'http://127.0.0.1'))
            raise openai.APIStatusError('busy', response=response, body={})
        resp = result()
        if outcome == 'partial':
            del resp.usage['completion_tokens']
        return resp

    def stream():
        choices = [dict(finish_reason='stop', delta=dict(content='late'))] if outcome == 'terminal_chunk' else []
        yield dict(choices=choices, usage=late().usage)
        calls.append('extra read')

    llm = client(quota, (lambda **kw: stream()) if outcome in ('chunk', 'terminal_chunk', 'iterator_429') else late)
    _timeout_when_blocked(llm, started)
    if outcome in ('native', 'native_delta'):
        from contextlib import nullcontext
        from types import SimpleNamespace
        from test_anthropic_client import _adapter

        def final():
            late()
            return SimpleNamespace(usage=SimpleNamespace(input_tokens=3000, output_tokens=1000,
                                                         cache_read_input_tokens=0, cache_creation_input_tokens=0))

        def events():
            yield dict(type='message_start', message=dict(usage=dict(
                input_tokens=3000, cache_read_input_tokens=0, cache_creation_input_tokens=0)))
            late()
            yield dict(type='message_delta', delta=dict(stop_reason='end_turn'), usage=dict(output_tokens=1000))
            calls.append('extra read')

        llm.config.provider = 'anthropic'
        llm.config.api_base = 'https://api.anthropic.com'
        llm.client = _adapter()
        llm.client._client.messages.stream = lambda **kw: nullcontext(
            events() if outcome == 'native_delta' else SimpleNamespace(get_final_message=final))
    with ThreadPoolExecutor() as pool:
        work = pool.submit(llm.chat_completion, [], first_token_timeout=.15, stream=False)
        try:
            assert started.wait(3)
            with pytest.raises(StreamInterruptedError):
                work.result(1)
            original, = quota.ledger()['items']
            assert original['status'] == 'sending'
        finally:
            now = time.time()
            release.set()
    row = wait_finished(quota)
    assert row['send_id'] == original['send_id'] and calls == ['send']
    if outcome in ('full', 'chunk', 'terminal_chunk', 'native', 'native_delta'):
        assert row['status'] == 'settled' and row['actual'] == '0.4'
    else:
        assert row['status'] == 'pending' and row['actual'] is None
    if outcome in ('429', 'iterator_429'):
        with quota._db() as db:
            assert db.execute('SELECT cooldown FROM quota_ledger').fetchone()[0] >= now + 23
        with pytest.raises(RequestCancelledError, match='截止'):
            reserve(quota, 'next', {'deadline': time.monotonic() + .1})
