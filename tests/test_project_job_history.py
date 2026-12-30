"""只在合成旧库的只读备份上迁移。可查看历史不等于可以恢复执行。"""
from contextlib import closing
import json
import sqlite3

import pytest

from db.snapshot import clone_sqlite_readonly
from live_app import running
from project_manager import ProjectManager
from server.appdb import AppDatabase
from server.errors import ApiError
from server.project_catalog import ProjectCatalog
from server.jobs.scope import _context


def old_copy(root, identity, digest, upgraded):
    original = root / 'old.db'
    with closing(sqlite3.connect(original)) as conn, conn:
        conn.executescript("""
            CREATE TABLE jobs(id TEXT PRIMARY KEY,kind TEXT,label TEXT,status TEXT,progress REAL,
                stage TEXT,payload_json TEXT,question_json TEXT,result_json TEXT,error TEXT,
                created_at TEXT,updated_at TEXT);
            CREATE TABLE job_events(job_id TEXT,seq INTEGER,kind TEXT,data_json TEXT,
                                    PRIMARY KEY(job_id,seq));
            CREATE TABLE job_scopes(job_id TEXT PRIMARY KEY,scope_json TEXT);
            CREATE TABLE api_log_entries(id INTEGER PRIMARY KEY,ts TEXT,duration_ms INTEGER,
                ok INTEGER, attempt INTEGER,error TEXT,task_type TEXT,model TEXT,usage_json TEXT,
                request_json TEXT,response_json TEXT,meta_json TEXT);
        """)
        for jid in ('scope', 'logged', 'conflict', 'name', 'bad', 'other', 'mixed'):
            payload = json.dumps(dict(name='oldgame', project='oldgame', project_id=identity,
                                      resume_version=1))
            conn.execute("INSERT INTO jobs VALUES (?, 'texts.translate-all.dialogue', ?, ?, 0,"
                         "'', ?, NULL, NULL, NULL, '2025-01-01','2025-01-01')",
                         (jid, jid, 'succeeded' if jid == 'logged' else 'failed', payload))
            conn.execute("INSERT INTO job_events VALUES (?,1,'log',?)", (jid, json.dumps({'text': jid})))
        for jid in ('scope', 'mixed'):
            conn.execute('INSERT INTO job_scopes VALUES (?,?)', (jid, json.dumps(
                dict(context=digest, entries={}, content='dialogue'))))
        conn.execute("INSERT INTO job_scopes VALUES ('bad','{')")
        for jid, pid in [('logged', identity), ('logged', identity), ('other', 'another'),
                         ('conflict', identity), ('conflict', 'another'), ('mixed', 'another'),
                         ('name', 'legacy')]:
            conn.execute("INSERT INTO api_log_entries(ts,meta_json) VALUES ('2025-01-01',?)",
                         (json.dumps(dict(job_id=jid, project_id=pid, project='oldgame')),))
        if upgraded:
            conn.executescript("""
                ALTER TABLE jobs ADD COLUMN owner_kind TEXT NOT NULL DEFAULT 'unknown';
                ALTER TABLE jobs ADD COLUMN project_id TEXT NOT NULL DEFAULT '';
                ALTER TABLE jobs ADD COLUMN generation INTEGER;
            """)
    before = original.read_bytes()
    clone_sqlite_readonly(original, root / 'data' / 'app.db')
    return original, before


async def open_jobs(client, name):
    tab = (await client.post('sessions', json={'name': name})).raise_for_status().json()
    return f"sessions/{tab['sid']}/jobs"


@pytest.mark.parametrize('upgraded', [False, True])
async def test_legacy_evidence_is_read_only_even_after_partial_upgrade(tmp_path, upgraded):
    with closing(ProjectManager(str(tmp_path / 'projects')).create_project('oldgame', '')) as db:
        identity = db.get_meta('translation_project_id')
        digest = _context(db, 'oldgame')
    original, before = old_copy(tmp_path, identity, digest, upgraded)
    async with running(tmp_path) as (client, state):
        path = await open_jobs(client, 'oldgame')
        other = await open_jobs(client, 'sample')
        rows = (await client.get(path)).raise_for_status().json()
        assert [r['id'] for r in rows] == ['logged', 'scope']
        assert all(r['history_only'] and not r['cancellable'] for r in rows)
        assert (await client.get(other)).json() == []
        assert (await client.get(path + '?active=1')).json() == []
        query = '/events/replay?cursor=scope:0,logged:0,name:0,other:0,conflict:0,mixed:0'
        pages = (await client.get(path + query)).raise_for_status().json()
        assert [p['logs'][0]['text'] for p in pages] == ['scope', 'logged']
        assert all(p['snapshot']['history_only'] for p in pages)
        assert (await client.get(other + query)).json() == []
        for jid in ('scope', 'logged', 'name', 'conflict', 'mixed'):
            row = state.app_db.get_job(jid)
            assert (row['owner_kind'], row['project_id'], row['generation']) == ('unknown', '', None)
            assert (await client.post(f'jobs/{jid}/resume')).status_code == 409
            for suffix in ('resume', 'cancel'):
                assert (await client.post(f'{path}/{jid}/{suffix}')).status_code == 404
        home = (await client.get('jobs')).raise_for_status().json()
        assert len(home) == 7 and all(r['history_only'] for r in home)
        assert {r['id']: r['history_project'] for r in home if r.get('history_project')} == {
            'scope': 'oldgame', 'logged': 'oldgame'}
        assert [r['id'] for r in (await client.get(f'jobs?project_id={identity}')).json()] == [
            'logged', 'scope']
        assert (await client.get('jobs/name')).json()['history_only']
    assert original.read_bytes() == before


