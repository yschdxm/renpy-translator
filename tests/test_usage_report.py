"""离线计量，真实应用生命周期，模拟 SDK 并控制返回顺序。"""
import asyncio
import threading
from decimal import Decimal
from types import SimpleNamespace

import pytest

from live_app import running, running_project


async def add_config(client, name='channel'):
    config = dict(name=name, model='mock', api_key='fake', api_base='http://localhost/v1',
                  max_context=8192, max_tokens=1024)
    (await client.post('configs', json=config)).raise_for_status()
    (await client.post(f'configs/{name}/activate')).raise_for_status()
    if hasattr(client, 'project'):
        (await client.get(client.project)).raise_for_status()
    return config


async def report(client, **params):
    res = await client.get('usage/report', params=params)
    assert res.headers['cache-control'] == 'no-store'
    return res.raise_for_status().json()


async def test_endpoint_change_separates_prices_and_queued_requests(tmp_path):
    async with running_project(tmp_path) as (client, state):
        cfg = await add_config(client)
        old = state.translator._llm.config
        price = dict(config='channel', model='mock', version=0, currency='USD', input='5')
        (await client.put('usage/prices', json=price)).raise_for_status()
        previous = old.usage_snapshot('channel', 'mock')
        assert previous['price']['input'] == '5'
        (await client.put('configs/channel', json=dict(cfg, temperature=0.3))).raise_for_status()
        assert old.usage_snapshot('channel', 'mock')['price']['input'] == '5'
        changed = dict(cfg, api_base='http://127.0.0.1:8081/v1')
        (await client.put('configs/channel', json=changed)).raise_for_status()
        assert (await client.get('usage/prices')).json()['items'][0]['version'] == 0
        (await client.put('usage/prices', json=dict(price, input='8'))).raise_for_status()
        assert previous['price']['input'] == '5'
        assert old.usage_snapshot('channel', 'mock').get('price') is None
        (await client.get(client.project)).raise_for_status()
        assert state.translator._llm.config.usage_snapshot('channel', 'mock')['price']['input'] == '8'
        queued = state.translator._llm.config
        (await client.delete('configs/channel')).raise_for_status()
        (await client.post('configs', json=changed)).raise_for_status()
        (await client.put('usage/prices', json=dict(price, input='6'))).raise_for_status()
        assert queued.usage_snapshot('channel', 'mock').get('price') is None


def response(**usage):
    return SimpleNamespace(model_dump=lambda: dict(usage=usage), choices=[
        SimpleNamespace(message=SimpleNamespace(content='ok', tool_calls=None))])


async def test_snapshot_on_send_reordered_finish_clear_and_restart(tmp_path):
    async with running_project(tmp_path) as (client, state):
        await add_config(client)
        prices = (await client.get('usage/prices')).raise_for_status().json()
        price, = prices['items']
        assert price == dict(config='channel', model='mock', version=0, currency='CNY',
                             input=None, output=None, cache_read=None, cache_write=None)
        llm = state.translator._llm
        llm.config.max_tokens = None
        pending = []

        async def start():
            sent, finish = threading.Event(), threading.Event()

            def create(**kwargs):
                sent.set()
                assert finish.wait(30)
                return response(prompt_tokens=100000, completion_tokens=0,
                                prompt_cache_hit_tokens=0, cache_creation_input_tokens=0)

            llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
            pending.append((finish, asyncio.create_task(asyncio.to_thread(
                llm.chat_completion, [], task_type='ui'))))
            assert await asyncio.to_thread(sent.wait, 15)

        try:
            for rate in ['10', '6']:
                await start()
                price = (await client.put('usage/prices', json=dict(price, input=rate))).raise_for_status().json()
            await start()
            (await client.delete(client.project)).raise_for_status()
        finally:
            for finish, result in reversed(pending):
                finish.set()
                assert await result == 'ok'
        data = await report(client, order='asc')
        a, b, c = data['requests']
        assert a['cost'] is None and Decimal(b['cost']) == 1 and Decimal(c['cost']) == Decimal('0.60')
        assert all(r['project'] == 'sample' and r['config'] == 'channel' for r in data['requests'])
        before = data['summary']
        assert before['priced'] == 2 and before['count'] == 3 and Decimal(before['costs']['CNY']) == Decimal('1.60')
        assert (await client.delete('logs/api')).json()['ok']
        (await client.put('usage/prices', json=dict(price, input='20'))).raise_for_status()
        assert (await report(client))['summary'] == before
    from server.appdb import AppDatabase
    db = AppDatabase(tmp_path / 'data' / 'app.db')
    try:
        data = db.usage_report()
        assert data['summary'] == before and data['total'] == 0
    finally:
        db.close()


