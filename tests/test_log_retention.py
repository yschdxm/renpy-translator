"""仅使用临时目录中的模拟日志。"""
from datetime import date, timedelta
import json

from live_app import running
from logger import TranslationLogger


async def test_history_beyond_ring_incremental_restart_and_expiry(tmp_path):
    async with running(tmp_path) as (client, state):
        status = (await client.get('logs/status')).json()
        assert status['retention_days'] == 30
        for days in [0, True, 3651, 1.5]:
            assert (await client.put('logs/retention', json={'days': days})).status_code == 422
        for n in range(510):
            state.logger.info(f'event-{n} password=fixture-only', 'archive')
        history = (await client.get('logs/history')).raise_for_status().json()
        rows = [r for r in history['entries'] if r['panel'] == 'archive']
        assert len(rows) == len({r['id'] for r in rows}) == 510
        assert 'fixture-only' not in str(rows)
        state.logger.warning('last', 'archive')
        delta = (await client.get('logs/history', params={'cursor': history['cursor']})).json()
        assert not delta['reset'] and [r['message'] for r in delta['entries']] == ['last']
        assert not (await client.get('logs/history', params={'cursor': delta['cursor']})).json()['entries']
        assert (await client.get('logs/history?cursor=bad')).json()['reset']
        assert (await client.put('logs/retention', json={'days': 7})).json()['retention_days'] == 7
        old = date.today() - timedelta(days=3)
        archive = tmp_path / 'logs' / f'app.{old}.log'
        archive.write_text(json.dumps(dict(time=f'{old} 02:00:00', module='renpy_translator.archive',
                                           level='ERROR', message='older')) + '\ninvalid\n')
        assert (await client.get('logs/history')).json()['entries'][0]['message'] == 'older'
        assert (await client.put('logs/retention', json={'days': 1})).json()['retention_days'] == 1
        assert not archive.exists()
        fresh = (await client.get('logs/history', params={'cursor': delta['cursor']})).json()
        assert fresh['reset'] and fresh['retention_days'] == 1
        assert not any(r['message'] == 'older' for r in fresh['entries'])
        state.logger.file_handler = None
        assert (await client.get('logs/history')).status_code == 503
    from server.app import create_app
    app = create_app(tmp_path)
    async with app.router.lifespan_context(app):
        logger = app.state.app_state.logger
        assert logger.status()['retention_days'] == 1
        restored = logger.history()['entries']
        assert [r for r in restored if r['panel'] == 'archive'][:510] == rows


def test_rotation_legacy_production_and_relocation(tmp_path):
    logger = TranslationLogger(root=tmp_path, production=True)
    logger.info('never on disk')
    logger.error('initial', 'task')
    first = logger.history()
    assert [e['message'] for e in first['entries']] == ['initial']
    logger.file_handler.day = date.today() - timedelta(days=1)
    logger.error('next', 'task')
    new = logger.history(first['cursor'])
    assert new['reset'] and [r['message'] for r in new['entries']] == ['initial', 'next']
    logger.relocate(tmp_path / 'new')
    assert not logger.history()['entries']



def test_read_chunks_and_locked_archive(tmp_path, monkeypatch):
    from logger import redact
    from pathlib import Path
    for secret in ('Authorization: Basic fixture', 'Cookie: a=1; b=fixture', r'{"password":"ab\"fixture"}'):
        assert 'fixture' not in redact(secret)
    logger = TranslationLogger(root=tmp_path, production=True)
    handler = logger.file_handler
    monkeypatch.setattr(handler, 'batch_size', 2)
    old = date.today() - timedelta(days=4)
    archive = tmp_path / 'logs' / f'app.{old}.log'
    archive.write_text((json.dumps(dict(time=f'{old} 01:02:03', module='test', level='ERROR', message='past')) + '\n') * 3)
    for i in range(3):
        logger.error(f'now{i}')
    result = logger.history()
    messages = []
    while True:
        assert len(result['entries']) <= 2
        messages.extend(row['message'] for row in result['entries'])
        if not result['more']:
            break
        result = logger.history(result['cursor'])
    assert messages == ['past'] * 3 + ['now0', 'now1', 'now2']
    original = Path.unlink
    def locked(path, *args, **kwargs):
        if path == archive:
            raise PermissionError
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'unlink', locked)
    logger.set_retention(1)
    assert logger.status()['warning'] == 'PermissionError'
    logger.error('unblocked')
    assert logger.history()['entries'][0]['message'] == 'now0'
    assert logger.history(result['cursor'])['reset']
