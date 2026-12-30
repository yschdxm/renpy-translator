"""交叉提交普通写请求、后台任务，检查拒绝、持久化和释放。"""
from upload_client import async_upload
import asyncio
import threading

import pytest

from live_app import text_edit, conflict, running_project, wait_job
from server.errors import ApiError


def _legacy_plan(db, project, *, enabled=True):
    return db.add_scheduled_task(dict(name='旧计划', project=project, kind='texts.translate-all.ui',
                                      schedule_type='delay', schedule={'minutes': 30}, enabled=enabled))


async def _assert_detached(client, db, tid):
    plan = db.get_scheduled_task(tid)
    assert plan['project'] == '' and not plan['enabled']
    assert (await client.post(f'scheduled/{tid}/run-now')).status_code == 404
    assert (await client.put(f'scheduled/{tid}', json={'enabled': True})).status_code == 404


async def test_current_rename_conflict_preserves_session_and_plans(tmp_path):
    async with running_project(tmp_path) as (client, state):
        state.project_manager.create_project('taken', '').close()
        _legacy_plan(state.app_db, 'sample')
        _legacy_plan(state.app_db, 'taken')
        before = state.app_db.list_scheduled_tasks()
        session = state.db
        conflict(await client.patch('projects/sample', json={'new_name': 'taken'}), 'PROJECT_BUSY')
        assert state.db is session and session.connected and state.current_project == 'sample'
        assert state.app_db.list_scheduled_tasks() == before
        (await client.delete(client.project)).raise_for_status()
        conflict(await client.patch('projects/sample', json={'new_name': 'taken'}), 'NAME_EXISTS')
        assert state.app_db.list_scheduled_tasks() == before


async def test_failed_rename_reopens_original_and_keeps_schedules_separate(tmp_path, monkeypatch):
    from pathlib import Path
    from server.api.projects import EditRequest, edit_project

    async with running_project(tmp_path) as (client, state):
        pm, db = state.project_manager, state.app_db
        original = _legacy_plan(db, 'sample')
        stale = _legacy_plan(db, 'destination')
        rename = Path.rename

        def fail(path, target):
            if path == pm.project_dir('sample'):
                raise PermissionError('occupied')
            return rename(path, target)

        monkeypatch.setattr(Path, 'rename', fail)
        (await client.delete(client.project)).raise_for_status()
        with pytest.raises(PermissionError, match='occupied'):
            await edit_project('sample', EditRequest(new_name='destination'), state.workspaces.root)
        sid = (await client.post('sessions', json={'name': 'sample'})).raise_for_status().json()['sid']
        client.project = 'sessions/' + sid
        state = state.workspaces.sessions[sid].runtime
        assert state.current_project == 'sample' and state.db.connected
        assert db.get_setting('current_project') == 'sample' and not pm.project_exists('destination')
        (await client.patch(client.project + '/texts/ui/1', json=await text_edit(client, 'ui', 1, '仍可校对'))).raise_for_status()
        assert (await state.db_call(state.db.get_ui_text, 1))['translated_text'] == '仍可校对'
        plan = db.get_scheduled_task(original)
        assert plan['project'] == 'sample' and not plan['enabled']
        await _assert_detached(client, db, stale)


async def test_rename_detaches_legacy_destination_before_moving(tmp_path, monkeypatch):
    from pathlib import Path

    async with running_project(tmp_path) as (client, state):
        db, pm = state.app_db, state.project_manager
        pm.create_project('source', '').close()
        current = _legacy_plan(db, 'sample')
        source = _legacy_plan(db, 'source')
        stale = _legacy_plan(db, 'destination')
        paused = _legacy_plan(db, 'destination', enabled=False)
        before = db.list_scheduled_tasks()
        conflict(await client.patch('projects/source', json={'new_name': 'sample'}), 'NAME_EXISTS')
        assert db.list_scheduled_tasks() == before

        seen = []
        rename = Path.rename

        def observe(path, target):
            if path == pm.project_dir('source'):
                seen.append(db.get_scheduled_task(stale)['project'])
            return rename(path, target)

        monkeypatch.setattr(Path, 'rename', observe)
        (await client.patch('projects/source', json={'new_name': 'destination'})).raise_for_status()
        assert seen == [''] and pm.project_exists('destination')
        for tid in (stale, paused):
            await _assert_detached(client, db, tid)
        moved = db.get_scheduled_task(source)
        assert moved['project'] == 'destination' and not moved['enabled']
        assert db.get_scheduled_task(current)['enabled']