async def test_validation_visibility_and_optimistic_price_lock(tmp_path):
    async with running(tmp_path) as (client, state):
        assert (await client.get('usage/prices')).json() == {'items': []}
        assert (await report(client))['summary']['tokens'] is None
        assert not any('/usage/' in path for path in client._transport.app.openapi()['paths'])
        cfg = await add_config(client)
        template = dict(config='channel', model='mock', currency='USD', input='0', version=0)
        for path in ['usage/prices', 'usage/report']:
            assert (await client.get(path, headers={'Origin': 'https://other.invalid'})).status_code == 403
        assert (await client.put('usage/prices', json=template,
                                 headers={'Sec-Fetch-Site': 'cross-site'})).status_code == 403
        for invalid in [-1, True, '1.0000000000001', 'Infinity', '-1', '1e-4', '3.', 'NaN']:
            assert (await client.put('usage/prices', json=dict(template, output=invalid))).status_code == 422
        for invalid in [dict(version=True), dict(currency='*'), dict(extra='bad')]:
            assert (await client.put('usage/prices', json=template | invalid)).status_code == 422
        responses = await asyncio.gather(*(client.put('usage/prices', json=dict(template, output='  '))
                                           for _ in range(2)))
        assert sorted(r.status_code for r in responses) == [200, 409]
        saved, = (await client.get('usage/prices')).json()['items']
        assert saved['version'] == 1 and saved['effective_at'] and saved['output'] is None
        assert saved['input'] == '0'
        (await client.put('configs/channel', json=dict(cfg, model='new'))).raise_for_status()
        blank, = (await client.get('usage/prices')).json()['items']
        assert blank['version'] == 0 and blank['model'] == 'new' and blank['input'] is None
        assert (await client.put('usage/prices', json=saved)).status_code == 409
        for invalid in ['page=0', 'size=201', 'status=600', 'start=2026-02-29', 'hour=24',
                        'end=20260101', 'sort=other', 'bucket=other', 'group=other']:
            assert (await client.get('usage/report?' + invalid)).status_code == 422
        assert (await client.get('usage/report?start=2026-01-02&end=2026-01-01')).status_code == 400
        assert not state.app_db.daily_usage()
        (await client.delete('configs/channel')).raise_for_status()
        await add_config(client)
        assert (await client.get('usage/prices')).json()['items'][0]['version'] == 0
        assert (await client.put('usage/prices', json=template)).json()['version'] == 2
        assert (await report(client, group='', page='', sort=''))['total'] == 0


def entry(ident, *, ts='2026-12-18T23:59:00+08:00', usage=None, ok=True, status=200,
          project='甲', project_id='p1', config='channel', price=None, provider='local', duration=500):
    return dict(ts=ts, duration_ms=duration, task_type='ui', model='mock', ok=ok,
                request={'messages': ['body never in report']}, response={},
                meta=dict(send_id=ident, project=project, project_id=project_id, provider=provider,
                          config=config, status=status, price=price), usage=usage or {})


