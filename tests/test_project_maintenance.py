"""Maintenance preflight is an observation, never permission to publish."""
import uuid
from contextlib import closing

import httpx
import pytest

from live_app import conflict, running, wait_job


def endpoint(identity: str, generation: int) -> str:
    return f'projects/{identity}/maintenance?generation={generation}'


async def availability(client, url):
    response = (await client.get(url)).raise_for_status()
    assert response.headers['cache-control'] == 'no-store'
    return response.json()


AVAILABLE = {'available': True}
OPEN = {'available': False, 'reason': 'open'}
BUSY = {'available': False, 'reason': 'busy'}


async def test_preflight_detects_other_client_and_does_not_renew_its_lease(tmp_path, monkeypatch):
    async with running(tmp_path) as (c, state):
        pm = state.project_manager
        pm.create_project('independent', '').close()
        url = endpoint(*pm.catalog.check('sample'))
        other_url = endpoint(*pm.catalog.check('independent'))
        assert await availability(c, url) == AVAILABLE
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=c._transport.app),
                                     base_url=c.base_url) as other:
            opened = (await other.post('sessions', json={'name': 'sample'})).raise_for_status().json()
            sid = opened['sid']
            tab = state.workspaces.sessions[sid]
            expires = tab.expires
            with monkeypatch.context() as patch:
                def unexpected(*args, **kwargs):
                    pytest.fail('Probe must not open a project, fetch job payloads or read prompts')
                patch.setattr(pm, 'open_project', unexpected)
                patch.setattr(state.app_db, 'list_jobs', unexpected)
                patch.setattr('prompt_store.request_snapshot', unexpected)
                assert await availability(c, url) == OPEN
                assert await availability(c, other_url) == AVAILABLE
                assert tab.expires == expires and set(state.workspaces.sessions) == {sid}
            assert (await c.get(url, headers={'origin': 'https://invalid.example'})).status_code == 403
            # At selection time the tab was closed. A later open must still block the real update.
            response = await c.post(f"projects/{opened['project_id']}/update?generation={opened['generation']}",
                                    json={'game_dir': 'unused'}, headers={'X-Operation-ID': uuid.uuid4().hex})
            # A client has to initialize its operation cookie before committing.
            assert response.status_code == 403
            (await c.get('operations')).raise_for_status()
            response = await c.post(f"projects/{opened['project_id']}/update?generation={opened['generation']}",
                                    json={'game_dir': 'unused'}, headers={'X-Operation-ID': uuid.uuid4().hex})
            conflict(response, 'PROJECT_BUSY')
            assert not state.app_db.list_jobs()
            async with state.workspaces.use(sid, False, False, prompts=False):
                (await other.delete('sessions/' + sid)).raise_for_status()
                assert await availability(c, url) == BUSY
            assert await availability(c, url) == AVAILABLE
        assert state.workspaces.uploads == 0 and not state.workspaces.maintenance


async def test_maintenance_rejects_names_stale_generation_and_reused_directory(tmp_path):
    async with running(tmp_path) as (c, state):
        pm = state.project_manager
        identity, generation = pm.catalog.check('sample')
        url = endpoint(identity, generation)
        for path in (endpoint('sample', generation), endpoint(uuid.uuid4().hex, generation),
                     endpoint(identity, generation + 1)):
            conflict(await c.get(path), 'SCOPE_CHANGED')
        for query in ('', '?generation=0', '?generation=wrong'):
            assert (await c.get(f'projects/{identity}/maintenance' + query)).status_code == 422
        with closing(pm.open_project('sample')) as db:
            db.set_meta('workspace_generation', str(generation + 1))
            conflict(await c.get(url), 'SCOPE_CHANGED')
            db.set_meta('workspace_generation', str(generation))
        response = await c.delete(f'projects/{identity}?generation={generation}')
        await wait_job(c, response.raise_for_status().json()['job_id'], 'succeeded')
        pm.create_project('sample', '').close()
        conflict(await c.get(url), 'SCOPE_CHANGED')
        assert await availability(c, endpoint(*pm.catalog.check('sample'))) == AVAILABLE


async def test_preflight_sees_handoffs_expired_tabs_maintenance_and_claims(tmp_path):
    async with running(tmp_path) as (c, state):
        ws = state.workspaces
        url = endpoint(*state.project_manager.catalog.check('sample'))
        sid = (await c.post('sessions', json={'name': 'sample'})).json()['sid']
        (await c.post('sessions/' + sid + '/transfer')).raise_for_status()
        assert await availability(c, url) == OPEN
        tab = ws.sessions[sid]
        tab.expires = 0
        tab.writes = 1
        assert await availability(c, url) == BUSY
        tab.writes = 0
        assert await availability(c, url) == AVAILABLE
        assert ws.sessions[sid] is tab and tab.expires == 0
        async with ws.maintain('sample', 'POST'):
            assert await availability(c, url) == BUSY
        async with state._relocation_lock:
            assert await availability(c, url) == BUSY
        with state.jobs.claim_one('sample', 'ui', 1):
            assert await availability(c, url) == BUSY
        with state.jobs.reserve('project.export-zip', 'synthetic', 'sample'):
            assert await availability(c, url) == BUSY
        with state.jobs.reserve('project.update', 'synthetic', 'independent'):
            assert await availability(c, url) == AVAILABLE
        assert await availability(c, url) == AVAILABLE


async def test_preflight_includes_active_upload_and_persisted_background_job(tmp_path):
    async with running(tmp_path) as (c, state):
        identity, generation = state.project_manager.catalog.check('sample')
        url = endpoint(identity, generation)
        await c.get('operations')
        operation = uuid.uuid4().hex
        data = dict(operation_id=operation, document_id=uuid.uuid4().hex,
                    path=f'/api/projects/{identity}/update-zip?generation={generation}',
                    fields={}, files=[dict(field='file', name='fixture.zip', size=3)])
        (await c.post('operations', json=data)).raise_for_status()
        assert await availability(c, url) == BUSY
        assert (await c.get('operations/' + operation)).json()['status'] == 'ready'
        (await c.post('operations/' + operation + '/cancel')).raise_for_status()
        assert await availability(c, url) == AVAILABLE
        job = state.app_db.create_job('ui.hints-rebuild', 'fixture', {}, project='sample',
                                      project_id=identity, generation=generation)
        try:
            assert await availability(c, url) == BUSY
        finally:
            state.app_db.update_job(job, status='succeeded')
        assert await availability(c, url) == AVAILABLE


async def test_preflight_never_rebinds_missing_ambiguous_or_publishing_project(tmp_path):
    async with running(tmp_path) as (c, state):
        pm = state.project_manager
        identity, generation = pm.catalog.check('sample')
        url = endpoint(identity, generation)
        live = pm.project_dir('sample')
        outside = tmp_path / 'moved'
        live.rename(outside)
        conflict(await c.get(url), 'SCOPE_CHANGED')
        assert not live.exists()
        outside.rename(live)
        with state.app_db._lock, state.app_db._conn as conn:
            conn.execute("UPDATE projects SET status='publishing' WHERE project_id=?", (identity,))
        assert await availability(c, url) == BUSY
        with state.app_db._lock, state.app_db._conn as conn:
            conn.execute("UPDATE projects SET status='active' WHERE project_id=?", (identity,))
        assert await availability(c, url) == AVAILABLE
        # The same value cannot mean one project by ID and another by directory.
        pm.create_project(identity, '').close()
        conflict(await c.get(url), 'SCOPE_CHANGED')
        assert state.workspaces.uploads == 0 and not state.workspaces.runtimes
        assert pm.catalog.check('sample') == (identity, generation)