@pytest.mark.parametrize('upload', [False, True])
async def test_create_detaches_legacy_plan_before_database_exists(tmp_path, monkeypatch, upload):
    from tests.test_project_flows_api import (
        _install_fake_sdk, _make_game_dir, _make_zip_bytes, _setup_sdk_getter,
    )

    async with running_project(tmp_path) as (client, state):
        db, pm = state.app_db, state.project_manager
        _install_fake_sdk(monkeypatch, tmp_path / 'sdk', 'translate chinese s_1:\n    "Hi"\n')
        _setup_sdk_getter(state, tmp_path / 'sdk', monkeypatch)
        current = _legacy_plan(db, 'sample')
        stale = _legacy_plan(db, 'reused')
        seen = []
        create = pm.create_project

        def observe(name, game_dir):
            seen.append(db.get_scheduled_task(stale)['project'])
            return create(name, game_dir)

        monkeypatch.setattr(pm, 'create_project', observe)
        source = _make_game_dir(tmp_path / 'fixture')
        conflict(await client.post('projects/create', json=dict(name='sample', game_dir=str(source))),
                 'NAME_EXISTS')
        if upload:
            data = _make_zip_bytes({'game/script.rpy': 'label start:\n    return\n'})
            response = await async_upload(client, 'projects/create-zip', data={'name': 'reused', 'backup': 'false'},
                                         files={'file': ('game.zip', data)})
        else:
            response = await client.post('projects/create', json=dict(
                name='reused', game_dir=str(source), backup=False))
        job = await wait_job(client, response.raise_for_status().json()['job_id'], 'succeeded', 'failed')
        assert job['status'] == 'succeeded' and pm.project_exists('reused')
        assert seen == ['']
        await _assert_detached(client, db, stale)
        assert db.get_scheduled_task(current)['enabled']


@pytest.mark.parametrize('requested, expected', [
    ('', 'sample_2'), ('sample-project', 'sample_2'), ('another', 'another'),
])
async def test_import_detaches_only_final_name(tmp_path, monkeypatch, requested, expected):
    from pathlib import Path
    from tests.test_project_flows_api import _make_zip_bytes

    async with running_project(tmp_path) as (client, state):
        db, pm = state.app_db, state.project_manager
        pm.create_project('sample_1', '').close()
        source = pm.create_project('archive', '')
        source.set_meta('name', 'sample')
        source.close()
        package = _make_zip_bytes({'folder/project.db': (pm.project_dir('archive') / 'project.db').read_bytes()})
        keep = [_legacy_plan(db, name) for name in ('sample', 'sample_1', 'archive')]
        before = [db.get_scheduled_task(tid) for tid in keep]
        stale = _legacy_plan(db, expected)
        rename = Path.rename
        seen = []

        def observe(path, target):
            if target == pm.project_dir(expected):
                seen.append(db.get_scheduled_task(stale)['project'])
            return rename(path, target)

        monkeypatch.setattr(Path, 'rename', observe)
        response = await async_upload(client, 'projects/import', data={'name': requested},
                                     files={'file': ('archive.zip', package)})
        job = await wait_job(client, response.raise_for_status().json()['job_id'], 'succeeded', 'failed')
        assert job['status'] == 'succeeded' and job['result']['project_name'] == expected
        assert seen == [''] and pm.project_exists(expected)
        await _assert_detached(client, db, stale)
        assert [db.get_scheduled_task(tid) for tid in keep] == before


