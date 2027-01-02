"""用真实任务库与模拟传输核对出站前的最后一次授权。"""
import asyncio

import httpx
import openai
import pytest

from llm_client import (
    FatalAPIError, RequestCancelledError, StreamInterruptedError, _usage_snapshot,
    bind_request_context, get_request_context,
)
from server.appdb import AppDatabase
from server.errors import ApiError
from server.jobs import JobRegistry
from server.jobs.scope import capture, remaining
from server.quota import QuotaService
from server.workspace_context import binding
from test_production_quota import client, policy, result


@pytest.fixture
def quota(tmp_path):
    service = QuotaService(tmp_path)
    yield service
    service.close()


def reserve(llm, send_id, ctx=None):
    cfg = llm.config
    return cfg.quota.acquire(cfg, ctx or {}, None, send_id, 'generation', 1000,
                             lambda: _usage_snapshot(cfg, cfg.model))


@pytest.mark.parametrize('code', [307, 408, 500, 502, 503, 504])
@pytest.mark.parametrize('native', [False, True])
def test_unknown_http_outcome_cannot_replay(quota, monkeypatch, code, native):
    calls = []
    monkeypatch.setattr('llm_client.time.sleep', lambda _: None)

    def send(**kw):
        calls.append(kw)
        res = httpx.Response(code, json={'error': {'message': 'unknown'}},
                             request=httpx.Request('POST', 'http://localhost'))
        if native:
            import anthropic
            raise anthropic.APIStatusError('unknown', response=res, body=res.json())
        raise openai.APIStatusError('unknown', response=res, body=res.json())

    llm = client(quota, send)
    if native:
        llm.config.provider = 'anthropic'
        llm.config.api_base = 'https://api.anthropic.com'
    with bind_request_context(extra={'retry_stream_disconnect': True}), pytest.raises(StreamInterruptedError):
        llm.chat_completion([])
    assert len(calls) == 1
    row, = quota.ledger()['items']
    assert row['status'] == 'pending' and row['reserved'] == '0.7'


@pytest.mark.parametrize('failure', ['malformed', 'decode', 'error', 'aborted'])
def test_invalid_response_is_not_a_disconnect(quota, monkeypatch, failure):
    monkeypatch.setattr('llm_client.time.sleep', lambda _: None)
    calls = []

    def send(**kw):
        calls.append(kw)
        if failure == 'error':
            return iter([{'error': {'message': 'invalid'}}])
        if failure == 'decode':
            raise ValueError('invalid response')
        response = result()
        if failure == 'malformed':
            response.choices = []
        else:
            response.choices[0].finish_reason = 'aborted'
        return response

    with bind_request_context(extra={'retry_stream_disconnect': True}), pytest.raises(StreamInterruptedError):
        client(quota, send).chat_completion([])
    assert len(calls) == 1
    assert quota.ledger()['total'] == 1 and quota.policies()['active'] == 0


def test_missing_quota_cannot_downgrade_project_client(quota):
    calls = []
    llm = client(quota, lambda **kw: calls.append(kw) or result())
    llm.config.quota = None
    with pytest.raises(FatalAPIError):
        llm.chat_completion([])
    assert not calls


def test_terminal_missing_and_wrong_generation_block_transport(quota):
    app = AppDatabase(quota.path)
    calls = []
    llm = client(quota, lambda **kw: calls.append(kw) or result())
    try:
        jid = app.create_job('texts.translate-all.ui', '任务', {}, project_id='A', generation=3)
        for ctx in [dict(job_id='missing'), dict(job_id=jid), dict(job_id=jid, generation=2),
                    dict(project_id='B'), dict(job_id=jid, project_id='B', generation=3)]:
            with bind_request_context(extra=ctx), pytest.raises(FatalAPIError):
                llm.chat_completion([])
        assert not calls and quota.ledger()['total'] == 0
        permit = reserve(llm, 'held', dict(job_id=jid, project_id='A', generation=3))
        app.update_job(jid, status='cancelled')
        try:
            with pytest.raises(FatalAPIError):
                permit.mark_sent()
        finally:
            permit.finish()
        assert quota.ledger()['items'][0]['status'] == 'released'
    finally:
        app.close()


