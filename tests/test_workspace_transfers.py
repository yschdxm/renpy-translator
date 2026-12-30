"""Handoff is independent of client acknowledgements and application restarts."""
import asyncio
import sqlite3

import httpx

from live_app import conflict, running
from server import operation_store
from server.app import create_app
from upload_client import manifest

TARGET = 'a' * 32
PROOF = 'b' * 64


async def prepare(client, tab=None):
    if tab is None:
        tab = (await client.post('sessions', json={'name': 'sample'})).raise_for_status().json()
    path = 'sessions/' + tab['sid']
    ticket = (await client.post(path + '/transfer', json={
        'target': TARGET, 'view': 'private draft',
    })).raise_for_status().json()
    return path, 'transfers/' + ticket['transfer_id'], dict(
        token=ticket['token'], target=TARGET, proof=PROOF)


async def test_targeted_handoff_and_lost_receipt(tmp_path):
    async with running(tmp_path) as (c, state):
        path, url, claim = await prepare(c)
        assert (await c.post('transfers/preview', json=claim)).status_code == 409
        assert (await c.post('transfers/claim', json=claim)).status_code == 409
        assert (await c.post(url+'/claim', json=dict(claim, target='f'*32))).status_code == 409
        view = (await c.post(url+'/claim', json=claim)).raise_for_status().json()
        assert view['view'] == 'private draft' and 'sid' not in view
        assert (await c.post(url+'/claim', json=claim)).status_code == 409
        assert (await c.get(url)).json()['status'] == 'claimed'
        assert (await c.put(path+'/style-guide', json={'expected_revision': 0, 'style_guide': 'late'})).status_code == 409
        assert (await c.post(url+'/commit', json={'proof': 'c'*64})).status_code == 409
        response = (await c.post(url+'/commit', json={'proof': PROOF})).raise_for_status()
        assert (await c.get(path)).status_code == 409
        assert (await c.post(path+'/abort')).status_code == 409
        receipt = (await c.get(url)).raise_for_status().json()
        assert receipt == {'status': 'committed', 'owner_epoch': 2}
        assert (await c.post(url+'/recover', json={'proof': 'c'*64})).status_code == 409
        recovered = (await c.post(url+'/recover', json={'proof': PROOF})).raise_for_status().json()
        assert recovered == response.json()
        assert len(state.workspaces.sessions) == 1
        _, second, new_claim = await prepare(c, recovered)
        (await c.post(second+'/claim', json=new_claim)).raise_for_status()
        (await c.post(second+'/commit', json={'proof': PROOF})).raise_for_status()
        assert (await c.get(second)).json()['owner_epoch'] == 3
        assert (await c.post(url+'/recover', json={'proof': PROOF})).status_code == 409


async def test_restart_resolves_both_sides_without_replaying_writes(tmp_path):
    async with running(tmp_path) as (c, _):
        _, url, claim = await prepare(c)
        (await c.post(url+'/claim', json=claim)).raise_for_status()
        old = (await c.post(url+'/commit', json={'proof': PROOF})).raise_for_status().json()
        _, abandoned, _ = await prepare(c)
    app = create_app(tmp_path)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url='http://127.0.0.1/api/') as c:
            assert (await c.get(abandoned)).json()['status'] == 'aborted'
            assert (await c.get(url)).json()['status'] == 'committed'
            new = (await c.post(url+'/recover', json={'proof': PROOF})).raise_for_status().json()
            assert new['sid'] != old['sid'] and new['owner_epoch'] == 3
            assert (await c.get('sessions/'+old['sid'])).status_code == 409
            assert (await c.get('sessions/'+new['sid'])).status_code == 200