@pytest.mark.parametrize('action', ['create', 'import'])
async def test_plan_write_failure_prevents_publishing_reused_name(tmp_path, monkeypatch, action):
    from tests.test_project_flows_api import _make_game_dir, _make_zip_bytes

    async with running_project(tmp_path) as (client, state):
        db, pm = state.app_db, state.project_manager
        pm.create_project('archive', '').close()
        stale = _legacy_plan(db, 'reused')
        before = db.get_scheduled_task(stale)
        original_dirs = set(pm.projects_dir.iterdir())

        def fail(ids, project, message):
            assert ids == [stale] and project == ''
            raise OSError('pause failed')

        monkeypatch.setattr(db, 'pause_project_schedules', fail)
        if action == 'create':
            source = _make_game_dir(tmp_path / 'fixture')
            response = await client.post('projects/create', json=dict(
                name='reused', game_dir=str(source), backup=False))
        else:
            package = _make_zip_bytes({'project.db': (pm.project_dir('archive') / 'project.db').read_bytes()})
            response = await async_upload(client, 'projects/import', data={'name': 'reused'},
                                         files={'file': ('archive.zip', package)})
        row = await wait_job(client, response.raise_for_status().json()['job_id'], 'succeeded', 'failed')
        assert row['status'] == 'failed' and 'pause failed' in row['error']
        assert set(pm.projects_dir.iterdir()) == original_dirs
        assert db.get_scheduled_task(stale) == before and not pm.project_exists('reused')


async def test_schedules_cannot_transfer_to_reused_project_names(tmp_path):
    async with running_project(tmp_path) as (client, state):
        db = state.app_db
        tid = db.add_scheduled_task(dict(name='任务', project='sample', kind='texts.translate-all.ui',
                                         schedule_type='delay', schedule={'minutes': 15}))
        (await client.delete(client.project)).raise_for_status()
        (await client.patch('projects/sample', json={'new_name': 'renamed'})).raise_for_status()
        plan = db.get_scheduled_task(tid)
        assert plan['project'] == 'renamed' and not plan['enabled']
        result = (await client.delete('projects/renamed')).raise_for_status().json()
        await wait_job(client, result['job_id'], 'succeeded')
        state.project_manager.create_project('renamed', '').close()
        assert db.get_scheduled_task(tid)['project'] == ''
        assert (await client.post(f'scheduled/{tid}/run-now')).status_code == 404
        assert (await client.put(f'scheduled/{tid}', json={'enabled': True})).is_error


async def test_stale_plan_edits_and_invalid_alias_are_rejected(tmp_path, monkeypatch):
    async with running_project(tmp_path) as (client, state):
        db = state.app_db
        task = dict(name='任务', project='sample', kind='texts.translate-all.ui',
                    schedule_type='delay', schedule={'minutes': 15})
        alias = dict(task, project='sample!')
        assert (await client.post('scheduled', json=alias)).status_code == 404
        tid = db.add_scheduled_task(alias)
        assert (await client.post(f'scheduled/{tid}/run-now')).status_code == 404
        tid = db.add_scheduled_task(task)
        update = db.update_scheduled_task

        def disconnect(ident, **fields):
            db.pause_project_schedules([ident], '', '解绑')
            return update(ident, **fields)

        monkeypatch.setattr(db, 'update_scheduled_task', disconnect)
        conflict(await client.put(f'scheduled/{tid}', json={'enabled': True}), 'SCOPE_CHANGED')
        assert not db.get_scheduled_task(tid)['enabled']


