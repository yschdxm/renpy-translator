"""本地真实配置和应用库，合成响应验证历史计价边界。"""
import sqlite3
from types import SimpleNamespace

import pytest

from live_app import running, running_project
from test_usage_report import add_config, report, response


TOKENS = dict(prompt_tokens=100000, completion_tokens=0, prompt_cache_hit_tokens=0,
              cache_creation_input_tokens=0)


def finish(state, ident, snapshot=None, usage=TOKENS, *, model='mock', config='channel', **extra):
    from server.diagnostics import record_call

    if snapshot is None:
        snapshot = state.app_db.usage_snapshot(config, model)
    record_call(state.app_db, {'model': model}, {'usage': usage}, 'ui',
                dict(snapshot, send_id=ident, config=config, provider='custom', **extra))


async def current(client):
    return (await client.get('usage/prices')).raise_for_status().json()['items'][0]


async def save(client, **fields):
    payload = (await current(client)) | fields
    return (await client.put('usage/prices', json=payload)).raise_for_status().json()


async def test_override_exact_only_keeps_original_and_survives_clear_and_restart(tmp_path):
    async with running(tmp_path) as (client, state):
        await add_config(client)
        db = state.app_db
        finish(state, 'unpriced')
        await save(client, input='10', output='30')
        finish(state, 'paid')
        finish(state, 'output', usage=dict(TOKENS, completion_tokens=100000))
        finish(state, 'unknown', usage=dict(TOKENS, cache_creation_input_tokens=None))
        cached = dict(prompt_tokens=100000, completion_tokens=0, prompt_tokens_details={'cached_tokens': 0})
        finish(state, 'read_only', usage=cached, read_only_cache=True)
        finish(state, 'unknown_write', usage=cached)
        late = db.usage_snapshot('channel', 'mock')
        originals = db.list_api_log_entries()
        before = (await report(client))['summary']
        assert before['costs'] == {'CNY': '6'} and before['priced'] == 3
        ordinary = await save(client, input='6', currency='USD')
        assert 'history_skipped' not in ordinary and 'history_updated' not in ordinary
        assert (await report(client))['summary'] == before
        changed = await save(client, output=None, overwrite_history=True)
        assert changed['history_updated'] == 3
        assert changed['history_skipped'] == 3  # 缺少输出单价一次，写入量未知两次
        assert not {'overwrite_history', 'history_updated', 'history_skipped'}.intersection(await current(client))
        assert db.list_api_log_entries() == originals
        finish(state, 'late', late)
        finish(state, 'late', late)
        result = await report(client, order='asc')
        assert result['summary']['costs'] == {'USD': '1.8', 'CNY': '5'}
        assert result['summary']['priced'] == 5
        assert [r['cost'] for r in result['requests']] == ['0.6', '0.6', '4', None, '0.6', None, '1']
        assert result['requests'][2]['currency'] == 'CNY'
        assert result['requests'][0]['currency'] == 'USD'
        assert (await client.delete('logs/api')).raise_for_status()
        assert (await report(client))['summary'] == result['summary']
        changed = await save(client, input='0', output='2', currency='EUR', overwrite_history=True)
        assert (changed['history_updated'], changed['history_skipped']) == (5, 2)
        data = await report(client)
        summary = data['summary']
        assert summary['count'] == 7 and summary['priced'] == 5 and summary['costs'] == {'EUR': '0.2'}
        assert data['total'] == 0 and data['groups'][0]['costs'] == summary['costs']
        assert data['series'][0]['costs'] == summary['costs']
        await save(client, currency='CNY', input='500')
    from server.appdb import AppDatabase

    db = AppDatabase(tmp_path / 'data' / 'app.db')
    try:
        assert db.usage_report()['summary'] == summary
        assert not db.list_api_log_entries()
    finally:
        db.close()