def test_deadline_after_guard_and_new_cooldown_block_reserved_send(quota, monkeypatch):
    llm = client(quota, None)
    now = [1.]
    monkeypatch.setattr('server.quota.time.monotonic', lambda: now[0])
    ctx = {'stop_at': 10., 'deadline': 2.}
    permit = reserve(llm, 'deadline', ctx)
    ctx['quality_guard'] = lambda: now.__setitem__(0, 3.)
    try:
        with pytest.raises(RequestCancelledError):
            permit.mark_sent()
    finally:
        permit.finish()
    first = reserve(llm, 'first')
    first.mark_sent()
    second = reserve(llm, 'second')
    first.finish(cooldown=5)
    try:
        with pytest.raises(FatalAPIError):
            second.mark_sent()
    finally:
        second.finish()
    assert [r['status'] for r in quota.ledger()['items']] == ['released', 'pending', 'released']


def test_retry_pins_original_model_across_mutation(quota, monkeypatch):
    sent = []
    monkeypatch.setattr('llm_client.time.sleep', lambda _: None)

    def send(**kw):
        sent.append(kw['model'])
        if len(sent) == 1:
            llm.config.model = 'changed'
            llm.config.usage_project_id = 'B'
            return iter([])
        return result()

    llm = client(quota, send)
    with bind_request_context(extra={'retry_stream_disconnect': True}):
        assert llm.chat_completion([]) == 'OK'
    assert sent == ['mock', 'mock']
    assert [r['project_id'] for r in quota.ledger()['items']] == ['A', 'A']


def test_generation_bound_resume_and_invalid_scope(sample_project):
    scope = capture(sample_project, 'sample', 'ui', [sample_project.get_ui_text(1)])
    for invalid in [scope | {'entries': None}, scope | {'entries': {'1': []}}]:
        with pytest.raises(ApiError):
            remaining(sample_project, 'sample', invalid)
    sample_project.set_meta('workspace_generation', '2')
    with pytest.raises(ApiError):
        remaining(sample_project, 'sample', scope)


def test_credential_revocation_reaches_other_service_before_send(tmp_path, quota):
    peer = QuotaService(tmp_path)
    llm = client(peer, lambda **kw: result())
    permit = reserve(llm, 'other')
    try:
        quota.invalidate(llm.config.config_name)
        with pytest.raises(FatalAPIError, match='失效'):
            permit.mark_sent()
        with pytest.raises(FatalAPIError, match='失效'):
            llm.chat_completion([])
        assert peer.revision(llm.config.config_name) == 1
    finally:
        permit.finish()
        peer.close()
    assert quota.ledger()['items'][0]['status'] == 'released'


def test_unknown_fallback_cost_stays_pending(quota):
    from server.diagnostics import record_call
    app = AppDatabase(quota.path)
    llm = client(quota, lambda **kw: result())
    llm.api_log_callback = lambda *args: record_call(app, *args)
    llm.config.model = 'claude-sonnet-5-5'
    llm.config.provider = 'anthropic'
    llm.config.api_base = 'https://api.anthropic.com'
    try:
        assert llm.chat_completion([]) == 'OK'
        report = app.usage_report()
        assert report['summary']['count'] == 1 and report['summary']['priced'] == 0
    finally:
        app.close()
    row, = quota.ledger()['items']
    assert row['status'] == 'pending' and row['actual'] is None


def test_cache_cannot_send_without_permit_or_accept_redirect(monkeypatch):
    from gemini_cache import GeminiCache, GeminiCacheError
    calls = []

    def redirect(*args, **kw):
        calls.append(1)
        return httpx.Response(307, json={'name': 'cachedContents/invalid'})

    monkeypatch.setattr(httpx.Client, 'post', redirect)
    monkeypatch.setattr(httpx.Client, 'delete', lambda *a, **kw: None)
    args = ('scope', 'offline', 'gemini-2.5-flash', 'prefix')
    cache = GeminiCache()
    try:
        with pytest.raises(GeminiCacheError):
            cache.acquire(*args)
        assert not calls
    finally:
        cache.close()
    with httpx.Client(transport=httpx.MockTransport(redirect)) as http:
        cache = GeminiCache(client=http)
        with pytest.raises(GeminiCacheError) as exc:
            cache.acquire(*args)
        assert exc.value.status_code == 307 and exc.value.server_state_unknown
        assert calls == [1]
        cache.close()