async def test_runtime_releases_open_project_on_setup_failure(tmp_path, monkeypatch):
    async with running_project(tmp_path) as (_, state):
        from unittest.mock import Mock
        db = Mock()
        monkeypatch.setattr(state.project_manager, 'open_project', lambda name: db)
        monkeypatch.setattr(state, '_current_model_config', Mock(side_effect=ValueError('bad config')))
        with pytest.raises(ValueError, match='bad config'):
            state.project_runtime('sample')
        db.close.assert_called_once()


async def test_export_and_bulk_edits_preserve_manual_translation(tmp_path):
    async with running_project(tmp_path) as (client, state):
        base = client.project + '/texts/ui/'
        async def save(text):
            return await client.patch(base + '1', json=await text_edit(client, 'ui', 1, text))

        with state.jobs.reserve('texts.translate-all.ui', '批译', 'sample'):
            (await save('人工')).raise_for_status()
            conflict(await client.post(base + 'clear', json={'ids': [1]}), 'JOB_ACTIVE')
        with state.jobs.reserve('export.game', '导出', 'sample'):
            conflict(await save('过期'), 'JOB_ACTIVE')
            conflict(await client.post(base + 'replace', json={'find': '人工'}), 'JOB_ACTIVE')
            assert (await state.db_call(state.db.get_ui_text, 1))['translated_text'] == '人工'
        (await save('校对')).raise_for_status()
        assert (await state.db_call(state.db.get_ui_text, 1))['translated_text'] == '校对'


async def test_pending_save_protects_project_until_sqlite_finishes(tmp_path, monkeypatch):
    async with running_project(tmp_path) as (client, state):
        enter, release = threading.Event(), threading.Event()
        update = state.db.save_manual_translation

        def paused(*args, **kwargs):
            enter.set()
            assert release.wait(10)
            return update(*args, **kwargs)

        monkeypatch.setattr(state.db, 'save_manual_translation', paused)
        op = asyncio.create_task(client.patch(client.project + '/texts/dialogue/1', json=await text_edit(client, 'dialogue', 1, '保留')))
        try:
            assert await asyncio.to_thread(enter.wait, 5)
            with pytest.raises(ApiError, match='保存'):
                with state.jobs.reserve('export.game', '导出', 'sample'):
                    pass
            conflict(await client.delete(client.project), 'PROJECT_BUSY')
        finally:
            release.set()
            (await op).raise_for_status()
        assert (await state.db_call(state.db.get_dialogue, 1))['translated_text'] == '保留'
        (await client.delete(client.project)).raise_for_status()


async def test_edits_with_running_build_and_language_change(tmp_path):
    async with running_project(tmp_path) as (client, state):
        base = client.project + '/graph/relations/edge'
        data = dict(source_var='first', target_var='second', relation='测试')
        with state.jobs.reserve('graph.relations-build', '关系图', 'sample'):
            conflict(await client.post(base, json=data), 'JOB_ACTIVE')
            conflict(await client.delete(base + '/1'), 'JOB_ACTIVE')
        term = client.project + '/glossary'
        (await client.post(term, json={'en_term': 'Demo', 'cn_term': '保留'})).raise_for_status()
        with state.jobs.reserve('project.update', '更新', 'sample'):
            conflict(await client.patch(term + '/Demo', json={'cn_term': '修改'}), 'JOB_ACTIVE')
            conflict(await client.delete(term + '/Demo'), 'JOB_ACTIVE')
            conflict(await client.put(client.project + '/style-guide', json={'style_guide': '修改'}), 'JOB_ACTIVE')
            conflict(await client.patch(client.project + '/names/Anna', json={'cn_name': '修改'}), 'JOB_ACTIVE')
        assert (await state.db_call(state.db.get_glossary_term, 'Demo'))['cn_term'] == '保留'
        (await client.delete(term + '/Demo')).raise_for_status()


