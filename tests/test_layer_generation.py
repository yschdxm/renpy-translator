"""破坏性翻译层维护必须撤销原会话、任务、预览及草稿的写权。"""
import asyncio
from contextlib import closing
import threading

import pytest

from live_app import conflict, running, text_edit
from server.errors import ApiError
from server.jobs.scope import capture, remaining
from tests.test_private_drafts import owner, write


def make_project(pm, name='layers'):
    with closing(pm.create_project(name, '')) as db:
        db.set_meta_many({'tl_target_language': 'chinese', 'translation_target_locale': 'zh-Hans',
                          'tl_target_dir': 'chinese'})
        base = dict(tl_identifier='a_1', tl_file='a.rpy', original_text='Hello')
        db.insert_dialogues([dict(base, tl_language=lang) for lang in ('chinese', 'Chinese')])
        db.save_tl_units([dict(base, tl_language=lang, unit_key=lang, row_kind='dialogue',
                               is_active_layer=lang == 'chinese', translated_text='Hi', is_translated=True)
                          for lang in ('chinese', 'Chinese')])
        db._conn.execute("UPDATE tl_units SET row_id=2 WHERE unit_key='Chinese'")
        db._conn.commit()


async def opened(client, name='layers'):
    tab = (await client.post('sessions', json={'name': name})).raise_for_status().json()
    return 'sessions/' + tab['sid'], tab


async def preview(client, path, action, **body):
    reply = await client.post(f'{path}/names/layers/{action}/preview', json=body)
    return reply.raise_for_status().json()['digest']


async def test_archive_restore_rejects_old_writes_resume_and_drafts(tmp_path):
    async with running(tmp_path) as (client, state):
        pm = state.project_manager
        make_project(pm)
        a, tab = await opened(client)
        b, peer = await opened(client)
        rt = state.workspaces.sessions[peer['sid']].runtime
        scope = capture(rt.db, 'layers', 'dialogue', [rt.db.get_dialogue(2)])
        jid = state.app_db.create_job('texts.translate-all.dialogue', '模拟', {'_scope': scope},
            project='layers', project_id=tab['project_id'], generation=tab['generation'])
        state.app_db.update_job(jid, status='failed')
        draft = write(value={'text': '人工草稿'})
        (await client.post(b + '/drafts/save', json=draft)).raise_for_status()
        digest = await preview(client, a, 'archive')
        reply = await client.post(a + '/names/layers/archive/apply', json={'digest': digest})
        batch = reply.raise_for_status().json()['batch_id']
        assert pm.catalog.check('layers') == (tab['project_id'], tab['generation'] + 1)
        for old in (a, b):
            conflict(await client.post(old + '/drafts/save', json=write(revision=1)), 'STALE_SESSION')
        c, after = await opened(client)
        assert after['runtime_id'] != tab['runtime_id']
        assert not (await client.post(c + '/drafts/read', json=owner)).json()['records']
        payload = dict(batch_id=batch, digest=await preview(client, c, 'restore', batch_id=batch))
        (await client.post(c + '/names/layers/restore/apply', json=payload)).raise_for_status()
        conflict(await client.post(c + '/renew'), 'STALE_SESSION')
        d, restored = await opened(client)
        assert restored['generation'] == tab['generation'] + 2
        assert not (await client.post(d + '/drafts/read', json=owner)).json()['records']
        old, = (await client.post('home/drafts/archive', json=owner)).json()['records']
        assert old['generation'] == tab['generation'] and old['value'] == draft['value']
        conflict(await client.post(d + '/names/layers/archive/apply', json={'digest': digest}),
                 'LAYER_ARCHIVE_CONFLICT')
        conflict(await client.post('jobs/' + jid + '/resume'), 'SCOPE_CHANGED')
        with closing(pm.open_project('layers')) as db:
            assert db.get_dialogue(2)['original_text'] == 'Hello'
            with pytest.raises(ApiError, match='项目或语言'):
                remaining(db, 'layers', state.app_db.job_scope(jid))
        assert len(state.app_db.list_jobs()) == 1