async def test_midnight_prices_weighted_cache_groups_pagination_and_duplicate(tmp_path):
    async with running(tmp_path) as (client, state):
        db = state.app_db
        await add_config(client)
        await add_config(client, 'free')
        for channel, currency, rate in [('channel', 'CNY', '10'), ('free', 'USD', '0')]:
            payload = dict(config=channel, model='mock', version=0, currency=currency,
                           input=rate, output='30', cache_read='2', cache_write='12')
            (await client.put('usage/prices', json=payload)).raise_for_status()
        cny, usd = db.usage_prices([('channel', 'mock'), ('free', 'mock')])
        native = dict(input_tokens=600, cache_read_input_tokens=300,
                      cache_creation_input_tokens=100, output_tokens=200, reasoning_tokens=75)
        zero = dict(prompt_tokens=2000, prompt_cache_hit_tokens=0,
                    cache_creation_input_tokens=0, completion_tokens=0)
        first = entry('a', usage=native, price=cny, ok=False, status=429)
        for record in [first, first, entry('b', usage=zero, config='free', price=usd, duration=0),
                       entry('c', ts='2026-12-19T00:00:00+08:00', project='改名', price=cny,
                             usage=dict(prompt_tokens=10000, completion_tokens=4)),
                       entry('d', project='乙', project_id='p2', provider='other', status=None, ok=False)]:
            await state.run_sync(db.insert_api_log_entry, record)
        data = await report(client, bucket='hour', group='model', page=1, size=2)
        summary = data['summary']
        assert summary['costs'] == {'CNY': '0.0138', 'USD': '0'} and summary['priced'] == 2
        assert summary['count'] == data['total'] == 4 and summary['failed'] == 2
        assert summary['tokens'] == 13204 and summary['cache_rate'] == .1
        assert summary['measured'] == 3 and summary['cache_measured'] == 2
        assert summary['cache_read'] == 300 and summary['cache_write'] == 100
        assert [r['bucket'] for r in data['series']] == ['2026-12-18T23:00', '2026-12-19T00:00']
        assert [r['key'] for r in data['groups']] == ['local/mock', 'other/mock']
        assert data['filters']['models'] == ['mock'] and data['filters']['providers'] == ['local', 'other']
        assert {r['project'] for r in data['requests']} == {'改名', '乙'}
        assert all(r['cost'] is None for r in data['requests'])
        assert 'body never' not in str(data)
        tail = await report(client, page=2, size=2)
        assert [r['speed'] for r in tail['requests']] == [None, 400]
        assert [r['cost'] for r in tail['requests']] == ['0', '0.0138']
        assert [r['id'] for r in tail['requests']] == [2, 1]
        grouped = await report(client, group='project', start='2026-12-18', end='2026-12-18',
                               hour='23', project='p1', provider='local', model='mock', task='ui')
        group, = grouped['groups']
        assert group['label'] == '改名' and group['count'] == grouped['total'] == 2
        assert (await report(client, project='改名', config='free'))['summary']['costs'] == {'USD': '0'}
        assert (await report(client, status='success'))['total'] == 2
        assert (await report(client, status='error'))['summary']['failed'] == 2
        assert (await report(client, status=429))['summary']['costs'] == {'CNY': '0.0138'}
        assert (await report(client, hour='00:00'))['total'] == 1
        assert (await report(client, model='local/mock'))['total'] == 3
        assert (await report(client, task='missing'))['summary']['cache_rate'] is None
        for sort in ['cost', 'input', 'output', 'duration_ms']:
            page = (await report(client, sort=sort, order='asc'))['requests']
            assert all(row[sort] is not None for row in page[:2])
        assert {row['key'] for row in tail['groups'][0]['configs']} == {'channel', 'free'}
        (await client.delete('logs/api')).raise_for_status()
        assert db.insert_api_log_entry(first) == 0
        assert (await report(client))['summary'] == summary
        assert (await report(client))['total'] == 0
        assert sum(row['calls'] for row in db.daily_usage()) == 4


