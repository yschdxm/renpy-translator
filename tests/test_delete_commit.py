"""删除项目的取消回执、磁盘目录、计划与持久终态必须一致。"""
import asyncio
import shutil
import threading
from pathlib import Path

import pytest

from live_app import conflict, running, wait_job
from project_manager import ProjectManager
from server.appdb import AppDatabase
from server.jobs.registry import JobCancelled, JobRecoveryRequired
from server.project_delete import (
    _Deletion, _identity, check_pending_deletion, recover_project_deletions,
)


def _plan(db, project, enabled=True):
    return db.add_scheduled_task(dict(name='测试', project=project, kind='texts.translate-all.ui',
                                      schedule_type='delay', schedule={'minutes': 60}, enabled=enabled))


def _terminal(db, ident):
    return [e['data']['status'] for e in db.get_events(ident) if e['kind'] == 'status']


@pytest.mark.parametrize('phase', ['before', 'staged', 'rollback_error', 'before_commit', 'receipt', 'committed'])
async def test_delete_cancel_boundary(tmp_path, monkeypatch, phase):
    async with running(tmp_path) as (client, state):
        db, pm = state.app_db, state.project_manager
        pm.create_project('target', '').close()
        source = pm.project_dir('target')
        (source / 'extra').write_bytes(b'unchanged')
        plans = [_plan(db, 'target'), _plan(db, 'target!', False)]
        other = _plan(db, 'sample')
        before = db.list_scheduled_tasks()
        entered, release = threading.Event(), threading.Event()
        scan, rename, cleanup = Path.rglob, Path.rename, shutil.rmtree
        commit = _Deletion.commit

        def pause():
            entered.set()
            assert release.wait(8)

        def count(path, *args, **kwargs):
            yield from scan(path, *args, **kwargs)
            if path == source and phase == 'before':
                pause()

        def move(path, target):
            if target == source and phase == 'rollback_error':
                raise PermissionError('busy')
            result = rename(path, target)
            if path == source and phase in ('staged', 'rollback_error'):
                pause()
            return result

        def decide(op):
            if phase == 'before_commit':
                pause()
            result = commit(op)
            if phase == 'receipt':
                pause()
                raise OSError('lost acknowledgement')
            return result

        def remove(path, *args, **kwargs):
            if phase == 'committed':
                pause()
            return cleanup(path, *args, **kwargs)

        with monkeypatch.context() as patch:
            patch.setattr(Path, 'rglob', count)
            patch.setattr(Path, 'rename', move)
            patch.setattr(_Deletion, 'commit', decide)
            patch.setattr(shutil, 'rmtree', remove)
            ident = (await client.delete('projects/target')).raise_for_status().json()['job_id']
            try:
                assert await asyncio.to_thread(entered.wait, 4)
                if phase in ('staged', 'before_commit'):
                    assert not source.exists() and db.list_scheduled_tasks() == before
                    assert {p.name for p in pm.list_projects()} == {'sample'}
                if phase == 'receipt':
                    assert db.get_scheduled_task(plans[0])['project'] == ''
                response = await client.post(f'jobs/{ident}/cancel?immediate=true')
            finally:
                release.set()
            row = await wait_job(client, ident, 'succeeded', 'failed', 'cancelled')
        assert _terminal(db, ident) == [row['status']]
        if phase in ('committed', 'receipt'):
            conflict(response, 'NOT_CANCELLABLE')
            assert row['status'] == 'succeeded' and row['result'] == {'deleted': 'target'}
            assert not source.exists() and db.get_scheduled_task(other)['enabled']
            for tid in plans:
                plan = db.get_scheduled_task(tid)
                assert not plan['enabled'] and plan['project'] == ''
            assert all(e['kind'] != 'stopping' for e in db.get_events(ident))
        elif phase == 'rollback_error':
            assert response.status_code == 200 and row['status'] == 'failed'
            assert '待核对' in row['error'] and not source.exists()
            await state.run_sync(recover_project_deletions, db, pm)
            assert (source / 'extra').read_bytes() == b'unchanged'
            assert db.list_scheduled_tasks() == before and _terminal(db, ident) == ['failed']
        else:
            assert response.status_code == 200 and row['status'] == 'cancelled'
            assert pm.project_exists('target') and (source / 'extra').read_bytes() == b'unchanged'
            assert db.list_scheduled_tasks() == before


async def test_plan_transaction_failure_restores_project_and_all_plans(tmp_path):
    async with running(tmp_path) as (client, state):
        db, pm = state.app_db, state.project_manager
        pm.create_project('target', '').close()
        _plan(db, 'target')
        _plan(db, 'target')
        before = db.list_scheduled_tasks()
        with db._lock, db._conn as conn:
            conn.execute("""
                CREATE TEMP TRIGGER fail_second BEFORE UPDATE ON scheduled_tasks
                WHEN EXISTS(SELECT 1 FROM scheduled_tasks WHERE project='')
                BEGIN SELECT RAISE(ABORT, 'plan error'); END
            """)
        ident = (await client.delete('projects/target')).raise_for_status().json()['job_id']
        row = await wait_job(client, ident, 'failed', 'succeeded', 'cancelled')
        assert row['status'] == 'failed' and 'plan error' in row['error']
        assert _terminal(db, ident) == ['failed'] and pm.project_exists('target')
    db = AppDatabase(tmp_path / 'data/app.db')
    try:
        recover_project_deletions(db, pm)
        assert db.list_scheduled_tasks() == before and pm.project_exists('target')
    finally:
        db.close()