async def test_metadata_and_copy_translation_keep_generation_and_session(tmp_path):
    async with running(tmp_path) as (client, state):
        make_project(state.project_manager)
        path, tab = await opened(client)
        selection = dict(mode='locked', language='en')
        language = path + '/names/language/'
        digest = (await client.post(language + 'preview', json=selection)).raise_for_status().json()['digest']
        (await client.post(language + 'apply', json=dict(selection, digest=digest))).raise_for_status()
        digest = await preview(client, path, 'migrate', source_language='Chinese')
        reply = await client.post(path + '/names/layers/migrate/apply',
                                  json=dict(source_language='Chinese', digest=digest))
        assert reply.raise_for_status().json()['migrated'] == 1
        renewed = (await client.post(path + '/renew')).raise_for_status().json()
        assert renewed['generation'] == tab['generation'] and renewed['runtime_id'] == tab['runtime_id']
        assert state.project_manager.catalog.check('layers') == (tab['project_id'], tab['generation'])


async def test_layer_commit_serializes_only_target_and_failure_keeps_sessions(tmp_path, monkeypatch):
    from services import tl_layer_isolation as layers

    async with running(tmp_path) as (client, state):
        make_project(state.project_manager)
        path, tab = await opened(client)
        other, _ = await opened(client, 'sample')
        apply = path + '/names/layers/archive/apply'
        digest = await preview(client, path, 'archive')
        conflict(await client.post(apply, json={'digest': 'stale'}), 'LAYER_ARCHIVE_CONFLICT')
        (await client.post(path + '/renew')).raise_for_status()
        async with state.workspaces.use(tab['sid'], False, False):
            conflict(await client.post(apply, json={'digest': digest}), 'PROJECT_BUSY')
        entered, release = threading.Event(), threading.Event()
        archive = layers.apply_layer_archive

        def pause(*args, **kwargs):
            entered.set()
            assert release.wait(8)
            return archive(*args, **kwargs)

        monkeypatch.setattr(layers, 'apply_layer_archive', pause)
        pending = asyncio.create_task(client.post(apply, json=dict(digest=digest)))
        try:
            assert await asyncio.to_thread(entered.wait, 4)
            async with asyncio.timeout(3):
                (await client.post(other + '/drafts/save', json=write(value={'text': 'B'}))).raise_for_status()
                old = await client.post(path + '/drafts/save', json=write(value={'text': 'A'}))
                assert old.status_code == 409
        finally:
            release.set()
            (await pending).raise_for_status()
        assert state.project_manager.catalog.check('layers') == (tab['project_id'], tab['generation'] + 1)


