import asyncio
from concurrent.futures import Future
from types import SimpleNamespace
from unittest.mock import Mock, AsyncMock

import pytest

from server.errors import ApiError
from server.scheduler import fire
from server.state import AppState
from services import name_readiness as readiness


def test_timeout_preserves_shared_future_and_propagates_failure(tmp_path):
    prep = readiness.NamePreparationCoordinator()
    shared = Future()

    async def check():
        with pytest.raises(TimeoutError):
            await prep.wait_project_async(tmp_path, timeout=0.01, future=shared)
        assert not shared.cancelled()
        shared.set_exception(ValueError('failed'))
        with pytest.raises(ValueError, match='failed'):
            await prep.wait_project_async(tmp_path, future=shared)

    asyncio.run(check())
    prep.shutdown()


def test_directory_mutation_excludes_new_jobs_and_refuses_timeout(tmp_path, monkeypatch):
    prep = readiness.NamePreparationCoordinator()
    state = AppState.__new__(AppState)
    state.name_prep = prep
    state.project_manager = SimpleNamespace(project_dir=lambda name: tmp_path)

    async def check():
        for scope in ('demo', None):
            async with state.pause_name_preparation(scope):
                with pytest.raises(RuntimeError):
                    prep.request(tmp_path / 'project.db')
        for attr, scope in [('drain_project_async', 'demo'), ('drain_all_async', None)]:
            monkeypatch.setattr(prep, attr, AsyncMock(return_value=False))
            with pytest.raises(ApiError, match='.+'):
                async with state.pause_name_preparation(scope):
                    pytest.fail('must not enter a destructive operation')
            assert not prep._moving_all and not prep._mutating

    asyncio.run(check())
    prep.shutdown()


@pytest.mark.parametrize('pending', [True, False])
def test_scheduler_only_waits_for_existing_scan(tmp_path, monkeypatch, pending):
    def unexpected(*args, **kwargs):
        pytest.fail('定时任务不得核验源码或启动新扫描')

    monkeypatch.setattr(readiness, 'check_name_readiness_fast', unexpected)
    export = AsyncMock(return_value={'job_id': None})
    monkeypatch.setattr('server.tasks.export.start_export_game', export)
    rt = Mock()
    rt.db.db_path = tmp_path / 'project.db'
    rt.db_call = AsyncMock(return_value={})
    wait = AsyncMock(return_value={'state': 'deferred'} if pending else None)
    state = SimpleNamespace(
        project_runtime=lambda name: rt, name_prep=SimpleNamespace(wait_project_async=wait),
        app_db=Mock(), schedule_name_preparation=unexpected,
    )
    task = {'id': 1, 'kind': 'export.game', 'project': 'demo',
            'schedule_type': 'delay', 'schedule': {'minutes': 5}}
    state.app_db.get_scheduled_task.return_value = task.copy()
    result = asyncio.run(fire(state, task))
    wait.assert_awaited_once_with(rt.db.db_path)
    if pending:
        assert 'error' in result
        export.assert_not_awaited()
    else:
        assert 'error' not in result
        export.assert_awaited_once()
    rt.close.assert_called_once()
    rt.db.invalidate_name_caches.assert_not_called()


def test_cancelling_preparation_does_not_accept_new_subscribers(tmp_path, monkeypatch):
    import threading
    started, release = threading.Event(), threading.Event()
    prep = readiness.NamePreparationCoordinator()

    def worker(*args, **kwargs):
        started.set()
        release.wait(5)
        return {'state': 'ready'}

    monkeypatch.setattr(readiness, 'ensure_name_data', worker)
    try:
        first = prep.request(tmp_path)
        assert started.wait(2)
        assert prep.cancel_project(tmp_path)
        with pytest.raises(RuntimeError):
            prep.request(tmp_path, force_verify=True)
        release.set()
        with pytest.raises(InterruptedError):
            first['future'].result(timeout=2)
        assert prep.get_active(tmp_path) is None
    finally:
        release.set()
        prep.shutdown()
