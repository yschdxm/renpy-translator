"""同名重建、身份迁移与定时任务必须以磁盘和持久目录为准。"""
from contextlib import closing

import pytest

from db.snapshot import clone_sqlite_readonly
from live_app import conflict, running, wait_job
from project_manager import ProjectManager
from server.appdb import AppDatabase
from server.project_delete import recover_project_deletions


def test_creation_and_import_use_independent_identity(tmp_path):
    pm = ProjectManager()
    with closing(pm.create_project('first', '')) as db:
        identity = db.get_meta('translation_project_id')
        assert identity and db.get_meta('workspace_generation') == '1'
        db.set_meta('workspace_generation', '25')
    assert pm.import_from_zip(pm.project_dir('first'), 'second')['success']
    with closing(pm.open_project('second')) as db:
        assert db.get_meta('translation_project_id') not in ('', identity)
        assert db.get_meta('workspace_generation') == '1'


def test_restart_migrates_once_and_quarantines_duplicate_and_restore(tmp_path):
    pm = ProjectManager()
    with closing(pm.create_project('legacy', '')) as db:
        db.set_meta_many({'translation_project_id': '', 'workspace_generation': '', 'style_guide': '手工'})
    with closing(AppDatabase(tmp_path / 'data/app.db')) as app:
        recover_project_deletions(app, pm)
        with closing(pm.open_project('legacy')) as db:
            identity = db.get_meta('translation_project_id')
            assert identity and db.get_meta('workspace_generation') == '1'
            assert db.get_meta('style_guide') == '手工'
        recover_project_deletions(app, pm)
        assert [(p.project_id, p.generation) for p in pm.list_projects()] == [(identity, 1)]
        clone_sqlite_readonly(pm.project_dir('legacy') / 'project.db', pm.project_dir('copy') / 'project.db')
        pm.create_project('other', '').close()
        recover_project_deletions(app, pm)
        assert [p.name for p in pm.list_projects()] == ['other']
        from server.errors import ApiError
        for name in ('legacy', 'copy'):
            with pytest.raises(ApiError) as exc:
                pm.open_project(name)
            assert exc.value.code == 'DUPLICATE_PROJECT'


async def test_removed_identity_and_stale_management_request_cannot_target_reused_name(tmp_path):
    async with running(tmp_path) as (client, state):
        pm = state.project_manager
        pm.create_project('reuse', '').close()
        first = (await client.get('projects/reuse/meta')).raise_for_status().json()
        assert first['project_id'] and first['generation'] == 1
        params = {k: first[k] for k in ('project_id', 'generation')}
        response = await client.delete('projects/reuse', params=params)
        await wait_job(client, response.raise_for_status().json()['job_id'], 'succeeded')
        pm.create_project('reuse', '').close()
        new = (await client.get('projects/reuse/meta')).raise_for_status().json()
        assert new['project_id'] != first['project_id'] and new['generation'] > first['generation']
        conflict(await client.delete('projects/reuse', params=params), 'SCOPE_CHANGED')
        conflict(await client.patch('projects/reuse', params=params, json={'new_name': 'bad'}), 'SCOPE_CHANGED')
        assert pm.project_exists('reuse') and not pm.project_exists('bad')
        assert len(state.app_db.list_jobs()) == 1