async def test_export_healing_and_project_local_backup(tmp_path):
    async with running_project(tmp_path) as (client, state):
        with state.jobs.reserve('export.game', '导出', 'sample'):
            for kind in ('graph.story-build', 'project.export-zip', 'embedded.auto',
                         'ui.hints-rebuild', 'single.embedded', 'embedded.edit'):
                with pytest.raises(ApiError, match='导出'):
                    with state.jobs.reserve(kind, kind, 'sample'):
                        pass
        with state.jobs.reserve('backup.attach', '备份', 'sample'):
            handle = state.jobs.create('texts.translate-all.dialogue', '独立翻译',
                                       {'_project': 'other'}, lambda job: asyncio.sleep(0))
            await wait_job(client, handle.id, 'succeeded')
            with state.jobs.claim_one('sample', 'dialogue', 2):
                with pytest.raises(ApiError, match='备份'):
                    with state.jobs.reserve('project.delete', '删除', 'sample'):
                        pass


async def test_cancelled_http_write_does_not_release_worker(tmp_path, monkeypatch):
    async with running_project(tmp_path) as (client, state):
        enter, release = threading.Event(), threading.Event()
        update = state.db.save_manual_translation

        def paused(*args, **kwargs):
            enter.set()
            assert release.wait(10)
            return update(*args, **kwargs)

        monkeypatch.setattr(state.db, 'save_manual_translation', paused)
        from server.api.texts import UpdateTextIn, update_text
        op = asyncio.create_task(update_text('ui', 1, UpdateTextIn(**await text_edit(client, 'ui', 1, '已提交')), state))
        try:
            assert await asyncio.to_thread(enter.wait, 5)
            op.cancel()
            await asyncio.sleep(0)
            with pytest.raises(ApiError, match='保存'):
                with state.jobs.reserve('export.game', '导出', 'sample'):
                    pass
        finally:
            release.set()
            with pytest.raises(asyncio.CancelledError):
                await op
        assert (await state.db_call(state.db.get_ui_text, 1))['translated_text'] == '已提交'
        (await client.delete(client.project)).raise_for_status()


async def test_detect_read_only_allowed_while_graph_runs(tmp_path):
    async with running_project(tmp_path) as (client, state):
        before = await state.db_call(state.db.get_source_language_profiles)
        with state.jobs.reserve('graph.relations-build', '图谱', 'sample'):
            url = client.project + '/names/language/detect'
            (await client.post(url, json={'save': False})).raise_for_status()
            conflict(await client.post(url, json={}), 'JOB_ACTIVE')
        assert before == await state.db_call(state.db.get_source_language_profiles)


async def test_review_prepare_guards_session_and_rechecks_model_scope(tmp_path, monkeypatch):
    from server.api import review
    async with running_project(tmp_path) as (client, state):
        enter, release = threading.Event(), threading.Event()
        state.translator = object()
        frozen = object()
        def freeze():
            enter.set()
            assert release.wait(10)
            return frozen, {}

        def plan(db, req, translator, **kwargs):
            return {'digest': 'changed' if translator is frozen else 'original', 'cache_policy': 'rerun'}, [1]

        monkeypatch.setattr(review, 'plan', plan)
        monkeypatch.setattr(state, 'require_model_ready', lambda: {})
        monkeypatch.setattr(state, 'build_frozen_translator', freeze)
        req = dict(domain='embedded', mode='deep', scope='all', digest='original')
        op = asyncio.create_task(client.post(client.project + '/review/ai', json=req))
        try:
            assert await asyncio.to_thread(enter.wait, 5)
            conflict(await client.delete(client.project), 'PROJECT_BUSY')
        finally:
            release.set()
            response = await op
            state.translator = None
        conflict(response, 'STALE_SCOPE')
        assert not state.app_db.list_jobs()


async def test_project_alias_cannot_delete_a_different_name(tmp_path):
    async with running_project(tmp_path) as (client, state):
        db = state.db
        response = await client.delete('projects/sample!')
        assert response.status_code == 400 and response.json()['error']['code'] == 'BAD_NAME'
        assert db.connected and state.current_project == 'sample'
        assert state.project_manager.project_exists('sample')
