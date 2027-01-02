"""操作回执只使用临时应用和合成输入。"""
import asyncio
from contextlib import closing
import json
import uuid

import httpx

from live_app import running, wait_job
from server.app import create_app


def fresh():
    return uuid.uuid4().hex


async def test_retry_after_response_loss_and_restart(tmp_path):
    ident = fresh()
    headers = {'X-Operation-ID': ident}
    async with running(tmp_path) as (c, state):
        await c.get('operations')
        tab = (await c.post('sessions', json={'name': 'sample'})).json()
        url = f"sessions/{tab['sid']}/texts/ui"
        row = (await c.get(url)).json()['rows'][0]
        path = f"{url}/{row['id']}"
        body = dict(translated_text='synthetic-private', expected_revision=row['row_revision'],
                    source_version=row['source_version'], expected_translation=row['translated_text'],
                    tl_language=row['tl_language'])
        for _ in range(2):
            assert (await c.patch(path, headers=headers, json=body)).json() == {'ok': True}
        body['translated_text'] = 'different'
        conflict = await c.patch(path, headers=headers, json=body)
        assert conflict.status_code == 409 and conflict.json()['error']['code'] == 'OPERATION_CONFLICT'
        assert (await c.get(url)).json()['rows'][0]['translated_text'] == 'synthetic-private'
        cookies = c.cookies
        with state.app_db._lock:
            values = state.app_db._conn.execute('SELECT * FROM operations').fetchall()
            assert len(values) == 1 and 'synthetic-private' not in str(tuple(values[0]))

    app = create_app(tmp_path)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url='http://127.0.0.1/api/') as other:
            query = 'operations/' + ident
            assert (await other.get(query)).status_code == 403
            other.cookies.update(cookies)
            assert (await other.get(query)).json()['result'] == {'ok': True}
            assert (await other.get(query, headers={'origin': 'https://invalid.example'})).status_code == 403
            tab = (await other.post('sessions', json={'name': 'sample'})).json()
            body['translated_text'] = 'synthetic-private'
            path = f"sessions/{tab['sid']}/texts/ui/{row['id']}"
            assert (await other.patch(path, headers=headers, json=body)).json() == {'ok': True}


async def register(c, name='upload', **changes):
    await c.get('operations')
    data = dict(operation_id=fresh(), document_id=fresh(), path='/api/projects/import',
                fields={'name': name}, files=[dict(field='file', name='test.zip', size=3)])
    data.update(changes)
    prefix = data['path'][5:].removesuffix('import/texts') if data['path'].startswith('/api/sessions/') else ''
    res = (await c.post(prefix + 'operations', json=data)).raise_for_status().json()
    assert res['status'] == 'ready'
    return {'X-Operation-ID': res['operation_id'], 'X-Upload-Permit': res['permit'],
            'X-Document-ID': data['document_id']}


async def test_upload_consumed_once_and_job_linked(tmp_path):
    async with running(tmp_path) as (c, state):
        headers = await register(c)
        op = headers['X-Operation-ID']
        path = 'operations/' + op
        form = dict(files={'file': ('test.zip', b'bad')}, data={'name': 'upload'})
        wrong = dict(headers, **{'X-Upload-Permit': fresh()})
        assert (await c.post('projects/import', **form, headers=wrong)).status_code == 403
        res = await c.post('projects/import', **form, headers=headers)
        job = res.raise_for_status().json()['job_id']
        await wait_job(c, job, 'failed')
        assert state.app_db.get_job(job)['operation_id'] == op
        info = (await c.get(path)).json()
        assert info['result'] == {'job_id': job} and 'permit' not in info
        assert (await c.post('projects/import', **form, headers=headers)).status_code == 409
        assert (await c.post(path + '/cancel')).status_code == 409
        assert len(state.app_db.list_jobs()) == 1


