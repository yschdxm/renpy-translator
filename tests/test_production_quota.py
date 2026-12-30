"""真实客户端发送边界，全部使用合成计价和模拟传输。"""
import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from llm_client import FatalAPIError, LLMClient, RequestCancelledError, bind_request_context
from translator import TranslationConfig


def policy(mode='strict', limit='1', **changes):
    settings = dict(version=0, concurrency=2, rpm=0, tpm=0, groups={},
                    limits=[dict(scope='model', key='mock', concurrency=2, rpm=0, tpm=0,
                                 input_cap=6000)],
                    budgets=[dict(scope='global', key='', period='all', utc_offset=0,
                                  currency='CNY', mode=mode, limit=limit)])
    return settings | changes


def client(service, create, project='A', price=True):
    rates = dict(input='100', output='100', cache_read='50', cache_write='100',
                 version=1, currency='CNY')
    cfg = TranslationConfig(config_name='mock-channel', model='mock', usage_project_id=project,
                            max_context=6000, max_tokens=1000, quota=service,
                            usage_snapshot=lambda *_: {'price': rates if price else None})
    llm = LLMClient(cfg)
    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    return llm


def result(tokens=3000):
    usage = dict(prompt_tokens=tokens, completion_tokens=1000, prompt_cache_hit_tokens=0,
                 cache_creation_input_tokens=0, completion_tokens_details={'reasoning_tokens': 500})
    return SimpleNamespace(model_dump=lambda: {'usage': usage}, usage=usage,
                           choices=[SimpleNamespace(message=SimpleNamespace(content='OK'))])


def test_atomic_shared_budget(tmp_path):
    from server.quota import QuotaService
    service = QuotaService(tmp_path)
    service.save_policies(policy())
    started, finish = threading.Event(), threading.Event()

    def slow(**kwargs):
        started.set()
        assert finish.wait(5)
        return result()

    with ThreadPoolExecutor() as pool:
        work = pool.submit(client(service, slow).chat_completion, [])
        try:
            assert started.wait(3)
            assert service.policies()['budgets'][0]['remaining'] == '0.3'
            with pytest.raises(FatalAPIError, match='预算'):
                client(service, lambda **kw: pytest.fail('超额'), 'B').chat_completion([])
        finally:
            finish.set()
        assert work.result() == 'OK'
    assert service.policies()['budgets'][0]['remaining'] == '0.6'
    assert service.ledger()['total'] == 1
    service.close()