async def test_no_override_across_endpoint_retirement_model_or_config(tmp_path):
    async with running_project(tmp_path) as (client, state):
        cfg = await add_config(client)
        old = state.translator._llm.config
        stale = await current(client)
        finish(state, 'old_unpriced')
        changed = dict(cfg, api_base='http://127.0.0.1:8081/v1')
        (await client.put('configs/channel', json=changed)).raise_for_status()
        payload = dict(stale, input='10', overwrite_history=True)
        assert (await client.put('usage/prices', json=payload)).status_code == 409
        finish(state, 'stale', old.usage_snapshot('channel', 'mock'))
        finish(state, 'new_unpriced')
        assert (await save(client, input='5', overwrite_history=True))['history_updated'] == 1
        late = state.app_db.usage_snapshot('channel', 'mock')
        (await client.delete('configs/channel')).raise_for_status()
        await add_config(client)
        finish(state, 'late', late)
        finish(state, 'other_model', model='other')
        finish(state, 'other_config', config='other')
        finish(state, 'fresh')
        result = await save(client, input='10', currency='USD', overwrite_history=True)
        assert (result['history_updated'], result['history_skipped']) == (1, 0)
        data = await report(client)
        assert data['summary']['costs'] == {'CNY': '1', 'USD': '1'}
        assert data['summary']['priced'] == 3 and data['summary']['count'] == 7
        assert not any('127.0.0.1' in str(item['meta']) for item in state.app_db.list_api_log_entries())


async def test_explicit_boolean_and_price_conflict_are_atomic(tmp_path):
    async with running(tmp_path) as (client, state):
        await add_config(client)
        finish(state, 'unpriced')
        pending = dict(await current(client), input='2')
        for flag in [1, 'true', None]:
            assert (await client.put('usage/prices', json=dict(pending, overwrite_history=flag))).status_code == 422
        await save(client, input='3', overwrite_history=False)
        assert (await client.put('usage/prices', json=dict(pending, overwrite_history=True))).status_code == 409
        assert (await report(client))['summary']['priced'] == 0
        assert (await current(client))['version'] == 1


async def test_first_price_after_purge_uses_only_verified_usage(tmp_path):
    async with running_project(tmp_path) as (client, state):
        await add_config(client)
        llm = state.translator._llm
        llm.config.max_tokens = None
        usage = dict(input_tokens=600, cache_read_input_tokens=300,
                     cache_creation_input_tokens=100, output_tokens=200)
        def create(**kwargs):
            assert kwargs['model'] == 'mock'
            reply = response(**usage)
            reply.model_dump = lambda: dict(usage=usage.copy(), model='provider-resolved-model')
            return reply

        llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        assert llm.chat_completion([], stream=False) == 'ok'
        first, = state.app_db.list_api_log_entries()
        assert first['model'] == first['request']['model'] == 'mock'
        assert first['response']['model'] == 'provider-resolved-model'
        usage.pop('cache_creation_input_tokens')
        assert llm.chat_completion([], stream=False) == 'ok'
        assert (await client.delete('logs/api')).raise_for_status()
        changed = await save(client, input='10', output='30', cache_read='2', cache_write='12',
                             overwrite_history=True)
        assert changed['history_updated'] == 1
        assert changed['history_skipped'] == 1
        result = await report(client)
        assert result['total'] == 0 and result['summary']['count'] == 2
        assert result['summary']['priced'] == 1 and result['summary']['costs'] == {'CNY': '0.0138'}