async def test_mismatch_and_cancel_are_isolated(tmp_path):
    async with running(tmp_path) as (c, state):
        a, b = await register(c, 'a'), await register(c, 'b')
        assert (await c.post('operations/' + a['X-Operation-ID'] + '/cancel')).json()['status'] == 'cancelled'
        form = dict(files={'file': ('test.zip', b'abc')}, data={'name': 'a'})
        assert (await c.post('projects/import', **form, headers=a)).status_code == 409
        assert (await c.post('projects/import', **form, headers=b)).status_code == 409
        assert not state.app_db.list_jobs()
        assert not list((state.temp_dir / 'uploads').glob('*'))
        assert (await c.post('projects/import', **form, headers={'Origin': 'http://127.0.0.1'})).status_code == 428


async def test_home_upload_cancel_allows_independent_handoff_and_releases_staging(tmp_path):
    async with running(tmp_path) as (c, state):
        tab = (await c.post('sessions', json={'name': 'sample'})).json()
        a = await register(c, 'a')
        b = await register(c, 'b')
        path = 'operations/' + a['X-Operation-ID']
        entered, release = asyncio.Event(), asyncio.Event()

        async def stream():
            yield b'--probe\r\nContent-Disposition: form-data; name="name"\r\n\r\na\r\n'
            entered.set()
            await release.wait()
            yield (b'--probe\r\nContent-Disposition: form-data; name="file"; filename="test.zip"\r\n'
                   b'\r\nbad\r\n--probe--\r\n')

        a['Content-Type'] = 'multipart/form-data; boundary=probe'
        task = asyncio.create_task(c.post('projects/import', content=stream(), headers=a))
        try:
            await asyncio.wait_for(entered.wait(), timeout=5)
            assert (await c.get(path)).json()['status'] == 'receiving'
            assert state.workspaces.uploads
            # A home import owns no session. Moving another project must leave this upload intact.
            ticket = (await c.post('sessions/' + tab['sid'] + '/transfer')).raise_for_status().json()
            moved = (await c.post('transfers/claim', json=ticket)).raise_for_status().json()
            assert moved['project_id'] == tab['project_id']
            assert (await c.get(path)).json()['status'] == 'receiving'
            assert (await c.post(path + '/cancel')).json()['status'] == 'cancelling'
            res = await c.post('projects/import', files={'file': ('test.zip', b'bad')},
                               data={'name': 'b'}, headers=b)
            await wait_job(c, res.raise_for_status().json()['job_id'], 'failed')
        finally:
            release.set()
            response = await task
        assert response.status_code >= 400
        assert (await c.get(path)).json()['status'] == 'cancelled'
        assert not state.workspaces.uploads
        assert len(state.app_db.list_jobs()) == 1
        assert not list((state.temp_dir / 'uploads').glob('*'))


async def test_scoped_import_checks_session_and_replays_only_counts(tmp_path):
    async with running(tmp_path) as (c, state):
        async def session():
            tab = (await c.post('sessions', json={'name': 'sample'})).json()
            return 'sessions/' + tab['sid']
        a, b = await session(), await session()
        row = (await c.get(a + '/texts/ui')).json()['rows'][0]
        data = json.dumps(dict(format_version=1, ui_texts=[
            dict(original=row['original_text'], translated='fixture-private')])).encode()
        dest = a + '/import/texts'
        headers = await register(c, path='/api/' + dest, fields={},
                                 files=[dict(field='file', name='edit.json', size=len(data))])
        form = {'file': ('edit.json', data)}
        assert (await c.post(b + '/import/texts', files=form, headers=headers)).status_code == 403
        result = (await c.post(dest, files=form, headers=headers)).raise_for_status().json()
        assert result['total'] == 1
        info = (await c.get('operations/' + headers['X-Operation-ID'])).json()
        assert 'fixture-private' not in str(info)
        assert info['result'] == result
        assert (await c.get(b + '/texts/ui')).json()['rows'][0]['translated_text'] == 'fixture-private'