async def test_plan_rejects_same_name_disk_replacement_before_dispatch(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        pm = state.project_manager
        pm.create_project('target', '').close()
        plan = dict(name='独立', project='target', kind='ui.hints-rebuild',
                    schedule_type='delay', schedule={'minutes': 30})
        tid = (await client.post('scheduled', json=plan)).raise_for_status().json()['id']
        pm.project_dir('target').rename(tmp_path / 'retained')
        ProjectManager().create_project('target', '').close()
        monkeypatch.setattr(state, 'project_runtime', lambda name: pytest.fail('不能打开替代项目'))
        response = await client.post(f'scheduled/{tid}/run-now')
        assert response.status_code in (404, 409)
        assert not state.app_db.get_scheduled_task(tid)['enabled']
        assert not state.app_db.list_jobs()


async def test_bad_project_name_never_publishes_or_deletes_existing_folder(tmp_path):
    async with running(tmp_path) as (client, state):
        path = state.project_manager.project_dir('preserve')
        path.mkdir()
        (path / 'marker').touch()
        response = await client.post('projects/create', json={'name': 'preserve!', 'game_dir': str(tmp_path)})
        assert response.status_code == 400
        assert (path / 'marker').exists() and not state.app_db.list_jobs()


async def test_stable_id_management_and_stale_report_are_guarded(tmp_path):
    async with running(tmp_path) as (client, state):
        pm = state.project_manager
        with closing(pm.create_project('test', '')) as db:
            db.insert_ui_texts([{'original_text': 'Test'}])
            db.save_update_review([dict(target_kind='ui', target_id=1, new_original='Test',
                                        old_original='Test!', old_translation='建议', ratio=.9)])
        identity, generation = pm.catalog.check('test')
        url = f'projects/{identity}'
        params = {'generation': generation}
        report = (await client.get(url + '/update-report', params=params)).raise_for_status().json()
        row, = report['review']
        assert report['project_id'] == identity and report['generation'] == generation
        with closing(pm.open_project('test')) as db:
            db.update_ui_text(1, '手工')
            db.update_ui_text(1, '')
        res = await client.post(url + f"/update-review/{row['id']}", params=params,
                                json={'action': 'apply', 'review_token': row['review_token']})
        conflict(res, 'STALE_PREVIEW')
        with closing(pm.open_project('test')) as db:
            assert not db.get_ui_text(1)['translated_text']
        (await client.patch(url, params=params, json={'new_name': 'renamed'})).raise_for_status()
        assert (await client.get(url + '/meta')).raise_for_status().json()['name'] == 'renamed'
        tab = (await client.post('sessions', json={'name': 'renamed'})).raise_for_status().json()
        conflict(await client.delete(url, params=params), 'PROJECT_BUSY')
        (await client.delete('sessions/' + tab['sid'])).raise_for_status()
        reply = (await client.delete(url, params=params)).raise_for_status().json()
        await wait_job(client, reply['job_id'], 'succeeded')
        pm.create_project('renamed', '').close()
        conflict(await client.delete('projects/renamed'), 'SCOPE_CHANGED')
        assert pm.project_exists('renamed')


def test_scheduler_runtime_exposes_only_explicit_dependencies():
    from types import SimpleNamespace
    from server.scheduler import ProjectRuntime
    base = SimpleNamespace(app_db=object(), jobs=object(), current_project='wrong', private_marker=object())
    rt = ProjectRuntime(base, 'correct', None, None, None)
    assert rt.app_db is base.app_db and rt.jobs is base.jobs and rt.current_project == 'correct'
    assert not hasattr(rt, 'private_marker')


def test_identity_checked_in_same_transaction_as_plan_trigger_and_invalid_scope(tmp_path):
    import sqlite3
    pm = ProjectManager()
    with closing(AppDatabase(tmp_path / 'data/app.db')) as db:
        recover_project_deletions(db, pm)
        pm.create_project('demo', '').close()
        identity, generation = pm.catalog.check('demo')
        tid = db.add_scheduled_task(dict(name='计划', project='demo', kind='ui.hints-rebuild',
                                         schedule_type='delay', schedule={'minutes': 1}))
        task = db.get_scheduled_task(tid)

        def bind(ident):
            return task, dict(last_job_id=ident, enabled=False)

        for wrong in (True, False):
            with pytest.raises(sqlite3.IntegrityError if wrong else TypeError):
                db.create_job(task['kind'], '测试', {'_scope': {'invalid': object()}},
                              scheduled_start=bind, project='demo', project_id=identity,
                              generation=generation + int(wrong))
            assert db.get_scheduled_task(tid) == task and not db.list_jobs()