def test_retry_holds_separate_reservations(tmp_path, monkeypatch):
    from server.quota import QuotaService
    service = QuotaService(tmp_path)
    service.save_policies(policy(limit='1.4'))
    calls = []
    monkeypatch.setattr('llm_client.time.sleep', lambda _: None)

    def send(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            return iter([{'choices': [{'delta': {'content': 'private'}}]}])
        return result()

    llm = client(service, send)
    with bind_request_context(extra={'retry_stream_disconnect': True}, job_id='j'):
        assert llm.chat_completion([]) == 'OK'
    service.close()
    service = QuotaService(tmp_path)
    items = service.ledger()['items']
    assert [item['status'] for item in items] == ['settled', 'pending']
    assert len({item['send_id'] for item in items}) == len(calls) == 2
    assert service.policies()['budgets'][0]['remaining'] == '0.3'
    assert 'private' not in repr(items)
    service.close()


@pytest.fixture
def quota(tmp_path):
    from server.quota import QuotaService
    q = QuotaService(tmp_path)
    yield q
    q.close()


def test_unknown_warn_and_strict(quota):
    quota.save_policies(policy())
    for priced in (False, True):
        if priced:
            quota.save_policies(policy(version=1, limits=[]))
        with pytest.raises(FatalAPIError, match='预算'):
            client(quota, lambda **kwargs: pytest.fail(), price=priced).chat_completion([])
    assert quota.ledger()['total'] == 0
    quota.save_policies(policy(mode='warn', version=2))
    assert client(quota, lambda **kwargs: result(), price=False).chat_completion([]) == 'OK'
    budget = quota.policies()['budgets'][0]
    assert budget['warning'] and budget['pending'] is None and budget['remaining'] is None
    row, = quota.ledger()['items']
    assert row['status'] == 'pending' and row['reserved'] is row['actual'] is None


def test_overrun_requires_confirmation(quota):
    from server.errors import ApiError
    quota.save_policies(policy('warn', limit='0.5'))
    llm = client(quota, lambda **kw: result(7000))
    assert llm.chat_completion([]) == 'OK'
    row, = quota.ledger()['items']
    assert row['actual'] == '0.8' and row['overrun'] and row['warning']
    assert quota.policies()['blocked']
    with pytest.raises(FatalAPIError, match='核对'):
        llm.chat_completion([])
    values = dict(version=row['version'], actual='0.8', currency='CNY',
                  evidence='statement-1', idempotency_key='id-1')
    confirmed = quota.reconcile(row['send_id'], **values)
    assert not quota.policies()['blocked']
    assert quota.reconcile(row['send_id'], **values) == confirmed
    for change in [dict(actual='0'), dict(idempotency_key='different')]:
        with pytest.raises(ApiError):
            quota.reconcile(row['send_id'], **(values | change))
    assert quota.ledger()['total'] == 1


def test_shared_group_cancel_and_revoke(tmp_path, quota):
    from server.quota import QuotaService
    settings = policy(groups={'mock-channel': 'shared', 'other': 'shared'}, budgets=[],
                      limits=[dict(scope='group', key='shared', concurrency=1, rpm=0, tpm=0)])
    quota.save_policies(settings)
    started, release, cancel = threading.Event(), threading.Event(), threading.Event()

    def slow(**kwargs):
        started.set()
        assert release.wait(5)
        return result()

    with ThreadPoolExecutor() as pool:
        work = pool.submit(client(quota, slow).chat_completion, [])
        try:
            assert started.wait(3)
            peer = QuotaService(tmp_path)
            second = client(peer, lambda **kw: pytest.fail(), 'B')
            second.config.config_name = 'other'
            queued = pool.submit(second.chat_completion, [], cancel_event=cancel)
            with peer._cv:
                assert peer._cv.wait_for(lambda: peer.policies()['waiting'] == 1, 1)
            assert peer.policies()['active'] == 1
            cancel.set()
            with pytest.raises(RequestCancelledError):
                queued.result(2)
            peer.invalidate('other')
            with pytest.raises(FatalAPIError, match='失效'):
                second.chat_completion([])
            assert peer.ledger()['total'] == 1
            assert peer.policies()['waiting'] == 0
            peer.close()
        finally:
            release.set()
        assert work.result() == 'OK'
    assert quota.policies()['active'] == 0


def test_rate_limit_and_deadline(quota):
    quota.save_policies(policy(tpm=6999))
    llm = client(quota, lambda **kw: pytest.fail())
    with pytest.raises(FatalAPIError, match='Token'):
        llm.chat_completion([])
    with bind_request_context(extra={'deadline': 0}), pytest.raises(RequestCancelledError):
        llm.chat_completion([])
    assert quota.ledger()['total'] == 0


def test_crash_and_atomic_correction(tmp_path, quota):
    from llm_client import _usage_snapshot
    from server.quota import QuotaService
    import sqlite3

    quota.save_policies(policy(limit='2'))
    config = client(quota, None).config
    for name in ['before', 'after']:
        permit = quota.acquire(config, {}, None, name, 'generation', 1000,
                               lambda: _usage_snapshot(config, config.model))
        if name == 'after':
            permit.mark_sent()
    # 进程退出会释放文件锁。新实例只能归还尚未标记发送的预留。
    quota._unlock()
    recovered = QuotaService(tmp_path)
    assert [r['status'] for r in recovered.ledger()['items']] == ['pending', 'released']
    assert recovered.policies()['budgets'][0]['remaining'] == '1.3'
    values = dict(version=2, actual='0.4', currency='CNY', evidence='sensitive', idempotency_key='id')
    with recovered._db(True) as db:
        db.execute("""CREATE TRIGGER fail BEFORE UPDATE ON quota_ledger
                      BEGIN SELECT RAISE(ABORT,'injected'); END""")
    with pytest.raises(sqlite3.IntegrityError):
        recovered.reconcile('after', **values)
    with recovered._db(True) as db:
        assert not db.execute('SELECT * FROM quota_corrections').fetchall()
        db.execute('DROP TRIGGER fail')
    assert recovered.reconcile('after', **values)['actual'] == '0.4'
    assert recovered.policies()['budgets'][0]['remaining'] == '1.6'
    recovered.close()


async def test_local_quota_api(quota):
    import asyncio
    import httpx
    from fastapi import FastAPI
    from server.api.quota import router
    from server.errors import register_error_handlers

    app = FastAPI()
    app.include_router(router, prefix='/api')
    register_error_handlers(app)
    app.state.app_state = SimpleNamespace(quota=quota, run_sync=asyncio.to_thread)
    assert not app.openapi()['paths']
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                 base_url='http://127.0.0.1/api/quota/') as http:
        response = await http.get('policies')
        assert response.headers['cache-control'] == 'no-store'
        assert response.json()['budgets'] == []
        assert (await http.get('ledger', headers={'origin': 'http://other.test'})).status_code == 403
        for invalid in [dict(concurrency=True), dict(tpm=-1), dict(budgets=policy()['budgets'] * 2)]:
            assert (await http.put('policies', json=policy(**invalid))).status_code == 422
        assert (await http.put('policies', json=policy())).json()['version'] == 1
        assert (await http.put('policies', json=policy())).status_code == 409
        empty = result()
        empty.model_dump = lambda: {}
        client(quota, lambda **kw: empty).chat_completion([])
        assert (await http.get('ledger?project_id=B')).json()['total'] == 0
        row, = (await http.get('ledger?status=pending&project_id=A')).json()['items']
        path = 'ledger/' + row['send_id'] + '/reconcile'
        values = dict(version=row['version'], actual='0', currency='CNY',
                      evidence='local statement', idempotency_key='test')
        for wrong in [dict(evidence=' '), dict(actual='-1'), dict(actual=0)]:
            assert (await http.post(path, json=values | wrong)).status_code == 422
        assert (await http.post(path, json=values | {'currency': 'USD'})).status_code == 409
        assert (await http.post(path, json=values)).json()['actual'] == '0'
        assert (await http.post(path, json=values)).json()['status'] == 'settled'
        assert (await http.get('policies')).json()['budgets'][0]['remaining'] == '1'


