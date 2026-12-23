"""应用日志的事件身份、采集时间和脱敏边界。"""
import logging
from collections import deque
from datetime import datetime

from live_app import running
from server.state import _RingBufferHandler


def _entry():
    record = logging.LogRecord('renpy_translator.ring_test', logging.INFO, __file__, 1,
                               'synthetic password=%s', ('fixture-only-value',), None)
    record.created = 1735689600.123456
    record.trace_id = 'same-trace'
    return record


def test_same_millisecond_distinct_ids_and_sanitized_fields():
    buffer = deque(maxlen=2)
    handler = _RingBufferHandler(buffer)
    handler.setFormatter(logging.Formatter())
    for _ in range(2):
        handler.handle(_entry())
    first, second = buffer
    assert first['id'] and second['id'] and first['id'] != second['id']
    assert first['ts'] == second['ts'] == datetime.fromtimestamp(
        _entry().created).astimezone().isoformat(timespec='milliseconds')
    assert first['time'] == first['ts'][11:19]
    assert first['message'] == 'synthetic password=[已过滤]'
    assert set(first) == {'time', 'ts', 'level', 'panel', 'message', 'id'}
    handler.handle(_entry())
    assert buffer[0] == second
    assert buffer[1]['id'] not in {first['id'], second['id']}


async def test_logs_api_preserves_ids_after_ring_rollover(tmp_path):
    async with running(tmp_path) as (client, state):
        handler = next(h for h in state.logger._logger.handlers if isinstance(h, _RingBufferHandler))
        capacity = state.log_buffer.maxlen
        for _ in range(capacity):
            handler.handle(_entry())

        async def snapshot(limit):
            response = await client.get('logs', params={'limit': limit, 'panel': 'ring_test'})
            response.raise_for_status()
            rows = response.json()
            assert all(row['message'] == 'synthetic password=[已过滤]' for row in rows)
            return rows

        before = await snapshot(capacity)
        assert len(before) == capacity
        assert len({row['id'] for row in before}) == capacity
        assert await snapshot(2) == before[-2:]
        handler.handle(_entry())
        after = await snapshot(capacity)
        assert after[:-1] == before[1:]
        assert after[-1]['id'] not in {row['id'] for row in before}
        assert after[-1]['ts'] == before[0]['ts']
        assert after[-1]['time'] == before[0]['time']