def test_upgrade_baseline_partial_details_rollback_and_reopen(tmp_path):
    import sqlite3
    from server.appdb import AppDatabase
    path = tmp_path / 'old.db'
    with sqlite3.connect(path) as conn:
        conn.executescript("""
            CREATE TABLE api_usage_daily (
                day TEXT, provider TEXT, model TEXT, task_type TEXT, calls INTEGER,
                failed INTEGER, known INTEGER, input INTEGER, output INTEGER, cached INTEGER,
                measured INTEGER, written INTEGER, cache_known INTEGER,
                PRIMARY KEY(day,provider,model,task_type));
            INSERT INTO api_usage_daily VALUES
                ('2026-12-18','local','mock','ui',100,2,95,200,100,40,100,0,5);
            CREATE TABLE api_log_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, duration_ms INTEGER,
                ok INTEGER DEFAULT 1, attempt INTEGER DEFAULT 1, error TEXT, task_type TEXT,
                model TEXT, usage_json TEXT, request_json TEXT, response_json TEXT, meta_json TEXT);
        """)
        conn.executemany("""INSERT INTO api_log_entries (ts,task_type,model,meta_json)
                         VALUES ('2026-12-18 00:01:00','ui','mock',?)""",
                         [('{"provider":"local"}',)] * 12)
    conn.close()
    db = AppDatabase(path)
    data = db.usage_report(bucket='hour')
    assert data['total'] == 12 and data['summary']['count'] == 100
    assert data['summary']['tokens'] == 300 and data['summary']['cache_rate'] == .4
    assert data['series'] == [] and data['missing_hours'] == 100
    midnight = db.usage_report(bucket='hour', hour='00')
    assert midnight['summary']['count'] == midnight['total'] == 0
    assert midnight['requests'] == []
    assert data['summary']['priced'] == 0 and data['summary']['costs'] == {}
    assert db.usage_report(status='error')['summary']['count'] == 2
    assert db.usage_report(status='success')['summary']['tokens'] is None
    record = entry('new', ts='2026-12-18T00:01:00+08:00', usage=dict(input_tokens=10, output_tokens=2))
    db._conn.execute("""CREATE TRIGGER fail BEFORE INSERT ON api_usage_daily
                       BEGIN SELECT RAISE(ABORT, 'injected'); END""")
    with pytest.raises(sqlite3.IntegrityError, match='injected'):
        db.insert_api_log_entry(record)
    db.close()
    db = AppDatabase(path)
    assert db.usage_report(bucket='hour') == data
    db._conn.execute('DROP TRIGGER fail')
    assert db.insert_api_log_entry(record)
    # 模拟已有新旧混合记录、尚未保存小时切换编号的库。
    with db._conn:
        db._conn.execute("DELETE FROM settings WHERE key='usage_daily_last_id'")
    db.close()
    db = AppDatabase(path)
    try:
        data = db.usage_report(group='project')
        assert data['summary']['count'] == db.daily_usage()[0]['calls'] == 101
        assert data['summary']['tokens'] == 312 and data['total'] == 13
        assert [r['key'] for r in data['groups']] == ['legacy', 'p1']
        midnight = db.usage_report(bucket='hour', hour='00')
        assert midnight['summary']['count'] == midnight['total'] == 1
        assert midnight['requests'][0]['id'] == 13
        assert midnight['series'][0]['tokens'] == 12
        db.clear_api_details()
        assert db.usage_report()['summary'] == data['summary']
        after = db.usage_report(bucket='hour', hour='00')
        assert after['total'] == 0 and after['summary'] == midnight['summary']
    finally:
        db.close()


