"""用量趋势和时间线必须来自同一筛选快照，不受详情分页影响。"""
import pytest

from live_app import running
from test_usage_report import entry, report


@pytest.mark.parametrize('bucket, periods', [
    ('month', ['2025-12', '2026-01', '2026-03']),
    ('year', ['2025', '2026']),
])
async def test_stacked_usage_and_timeline(tmp_path, bucket, periods):
    async with running(tmp_path) as (client, state):
        for i, day in enumerate(['2025-12-31', '2026-01-01', '2026-01-01', '2026-03-02']):
            record = entry(str(i), ts=day+'T10:20:03+08:00', project_id=f'p{i%2}',
                           project=f'Game {i%2}', usage={'prompt_tokens': 120, 'completion_tokens': i})
            record['model'] = f'model-{i%2}'
            state.app_db.insert_api_log_entry(record)
        data = await report(client, size=1, bucket=bucket)
        assert [p['bucket'] for p in data['series']] == periods
        assert len(data['requests']) == 1
        assert len(data['timeline']) == data['total'] == 4
        assert all(set(event) == {'id', 'ts', 'duration_ms', 'ok', 'model', 'task'} for event in data['timeline'])
        for p in data['series']:
            for dimension in ('models', 'projects'):
                assert sum(g['tokens'] for g in p[dimension]) == p['tokens']
        assert {g['label'] for g in data['series'][1]['projects']} == {'Game 0', 'Game 1'}
        filtered = await report(client, bucket=bucket, project='p1', end='2026-02-28')
        assert len(filtered['timeline']) == filtered['summary']['count'] == 1
        assert filtered['series'][0]['models'][0]['label'] == 'model-1'
        assert filtered['series'][0]['tokens'] == 121


@pytest.mark.parametrize('order', ['asc', 'desc'])
def test_mixed_cost_sort_unknown_currency(order):
    from server.usage import _paginate

    rows = [dict(id=i, ts='2025-01-01T00:00:00', cost=cost, currency=currency)
            for i, (cost, currency) in enumerate([('0', None), ('1', 'USD'), (None, None)])]
    result = _paginate(rows, 'cost', order, 1, 20)
    assert [item['id'] for item in result] == ([0, 1, 2] if order == 'asc' else [1, 0, 2])