async def test_only_prior_terminal_generations_visible_before_paging(tmp_path):
    with closing(ProjectManager(str(tmp_path / 'projects')).create_project('oldgame', '')) as db:
        identity = db.get_meta('translation_project_id')
        db.set_meta('workspace_generation', '3')
    async with running(tmp_path) as (client, state):
        path = await open_jobs(client, 'oldgame')
        app = state.app_db

        def add(gen, pid=identity, status='failed'):
            jid = app.create_job('export.game', 'export', {}, project='oldgame',
                                 project_id=pid, generation=gen)
            app.update_job(jid, status=status, result={'platform_errors': ['test']})
            return jid

        old, current = add(1), add(3)
        foreign = add(2, 'retired-id')
        add(4)
        add(0)
        add(2, status='running')
        assert (await client.get(path + '?active=1')).json() == []
        first, second = [(await client.get(f'{path}?limit=1&offset={i}')).json()[0] for i in range(2)]
        assert first['id'] == current and not first.get('history_only')
        assert second['id'] == old and second['history_only']
        assert (await client.get(path + '?offset=2')).json() == []
        assert (await client.get(f'jobs/{old}')).json()['history_only']
        assert (await client.get(f'{path}/{foreign}')).status_code == 404
        assert (await client.post(f'{path}/{old}/resume')).status_code == 404
        assert (await client.post(f'jobs/{old}/resume')).status_code == 409
        assert len(app.list_jobs()) == 6


def test_legacy_history_survives_rename_and_clear_but_not_same_name_recreation(tmp_path):
    pm = ProjectManager(str(tmp_path / 'projects'))
    with closing(pm.create_project('oldgame', '')) as db:
        identity = db.get_meta('translation_project_id')
        digest = _context(db, 'oldgame')
    old_copy(tmp_path, identity, digest, True)
    path = tmp_path / 'data' / 'app.db'
    with closing(AppDatabase(path)) as app:
        pm.catalog = ProjectCatalog(app, pm)
        pm.open_project('oldgame').close()
        app.clear_api_details()
        pm.catalog.rename('oldgame', 'renamed', pause=True)
    with closing(AppDatabase(path)) as app:
        pm.catalog = ProjectCatalog(app, pm)
        with closing(pm.open_project('renamed')) as db:
            assert db.get_meta('translation_project_id') == identity
        assert pm.delete_project('renamed')
        with closing(pm.create_project('renamed', '')) as db:
            other = db.get_meta('translation_project_id')
        assert identity != other
        assert app.list_jobs(project_id=other, history=True) == []
        assert app.job_page('scope', 0, dict(project_id=other, generation=2)) is None
        rows = app.list_jobs(project_id=identity, history=True)
        assert [row['id'] for row in rows] == ['logged', 'scope']
        assert all(row['project_id'] == '' for row in rows)


def test_history_link_failure_keeps_project_open_and_can_retry(tmp_path):
    pm = ProjectManager(str(tmp_path / 'projects'))
    with closing(pm.create_project('oldgame', '')) as db:
        identity = db.get_meta('translation_project_id')
        digest = _context(db, 'oldgame')
    old_copy(tmp_path, identity, digest, False)
    with closing(AppDatabase(tmp_path / 'data' / 'app.db')) as app:
        pm.catalog = ProjectCatalog(app, pm)
        with app._lock, app._conn as conn:
            conn.execute("""CREATE TRIGGER fail_history BEFORE UPDATE ON job_history_links
                         BEGIN SELECT RAISE(ABORT,'fail'); END""")
        with closing(pm.open_project('oldgame')) as db:
            assert db.get_meta('translation_project_id') == identity
        assert [r['id'] for r in app.list_jobs(project_id=identity, history=True)] == ['logged']
        with app._lock, app._conn as conn:
            conn.execute("DROP TRIGGER fail_history")
        pm.open_project('oldgame').close()
        assert [r['id'] for r in app.list_jobs(project_id=identity, history=True)] == ['logged', 'scope']


async def test_one_broken_historical_snapshot_does_not_hide_other_jobs(tmp_path):
    async with running(tmp_path) as (client, state):
        db = state.app_db
        good = db.create_job('test', 'ok', {})
        db.update_job(good, status='succeeded', result={'total': 8})
        bad = db.create_job('test', 'bad', {})
        db.update_job(bad, status='failed', result='{', payload='invalid')
        rows = (await client.get('jobs')).raise_for_status().json()
        assert [row['id'] for row in rows] == [bad, good]
        assert rows[1]['result'] == {'total': 8}
        assert rows[0]['history_only'] and rows[0]['result'] is None
        with db._lock:
            assert db._conn.execute('SELECT result_json FROM jobs WHERE id=?', (bad,)).fetchone()[0] == '{'


async def test_direct_resume_rejects_unknown_owner_even_with_a_matching_scope(tmp_path, sample_project):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from server.api.jobs import resume_job
    from server.jobs.scope import capture

    async def call(fn, *args):
        return fn(*args)

    db = sample_project
    db.set_meta_many({'translation_project_id': 'real-id', 'workspace_generation': '1'})
    with closing(AppDatabase(tmp_path / 'app.db')) as app:
        scope = capture(db, 'demo', 'dialogue', db.get_dialogues_filtered()[:1])
        jid = app.create_job('texts.translate-all.dialogue', 'old', {'_scope': scope})
        app.mark_interrupted()
        state = SimpleNamespace(db=db, current_project='demo', app_db=app,
                                jobs=Mock(), db_call=Mock(side_effect=call), run_sync=call,
                                translation_service=Mock())
        with pytest.raises(ApiError) as err:
            await resume_job(jid, state)
        assert err.value.code == 'SCOPE_CHANGED'
        state.db_call.assert_not_called()
        state.jobs.create.assert_not_called()