def test_anthropic_native_measured_once(quota):
    from test_anthropic_client import _adapter
    llm = client(quota, None)
    llm.config.provider = 'anthropic'
    llm.config.api_base = 'https://api.anthropic.com'
    llm.config.model = 'claude-haiku-5-5'
    llm.client = _adapter()
    assert llm.chat_completion([dict(role='user', content='hello')]) == '译文'
    request, = llm.client._client.messages.calls
    assert '_before_transport' not in request
    row, = quota.ledger()['items']
    assert row['actual'] == '0.016' and row['status'] == 'settled'


def test_cache_billed_at_leader_only(quota, monkeypatch):
    import gemini_cache
    import httpx
    from test_prompt_cache import request
    responses = []

    def handler(req):
        responses.append(req.method)
        assert quota.policies()['active'] == (1 if req.method == 'POST' else 0)
        return httpx.Response(200, json={'name': 'cachedContents/c1'})

    real = gemini_cache.GeminiCache
    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        monkeypatch.setattr(gemini_cache, 'GeminiCache', lambda **kw: real(client=http, **kw))
        llm = client(quota, lambda **kw: result())
        cfg = llm.config
        cfg.provider = 'gemini'
        cfg.model = 'gemini-2.5-flash'
        cfg.api_base = 'https://generativelanguage.googleapis.com/v1beta/openai/'
        cfg.api_key = 'simulation'
        cfg.explicit_cache = True
        settings = policy(concurrency=1)
        settings['limits'][0]['key'] = cfg.model
        quota.save_policies(settings)
        with pytest.raises(FatalAPIError, match='预算'):
            llm.chat_completion(request())
        assert not responses and quota.ledger()['total'] == 0
        quota.save_policies(policy('warn', version=1, concurrency=1))
        for i in range(2):
            assert llm.chat_completion(request(text=str(i))) == 'OK'
        llm.close()
    assert responses == ['POST', 'DELETE']
    a, b, creation = quota.ledger()['items']
    assert a['kind'] == b['kind'] == 'generation'
    assert creation['kind'] == 'cache_create' and creation['status'] == 'pending'
    assert creation['reserved'] is None and creation['actual'] is None