async def test_cross_workspace_control_and_contradictory_claims(quota):
    app = AppDatabase(quota.path)
    registry = JobRegistry(app, None)
    token = binding.set(('sample', 'A', 3))
    job = registry.create('test', '任务', {}, lambda j: j.ask('confirm', {}))
    try:
        async with asyncio.timeout(2):
            while not job._question_id:
                await asyncio.sleep(.01)
        other = binding.set(('second', 'B', 3))
        try:
            assert not registry.answer(job.id, job._question_id, {'ok': True})
            assert not registry.cancel(job.id)
            assert not job.cancel_event.is_set()
            with pytest.raises(ApiError):
                registry.create('texts.translate-all.ui', '冲突', {
                    '_project': 'second', '_claim': ('sample', 'ui', [1])}, lambda _: asyncio.sleep(0))
        finally:
            binding.reset(other)
        assert registry.answer(job.id, job._question_id, {'ok': True})
    finally:
        binding.reset(token)
        if not job.done:
            registry.cancel(job.id)
        while not job.done:
            await asyncio.sleep(.01)
        app.close()


def test_admission_rechecked_after_stream_failure(quota, monkeypatch):
    quota.save_policies(policy(limit='1'))
    monkeypatch.setattr('llm_client.time.sleep', lambda _: None)
    calls = []
    llm = client(quota, lambda **kw: calls.append(kw) or iter([]))
    with bind_request_context(extra={'retry_stream_disconnect': True}), pytest.raises(FatalAPIError, match='预算'):
        llm.chat_completion([])
    assert len(calls) == 1 and quota.ledger()['total'] == 1
    assert quota.policies()['budgets'][0]['pending'] == '0.7'


async def test_job_freezes_owner_and_rechecks_manual_edit_after_pricing(quota, sample_project):
    from translator import AITranslator
    app = AppDatabase(quota.path)
    registry = JobRegistry(app, None, project_key=lambda _: str(sample_project.db_path.parent))
    sample_project.set_meta_many({'translation_project_id': 'A', 'workspace_generation': '3'})
    row = sample_project.get_ui_text(1)
    scope = capture(sample_project, 'sample', 'ui', [row])
    attempts = []
    seen = {}
    llm = client(quota, lambda **kw: attempts.append(kw) or result())
    translator = AITranslator(llm.config)
    translator._llm = llm
    price = llm.config.usage_snapshot

    def lookup(*args):
        sample_project.update_ui_text(1, '人工译文')
        return price(*args)

    llm.config.usage_snapshot = lookup

    async def body(job):
        seen.update(get_request_context())
        await asyncio.to_thread(translator.translate_batch, [row], 'ui')

    try:
        token = binding.set(('sample', 'A', 3))
        try:
            job = registry.create('texts.translate-all.ui', '翻译', {
                '_claim': ('sample', 'ui', [1]), '_scope': scope}, body)
        finally:
            binding.reset(token)
        async with asyncio.timeout(5):
            while not job.done:
                await asyncio.sleep(.01)
        assert seen['project_id'] == 'A' and seen['generation'] == 3
        assert job.id in seen['cache_scope']
        assert not attempts and quota.ledger()['total'] == 0
        assert app.get_job(job.id)['status'] == 'failed'
        assert sample_project.get_ui_text(1)['translated_text'] == '人工译文'
    finally:
        app.close()