def test_retries_stream_timing_interruption_and_storage_failure(tmp_path, monkeypatch):
    import httpx
    import openai
    from llm_client import LLMClient, StreamInterruptedError
    from server.state import AppState
    from translator import TranslationConfig

    state = AppState(tmp_path)
    db = state.app_db
    clock = [0.]
    calls = []
    cfg = TranslationConfig(config_name='test', model='mock', usage_snapshot=db.usage_snapshot)
    llm = LLMClient(cfg, api_log_callback=state._on_api_log)
    llm._clock = lambda: clock[0]
    usage = dict(prompt_tokens=50, completion_tokens=6, prompt_cache_hit_tokens=1,
                 cache_creation_input_tokens=0)

    def stream():
        clock[0] += .25
        yield {'choices': [{'delta': {'reasoning_content': 'thinking'}}]}
        clock[0] += .5
        yield {'choices': [{'delta': {'content': 'text'}}]}
        clock[0] += .25
        yield {'choices': [], 'usage': usage}
        if len(calls) == 4:
            raise IOError('lost')
        yield {'choices': [{'delta': {}, 'finish_reason': 'stop'}]}

    def create(**kwargs):
        calls.append(kwargs)
        if len(calls) <= 2:
            payload = {'error': {'message': 'unavailable'}, 'usage': usage}
            res = httpx.Response(429, json=payload, request=httpx.Request('POST', 'http://localhost'))
            raise openai.APIStatusError('busy', response=res, body=payload)
        return stream()

    monkeypatch.setattr('llm_client.time.sleep', lambda _: None)
    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    try:
        db.save_usage_price(dict(config='test', model='mock', version=0, currency='CNY',
                                 input='1', output='0', cache_read='0', cache_write=None))
        assert llm.chat_completion([]) == 'text'
        result = db.usage_report(order='asc')
        assert [r['attempt'] for r in result['requests']] == [1, 2, 3]
        assert [r['status'] for r in result['requests']] == [429, 429, 200]
        assert result['summary']['retries'] == 2 and result['summary']['logical'] == 1
        assert result['summary']['priced'] == 3 and result['summary']['costs'] == {'CNY': '0.000147'}
        assert db.usage_report(status='success')['summary']['logical'] == 1
        assert db.usage_report(status='429')['summary']['logical'] == 1
        success = result['requests'][-1]
        assert success['ttfb_ms'] == 250 and success['first_text_ms'] == 750
        assert success['duration_ms'] == 1000 and success['speed'] == 6
        with pytest.raises(StreamInterruptedError):
            llm.chat_completion([])
        broken = db.usage_report()['requests'][0]
        assert broken['status'] == 200 and not broken['ok'] and broken['input'] == 50
        assert len(calls) == 4
        monkeypatch.setattr(cfg, 'usage_snapshot', lambda *_: 1 / 0)
        assert llm.chat_completion([]) == 'text'
        assert db.usage_report()['requests'][0]['cost'] is None
        monkeypatch.setattr(db, 'insert_api_log_entry', lambda *_: 1 / 0)
        assert llm.chat_completion([]) == 'text'
        assert len(calls) == 6 and state.api_log_error == 'ZeroDivisionError'
    finally:
        db.close()


def test_partial_and_fractional_prices():
    from usage_accounting import cost_units, format_cost, normalized
    price = dict(input='0.000000000001', cache_read='0', cache_write='0', output=None)
    usage = dict(prompt_tokens=1, completion_tokens=0, prompt_cache_hit_tokens=0,
                 cache_creation_input_tokens=0)
    assert format_cost(cost_units(normalized(usage), price)) == '0.000000000000000001'
    assert cost_units(normalized(usage), dict(input=None)) is None
    assert cost_units(normalized(dict(usage, completion_tokens=1)), price) is None
    assert cost_units(normalized(dict(usage, completion_tokens=None)), price) is None
    assert cost_units(normalized(dict(usage, prompt_cache_hit_tokens=None)), price) is None
    assert cost_units(normalized(dict(usage, cache_creation_input_tokens=None)), price) is None
    assert cost_units(normalized(dict(prompt_tokens=0, completion_tokens=0)), price) == 0