def test_cancel_does_not_release_running_transport(quota):
    started, release, cancel, aborted = (threading.Event() for _ in range(4))

    def send(**kwargs):
        from llm_client import _ABORT_HANDLE_CTX
        _ABORT_HANDLE_CTX.get().register_closer(aborted.set)
        started.set()
        assert release.wait(5)
        return result()

    with ThreadPoolExecutor() as pool:
        work = pool.submit(client(quota, send).chat_completion, [], cancel_event=cancel)
        try:
            assert started.wait(3)
            cancel.set()
            assert aborted.wait(2)
            assert quota.policies()['active'] == 1
        finally:
            release.set()
        with pytest.raises(RequestCancelledError):
            work.result()
    with quota._cv:
        assert quota._cv.wait_for(lambda: not quota._active, 3)
    row, = quota.ledger()['items']
    # 取消时仍占位，实际退出时同步响应已提供完整用量，必须按原价结算。
    assert row['status'] == 'settled' and row['reserved'] == '0.7' and row['actual'] == '0.4'
    assert quota.policies()['active'] == 0


def test_429_shared_cooldown_and_compat_attempts(quota, monkeypatch):
    import httpx
    import openai
    import time
    from datetime import datetime
    now = [time.time()]
    ids = []
    waits = []

    def advance(delay):
        waits.append(delay)
        now[0] += delay

    def send(**kwargs):
        ids.append(kwargs)
        if len(ids) < 3:
            code = 429 if len(ids) == 1 else 400
            body = {'error': {'message': 'unsupported parameter: stream_options'}}
            response = httpx.Response(code, headers={'Retry-After': '3'}, json=body,
                                      request=httpx.Request('POST', 'http://localhost'))
            raise openai.APIStatusError('busy', response=response, body=body)
        return result()

    monkeypatch.setattr('llm_client.time.sleep', advance)
    monkeypatch.setattr('server.quota.time.time', lambda: now[0])
    llm = client(quota, send)
    monkeypatch.setattr(llm, '_no_stream_options', set())
    lookup = llm.config.usage_snapshot
    llm.config.usage_snapshot = lambda *args: dict(
        **lookup(*args), started_at=datetime.fromtimestamp(now[0]).astimezone().isoformat())
    assert llm.chat_completion([]) == 'OK'
    assert len(ids) == 3 and waits == [3] and 'stream_options' not in ids[-1]
    final, compat, busy = quota.ledger()['items']
    assert final['actual'] == '0.4' and compat['status'] == busy['status'] == 'pending'
    with quota._db() as db:
        assert db.execute('SELECT max(cooldown) FROM quota_ledger').fetchone()[0] == now[0]


def test_failure_to_settle_keeps_hold_and_never_replays(quota):
    calls = []

    def send(**kwargs):
        calls.append(1)
        with quota._db(True) as db:
            db.execute("""CREATE TRIGGER fail BEFORE UPDATE ON quota_ledger WHEN NEW.status='settled'
                          BEGIN SELECT RAISE(ABORT,'simulated failure'); END""")
        return result()

    quota.save_policies(policy())
    assert client(quota, send).chat_completion([]) == 'OK'
    assert calls == [1]
    assert quota.policies()['budgets'][0]['pending'] == '0.7'
    assert quota.ledger()['items'][0]['status'] == 'pending'


async def test_live_config_test_and_price_changes(tmp_path, monkeypatch):
    from live_app import running
    from openai.resources.chat.completions import Completions

    sends = []

    def send(*args, **kwargs):
        sends.append(kwargs['model'])
        return result(500)

    monkeypatch.setattr(Completions, 'create', send)
    async with running(tmp_path) as (http, state):
        cfg = dict(name='mock-channel', api_base='http://127.0.0.1:1/v1', api_key='offline',
                   model='mock', provider='custom', max_context=6000, max_tokens=1000)
        assert (await http.post('configs', json=cfg)).status_code == 200
        assert (await http.put('quota/policies', json=policy())).status_code == 200
        assert (await http.post('configs/test', json=cfg)).status_code == 502
        assert sends == []
        price = dict(config=cfg['name'], model='mock', version=0, currency='CNY',
                     input='100', output='100', cache_read='50', cache_write='100')
        assert (await http.put('usage/prices', json=price)).status_code == 200
        assert (await http.post('configs/test', json=cfg)).status_code == 200
        row, = (await http.get('quota/ledger')).json()['items']
        assert row['kind'] == 'test' and row['actual'] == '0.15'
        assert sends == ['mock']
        frozen = state._build_translation_config(state.config_manager.get_config_by_name(cfg['name']))
        assert frozen.quota is state.quota
        price.update(input='200', version=1, overwrite_history=True)
        assert (await http.put('usage/prices', json=price)).status_code == 200
        state.app_db.clear_api_details()
        assert state.quota.ledger()['items'] == [row]
        assert (await http.delete('configs/mock-channel')).status_code == 200
        assert (await http.post('configs', json=cfg)).status_code == 200
        with pytest.raises(FatalAPIError, match='失效'):
            LLMClient(frozen).chat_completion([])
        assert sends == ['mock']