async def test_workspace_edit_while_waiting_then_resume_original_subset(tmp_path):
    import threading
    from http.server import ThreadingHTTPServer
    from live_app import running, wait_job
    from scripts.smoke import Model

    class Disconnect(Model):
        def reply(self, req):
            if len(self.server.calls) == 1:
                self.send_response(200)
                self.send_header('Content-Type', 'text/event-stream')
                self.end_headers()
                self.wfile.write(b'data: {"choices":[{"index":0,"delta":{"content":"x"}}]}\n\n')
                return
            super().reply(req)

    async with running(tmp_path) as (http, state):
        with ThreadingHTTPServer(('127.0.0.1', 0), Disconnect) as model:
            model.calls = []
            threading.Thread(target=model.serve_forever, daemon=True).start()
            cfg = dict(name='fixture', model='mock', provider='custom', api_key='offline',
                       api_base=f'http://127.0.0.1:{model.server_port}/v1', max_context=32768, max_tokens=4096)
            (await http.post('configs', json=cfg)).raise_for_status()
            (await http.post('configs/fixture/activate')).raise_for_status()
            tab = (await http.post('sessions', json={'name': 'sample'})).raise_for_status().json()
            base = f"sessions/{tab['sid']}"
            state.quota.save_policies(policy(concurrency=1, budgets=[]))
            held = reserve(client(state.quota, None), 'busy')
            held.mark_sent()
            try:
                job = (await http.post(base + '/texts/ui/translate-selected',
                                       json=dict(project='sample', ids=[1, 2]))).raise_for_status().json()
                async with asyncio.timeout(40):
                    while not state.quota.policies()['waiting']:
                        assert state.app_db.get_job(job['job_id'])['status'] == 'running'
                        await asyncio.sleep(.02)
                async with state.workspaces.use(tab['sid'], False, True) as rt:
                    await rt.db_call(rt.db.update_ui_text, 2, '人工译文')
                held.finish()
                stopped = await wait_job(http, job['job_id'], 'failed', 'succeeded')
                assert stopped['status'] == 'failed' and not model.calls
                assert state.quota.ledger(project_id=tab['project_id'])['total'] == 0
                retry = (await http.post(base + '/jobs/' + job['job_id'] + '/resume')).raise_for_status().json()
                final = await wait_job(http, retry['job_id'], 'failed', 'succeeded')
                assert final['status'] == 'succeeded'
                assert len(model.calls) == 2 and model.calls[0]['messages'] == model.calls[1]['messages']
                assert 'Harbor 2' not in str(model.calls)
                rows = state.quota.ledger(project_id=tab['project_id'])['items']
                assert {r['job_id'] for r in rows} == {retry['job_id']}
                assert len({r['send_id'] for r in rows}) == 2
                async with state.workspaces.use(tab['sid'], False, False) as rt:
                    assert (await rt.db_call(rt.db.get_ui_text, 1))['translated_text'] == '港口一'
                    assert (await rt.db_call(rt.db.get_ui_text, 2))['translated_text'] == '人工译文'
            finally:
                held.finish()
                model.shutdown()


def test_guard_rechecked_after_ledger_write(quota, monkeypatch):
    from contextlib import contextmanager
    original = quota._db
    edited = False
    calls = []

    @contextmanager
    def delayed(write=False):
        nonlocal edited
        with original(write) as db:
            if write and db.execute("SELECT 1 FROM quota_ledger WHERE status='reserved'").fetchone():
                edited = True
            yield db

    def guard():
        if edited:
            raise FatalAPIError(409, '已变更')

    monkeypatch.setattr(quota, '_db', delayed)
    with bind_request_context(extra={'quality_guard': guard}), pytest.raises(FatalAPIError, match='已变更'):
        client(quota, lambda **kw: calls.append(kw) or result()).chat_completion([])
    assert not calls and quota.ledger()['items'][0]['status'] == 'released'


def test_strict_reservation_cannot_shrink_configured_window(quota):
    settings = policy(limit='0.3')
    settings['limits'][0]['input_cap'] = 10
    quota.save_policies(settings)
    calls = []
    with pytest.raises(FatalAPIError, match='预算'):
        client(quota, lambda **kw: calls.append(kw) or result()).chat_completion([])
    assert not calls and quota.ledger()['total'] == 0


@pytest.mark.parametrize('tools', [True, False])
def test_refusal_is_final_even_when_budget_remains(quota, tools, monkeypatch):
    from test_anthropic_client import _adapter, _message
    llm = client(quota, None)
    llm.config.provider = 'anthropic'
    llm.config.api_base = 'https://api.anthropic.com'
    llm.client = _adapter(_message('refusal'))
    monkeypatch.setattr('llm_client.time.sleep', lambda _: None)
    with pytest.raises(FatalAPIError, match='拒绝'):
        llm.chat_completion([], return_message=tools)
    assert len(llm.client._client.messages.calls) == 1
    assert quota.ledger()['items'][0]['status'] == 'settled'