async def test_commit_failure_and_delayed_abort(tmp_path):
    async with running(tmp_path) as (c, state):
        path, url, claim = await prepare(c)
        (await c.post(url+'/claim', json=claim)).raise_for_status()
        with sqlite3.connect(tmp_path / 'data/app.db') as db:
            db.execute("""CREATE TRIGGER fail BEFORE UPDATE ON transfers
                        WHEN NEW.status='committed' BEGIN SELECT RAISE(ABORT,'failed'); END""")
            result = await c.post(url+'/commit', json={'proof': PROOF})
            assert result.status_code >= 400
            assert db.execute('SELECT owner_epoch FROM workspace_tabs').fetchone() == (1,)
            assert 'private draft' not in str(db.execute('SELECT * FROM transfers').fetchall())
        assert (await c.post(path+'/abort', json={'transfer_id':url.split('/')[-1]})).status_code == 200
        assert (await c.get(url)).json()['status'] == 'aborted'
        tab = (await c.post(path+'/renew')).json()
        _, current, _ = await prepare(c, tab)
        assert (await c.post(path+'/abort', json={'transfer_id':url.split('/')[-1]})).status_code == 409
        assert (await c.get(current)).json()['status'] == 'prepared'
        state.workspaces.sessions[tab['sid']].pending_until = 0
        assert (await c.get(current)).json()['status'] == 'aborted'
        assert (await c.put(path+'/style-guide', json={'expected_revision': 0, 'style_guide': 'ok'})).status_code == 200

async def test_targeted_move_drains_admitted_edit_before_preparing(tmp_path):
    async with running(tmp_path) as (c, state):
        tab = (await c.post('sessions', json={'name':'sample'})).raise_for_status().json()
        ws = state.workspaces
        async with ws.use(tab['sid'], False, True):
            request = asyncio.create_task(prepare(c, tab))
            async with asyncio.timeout(2):
                while not ws.sessions[tab['sid']].ticket and not request.done():
                    await asyncio.sleep(.005)
            assert not request.done()
            path = 'sessions/' + tab['sid']
            late = await c.put(path + '/style-guide', json={'style_guide':'late','expected_revision':0})
            assert late.status_code == 409
        _, url, _ = await request
        assert (await c.get(url)).json()['status'] == 'prepared'


async def test_only_source_upload_or_write_blocks_handoff(tmp_path):
    async with running(tmp_path) as (c, state):
        state.project_manager.create_project('second', '').close()
        a, b = [(await c.post('sessions', json={'name': name})).raise_for_status().json()
                for name in ('sample', 'second')]
        path = 'sessions/' + a['sid']
        (await c.get('operations')).raise_for_status()

        async def reserve(prefix, endpoint, filename):
            plan = manifest('/api/' + prefix + endpoint, {}, {'file': (filename, b'fixture')})
            reply = (await c.post(prefix + 'operations', json=plan)).raise_for_status().json()
            assert reply['status'] == 'ready'
            return 'operations/' + reply['operation_id']

        home = await reserve('', 'projects/import', 'project.zip')
        other = await reserve('sessions/' + b['sid'] + '/', 'import/texts', 'edit.json')
        own = await reserve(path + '/', 'import/texts', 'edit.json')
        conflict(await c.post(path + '/transfer'), 'PROJECT_BUSY')
        conflict(await c.post(path + '/transfer', json={'target': TARGET}), 'PROJECT_BUSY')
        assert not state.workspaces.sessions[a['sid']].ticket
        assert (await c.post(own + '/cancel')).raise_for_status().json()['status'] == 'cancelled'
        async with state.workspaces.use(b['sid'], False, True):
            _, url, claim = await prepare(c, a)
            (await c.post(url + '/claim', json=claim)).raise_for_status()
            result = (await c.post(url + '/commit', json={'proof': PROOF})).raise_for_status().json()
            assert result['project_id'] == a['project_id']
        assert state.workspaces.uploads == 2
        for operation in (home, other):
            assert (await c.get(operation)).raise_for_status().json()['status'] == 'ready'
            (await c.post(operation + '/cancel')).raise_for_status()
        assert not state.workspaces.uploads
        assert not state.app_db.list_jobs()