def test_scope_currency_and_rollover(quota):
    from datetime import datetime, timezone
    from server.quota_ledger import balance

    base = policy()['budgets'][0]
    policy_set = policy(groups={'mock-channel': 'shared'}, budgets=[
        base, base | dict(currency='USD'), base | dict(scope='group', key='shared'),
        base | dict(scope='job', key='narrow', limit='0.6'),
        base | dict(scope='project', key='A', period='month', utc_offset=480)])
    quota.save_policies(policy_set)
    llm = client(quota, lambda **kw: result())
    with bind_request_context(job_id='narrow'), pytest.raises(FatalAPIError, match='预算'):
        llm.chat_completion([])
    assert quota.ledger()['total'] == 0
    assert llm.chat_completion([]) == 'OK'
    assert [b['remaining'] for b in quota.policies()['budgets']] == ['0.6', '1', '0.6', '0.6', '0.6']
    # 同一发送的北京时间跨月，UTC 仍在上月。
    stamp = datetime(2026, 1, 31, 15, 59, tzinfo=timezone.utc).timestamp()
    with quota._db(True) as db:
        db.execute('UPDATE quota_ledger SET stamp=?', (stamp,))
        for period in ['month', 'day']:
            b = base | dict(period=period, utc_offset=480)
            assert balance(db, b, stamp)['settled'] == '0.4'
            assert balance(db, b, stamp+60)['settled'] == '0'
            assert balance(db, b | dict(utc_offset=0), stamp+60)['settled'] == '0.4'


def test_pre_send_release_and_job_scope(quota):
    from llm_client import _usage_snapshot
    from server.appdb import AppDatabase

    db = AppDatabase(quota.path)
    try:
        job_id = db.create_job('fixture', 'fixture', {}, project_id='A')
        with bind_request_context(job_id=job_id), pytest.raises(FatalAPIError, match='项目'):
            client(quota, lambda **kw: pytest.fail(), 'other').chat_completion([])
        assert quota.ledger()['total'] == 0
        cfg = client(quota, None).config
        permit = quota.acquire(cfg, {}, None, 'test', 'generation', 1000,
                               lambda: _usage_snapshot(cfg, cfg.model))
        quota.save_policies(policy())
        with pytest.raises(FatalAPIError, match='策略'):
            permit.mark_sent()
        permit.finish()
        permit.finish(result().usage)
        assert quota.ledger()['items'][0]['status'] == 'released'
        assert quota.policies()['budgets'][0]['remaining'] == '1'
    finally:
        db.close()


@pytest.mark.parametrize('mode', ['cooldown', 'rpm', 'tpm'])
def test_rolling_limits_wait_before_pricing_and_recheck_cancel(quota, mode):
    from llm_client import _usage_snapshot
    settings = policy(budgets=[], groups={'mock-channel': 'same', 'other': 'same'})
    settings['limits'].append(dict(scope='group', key='same', concurrency=2,
                                   rpm=int(mode == 'rpm'), tpm=7000 if mode == 'tpm' else 0))
    quota.save_policies(settings)
    cfg = client(quota, None).config
    permit = quota.acquire(cfg, {}, None, 'first', 'generation', 1000,
                           lambda: _usage_snapshot(cfg, cfg.model))
    permit.mark_sent()
    permit.finish(cooldown=3 if mode == 'cooldown' else 0)
    second = client(quota, lambda **kwargs: pytest.fail())
    second.config.config_name = 'other'
    second.config.usage_snapshot = lambda *_: pytest.fail('等待时不应提前冻结价表')
    cancel = threading.Event()
    waited = threading.Event()

    def guard():
        if quota.policies()['waiting']:
            if waited.is_set():
                cancel.set()
            waited.set()

    with bind_request_context(extra={'quality_guard': guard}), pytest.raises(RequestCancelledError):
        second.chat_completion([], cancel_event=cancel)
    assert waited.is_set() and quota.ledger()['total'] == 1
    assert quota.policies()['waiting'] == 0