async def test_reimport_same_path_rejects_previous_previews(tmp_path):
    from shutil import copytree

    async with running(tmp_path) as (client, state):
        pm = state.project_manager
        make_project(pm)
        make_project(pm, 'recipient')
        for name, text in [('layers', '配对'), ('recipient', '')]:
            with closing(pm.open_project(name)) as db:
                db.insert_ui_texts([dict(original_text='Match', translated_text=text,
                                         is_translated=bool(text), tl_language='chinese')])
        target, recipient = await opened(client, 'recipient')
        route = target + '/import/from-project/'
        options = dict(source_project='layers', types=['ui'])
        plan = (await client.post(route + 'preview', json=options)).raise_for_status().json()
        entry, = plan['direct']
        selection = dict(type=entry['type'], key=entry['key'])
        old, tab = await opened(client)
        client.project = old
        body = await text_edit(client, 'dialogue', 1, '旧请求')
        rt = state.workspaces.sessions[tab['sid']].runtime
        scope = capture(rt.db, 'layers', 'dialogue', [rt.db.get_dialogue(1)])
        jid = state.app_db.create_job('texts.translate-all.dialogue', '旧范围', {'_scope': scope},
            project='layers', project_id=tab['project_id'], generation=tab['generation'])
        state.app_db.update_job(jid, status='failed')
        (await client.post(old + '/drafts/save', json=write(value={'text': '旧草稿'}))).raise_for_status()
        payload = dict(source_language='Chinese')
        migration = await preview(client, old, 'migrate', **payload)
        archive = await preview(client, old, 'archive')
        (await client.delete(old)).raise_for_status()

        source = copytree(pm.project_dir('layers'), tmp_path / 'package')
        assert pm.delete_project('layers')
        assert pm.import_from_zip(source, 'layers')['success']
        new, imported = await opened(client)
        assert tab['project_id'] != imported['project_id'] and tab['generation'] < imported['generation']
        request = dict(options, expected_digest=plan['digest'], selections=[selection])
        conflict(await client.post(route + 'apply', json=request), 'IMPORT_CONFLICT')
        row, = state.workspaces.sessions[recipient['sid']].runtime.db.get_all_ui_texts()
        assert not row['translated_text']
        conflict(await client.post('jobs/' + jid + '/resume'), 'SCOPE_CHANGED')
        assert (await client.patch(new + '/texts/dialogue/1', json=body)).status_code == 409
        assert not (await client.post(new + '/drafts/read', json=owner)).raise_for_status().json()['records']
        assert not state.workspaces.sessions[imported['sid']].runtime.db.get_dialogue(1)['translated_text']
        conflict(await client.post(new + '/names/layers/migrate/apply', json=dict(payload, digest=migration)),
                 'LAYER_MIGRATION_CONFLICT')
        conflict(await client.post(new + '/names/layers/archive/apply', json=dict(digest=archive)),
                 'LAYER_ARCHIVE_CONFLICT')


async def test_managed_layer_write_requires_catalog_reservation(tmp_path):
    from services import tl_layer_isolation as layers

    async with running(tmp_path) as (client, state):
        pm = state.project_manager
        make_project(pm)
        original = pm.catalog.check('layers')
        with closing(pm.open_project('layers')) as db:
            plan = layers.preview_layer_archive(db)
            with pytest.raises(ValueError, match='项目目录'):
                layers.apply_layer_archive(db, plan['digest'])
            assert db.get_dialogue(2) and not layers.list_archive_batches(db)
        assert pm.catalog.check('layers') == original
        path, _ = await opened(client)
        reply = await client.post(path + '/names/layers/archive/apply', json={'digest': plan['digest']})
        batch = reply.raise_for_status().json()['batch_id']
        with closing(pm.open_project('layers')) as db:
            restore = layers.preview_layer_restore(db, batch)
            with pytest.raises(ValueError, match='项目目录'):
                layers.apply_layer_restore(db, batch, restore['digest'])
            assert not db.get_dialogue(2)
            assert layers.preview_layer_restore(db, batch)['digest'] == restore['digest']
        assert pm.catalog.check('layers') == (original[0], original[1] + 1)


@pytest.mark.parametrize('phase', ['before', 'committed', 'unproven'])
def test_restart_recovers_only_matching_layer_receipt(tmp_path, phase):
    from project_manager import ProjectManager
    from server.appdb import AppDatabase
    from server.project_delete import recover_project_deletions
    from services.tl_layer_isolation import preview_layer_archive, apply_layer_archive

    pm = ProjectManager()
    path = tmp_path / 'data/app.db'
    with closing(AppDatabase(path)) as app:
        recover_project_deletions(app, pm)
        make_project(pm)
        make_project(pm, 'other')
        previous = pm.catalog.check('layers')
        with closing(pm.open_project('layers')) as db:
            plan = preview_layer_archive(db)
            change = pm.catalog.begin_layer_change('layers', *previous)
            with pytest.raises(ApiError):
                pm.open_project('layers')
            assert pm.catalog.check('other')[0] != previous[0]
            if phase == 'committed':
                apply_layer_archive(db, plan['digest'], change=change)
            if phase == 'unproven':
                db.set_meta('workspace_generation', str(previous[1] + 1))
    with closing(AppDatabase(path)) as app:
        for _ in range(2):
            recover_project_deletions(app, pm)
            assert pm.catalog.check('other')[1] == 1
            if phase == 'unproven':
                with pytest.raises(ApiError):
                    pm.open_project('layers')
            else:
                assert pm.catalog.check('layers') == (previous[0], previous[1] + (phase == 'committed'))
                with closing(pm.open_project('layers')) as db:
                    assert bool(db.get_dialogue(2)) == (phase == 'before')