async def test_registration_finishing_during_drain_keeps_source_writable(tmp_path, monkeypatch):
    async with running(tmp_path) as (c, state):
        tab = (await c.post('sessions', json={'name': 'sample'})).raise_for_status().json()
        path = 'sessions/' + tab['sid']
        (await c.get('operations')).raise_for_status()
        plan = manifest('/api/' + path + '/import/texts', {}, {'file': ('edit.json', b'{}')})
        entered, release = asyncio.Event(), asyncio.Event()
        run = state.run_sync

        async def pause(fn, *args, **kwargs):
            if fn is operation_store.begin:
                entered.set()
                await release.wait()
            return await run(fn, *args, **kwargs)

        monkeypatch.setattr(state, 'run_sync', pause)
        source = state.workspaces.sessions[tab['sid']]
        registration = asyncio.create_task(c.post(path + '/operations', json=plan))
        try:
            async with asyncio.timeout(5):
                await entered.wait()
                move = asyncio.create_task(c.post(path + '/transfer', json={'target': TARGET}))
                while not source.ticket and not move.done():
                    await asyncio.sleep(.005)
                assert source.ticket and not move.done()
        finally:
            release.set()
            reply = await registration
        assert reply.raise_for_status().json()['status'] == 'ready'
        conflict(await move, 'PROJECT_BUSY')
        assert not source.ticket
        (await c.post('operations/' + plan['operation_id'] + '/cancel')).raise_for_status()
        _, url, _ = await prepare(c, tab)
        assert (await c.get(url)).raise_for_status().json()['status'] == 'prepared'


async def test_concurrent_commit_and_abort_have_one_winner(tmp_path):
    async with running(tmp_path) as (c, state):
        path, url, claim = await prepare(c)
        (await c.post(url+'/claim', json=claim)).raise_for_status()
        commit, abort = await asyncio.gather(
            c.post(url+'/commit', json={'proof':PROOF}),
            c.post(path+'/abort', json={'transfer_id':url.split('/')[-1]}))
        assert sorted([commit.status_code,abort.status_code]) == [200,409]
        result = (await c.get(url)).json()
        assert result['status'] == ('committed' if commit.is_success else 'aborted')
        assert len(state.workspaces.sessions) == 1
        assert (path.split('/')[-1] in state.workspaces.sessions) == abort.is_success

async def test_changed_language_blocks_publication(tmp_path):
    async with running(tmp_path) as (c, state):
        path, url, claim = await prepare(c)
        (await c.post(url+'/claim', json=claim)).raise_for_status()
        rt = state.workspaces.sessions[path.split('/')[-1]].runtime
        await rt.db_call(rt.db.set_meta, 'tl_target_language', 'french')
        blocked = await c.post(url+'/commit', json={'proof': PROOF})
        assert blocked.status_code == 409 and blocked.json()['error']['code'] == 'SCOPE_CHANGED'
        (await c.post(path+'/abort', json={'transfer_id':url.split('/')[-1]})).raise_for_status()
        assert (await c.get(path)).status_code == 200


async def test_legacy_ticket_cannot_be_reused_or_leak_into_receipts(tmp_path):
    async with running(tmp_path) as (c, state):
        tab = (await c.post('sessions', json={'name':'sample'})).raise_for_status().json()
        path = 'sessions/' + tab['sid']
        transfer = (await c.post(path+'/transfer', json={'view':'private'})).raise_for_status().json()
        assert (await c.post('transfers/preview', json=transfer)).json()['view'] == 'private'
        moved = (await c.post('transfers/claim', json=transfer)).raise_for_status().json()
        assert (await c.post('transfers/claim', json=transfer)).status_code == 409
        assert (await c.get(path)).status_code == 409
        assert (await c.get('sessions/' + moved['sid'])).status_code == 200
        assert len(state.workspaces.sessions) == 1
        receipt = await c.get('transfers/' + transfer['transfer_id'])
        assert receipt.json() == {'status':'committed', 'owner_epoch':2}
        assert receipt.headers['cache-control'] == 'no-store'

async def test_invalid_target_never_downgrades_to_an_unbound_legacy_ticket(tmp_path):
    async with running(tmp_path) as (c, state):
        tab = (await c.post('sessions', json={'name':'sample'})).raise_for_status().json()
        response = await c.post('sessions/' + tab['sid'] + '/transfer',
                                json={'target':'bad', 'view':'private draft'})
        assert response.status_code == 400
        assert 'private draft' not in response.text
        assert not state.workspaces.sessions[tab['sid']].ticket
