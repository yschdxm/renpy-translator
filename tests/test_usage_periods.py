"""新旧项目的计量、分时单价和历史重算均使用合成发送。"""
import sqlite3
from datetime import datetime
from decimal import Decimal

import pytest

from live_app import running
from server.usage import effective_price
from server.appdb import AppDatabase
from test_usage_report import add_config, entry, report
from test_usage_repricing import current, save, TOKENS


def band(start='22:30', end='06:00', rate='2'):
    return dict(start=start, end=end, input=rate, output='0', cache_read='0', cache_write='0')


def test_cache_breakdown_survives_partial_samples_and_purge(tmp_path):
    db = AppDatabase(tmp_path / 'test.db')
    try:
        # 模拟截图。一条零命中，另一条读命中，均没有单列缓存写入。
        for index, (size, out, hit) in enumerate([(3885, 2899, 0), (980, 2446, 384)]):
            db.insert_api_log_entry(entry(str(index), usage=dict(
                prompt_tokens=size, completion_tokens=out, prompt_cache_hit_tokens=hit)))
        summary = db.usage_report()['summary']
        assert summary['tokens'] == 10210
        assert summary['uncached'] == 4481 and summary['cache_read'] == 384
        assert summary['cache_write'] is None
        db.insert_api_log_entry(entry('unknown', usage={'prompt_tokens': 89, 'completion_tokens': 0}))
        db.insert_api_log_entry(entry('create', usage=dict(
            input_tokens=40, cache_read_input_tokens=8, cache_creation_input_tokens=12, output_tokens=0)))
        db._conn.execute('DELETE FROM api_log_entries')
        db._conn.commit()
        data = db.usage_report(bucket='month')
        for metrics in [data['summary'], data['series'][0], data['series'][0]['models'][0], data['groups'][0]]:
            assert metrics['uncached'] == 4521
            assert metrics['cache_read'] == 392
            assert metrics['cache_write'] == 12
            assert metrics['input'] - sum(metrics[k] for k in ('uncached','cache_read','cache_write')) == 89
    finally:
        db.close()


async def test_time_price_validation_and_disabling(tmp_path):
    async with running(tmp_path) as (client, state):
        await add_config(client)
        base = await current(client)
        for invalid in [
            dict(periods=[band('8:00')]), dict(periods=[band('00:00', '24:00')]),
            dict(periods=[band('08:00','08:00')]), dict(periods=[band(), band('05:59','08:00')]),
            dict(periods=[band(), band('23:00','23:30')]), dict(periods=[band(rate='-3')]),
            dict(periods=[band()] * 25), dict(periods=[band()], utc_offset=900),
            dict(periods=[band()], utc_offset=True), dict(periods=[band()], utc_offset=1),
        ]:
            assert (await client.put('usage/prices', json=base | invalid)).status_code == 422
        assert await current(client) == base
        price = await save(client, input='10', periods=[band(), band('06:00','09:00')], utc_offset=480)
        assert await current(client) == price
        assert price['periods'][0] == band() and price['utc_offset'] == 480
        result = await save(client, periods=[], utc_offset=None)
        assert not result.get('periods') and not result.get('utc_offset')
        assert await current(client) == result


async def test_send_time_freeze_and_minute_precise_reprice(tmp_path, monkeypatch):
    import server.appdb as module

    async with running(tmp_path) as (client, state):
        await add_config(client)
        db = state.app_db
        await save(client, input='10', periods=[band()], utc_offset=480)
        clock = datetime.fromisoformat('2026-12-15T14:30:00+00:00')
        class Clock:
            @classmethod
            def now(cls):
                return clock
        monkeypatch.setattr(module, 'datetime', Clock)
        frozen = db.usage_snapshot('channel', 'mock')
        assert frozen['price']['input'] == '2'
        for n, time in enumerate(['14:29:59', '14:30:00', '21:59:59', '22:00:00']):
            clock = datetime.fromisoformat('2026-12-15T' + time + '+00:00')
            snap = db.usage_snapshot('channel', 'mock')
            db.insert_api_log_entry(entry(str(n), ts=snap['started_at'], usage=TOKENS, price=snap['price']))
        before = await report(client, order='asc')
        assert [r['cost'] for r in before['requests']] == ['1','0.2','0.2','1']
        new = await save(client, input='20', periods=[band(rate='4')], overwrite_history=True)
        assert new['history_updated'] == 4
        db.insert_api_log_entry(entry('late', ts=frozen['started_at'], usage=TOKENS, price=frozen['price']))
        result = await report(client, order='asc')
        assert [r['cost'] for r in result['requests']] == ['2','0.4','0.2','0.4','2']
        assert result['summary']['costs'] == {'CNY': '5'}
        (await client.delete('logs/api')).raise_for_status()
        saved = await save(client, input='30', periods=[band(rate='1')], overwrite_history=True)
        assert saved['history_updated'] == 5
        assert Decimal((await report(client))['summary']['costs']['CNY']) == Decimal('6.3')


