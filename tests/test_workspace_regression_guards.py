"""Workspace regressions on isolated projects. Never dispatch a provider request."""
import asyncio
from contextlib import closing
import sqlite3
import time
import uuid

import httpx
import pytest

from db.snapshot import clone_sqlite_readonly
from live_app import conflict, running, running_project, text_edit, wait_job
from server import operation_store as store
from server.appdb import AppDatabase
from server.errors import ApiError


@pytest.mark.parametrize('key,value,code', [
    ('tl_target_language', 'custom_fan', 'BAD_TARGET'),
    ('prompt_overrides', '{', 'BAD_PROMPTS'),
    ('prompt_overrides', '{"ui.system": false, "name.user": "keep"}', 'BAD_PROMPTS'),
])
async def test_review_before_repair_and_reject_unsafe_writes(tmp_path, key, value, code):
    async with running(tmp_path) as (c, root):
        with closing(root.project_manager.open_project('sample')) as db:
            db.set_meta(key, value)
        tab = (await c.post('sessions', json={'name': 'sample'})).raise_for_status().json()
        path = c.project = 'sessions/' + tab['sid']
        rt = root.workspaces.sessions[tab['sid']].runtime
        assert (await c.get(path)).raise_for_status().json()['current_project'] == 'sample'
        assert (await c.get(path + '/jobs')).raise_for_status().json() == []
        edit = await text_edit(c, 'ui', 1, 'after repair')
        conflict(await c.patch(path + '/texts/ui/1', json=edit), code)
        conflict(await c.post(path + '/texts/ui/1/translate'), code)
        conflict(await c.post(path + '/jobs/nonexistent/resume'), code)
        assert rt.db.get_meta(key) == value and not root.app_db.list_jobs()
        if code == 'BAD_TARGET':
            assert (await c.get(path + '/names/language')).json()['target']['needs_review']
            (await c.post(path + '/names/language/confirm-target',
                          json=dict(project='sample', locale='fr', layer=value))).raise_for_status()
        else:
            assert (await c.get(path + '/import/from-projects')).raise_for_status().json()['projects'] == []
            catalog = (await c.get(path + '/prompts')).raise_for_status().json()
            assert catalog['damaged']
            reset = dict(scope='project', project='sample', revision=catalog['revision'])
            conflict(await c.post(path + '/prompts/ui.system/reset', json=reset | {'revision': 'old'}),
                     'PROMPT_CHANGED')
            (await c.post(path + '/prompts/ui.system/reset', json=reset)).raise_for_status()
            assert rt.db.get_meta('prompt_overrides_damaged') == value
            if 'keep' in value:
                assert 'keep' in rt.db.get_meta('prompt_overrides')
            assert not (await c.get(path + '/prompts')).json()['damaged']
        (await c.patch(path + '/texts/ui/1', json=edit)).raise_for_status()
        assert rt.db.get_ui_text(1)['translated_text'] == 'after repair'


async def test_cancel_and_replay_ignore_project_lock_but_require_owner(tmp_path):
    async with running(tmp_path) as (c, root):
        root.project_manager.create_project('other', '').close()
        sid, other = [(await c.post('sessions', json={'name': name})).json()['sid']
                      for name in ('sample', 'other')]
        gate = asyncio.Event()
        async with root.workspaces.use(sid, False, False) as rt:
            job = root.jobs.create('ui.hints-rebuild', 'fixture', {'_project': 'sample'}, lambda j: gate.wait())
        try:
            other_path = f'sessions/{other}/jobs/{job.id}/cancel'
            assert (await c.post(other_path)).status_code == 404
            assert not job.cancel_event.is_set()
            path = f'sessions/{sid}/jobs/'
            await c.get('operations')
            async with rt.db_lock, asyncio.timeout(2):
                page, result = await asyncio.gather(
                    c.get(path + 'events/replay?cursor=' + job.id + ':0'),
                    c.post(path + job.id + '/cancel?immediate=true',
                           headers={'X-Operation-ID': uuid.uuid4().hex}))
                assert page.raise_for_status().json()[0]['id'] == job.id
                assert result.raise_for_status().json() == {'ok': True}
                assert job.cancel_event.is_set() and job.abort_event.is_set()
        finally:
            gate.set()


async def test_session_refreshes_deferred_model_even_when_prompt_data_is_broken(tmp_path, monkeypatch):
    async with running_project(tmp_path) as (c, rt):
        await rt.db_call(rt.db.set_meta, 'prompt_overrides', '{')
        rt.workspaces.model_revision += 1
        refreshes = []
        monkeypatch.setattr(rt, 'refresh_translator', lambda: refreshes.append(True))
        (await c.get(c.project + '/jobs')).raise_for_status()
        assert not refreshes
        (await c.get(c.project)).raise_for_status()
        assert refreshes == [True] and rt.model_revision == rt.workspaces.model_revision