async def test_scheduled_translator_uses_target_project(tmp_path):
    from db import ProjectDatabase

    async with running_project(tmp_path) as (client, state):
        await add_config(client)
        folder = tmp_path / 'projects' / 'other'
        folder.mkdir()
        db = ProjectDatabase(folder / 'project.db')
        db.connect()
        db.set_meta('translation_project_id', 'scheduled-id')
        db.close()
        rt = await state.run_sync(state.project_runtime, 'other')
        try:
            frozen, _ = await state.run_sync(rt.build_frozen_translator)
            assert frozen.config.usage_project_id == 'scheduled-id'
            assert frozen.config.cache_project == 'other'
            assert state.translator.config.usage_project_id != 'scheduled-id'
            current = state.translator.config.usage_project_id
            await state.run_sync(state.app_db.insert_api_log_entry,
                                 entry('first', project_id=current, project='sample'))
            (await client.delete(client.project)).raise_for_status()
            (await client.patch('projects/sample', json={'new_name': 'new'})).raise_for_status()
            await state.run_sync(state.app_db.insert_api_log_entry,
                                 entry('late', project_id=current, project='sample'))
            group, = (await report(client, group='project'))['groups']
            assert group['label'] == 'new' and group['key'] == current and group['count'] == 2
        finally:
            rt.close()


def test_cancelled_during_snapshot_never_dispatches_or_counts():
    from llm_client import LLMClient, RequestCancelledError
    from translator import TranslationConfig

    stop = threading.Event()
    sent, logged = [], []

    def lookup(*_):
        stop.set()
        return {}

    def create(**kwargs):
        sent.append(kwargs)
        return response()

    llm = LLMClient(TranslationConfig(config_name='channel', usage_snapshot=lookup),
                    api_log_callback=lambda *args: logged.append(args))
    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    with pytest.raises(RequestCancelledError):
        llm.chat_completion([], cancel_event=stop)
    assert not sent and not logged


def test_repeated_hour_time_order(tmp_path):
    from server.appdb import AppDatabase

    db = AppDatabase(tmp_path / 'clock.db')
    try:
        db.insert_api_log_entry(entry('later', ts='2026-11-01T01:05:00-05:00'))
        db.insert_api_log_entry(entry('earlier', ts='2026-11-01T01:55:00-04:00'))
        data = db.usage_report(bucket='hour')
        assert data['series'][0]['count'] == 2
        assert [row['id'] for row in data['requests']] == [1, 2]
    finally:
        db.close()

def test_retry_across_midnight_counts_once_per_filtered_range(tmp_path):
    from server.appdb import AppDatabase

    db = AppDatabase(tmp_path / 'retry.db')
    try:
        failed = entry('failed', ok=False, status=429)
        retry = entry('retried', ts='2026-12-19T00:00:00+08:00')
        retry.update(attempt=2, previous_attempts=[('2026-12-18T23', False, 429)])
        db.insert_api_log_entry(failed)
        db.insert_api_log_entry(retry)
        db.clear_api_details()
        for bucket in ('hour', 'day'):
            data = db.usage_report(bucket=bucket)
            assert data['summary']['logical'] == 1 and data['summary']['retries'] == 1
            assert [point['logical'] for point in data['series']] == [1, 1]
        assert db.usage_report(start='2026-12-19')['summary']['logical'] == 1
        assert db.usage_report(hour='00')['summary']['logical'] == 1
    finally:
        db.close()