async def test_registration_limits_and_draft_exclusion(tmp_path):
    async with running(tmp_path) as (c, state):
        await c.get('operations')
        headers = {'X-Operation-ID': fresh()}
        for method in ('read', 'save'):
            res = await c.post('home/drafts/' + method, json={'profile': 'private'}, headers=headers)
            assert res.status_code == 400 and 'private' not in res.text
        assert (await c.get('operations')).json()['operations'] == []
        data = dict(document_id=fresh(), operation_id=fresh(), path='/api/fonts', fields={},
                    files=[dict(field='file', name='demo.ttf', size=201 << 20)])
        assert (await c.post('operations', json=data)).status_code == 413
        data.update(path='/api/projects/create-zip', fields={'name': 'demo'},
                    files=[dict(field='file', name='demo.apk', size=3),
                           dict(field='companions', name='Demo.apk', size=1)])
        assert (await c.post('operations', json=data)).status_code == 400
        data['files'][1]['name'] = 'part.rpa'
        first = (await c.post('operations', json=data)).raise_for_status().json()
        duplicate = (await c.post('operations', json=data)).raise_for_status().json()
        assert 'permit' in first and 'permit' not in duplicate
        data['files'][1]['size'] = 2
        assert (await c.post('operations', json=data)).status_code == 409
        data['operation_id'] = fresh()
        assert (await c.post('operations', json=data)).status_code == 409
        assert not any(p.startswith(('/api/operations', '/api/drafts'))
                       for p in c._transport.app.openapi()['paths'])


async def test_job_scope_rollback_and_unknown_restart(tmp_path):
    import sqlite3
    import pytest
    from server import operation_store as store
    from server.appdb import AppDatabase

    path = tmp_path / 'fixture.db'
    db = AppDatabase(path)
    store.recover(db)
    ident, owner = fresh(), fresh()
    assert store.begin(db, ident, owner, 'fixture') is None
    token = store.current_operation.set(ident)
    try:
        with db._conn:
            db._conn.execute("""CREATE TRIGGER fail_scope BEFORE INSERT ON job_scopes
                                 BEGIN SELECT RAISE(ABORT, 'fixture'); END""")
        with pytest.raises(sqlite3.IntegrityError):
            db.create_job('fixture', 'fixture', {'_scope': {'rows': [1]}})
        assert not db.list_jobs()
        assert store.read(db, ident, owner)['status'] == 'committing'
    finally:
        store.current_operation.reset(token)
        db.close()
    db = AppDatabase(path)
    try:
        store.recover(db)
        assert store.begin(db, ident, owner, 'fixture')['status'] == 'unknown'
        assert not db.list_jobs()
    finally:
        db.close()


async def test_project_commit_crash_reconciles_only_actual_receipts(tmp_path):
    import pytest
    from server import operation_store as store

    owner, success, rolled_back = (fresh() for _ in range(3))
    async with running(tmp_path) as (c, state):
        tab = (await c.post('sessions', json={'name': 'sample'})).json()
        rt = state.workspaces.sessions[tab['sid']].runtime

        def apply(receipt, fail):
            with rt.db.exclusive_transaction() as conn:
                conn.execute('UPDATE ui_texts SET translated_text=? WHERE id=1',
                             ('rollback' if fail else 'committed',))
                receipt(conn)
                if fail:
                    raise RuntimeError('rollback')

        for ident in (success, rolled_back):
            edit = store.ManualReceipt(rt.workspace_id, rt.generation, store.digest(ident, owner, 'edit'))
            assert store.begin(state.app_db, ident, owner, 'edit', edit=edit) is None
            if ident == success:
                await rt.db_call(apply, edit, False)
            else:
                with pytest.raises(RuntimeError):
                    await rt.db_call(apply, edit, True)
            assert store.read(state.app_db, ident, owner)['status'] == 'committing'

    app = create_app(tmp_path)
    async with app.router.lifespan_context(app):
        state = app.state.app_state
        assert store.read(state.app_db, success, owner)['result'] == {'ok': True}
        assert store.read(state.app_db, rolled_back, owner)['status'] == 'unknown'
        assert not state.app_db.list_jobs()
        with closing(state.project_manager.open_project('sample')) as db:
            assert db.get_ui_text(1)['translated_text'] == 'committed'