async def test_duplicate_refresh_quarantines_both_and_recovers_original(tmp_path):
    async with running(tmp_path) as (c, root):
        pm = root.project_manager
        original = (await c.get('projects')).json()[0]
        tab = (await c.post('sessions', json={'name': 'sample'})).json()
        c.project = 'sessions/' + tab['sid']
        edit = await text_edit(c, 'ui', 1, 'ambiguous')
        clone_sqlite_readonly(pm.project_dir('sample') / 'project.db', pm.project_dir('copy') / 'project.db')
        assert (await c.get('projects')).json() == []
        assert (await c.get('projects/conflicts')).json()['duplicates'] == ['copy', 'sample']
        for name in ('sample', 'copy'):
            conflict(await c.post('sessions', json={'name': name}), 'DUPLICATE_PROJECT')
        conflict(await c.patch(c.project + '/texts/ui/1', json=edit), 'DUPLICATE_PROJECT')
        (await c.delete(c.project)).raise_for_status()
        pm.project_dir('copy').rename(tmp_path / 'outside')
        assert (await c.get('projects')).json() == [original]
        assert (await c.get('projects/conflicts')).json()['duplicates'] == []
        with closing(pm.open_project('sample')) as db:
            assert db.get_ui_text(1)['translated_text'] != 'ambiguous'


async def test_delete_replay_checks_original_request_and_owner_first(tmp_path):
    async with running(tmp_path) as (c, root):
        await c.get('operations')
        item = (await c.get('projects')).json()[0]
        url = 'projects/' + item['project_id'] + '?generation=1'
        headers = {'X-Operation-ID': uuid.uuid4().hex}
        result = (await c.delete(url, headers=headers)).raise_for_status().json()
        await wait_job(c, result['job_id'], 'succeeded')
        root.project_manager.create_project('sample', '').close()
        assert (await c.delete(url, headers=headers)).raise_for_status().json() == result
        conflict(await c.delete(url[:-1] + '2', headers=headers), 'OPERATION_CONFLICT')
        conflict(await c.delete(url, headers={'X-Operation-ID': uuid.uuid4().hex}), 'SCOPE_CHANGED')
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=c._transport.app),
                                     base_url=c.base_url) as other:
            await other.get('operations')
            assert (await other.delete(url, headers=headers)).status_code == 403
        assert root.project_manager.project_exists('sample') and len(root.app_db.list_jobs()) == 1


async def test_obsolete_routes_give_migration_without_implicit_writes(tmp_path):
    async with running_project(tmp_path) as (c, rt):
        for method, path in [('GET', 'session'), ('POST', 'session/open'),
                             ('PATCH', 'current/texts/ui/1'), ('PUT', 'drafts/old')]:
            response = await c.request(method, path, json={'translated_text': 'forbidden'})
            assert response.status_code == 404
            error = response.json()['error']
            assert error['code'] == 'CLIENT_UPGRADE_REQUIRED'
            assert 'POST /api/sessions' in error['message'] and '{sid}' in error['message']
        assert rt.db.get_ui_text(1)['translated_text'] != 'forbidden'
        assert len(rt.workspaces.sessions) == 1


async def test_receipt_startup_and_expiry_without_sqlite_unixepoch(tmp_path, monkeypatch):
    # Ubuntu 22.04 打包机的 SQLite 没有 unixepoch()。
    def authorize(action, arg, function, database, trigger):
        if action == sqlite3.SQLITE_FUNCTION and function == 'unixepoch':
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    recover = store.recover

    def legacy_recover(db, manager):
        db._conn.set_authorizer(authorize)
        recover(db, manager)

    monkeypatch.setattr(store, 'recover', legacy_recover)
    async with running(tmp_path) as (_, root):
        db = root.app_db
        store.begin(db, 'probe', 'owner', 'request')
        now = int(time.time())
        store.transition(db, 'probe', 'committing', 'cancelled')
        finished, = db._conn.execute("SELECT finished_at FROM operations WHERE id='probe'").fetchone()
        assert now <= finished <= int(time.time())
        store.prune(db, root.project_manager, now=finished + 30 * 86400 - 1)
        assert store.read(db, 'probe', 'owner')['status'] == 'cancelled'
        store.prune(db, root.project_manager, now=finished + 30 * 86400)
        assert db._conn.execute("SELECT id FROM retired_operations WHERE id='probe'").fetchone()