@pytest.mark.parametrize('native', [True, False])
def test_timeout_preserves_complete_validated_tool_only(quota, native):
    import json
    from contextlib import nullcontext
    from test_anthropic_client import _adapter
    from translator import AITranslator
    args = dict(translations=[dict(id=1, translation='早上好')], terms=[dict(en_term='day', cn_term='日')])

    def stream():
        if native:
            yield dict(type='content_block_start', index=0,
                       content_block=dict(type='tool_use', name='submit_translations', input=args))
            yield dict(type='content_block_stop', index=0)
        else:
            call = dict(index=0, function=dict(name='submit_translations', arguments=json.dumps(args)))
            yield dict(choices=[dict(delta=dict(tool_calls=[call]))])
        raise httpx.ReadTimeout('timeout')

    llm = client(quota, lambda **kw: stream())
    if native:
        llm.config.provider = 'anthropic'
        llm.config.api_base = 'https://api.anthropic.com'
        llm.client = _adapter()
        llm.client._client.messages.stream = lambda **kw: nullcontext(stream())
    translator = AITranslator(llm.config)
    translator._llm = llm
    items = [dict(id=5, original_text='Morning'), dict(id=8, original_text='Later')]
    with bind_request_context(extra={'retry_stream_disconnect': True}), pytest.raises(StreamInterruptedError) as exc:
        translator.translate_batch(items, 'ui')
    assert exc.value.salvaged == {0: '早上好'}
    assert exc.value.terms == args['terms'] and exc.value.remaining_indices == [1]
    assert quota.ledger()['total'] == 1 and quota.ledger()['items'][0]['status'] == 'pending'


def test_bad_explicit_cache_write_never_turns_into_zero(quota):
    response = result()
    response.usage['cache_creation_input_tokens'] = -1
    llm = client(quota, lambda **kw: response)
    llm.config.api_base = 'https://api.openai.com/v1'
    llm.config.model = 'gpt-4o-mini'
    llm.config.provider = 'openai'
    assert llm.chat_completion([]) == 'OK'
    row, = quota.ledger()['items']
    assert row['actual'] is None and row['status'] == 'pending'


def test_generation_changed_after_reservation_blocks_dispatch(quota):
    app = AppDatabase(quota.path)
    try:
        with quota._db(True) as db:
            db.execute('CREATE TABLE projects(project_id TEXT, generation INTEGER, status TEXT)')
            db.execute("INSERT INTO projects VALUES('A',1,'active')")
        jid = app.create_job('texts.translate-all.ui', '任务', {}, project_id='A', generation=1)
        permit = reserve(client(quota, None), 'old', dict(job_id=jid, project_id='A', generation=1))
        with quota._db(True) as db:
            db.execute('UPDATE projects SET generation=2')
        try:
            with pytest.raises(FatalAPIError, match='项目'):
                permit.mark_sent()
        finally:
            permit.finish()
        assert quota.ledger()['items'][0]['status'] == 'released'
    finally:
        app.close()


def test_sdk_owned_remote_transport_requires_admission(monkeypatch):
    from llm_client import LLMClient
    from translator import TranslationConfig
    calls = []

    def send(self, request):
        calls.append(request.method)
        return httpx.Response(200, json={'choices': [{'index': 0, 'message': {'content': 'ok'}}]})

    monkeypatch.setattr(httpx.HTTPTransport, 'handle_request', send)
    llm = LLMClient(TranslationConfig(api_key='offline', api_base='https://mock.invalid/v1'))
    try:
        with pytest.raises((FatalAPIError, StreamInterruptedError)):
            llm.chat_completion([], stream=False)
        assert calls == []
    finally:
        llm.close()


@pytest.mark.parametrize('kind', ['refusal', 'aborted', 'delta_refusal', 'empty'])
def test_stream_rejection_before_missing_tail_never_replays(quota, monkeypatch, kind):
    from contextlib import nullcontext
    from test_anthropic_client import _adapter
    monkeypatch.setattr('llm_client.time.sleep', lambda _: None)

    def send(**kwargs):
        if kind == 'empty':
            response = result()
            response.choices[0].message.content = None
            return response
        return iter([dict(choices=[dict(delta=dict(refusal='denied'))])])

    llm = client(quota, send)
    if kind in ('refusal', 'aborted'):
        llm.config.provider = 'anthropic'
        llm.config.api_base = 'https://api.anthropic.com'
        llm.client = _adapter()
        event = dict(type='message_delta', delta=dict(stop_reason=kind))
        llm.client._client.messages.stream = lambda **kw: nullcontext(iter([event]))
    expected = FatalAPIError if 'refusal' in kind else StreamInterruptedError
    with bind_request_context(extra={'retry_stream_disconnect': True}), pytest.raises(expected):
        llm.chat_completion([])
    assert quota.ledger()['total'] == 1


def test_raw_sdk_transport_cannot_reuse_loopback_permit():
    from llm_client import check_generation_request
    with pytest.raises(FatalAPIError):
        check_generation_request(httpx.Request('POST', 'http://127.0.0.1/v1/chat/completions'))