async def test_duplicate_in_flight_and_nonreplayable_body(tmp_path):
    async with running(tmp_path) as (c, state):
        await c.get('operations')
        op = fresh()
        headers = {'X-Operation-ID': op}
        entered, release = asyncio.Event(), asyncio.Event()
        calls = []

        @c._transport.app.post('/api/fixture/once')
        async def once():
            calls.append(True)
            entered.set()
            await release.wait()
            return {'text': 'do-not-persist', 'token': 'private'}

        async def submit():
            return await c.post('fixture/once', headers=headers, json={'text': 'input'})

        task = asyncio.create_task(submit())
        try:
            await asyncio.wait_for(entered.wait(), timeout=5)
            assert (await submit()).status_code == 409
            assert (await c.post('operations/' + op + '/cancel')).status_code == 409
        finally:
            release.set()
            assert (await task).raise_for_status().json()['text'] == 'do-not-persist'
        result = (await c.get('operations/' + op)).raise_for_status().json()
        assert result['status'] == 'succeeded' and 'result' not in result
        assert (await submit()).status_code == 409 and len(calls) == 1
        with state.app_db._lock:
            data = tuple(state.app_db._conn.execute('SELECT * FROM operations').fetchone())
            assert not any(text in str(data) for text in ('input', 'private', 'do-not-persist'))


async def test_bad_document_and_target_do_not_read_stream(tmp_path):
    async with running(tmp_path) as (c, state):
        headers = await register(c)
        headers['Content-Type'] = 'multipart/form-data; boundary=probe'

        async def unread():
            raise AssertionError('unauthorized body read')
            yield b''

        wrong = dict(headers, **{'X-Document-ID': fresh()})
        assert (await c.post('projects/import', headers=wrong, content=unread())).status_code == 403
        assert (await c.post('projects/create-zip', headers=headers, content=unread())).status_code == 403
        large = dict(headers, **{'Content-Length': str(2 << 20)})
        assert (await c.post('projects/import', headers=large, content=unread())).status_code == 413
        assert not state.app_db.list_jobs()
        assert not list((state.temp_dir / 'uploads').glob('*'))


async def test_management_upload_rechecks_generation_and_consumes_once(tmp_path):
    async with running(tmp_path) as (c, state):
        await c.get('operations')
        identity, generation = state.project_manager.catalog.check('sample')
        url = f'/api/projects/sample/update-zip?project_id={identity}&generation='
        data = dict(operation_id=fresh(), document_id=fresh(), path=url + str(generation + 1),
                    fields={}, files=[dict(field='file', name='fixture.zip', size=3)])
        assert (await c.post('operations', json=data)).status_code == 409
        headers = await register(c, **dict(data, path=url + str(generation)))
        assert state.workspaces.uploads == 1
        files = {'file': ('fixture.zip', b'abc')}
        wrong = await c.post('projects/sample/update-zip', headers=headers, files=files)
        assert wrong.status_code == 403
        result = await c.post(url[5:] + str(generation), headers=headers, files=files)
        job = result.raise_for_status().json()['job_id']
        await wait_job(c, job, 'failed')
        assert not state.workspaces.uploads
        assert state.app_db.get_job(job)['operation_id'] == data['operation_id']
        assert len(state.app_db.list_jobs()) == 1


async def test_http_manual_edit_proves_commit_after_receipt_loss(tmp_path, monkeypatch):
    from server import operation_store as store
    from live_app import running_project, text_edit

    original = store.transition
    ident = fresh()
    headers = {'X-Operation-ID': ident}

    def drop_result(db, key, before, after, result=None):
        if key == ident and before == 'committing':
            return False
        return original(db, key, before, after, result)

    async with running_project(tmp_path) as (c, runtime):
        await c.get('operations')
        body = await text_edit(c, 'ui', 1, 'receipt-fixture')
        path = c.project + '/texts/ui/1'
        with monkeypatch.context() as patch:
            patch.setattr(store, 'transition', drop_result)
            assert (await c.patch(path, json=body, headers=headers)).status_code == 200
        assert (await c.get('operations/' + ident)).json()['status'] == 'committing'
        cookies = c.cookies
        revision = (await runtime.db_call(runtime.db.editable_text, 'ui', 1))['row_revision']

    app = create_app(tmp_path)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), cookies=cookies,
                                     base_url='http://127.0.0.1/api/') as other:
            assert (await other.get('operations/' + ident)).json()['result'] == {'ok': True}
            tab = (await other.post('sessions', json={'name': 'sample'})).json()
            path = 'sessions/' + tab['sid'] + '/texts/ui'
            assert (await other.patch(path + '/1', json=body, headers=headers)).status_code == 200
            row = (await other.get(path, params={'item_id': 1})).json()['rows'][0]
            assert row['row_revision'] == revision and row['translated_text'] == 'receipt-fixture'