async def test_retention_reconciles_edit_and_keeps_uncertain_receipts(tmp_path):
    async with running_project(tmp_path) as (c, rt):
        db = rt.app_db
        await c.get('operations')
        edit = await text_edit(c, 'ui', 1, 'saved')
        ident = uuid.uuid4().hex
        (await c.patch(c.project + '/texts/ui/1', json=edit, headers={'X-Operation-ID': ident})).raise_for_status()
        for status in ('unknown', 'receiving', 'cancelled', 'committing', 'rejected'):
            store.begin(db, status, 'owner', 'request', kind='import')
            store.transition(db, status, 'committing', status)
        now = int(time.time())
        store.prune(db, rt.project_manager, now=now + 86400)
        assert (await c.get('operations/' + ident)).json()['result'] == {'ok': True}
        store.prune(db, rt.project_manager, now=now + 31 * 86400)
        assert {r[0] for r in db._conn.execute('SELECT id FROM operations')} == {
            'unknown', 'receiving', 'committing'}
        assert not db._conn.execute('SELECT * FROM operation_edits').fetchall()
        assert not db._conn.execute("SELECT * FROM operation_uploads WHERE id='cancelled'").fetchall()
        with closing(sqlite3.connect(rt.db.db_path)) as conn:
            assert conn.execute('SELECT COUNT(*) FROM manual_receipts').fetchone()[0] == 0
        assert rt.db.get_ui_text(1)['translated_text'] == 'saved'
        with pytest.raises(ApiError) as exc:
            store.begin(db, ident, 'owner', 'different')
        assert exc.value.code == 'OPERATION_CONFLICT'
        store.prune(db, rt.project_manager, now=now + 91 * 86400)
        assert store.begin(db, ident, 'owner', 'new') is None


def test_existing_receipts_get_a_full_retention_window(tmp_path):
    with closing(AppDatabase(tmp_path / 'legacy.db')) as db:
        db._conn.executescript("""
            CREATE TABLE operations(id TEXT PRIMARY KEY,owner TEXT,digest TEXT,status TEXT,
                                    expires INTEGER,resource TEXT,job_id TEXT,result TEXT);
            INSERT INTO operations VALUES('old','owner','req','succeeded',0,'',NULL,'{"ok":true}');
        """)
        before = int(time.time())
        store.recover(db)
        assert db._conn.execute("SELECT finished_at FROM operations").fetchone()[0] >= before
        assert store.begin(db, 'old', 'owner', 'req')['result'] == {'ok': True}


async def test_retention_excludes_jobs_in_progress_recoverable_or_unsettled(tmp_path):
    async with running(tmp_path) as (_, root):
        db = root.app_db
        jobs = {}
        for ident in ('success', 'running', 'failed', 'pending', 'interrupted'):
            store.begin(db, ident, 'owner', 'request')
            token = store.current_operation.set(ident)
            try:
                jobs[ident] = db.create_job('ui.batch', 'fixture', {'_scope': {'rows': [1]}})
            finally:
                store.current_operation.reset(token)
            if ident != 'running':
                db.update_job(jobs[ident], status='succeeded' if ident in ('success', 'pending') else ident)
        with db._lock, db._conn as conn:
            conn.execute("""INSERT INTO quota_ledger(send_id,ts,stamp,project_id,job_id,config,account,
                model,kind,tokens,currency,price,status,warning,owner)
                VALUES('stub','synthetic',0,'',?,'','','','',0,'','','pending',1,'')""", (jobs['pending'],))
        now = int(time.time()) + 31 * 86400
        store.prune(db, root.project_manager, now=now)
        assert {r[0] for r in db._conn.execute('SELECT id FROM operations')} == set(jobs) - {'success'}
        assert store.read(db, 'pending', 'owner')['job_id'] == jobs['pending']
        assert db.get_job(jobs['success'])['status'] == 'succeeded'
        assert db.job_scope(jobs['failed']) is not None
        with db._lock, db._conn as conn:
            conn.execute("UPDATE quota_ledger SET status='settled',actual='0' WHERE send_id='stub'")
        store.prune(db, root.project_manager, now=now)
        assert not db._conn.execute("SELECT 1 FROM operations WHERE id='pending'").fetchone()
        assert db._conn.execute("SELECT status FROM quota_ledger WHERE send_id='stub'").fetchone()[0] == 'settled'


async def test_locked_proof_retries_without_discarding_receipt(tmp_path):
    async with running_project(tmp_path) as (c, rt):
        await c.get('operations')
        ident = uuid.uuid4().hex
        edit = await text_edit(c, 'ui', 1, 'preserve')
        (await c.patch(c.project + '/texts/ui/1', json=edit, headers={'X-Operation-ID': ident})).raise_for_status()
        now = int(time.time()) + 31 * 86400
        with closing(sqlite3.connect(rt.db.db_path)) as conn:
            conn.execute('BEGIN IMMEDIATE')
            store.prune(rt.app_db, rt.project_manager, now=now)
            assert (await c.get('operations/' + ident)).json()['result'] == {'ok': True}
            conn.rollback()
            conn.execute("CREATE TRIGGER unsafe AFTER DELETE ON manual_receipts BEGIN DELETE FROM ui_texts; END")
            store.prune(rt.app_db, rt.project_manager, now=now)
            assert conn.execute('SELECT COUNT(*) FROM manual_receipts').fetchone()[0] == 1
            conn.execute('DROP TRIGGER unsafe')
        store.prune(rt.app_db, rt.project_manager, now=now)
        assert (await c.get('operations/' + ident)).status_code == 403
        assert rt.db.get_ui_text(1)['translated_text'] == 'preserve'