async def test_layer_failure_rolls_back_rows_and_receipt_together(tmp_path, monkeypatch):
    from services import tl_layer_isolation as layers

    async with running(tmp_path) as (client, state):
        make_project(state.project_manager)
        path, tab = await opened(client)
        rt = state.workspaces.sessions[tab['sid']].runtime
        digest = await preview(client, path, 'archive')
        advance = layers._advance_layer

        def fail(conn, change):
            advance(conn, change)
            raise ValueError('模拟调代后失败')

        monkeypatch.setattr(layers, '_advance_layer', fail)
        conflict(await client.post(path + '/names/layers/archive/apply', json={'digest': digest}),
                 'LAYER_ARCHIVE_CONFLICT')
        assert state.project_manager.catalog.check('layers') == (tab['project_id'], tab['generation'])
        assert rt.db.get_dialogue(2) and not rt.db.get_meta('layer_change_receipt')
        assert not layers.list_archive_batches(rt.db)
        assert await preview(client, path, 'archive') == digest


@pytest.mark.parametrize('switch', [False, True])
async def test_update_rollback_distinguishes_preparation_from_database_switch(tmp_path, switch):
    from tests.test_project_publication import _job
    from server.project_publication import UpdatePublication

    async with running(tmp_path) as (client, state):
        pm = state.project_manager
        make_project(pm)
        (pm.project_dir('layers') / 'game').mkdir()
        path, tab = await opened(client)
        client.project = path
        body = await text_edit(client, 'dialogue', 1, '旧请求')
        digest = await preview(client, path, 'archive')
        rt = state.workspaces.sessions[tab['sid']].runtime
        scope = capture(rt.db, 'layers', 'dialogue', [rt.db.get_dialogue(1)])
        job_id = state.app_db.create_job('texts.translate-all.dialogue', '旧范围', {'_scope': scope},
            project='layers', project_id=tab['project_id'], generation=tab['generation'])
        state.app_db.update_job(job_id, status='failed')
        (await client.post(path + '/drafts/save', json=write(value={'text': '旧草稿'}))).raise_for_status()
        (await client.delete(path)).raise_for_status()
        operation = UpdatePublication(pm.catalog, 'layers', _job(state.app_db))
        staged = operation.prepare()
        with closing(staged.open_project('layers')) as db:
            db.set_meta('workspace_generation', str(tab['generation'] + 1))
        (staged.project_dir('layers') / 'game').mkdir()
        operation.begin_commit({})
        if switch:
            operation.switch()
        operation.finish()
        current, reopened = await opened(client)
        assert reopened['generation'] == tab['generation'] + (2 if switch else 0)
        drafts = (await client.post(current + '/drafts/read', json=owner)).raise_for_status().json()['records']
        assert bool(drafts) == (not switch)
        with closing(pm.open_project('layers')) as restored:
            if switch:
                with pytest.raises(ApiError):
                    remaining(restored, 'layers', state.app_db.job_scope(job_id))
            else:
                assert remaining(restored, 'layers', state.app_db.job_scope(job_id))[0]['id'] == 1
        if switch:
            conflict(await client.post('jobs/' + job_id + '/resume'), 'SCOPE_CHANGED')
            conflict(await client.post(current + '/names/layers/archive/apply', json={'digest': digest}),
                     'LAYER_ARCHIVE_CONFLICT')
            assert (await client.patch(current + '/texts/dialogue/1', json=body)).status_code == 409
            assert not state.workspaces.sessions[reopened['sid']].runtime.db.get_dialogue(1)['translated_text']
        else:
            assert await preview(client, current, 'archive') == digest