async def test_legacy_upload_without_headers_cannot_read_a_byte(tmp_path):
    async with running(tmp_path) as (c, state):
        read = []

        async def stream():
            read.append(True)
            yield b'--bad--\r\n'

        for url in ('projects/import', 'projects/create-zip', 'fonts', 'backups/attach/sample'):
            res = await c.post(url, headers={'Content-Type': 'multipart/form-data; boundary=bad'},
                               content=stream())
            assert res.status_code == 428 and res.json()['error']['code'] == 'OPERATION_REQUIRED'
        assert not read and not state.app_db.list_jobs()


async def test_upload_history_across_windows_reuses_original_operation(tmp_path):
    async with running(tmp_path) as (c, state):
        a = await register(c, 'left')
        b = await register(c, 'right')
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=c._transport.app),
                                     cookies=c.cookies, base_url=c.base_url) as other:
            rows = (await other.get('operations?uploads=true')).json()['operations']
            assert {r['operation_id'] for r in rows} == {a['X-Operation-ID'], b['X-Operation-ID']}
            assert all(r['kind'] == 'import' and r['cancellable'] for r in rows)
            assert 'test.zip' not in str(rows)
            cancelled = 'operations/' + a['X-Operation-ID']
            assert (await other.post(cancelled + '/cancel')).json()['status'] == 'cancelled'
            assert (await c.get(cancelled)).json()['status'] == 'cancelled'
            assert (await c.get('operations/' + b['X-Operation-ID'])).json()['status'] == 'ready'
            assert state.workspaces.uploads == 1


async def test_upload_id_and_name_reserve_the_same_directory(tmp_path):
    async with running(tmp_path) as (c, state):
        await c.get('operations')
        project, version = state.project_manager.catalog.check('sample')
        data = dict(operation_id=fresh(), document_id=fresh(),
                    path=f'/api/projects/{project}/update-zip?generation={version}',
                    fields={}, files=[dict(field='file', name='fixture.zip', size=3)])
        first = (await c.post('operations', json=data)).raise_for_status().json()
        data.update(operation_id=fresh(), path=f'/api/projects/sample/update-zip?project_id={project}&generation={version}')
        assert (await c.post('operations', json=data)).status_code == 409
        assert (await c.post('operations/' + first['operation_id'] + '/cancel')).is_success
        assert (await c.post('operations', json=data)).is_success


async def test_remote_cancel_wakes_idle_receiver(tmp_path):
    async with running(tmp_path) as (c, state):
        headers = await register(c)
        path = 'operations/' + headers['X-Operation-ID']
        entered, release = asyncio.Event(), asyncio.Event()

        async def paused():
            yield b'--probe\r\n'
            entered.set()
            await release.wait()
            yield b'--probe--\r\n'

        headers['Content-Type'] = 'multipart/form-data; boundary=probe'
        task = asyncio.create_task(c.post('projects/import', headers=headers, content=paused()))
        try:
            await asyncio.wait_for(entered.wait(), timeout=5)
            assert (await c.post(path + '/cancel')).is_success
            for _ in range(50):
                if (await c.get(path)).json()['status'] == 'cancelled':
                    break
                await asyncio.sleep(.01)
            else:
                raise AssertionError('a stalled connection retained the upload reservation')
        finally:
            release.set()
            response = await task
        assert response.json()['error']['code'] == 'UPLOAD_CANCELLED'
        assert not state.workspaces.uploads
        assert not state.app_db.list_jobs()
