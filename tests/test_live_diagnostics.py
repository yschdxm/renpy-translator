"""通过 API 复验用户能拿到的故障编号、AI 诊断与用量。"""
import json
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from live_app import running


async def test_ui_error_correlates_to_report_without_sending_free_text(tmp_path):
    async with running(tmp_path) as (client, _):
        status = (await client.get('logs/status')).raise_for_status().json()
        folder = Path(status['path'])
        assert folder.is_relative_to(tmp_path)
        result = await client.put('logs/verbose', params={'enabled': False})
        # 开发态仍为详细级别，生产环境可恢复为仅记录错误。
        assert result.json()['verbose'] == (not status['production'])
        (folder / 'app.log.1').write_text(
            'not json\n[]\n{"level":"INFO","id":"ignored"}\n'
            '{"level":"ERROR","id":"previous","message":"private-body"}\n', encoding='utf-8')
        fault = dict(id='012345abcdef', source='vue', type='TypeError', frame='app.js:12:30')
        assert (await client.post('logs/client', json=fault)).json() == {'id': fault['id']}
        assert (await client.post('logs/client', json={**fault, 'frame': '?key=bad'})).status_code == 422
        report = (await client.get('logs/report')).raise_for_status()
        assert report.headers['cache-control'] == 'no-store'
        with ZipFile(BytesIO(report.content)) as archive:
            assert archive.namelist() == ['diagnostics.json']
            raw = archive.read('diagnostics.json')
        assert b'private-body' not in raw and b'ignored' not in raw
        errors = {row['id']: row for row in json.loads(raw)['errors'] if 'id' in row}
        assert 'previous' in errors
        assert errors[fault['id']]['event'] == 'client.vue TypeError'
        assert (await client.get('logs/report', headers={'Sec-Fetch-Site': 'cross-site'})).status_code == 403


async def test_detail_visibility_pagination_and_usage_survive_purge(tmp_path):
    async with running(tmp_path) as (client, state):
        for idx in range(3):
            await state.run_sync(state.app_db.insert_api_log_entry, dict(
                ts='2026-12-21T01:00:00', duration_ms=20, ok=idx != 0, attempt=1,
                task_type='ui' if idx == 1 else 'dialogue', model='fixture',
                request={'text': f'sample-{idx}', 'api_key': 'fixture-only-secret'},
                response={'content': 'sample-output'}, meta={'provider': 'custom'},
                usage={'input_tokens': 12, 'output_tokens': 6}))
        page = (await client.get('logs/api?task_type=dialogue&limit=1')).json()
        assert len(page['entries']) == 1
        latest = page['entries'][0]
        assert 'request' not in latest and 'response' not in latest
        older = (await client.get('logs/api', params={'before_id': latest['id'],
                                                     'task_type': 'dialogue'})).json()['entries']
        assert len(older) == 1 and not older[0]['ok']
        path = f"logs/api/{latest['id']}"
        detail = (await client.get(path)).raise_for_status()
        assert detail.headers['cache-control'] == 'no-store'
        assert 'sample-2' in detail.text and 'fixture-only-secret' not in detail.text
        headers = {'Origin': 'https://example.invalid'}
        assert (await client.get(path, headers=headers)).status_code == 403
        assert (await client.delete('logs/api', headers=headers)).status_code == 403
        usage = (await client.get('logs/usage?task_type=dialogue')).json()
        assert usage[0]['input'] == 24 and usage[0]['calls'] == 2 and usage[0]['failed'] == 1
        assert (await client.delete('logs/api')).json()['ok']
        assert not (await client.get('logs/api')).json()['entries']
        expired = await client.get(path)
        assert expired.status_code == 404 and expired.json()['error']['code'] == 'TRACE_EXPIRED'
        assert (await client.get('logs/usage?task_type=dialogue')).json() == usage


async def test_usage_api_exposes_breakdown_and_ratios_without_double_counting(tmp_path):
    async with running(tmp_path) as (client, state):
        await state.run_sync(state.app_db.insert_api_log_entry, dict(
            ts='2026-12-22T01:00:00', duration_ms=15, ok=True, attempt=1,
            task_type='dialogue', model='fixture',
            request={'model': 'fixture'}, response={}, meta={'provider': 'custom'},
            usage={
                'prompt_tokens': 100,
                'prompt_tokens_details': {'cached_tokens': 30, 'cache_creation_input_tokens': 10},
                'completion_tokens': 40,
                'completion_tokens_details': {'reasoning_tokens': 12},
            }))
        await state.run_sync(state.app_db.insert_api_log_entry, dict(
            ts='2026-12-22T01:01:00', duration_ms=10, ok=True, attempt=1,
            task_type='dialogue', model='fixture',
            request={'model': 'fixture'}, response={}, meta={'provider': 'custom'},
            usage={'prompt_tokens': 50, 'completion_tokens': 10}))
        rows = (await client.get('logs/usage?task_type=dialogue')).raise_for_status().json()
        assert len(rows) == 1
        row = rows[0]
        assert row['input_total'] == 150
        assert row['output_total'] == 50
        assert row['cached_total'] == 30
        assert row['written_total'] == 10
        assert row['uncached_total'] == 60
        assert row['reasoning_total'] == 12
        assert row['measured'] == 100
        assert row['cache_hit_rate'] == 0.3
        assert row['measurable_ratio'] == 0.5
        assert row['usage_known_ratio'] == 1.0
        assert (await client.delete('logs/api')).json()['ok']
        assert (await client.get('logs/usage?task_type=dialogue')).json() == rows