def test_reprice_transaction_rolls_back_on_second_hour(tmp_path):
    from server.appdb import AppDatabase
    from test_usage_report import entry

    db = AppDatabase(tmp_path / 'rollback.db')
    try:
        price = db.save_usage_price(dict(config='channel', model='mock', currency='CNY',
                                         version=0, input='10', output=None, cache_read=None, cache_write=None))
        for hour in ['00', '01']:
            db.insert_api_log_entry(entry(hour, ts=f'2026-12-18T{hour}:00:00+08:00', usage=TOKENS, price=price))
        before = db.usage_report()
        db._conn.execute("""CREATE TRIGGER fail_second BEFORE UPDATE OF override_version ON usage_hourly
                            WHEN (SELECT count(*) FROM usage_hourly WHERE override_version IS NOT NULL) = 1
                            BEGIN SELECT RAISE(ABORT, 'write failed'); END""")
        with pytest.raises(sqlite3.IntegrityError, match='write failed'):
            db.save_usage_price(dict(price, overwrite_history=True, input='0'))
        assert db.usage_prices([('channel', 'mock')]) == [price]
        assert db.usage_report() == before
    finally:
        db.close()


def test_upgrade_retains_originals_and_only_reprices_proven_hours(tmp_path, monkeypatch):
    """模拟原小时库，包含同名退役版本、无价历史和清理过部分明细的有效版本。"""
    from server import usage
    from server.appdb import AppDatabase
    from test_usage_report import entry

    path = tmp_path / 'old.db'
    db = AppDatabase(path)
    try:
        payload = dict(config='channel', model='mock', version=0, currency='CNY',
                       input='10', output=None, cache_read=None, cache_write=None)
        retired = db.save_usage_price(payload)
        db.retire_usage_prices('channel')
        active = db.save_usage_price(payload)
        for ident, price in [('retired', retired), ('pruned', active), ('active', active), ('unknown', None)]:
            db.insert_api_log_entry(entry(ident, usage=TOKENS, price=price))
        db.insert_api_log_entry(entry('missing', price=active, ok=False, status=429,
                                      usage=dict(TOKENS, cache_creation_input_tokens=None)))
        db._conn.execute('DELETE FROM api_log_entries WHERE id=2')
        db._conn.commit()
        before = db.usage_report()
        originals = db.list_api_log_entries()
    finally:
        db.close()
    with sqlite3.connect(path) as conn:
        conn.executescript("""
            ALTER TABLE api_log_entries DROP COLUMN usage_hour_id;
            ALTER TABLE usage_hourly RENAME TO original;
            CREATE TABLE usage_hourly AS SELECT day,hour,offset,provider,model,task_type,project_id,
                config,ok,status,version,currency,previous,amount,calls,retries,priced,known,cache_known,
                measured,input,output,cached,written FROM original;
            DROP TABLE original;
            DROP TABLE usage_scopes;
        """)
    db = AppDatabase(path)
    try:
        assert db.usage_report() == before
        price, = db.usage_prices([('channel', 'mock')])
        result = db.save_usage_price(dict(price, input='2', currency='USD', overwrite_history=True))
        assert result['history_updated'] == 2
        assert result['history_skipped'] == 1
        calculate = usage.cost_units
        seen = []

        def capture(counts, rates, **kwargs):
            seen.append(rates)
            return calculate(counts, rates, **kwargs)

        monkeypatch.setattr(usage, 'cost_units', capture)
        data = db.usage_report(order='asc')
        assert seen == [dict(input='2', output=None, cache_read=None, cache_write=None)]
        assert data['summary']['costs'] == {'CNY': '1', 'USD': '0.4'}
        assert [row['cost'] for row in data['requests']] == ['1', '0.2', None, None]
        assert db.list_api_log_entries() == originals
    finally:
        db.close()



async def test_price_keys_use_same_model_whitespace_as_request_diagnostics(tmp_path):
    async with running(tmp_path) as (client, state):
        cfg = await add_config(client)
        (await client.put('configs/channel', json=dict(cfg, model=' mock '))).raise_for_status()
        finish(state, 'before', model=' mock ')
        price = await save(client, input='5', overwrite_history=True)
        assert price['history_updated'] == 1
        finish(state, 'after', model=' mock ')
        assert (await report(client))['summary']['costs'] == {'CNY': '1'}
        assert (await current(client))['version'] == 1