def test_completed_empty_response_rechecks_before_retry(quota, monkeypatch):
    monkeypatch.setattr('llm_client.time.sleep', lambda _: None)
    calls = []

    def send(**kwargs):
        calls.append(kwargs)
        response = result()
        response.choices[0].finish_reason = 'stop'
        response.choices[0].message.content = None
        return response

    quota.save_policies(policy(limit='1'))
    with pytest.raises(FatalAPIError, match='预算'):
        client(quota, send).chat_completion([])
    assert len(calls) == 1 and quota.ledger()['total'] == 1
    assert quota.ledger()['items'][0]['status'] == 'settled'


def test_unbound_scope_never_allocates_identity_or_uses_another_db(sample_project, tmp_path):
    from db import ProjectDatabase
    scope = capture(sample_project, 'sample', 'ui', [sample_project.get_ui_text(1)])
    assert not sample_project.get_meta('translation_project_id')
    peer = ProjectDatabase(tmp_path / 'peer.db')
    peer.connect()
    try:
        with pytest.raises(ApiError):
            remaining(peer, 'sample', scope)
    finally:
        peer.close()
    sample_project.set_meta('translation_project_id', 'A')
    scope = capture(sample_project, 'sample', 'ui', [sample_project.get_ui_text(1)])
    with pytest.raises(ApiError):
        remaining(sample_project, 'sample', scope | {'project_id': 'B'})


def test_legacy_retry_without_original_job_must_not_send(quota):
    app = AppDatabase(quota.path)
    calls = []
    try:
        jid = app.create_job('texts.failed-retry.ui', '旧计划', {}, project_id='A', generation=1)
        with bind_request_context(job_id=jid, extra=dict(project_id='A', generation=1)), \
                pytest.raises(FatalAPIError, match='原任务'):
            client(quota, lambda **kw: calls.append(kw) or result()).chat_completion([])
        assert not calls and quota.ledger()['total'] == 0
    finally:
        app.close()


async def test_schedule_target_changed_during_registration(quota):
    from server.project_catalog import _SCHEMA
    app = AppDatabase(quota.path)
    registry = JobRegistry(app, None)
    try:
        app._conn.executescript(_SCHEMA)
        tid = app.add_scheduled_task(dict(name='计划', kind='backup.verify', project='gone',
                                          schedule_type='delay', schedule={'minutes': 60}))
        task = app.get_scheduled_task(tid)
        with registry.reserve('scheduler.start', '计划', 'gone',
                              before_create=lambda jid: (task, {'last_job_id': jid})):
            with pytest.raises(ApiError) as exc:
                registry.create('backup.verify', '备份', {}, lambda _: asyncio.sleep(0))
        assert exc.value.code == 'SCHEDULE_CHANGED'
        assert not app.list_jobs() and app.get_scheduled_task(tid) == task
    finally:
        app.close()


@pytest.mark.parametrize('refused', [False, True])
def test_disconnect_valid_tool_survives_retry_without_more_sends(quota, monkeypatch, refused):
    import json
    from translator import AITranslator
    monkeypatch.setattr('llm_client.time.sleep', lambda _: None)
    sent = []

    def send(**kw):
        sent.append(kw['messages'])
        index = len(sent)
        args = dict(translations=[dict(id=index, translation='上午好' if index == 1 else '再见')])
        tool = dict(index=0, function=dict(name='submit_translations', arguments=json.dumps(args)))
        reason = None if index == 1 else 'content_filter' if refused else 'tool_calls'
        return iter([dict(choices=[dict(delta=dict(tool_calls=[tool]), finish_reason=reason)])])

    llm = client(quota, send)
    translator = AITranslator(llm.config)
    translator._llm = llm
    items = [dict(id=5, original_text='Morning'), dict(id=8, original_text='Bye')]
    with bind_request_context(extra={'retry_stream_disconnect': True}):
        if refused:
            with pytest.raises(FatalAPIError) as exc:
                translator.translate_batch(items, 'ui')
            assert exc.value.salvaged == {0: '上午好'}
        else:
            merged, _, missing, _ = translator.translate_batch(items, 'ui')
            assert merged == {0: '上午好', 1: '再见'} and not missing
    assert len(sent) == 2 and sent[0] == sent[1]
    assert quota.ledger()['total'] == 2