@pytest.mark.parametrize('provider,base,model,expected', [
    ('openai', 'https://api.openai.com/v1', 'gpt-4o-mini', '0.0136'),
    ('deepseek', 'https://api.deepseek.com/v1', 'deepseek-flash', '0.0136'),
    ('openai', 'https://proxy.invalid/v1', 'gpt-4o-mini', None),
    ('openai', 'https://api.openai.com/v1', 'unknown', None),
    ('dashscope', 'https://dashscope.aliyuncs.com/compatible-mode/v1', 'qwen3.8-flash', None),
])
def test_cached_read_only_prices_by_protocol(tmp_path, provider, base, model, expected):
    from llm_client import LLMClient
    from server.state import AppState
    from translator import TranslationConfig

    state = AppState(tmp_path)
    db = state.app_db
    try:
        db.save_usage_price(dict(config='fixture', model=model, currency='CNY', version=0,
                                 input='10', output='30', cache_read='2', cache_write=None))
        cfg = TranslationConfig(config_name='fixture', provider=provider, api_base=base, model=model,
                                usage_snapshot=db.usage_snapshot)
        llm = LLMClient(cfg, api_log_callback=state._on_api_log)
        usage = dict(prompt_tokens=1000, completion_tokens=200,
                     prompt_tokens_details=dict(cached_tokens=300))
        if provider == 'deepseek':
            usage = dict(prompt_cache_hit_tokens=300, prompt_cache_miss_tokens=700,
                         completion_tokens=200)
        llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
            create=lambda **kw: response(**usage))))
        assert llm.chat_completion([], stream=False) == 'ok'
        report = db.usage_report()
        item, = report['requests']
        assert item['cost'] == expected
        assert item['cache_write'] is None and report['summary']['cache_write'] is None
        assert report['summary']['priced'] == int(expected is not None)
        assert report['summary']['costs'] == ({'CNY': expected} if expected else {})
        assert db.daily_usage()[0]['written_total'] is None
        if expected and provider == 'openai':
            for patch in [dict(prompt_tokens=None), dict(completion_tokens=None),
                          dict(prompt_tokens_details={}), dict(cache_creation_input_tokens=None),
                          dict(cache_creation_input_tokens=-1), dict(cache_creation_input_tokens=30)]:
                original = usage.copy()
                usage.update(patch)
                assert llm.chat_completion([], stream=False) == 'ok'
                assert db.usage_report(sort='time')['requests'][0]['cost'] is None
                usage.clear()
                usage.update(original)
            assert db.usage_report()['summary']['priced'] == 1
    finally:
        db.close()


async def test_delete_cannot_retire_before_checked_price_is_saved(tmp_path, monkeypatch):
    """查到配置后暂停，确保删除不会先于保存完成退役，导致同名新配置继承价格。"""
    async with running(tmp_path) as (client, state):
        await add_config(client)
        price = dict(config='channel', model='mock', currency='CNY', input='10', version=0)
        db = state.app_db
        lookup = state.config_manager.get_config_by_name
        retire = db.retire_usage_prices
        checked, resume, competing = threading.Event(), threading.Event(), threading.Event()
        lock = state._config_lock

        class ObservedLock:
            def __enter__(self):
                if not lock.acquire(blocking=False):
                    competing.set()
                    lock.acquire()

            def __exit__(self, *_):
                lock.release()

        def pause_lookup(name):
            cfg = lookup(name)
            if not checked.is_set():
                checked.set()
                assert resume.wait(15)
            return cfg

        def observe_retire(name):
            retire(name)
            competing.set()

        monkeypatch.setattr(state, '_config_lock', ObservedLock())
        monkeypatch.setattr(state.config_manager, 'get_config_by_name', pause_lookup)
        monkeypatch.setattr(db, 'retire_usage_prices', observe_retire)
        saving = asyncio.create_task(client.put('usage/prices', json=price))
        try:
            assert await asyncio.to_thread(checked.wait, 10)
            deleting = asyncio.create_task(client.delete('configs/channel'))
            assert await asyncio.to_thread(competing.wait, 10)
        finally:
            resume.set()
        assert (await saving).raise_for_status().json()['version'] == 1
        assert (await deleting).raise_for_status().json()['ok']
        assert (await client.put('usage/prices', json=price)).status_code == 409
        await add_config(client)
        fresh, = (await client.get('usage/prices')).json()['items']
        assert fresh['version'] == 0 and fresh['input'] is None
        assert db.usage_snapshot('channel', 'mock')['price'] is None
