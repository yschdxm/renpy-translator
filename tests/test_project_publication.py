"""在发布关键边界模拟进程退出，重新打开应用库核对回执与人工数据。"""
from contextlib import closing
from types import SimpleNamespace

import pytest

from project_manager import ProjectManager
from server.appdb import AppDatabase
from server.project_delete import recover_project_deletions
from live_app import running, wait_job, conflict


def _job(db):
    ident = db.create_job('project.update', '测试更新', {'name': 'demo'})
    return SimpleNamespace(id=ident, check_cancelled=lambda: None, committed_result=None,
                           guard_cancellation=lambda cancel: None)


def _setup(tmp_path):
    pm = ProjectManager()
    db = AppDatabase(tmp_path / 'data/app.db')
    recover_project_deletions(db, pm)
    with closing(pm.create_project('demo', '')) as old:
        old.set_meta('style_guide', '人工保留')
    folder = pm.project_dir('demo')
    (folder / 'game').mkdir()
    (folder / 'game' / 'old').touch()
    (folder / 'custom').touch()
    return pm, db, folder


@pytest.mark.parametrize('stage', ['copy', 'ready', 'switch', 'receipt'])
def test_restart_reconciles_torn_update_and_preserves_manual_data(tmp_path, stage):
    from server.project_publication import UpdatePublication
    pm, db, folder = _setup(tmp_path)
    with closing(db):
        before = pm.catalog.check('demo')
        job = _job(db)
        publication = UpdatePublication(pm.catalog, 'demo', job)
        staged = publication.prepare()
        if stage != 'copy':
            with closing(staged.open_project('demo')) as new:
                new.set_meta_many({'style_guide': '新版', 'workspace_generation': '2'})
            (staged.project_dir('demo') / 'game').mkdir()
            (staged.project_dir('demo') / 'game' / 'new').touch()
            if stage != 'ready':
                publication.begin_commit({'success': True})
                publication.switch()
                if stage == 'receipt':
                    publication.confirm()
    with closing(AppDatabase(tmp_path / 'data/app.db')) as reopened:
        for _ in range(2):
            recover_project_deletions(reopened, pm)
            reopened.mark_interrupted()
        receipt = stage == 'receipt'
        assert pm.catalog.check('demo') == (before[0], {'receipt': 2, 'switch': 3}.get(stage, 1))
        with closing(pm.open_project('demo')) as db:
            assert db.get_meta('style_guide') == ('新版' if receipt else '人工保留')
        assert (folder / 'custom').exists()
        assert [p.name for p in (folder / 'game').iterdir()] == ['new' if receipt else 'old']
        assert reopened.get_job(job.id)['status'] == ('succeeded' if receipt else 'interrupted')
        if receipt:
            assert reopened.get_job(job.id)['result'] == {
                'success': True, 'project_id': before[0], 'generation': 2}
        assert [p.name for p in pm.list_projects()] == ['demo']


async def test_update_uses_snapshot_rejects_old_generation_and_renames_bound_plan(tmp_path, monkeypatch):
    from tests.test_project_flows_api import _install_fake_sdk, _make_game_dir, _setup_sdk_getter
    async with running(tmp_path) as (client, state):
        _install_fake_sdk(monkeypatch, tmp_path / 'sdk', 'translate chinese s_1:\n    "Hi"\n')
        _setup_sdk_getter(state, tmp_path / 'sdk', monkeypatch)
        monkeypatch.setattr('server.api.embedded.schedule_local_scan', lambda *a: None)
        pm = state.project_manager
        with closing(pm.create_project('demo', '')) as db:
            db.set_meta('style_guide', '人工保留')
        plan = dict(name='计划', project='demo', kind='ui.hints-rebuild',
                    schedule_type='delay', schedule={'minutes': 30})
        tid = (await client.post('scheduled', json=plan)).raise_for_status().json()['id']
        meta = (await client.get('projects/demo/meta')).raise_for_status().json()
        old = dict(project_id=meta['project_id'], generation=meta['generation'])
        source = _make_game_dir(tmp_path / 'next')
        data = {'game_dir': str(source), 'backup': False}
        response = await client.post('projects/demo/update', json=data, params=old)
        result = await wait_job(client, response.raise_for_status().json()['job_id'], 'succeeded', 'failed')
        assert result['status'] == 'succeeded'
        assert pm.catalog.check('demo') == (old['project_id'], 2)
        assert result['result']['project_id'] == old['project_id']
        assert result['result']['generation'] == 2
        conflict(await client.post('projects/demo/update', json=data, params=old), 'SCOPE_CHANGED')
        backups = list((pm.project_dir('demo') / 'backups').glob('project-*.db'))
        assert len(backups) == 1
        with closing(pm.open_project('demo')) as db:
            assert db.get_meta('style_guide') == '人工保留'
        params = dict(old, generation=2)
        (await client.patch('projects/demo', params=params, json={'new_name': 'moved'})).raise_for_status()
        assert pm.catalog.check('moved') == (old['project_id'], 2)
        saved = state.app_db.get_scheduled_task(tid)
        assert saved['enabled'] and saved['project'] == 'moved' and pm.catalog.schedule_matches(saved)


