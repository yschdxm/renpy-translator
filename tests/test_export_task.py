"""真实导出任务编排，隔离 SDK 和故障注入。"""
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from server.jobs import JobCancelled
from server.tasks.export import start_export_game
from services import game_export, original_rpyc
from services.export_healer import ExportHealer


@pytest.mark.parametrize('failure', ['cancel', 'disk', 'late_cancel', 'success', 'reexport', 'invalid'])
async def test_packaging_preserves_previous_archive(tmp_path, sample_project, monkeypatch, failure):
    async def invoke(fn, *args, **kwargs):
        return fn(*args, **kwargs)

    state = SimpleNamespace(db=sample_project, run_sync=invoke, db_call=invoke, logger=Mock(),
                            project_manager=Mock(), current_project='sample', jobs=Mock(),
                            root=tmp_path, translator=None)
    state.project_manager.project_dir.return_value = tmp_path / 'projects/sample'
    destination = tmp_path / 'exports/sample/sample-translated.zip'
    destination.parent.mkdir(parents=True)
    destination.write_bytes(b'previous')
    monkeypatch.setattr('server.sdk_download.ensure_sdk', AsyncMock(return_value='fixture'))
    monkeypatch.setattr('services.game_pipeline.record_sdk_usage', Mock())
    monkeypatch.setattr(original_rpyc, 'restore_original_rpyc', Mock(return_value={'restored': 1}))
    exporter = Mock()
    exporter.export.side_effect = lambda *a, **kw: {'success': True}
    monkeypatch.setattr(game_export, 'GameExporter', Mock(return_value=exporter))
    results = {'reexport': ['reexport', 'ok'], 'invalid': ['failed']}.get(failure, ['ok'])
    monkeypatch.setattr(ExportHealer, 'validate_and_heal', AsyncMock(side_effect=results))
    job = Mock()
    job.cancel_event.is_set.return_value = False

    def write_package(root, target, **kwargs):
        target.write_bytes(b'partial')
        if failure == 'cancel':
            raise game_export.ExportCancelled()
        if failure == 'disk':
            raise OSError('disk full')
        target.write_bytes(b'complete')
        if failure == 'late_cancel':
            job.check_cancelled.side_effect = JobCancelled()

    monkeypatch.setattr(game_export, 'zip_directory', write_package)
    await start_export_game(state)
    execute = state.jobs.create.call_args.args[3]
    if failure in ('success', 'reexport'):
        result = await execute(job)
        assert result['package'] == str(destination)
        assert destination.read_bytes() == b'complete'
        assert exporter.export.call_count == len(results)
    else:
        expected = {'cancel': game_export.ExportCancelled, 'late_cancel': JobCancelled,
                    'disk': OSError, 'invalid': RuntimeError}
        with pytest.raises(expected[failure]):
            await execute(job)
        assert destination.read_bytes() == b'previous'
    assert list(destination.parent.iterdir()) == [destination]