def _prepare(tmp_path, *, bound=False):
    db = AppDatabase(tmp_path / 'data/app.db')
    pm = ProjectManager()
    if bound:
        recover_project_deletions(db, pm)
    pm.create_project('target', '').close()
    _plan(db, 'target')
    ident = db.create_job('project.delete', '删除', {'name': 'target'})
    op = _Deletion(db, pm, ident, 'target', _identity(pm.project_dir('target')))
    op.prepare()
    return op


@pytest.mark.parametrize('phase', ['prepared', 'staged', 'cancelling', 'committed', 'cleaned'])
def test_restart_reconciles_directory_plans_and_receipt(tmp_path, phase):
    op = _prepare(tmp_path, bound=True)
    try:
        before = op.db.list_scheduled_tasks()
        assert before[0]['project_id'] == op.manager.catalog.check('target')[0]
        if phase != 'prepared':
            op.source.rename(op.staged)
        if phase == 'cancelling':
            assert op.try_cancel()
            with pytest.raises(JobCancelled):
                op.commit()
        if phase in ('committed', 'cleaned'):
            assert op.commit() == 1 and not op.try_cancel()
            if phase == 'cleaned':
                assert op.cleanup()
            op.manager.create_project('target', '').close()
            (op.source / 'new').touch()
            new_plan = _plan(op.db, 'target')
    finally:
        op.db.close()

    db = AppDatabase(tmp_path / 'data/app.db')
    try:
        recover_project_deletions(db, op.manager)
        db.mark_interrupted()
        recover_project_deletions(db, op.manager)
        row = db.get_job(op.job_id)
        assert not op.staged.exists() and op.manager.project_exists('target')
        if phase in ('committed', 'cleaned'):
            assert row['status'] == 'succeeded' and row['result'] == {'deleted': 'target'}
            assert _terminal(db, op.job_id) == ['succeeded']
            assert (op.source / 'new').exists() and db.get_scheduled_task(new_plan)['enabled']
            plan = db.get_scheduled_task(before[0]['id'])
            assert not plan['enabled'] and plan['project'] == ''
        else:
            assert db.list_scheduled_tasks() == before
            if phase == 'cancelling':
                assert row['status'] == 'cancelled' and _terminal(db, op.job_id) == ['cancelled']
            else:
                assert row['status'] == 'interrupted'
    finally:
        db.close()


def test_conflicting_restore_never_overwrites_either_copy(tmp_path):
    op = _prepare(tmp_path)
    try:
        op.source.rename(op.staged)
        op.manager.create_project('target', '').close()
        replacement = _identity(op.source)
        with pytest.raises(JobRecoveryRequired):
            recover_project_deletions(op.db, op.manager)
        with pytest.raises(JobRecoveryRequired):
            check_pending_deletion(op.db, op.manager, 'target')
        assert _identity(op.source) == replacement and _identity(op.staged) == op.directory_id
        assert op.db.list_scheduled_tasks()[0]['enabled']
    finally:
        op.db.close()


async def test_startup_recovers_receipt_before_marking_jobs_interrupted(tmp_path):
    op = _prepare(tmp_path)
    try:
        original = op.db.list_scheduled_tasks()[0]['id']
        op.source.rename(op.staged)
        op.db.update_scheduled_task(original, project='sample')
        added = _plan(op.db, 'target')
        assert op.commit() == 1
    finally:
        op.db.close()
    async with running(tmp_path) as (_, state):
        db = state.app_db
        assert not op.staged.exists() and not op.source.exists()
        assert state.interrupted_count == 0 and db.get_job(op.job_id)['status'] == 'succeeded'
        assert _terminal(db, op.job_id) == ['succeeded']
        # 没有历史绑定，仅改显示名不能让旧计划继承 sample 的执行权。
        kept = db.get_scheduled_task(original)
        assert kept['project'] == 'sample' and not kept['enabled'] and '身份' in kept['last_status']
        assert not db.get_scheduled_task(added)['enabled'] and not db.get_scheduled_task(added)['project']


async def test_committed_delete_survives_terminal_write_failure(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        db, pm = state.app_db, state.project_manager
        pm.create_project('target', '').close()
        update, writes = db.update_job, []

        def fail_once(ident, **fields):
            if 'status' in fields:
                writes.append(fields['status'])
                if len(writes) == 1:
                    raise OSError('transient')
            return update(ident, **fields)

        monkeypatch.setattr(db, 'update_job', fail_once)
        ident = (await client.delete('projects/target')).raise_for_status().json()['job_id']
        row = await wait_job(client, ident, 'failed', 'succeeded')
        assert row['result'] == {'deleted': 'target'} and writes == ['succeeded', 'succeeded']
        assert _terminal(db, ident) == ['succeeded'] and not pm.project_exists('target')


async def test_cleanup_failure_does_not_undo_success_or_delete_replacement(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        db, pm = state.app_db, state.project_manager
        pm.create_project('target', '').close()
        tid = _plan(db, 'target')
        retained = []

        def fail(path):
            retained.append(path)
            raise PermissionError('busy')

        with monkeypatch.context() as patch:
            patch.setattr(shutil, 'rmtree', fail)
            ident = (await client.delete('projects/target')).raise_for_status().json()['job_id']
            row = await wait_job(client, ident, 'failed', 'succeeded')
        assert row['status'] == 'succeeded' and '重启' in row['stage']
        assert retained[0].is_dir() and not pm.project_exists('target')
        assert db.get_scheduled_task(tid)['project'] == ''
        pm.create_project('target', '').close()
    db = AppDatabase(tmp_path / 'data/app.db')
    try:
        recover_project_deletions(db, pm)
        assert not retained[0].exists() and pm.project_exists('target')
        assert _terminal(db, ident) == ['succeeded']
    finally:
        db.close()