@pytest.mark.parametrize('published', [False, True])
def test_create_restart_never_opens_unfinished_project(tmp_path, published):
    from server.project_publish_new import NewProject
    pm = ProjectManager()
    with closing(AppDatabase(tmp_path / 'data/app.db')) as app:
        recover_project_deletions(app, pm)
        ident = app.create_job('project.create', '创建', {}, owner_kind='pending')
        job = SimpleNamespace(id=ident, guard_cancellation=lambda _: None, check_cancelled=lambda: None)
        op = NewProject(pm.catalog, 'fresh', job)
        op.reserve()
        with closing(pm.create_project('fresh', '')) as db:
            identity = db.get_meta('translation_project_id')
        assert not pm.list_projects()
        if published:
            op.commit({'success': True})
    with closing(AppDatabase(tmp_path / 'data/app.db')) as app:
        for _ in range(2):
            recover_project_deletions(app, pm)
            app.mark_interrupted()
        row = app.get_job(ident)
        if published:
            assert row['status'] == 'succeeded' and row['project_id'] == identity
            assert row['result'] == {'success': True, 'project_id': identity, 'generation': row['generation']}
            assert [p.name for p in pm.list_projects()] == ['fresh']
        else:
            assert row['status'] == 'interrupted'
            assert not pm.project_exists('fresh') and not pm.list_projects()


def test_interrupted_rename_reconciles_original_plan_and_name(tmp_path, monkeypatch):
    pm, db, folder = _setup(tmp_path)
    with closing(db):
        target = pm.catalog.check('demo')
        tid = db.add_scheduled_task(dict(name='计划', project='demo', kind='ui.hints-rebuild',
                                         schedule_type='delay', schedule={'minutes': 10}))
        def crash(_):
            raise OSError('interrupt')
        monkeypatch.setattr(pm.catalog, '_finish_rename', crash)
        with pytest.raises(OSError):
            pm.catalog.rename('demo', 'moved', pause=False)
        assert not folder.exists()
        recover_project_deletions(db, pm)
        assert pm.catalog.check('moved') == target
        task = db.get_scheduled_task(tid)
        assert task['enabled'] and pm.catalog.schedule_matches(task) and task['project'] == 'moved'
        with closing(pm.create_project('demo', '')) as new:
            assert new.get_meta('translation_project_id') != target[0]
            assert int(new.get_meta('workspace_generation')) > target[1]


@pytest.mark.parametrize('late', [False, True])
def test_cancellation_and_late_writes_never_publish_stale_snapshot(tmp_path, late):
    from server.project_publication import UpdatePublication
    from server.jobs.registry import JobCancelled, JobRecoveryRequired
    pm, db, folder = _setup(tmp_path)
    with closing(db):
        job = _job(db)
        publication = UpdatePublication(pm.catalog, 'demo', job)
        staged = publication.prepare()
        with closing(staged.open_project('demo')) as db2:
            db2.set_meta('workspace_generation', '2')
        (staged.project_dir('demo') / 'game').mkdir()
        if late:
            with closing(pm.open_project('demo')) as manual:
                manual.set_meta('style_guide', '更新中的人工编辑')
        else:
            assert publication.cancel()
        with pytest.raises(JobRecoveryRequired if late else JobCancelled):
            publication.begin_commit({})
        publication.finish()
        assert pm.catalog.check('demo')[1] == 1
        assert not (folder / 'backups').exists()
        assert (folder / 'game' / 'old').exists()
        with closing(pm.open_project('demo')) as old:
            assert old.get_meta('style_guide') == ('更新中的人工编辑' if late else '人工保留')


def test_half_backup_cannot_replace_full_backup_or_change_live_generation(tmp_path, monkeypatch):
    from server.project_publication import UpdatePublication
    pm, db, folder = _setup(tmp_path)
    backup = folder / 'backups' / 'project-20110101-000000.db'
    backup.parent.mkdir()
    backup.write_bytes(b'before')
    with closing(db):
        def abort(_source, dest, progress):
            dest.write_bytes(b'partial')
            raise OSError('cancel')
        monkeypatch.setattr('server.project_publication.clone_sqlite_readonly', abort)
        publication = UpdatePublication(pm.catalog, 'demo', _job(db))
        with pytest.raises(OSError):
            publication.prepare()
        publication.finish()
        assert backup.read_bytes() == b'before'
        assert not publication.root.exists()
        assert pm.catalog.check('demo')[1] == 1
        assert (folder / 'game' / 'old').exists()


def test_failed_reopen_is_quarantined_and_keeps_both_versions(tmp_path, monkeypatch):
    from server import project_publication
    from server.errors import ApiError
    from server.jobs.registry import JobRecoveryRequired
    pm, db, folder = _setup(tmp_path)
    with closing(db):
        op = project_publication.UpdatePublication(pm.catalog, 'demo', _job(db))
        staged = op.prepare()
        with closing(staged.open_project('demo')) as new:
            new.set_meta('workspace_generation', '2')
        (staged.project_dir('demo') / 'game').mkdir()
        op.begin_commit({'success': True})
        assert not op.cancel()
        op.switch()
        def fail(*args):
            raise JobRecoveryRequired('reopen')
        with monkeypatch.context() as patch:
            patch.setattr(project_publication, '_verify', fail)
            with pytest.raises(JobRecoveryRequired):
                op.confirm()
        op.finish()
        recover_project_deletions(db, pm)
        assert (folder / 'project.db').exists() and (op.old / 'project.db').exists()
        assert (op.old / 'game' / 'old').exists()
        with pytest.raises(ApiError):
            pm.open_project('demo')
        pm.create_project('unrelated', '').close()
        assert [p.name for p in pm.list_projects()] == ['unrelated']