def test_legacy_minute_recovery_and_ambiguous_repricing(tmp_path):
    path = tmp_path / 'legacy.db'
    db = AppDatabase(path)
    try:
        base = dict(config='channel', model='mock', version=0, currency='USD', input='10',
                    output='0', cache_read='0', cache_write='0')
        price = db.save_usage_price(base)
        for n, time in enumerate(['21:10', '22:29', '22:29', '23:10']):
            db.insert_api_log_entry(entry(str(n), ts=f'2026-12-18T{time}:00+08:00',
                                          usage=TOKENS, price=price))
        with db._conn as conn:
            conn.execute("DELETE FROM api_log_entries WHERE ts NOT LIKE '%T21:%'")
            conn.execute('DROP INDEX usage_open_hours')
            conn.execute('ALTER TABLE usage_hourly DROP COLUMN minute')
            conn.execute('ALTER TABLE usage_hourly DROP COLUMN uncached')
            conn.execute('ALTER TABLE usage_prices DROP COLUMN schedule')
    finally:
        db.close()
    db = AppDatabase(path)
    try:
        assert db.usage_report()['summary']['uncached'] == 400000
        assert [r[0] for r in db._conn.execute(
            'SELECT minute FROM usage_hourly ORDER BY hour')] == [10, -1, -1]
        change = dict(base, version=1, input='20', periods=[band()], overwrite_history=True)
        db._conn.execute('''CREATE TRIGGER stop_update BEFORE UPDATE ON usage_hourly
                            WHEN OLD.hour='23' BEGIN SELECT RAISE(ABORT, 'stop'); END''')
        with pytest.raises(sqlite3.IntegrityError, match='stop'):
            db.save_usage_price(change)
        assert db.usage_report()['summary']['costs'] == {'USD': '4'}
        db._conn.execute('DROP TRIGGER stop_update')
        result = db.save_usage_price(change)
        assert result['history_updated'] == result['history_skipped'] == 2
        assert db.usage_report()['summary']['costs'] == {'USD': '4.2'}
    finally:
        db.close()


@pytest.mark.parametrize(('timestamp', 'offset', 'expected'), [
    ('2026-12-18T22', None, None),
    ('2026-12-18T23:xx', None, '2'),
    ('2026-12-18T99:00', None, None),
    ('2026-12-18T22:75', None, None),
    ('2026-12-18T22:35', 0, None),
    ('2026-12-18T22:35+aa:bb', 0, None),
    ('2026-12-18T22:35+29:61', 0, None),
    ('2026-12-18T14:30Z', 480, '2'),
    ('2026-12-18T14:30:00-08:00', 0, '2'),
])
def test_uncertain_timestamps_never_guess_rates(timestamp, offset, expected):
    price = dict(input='10', output='0', cache_read='0', cache_write='0',
                 periods=[band()], utc_offset=offset)
    assert effective_price(price, timestamp)['input'] == expected


def test_unambiguous_hour_despite_boundary():
    price = dict(input='2', output='0', cache_read='0', cache_write='0', periods=[band()])
    assert effective_price(price, '2026-12-18T22')['input'] == '2'


async def test_missing_cache_rate_explains_unpriced_calls_after_purge(tmp_path):
    from test_usage_repricing import finish

    async with running(tmp_path) as (client, state):
        await add_config(client)
        await save(client, input='1', output='4', cache_write='0.02')
        finish(state, 'miss', usage=TOKENS)
        finish(state, 'hit', usage=dict(TOKENS, prompt_cache_hit_tokens=50000))
        finish(state, 'unknown', usage={'prompt_tokens': 100})
        state.app_db.clear_api_details()
        data = await report(client)
        assert data['summary']['costs'] == {'CNY': '0.1'}
        assert data['summary']['priced'] == 1
        assert data['missing_prices'] == {'cache_read': 1}
        await save(client, cache_read='0.02', overwrite_history=True)
        data = await report(client)
        assert data['missing_prices'] == {}
        assert data['summary']['costs'] == {'CNY': '0.151'}
        assert data['summary']['priced'] == 2


async def test_missing_prices_use_original_period_and_report_filters(tmp_path):
    async with running(tmp_path) as (client, state):
        await add_config(client)
        period = dict(band(), cache_read=None)
        await save(client, input='1', output='4', cache_read='0', periods=[period], utc_offset=480)
        price = await current(client)
        for hour in ('20', '23'):
            record = entry(hour, ts=f'2026-12-18T{hour}:30:00+08:00',
                           usage=dict(TOKENS, prompt_cache_hit_tokens=1200), price=price)
            state.app_db.insert_api_log_entry(record)
        await save(client, periods=[band()])
        assert (await report(client, hour='20'))['missing_prices'] == {}
        assert (await report(client, hour='23'))['missing_prices'] == {'cache_read': 1}
        assert (await report(client, status='error'))['missing_prices'] == {}
