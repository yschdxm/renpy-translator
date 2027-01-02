"""Private recovery is separate from published translations and is revision checked."""
import asyncio
import sqlite3
from contextlib import closing

from live_app import running


async def project(client):
    tab = (await client.post('sessions', json={'name': 'sample'})).raise_for_status().json()
    return 'sessions/' + tab['sid'] + '/drafts/'


owner = {'profile': 'a' * 64}


def write(resource='texts.ui', revision=0, value=None, language='chinese'):
    return dict(owner, language=language, resource=resource, revision=revision,
                value=value, dirty=value is not None)


async def test_private_drafts_stale_save_and_reload(tmp_path):
    async with running(tmp_path) as (c, state):
        a, b = await project(c), await project(c)
        async def read(path=a, profile=owner):
            result = await c.post(path + 'read', json=profile)
            assert result.headers['cache-control'] == 'no-store'
            return result.raise_for_status().json()
        assert (await read())['records'] == {}
        value = {'edit': {'row': {'row_revision': 1}, 'text': 'draft 1', 'cursor': 1}}
        saved = write(value=value)
        assert (await c.post(a+'save', json=saved)).raise_for_status().json()['revision'] == 1
        assert (await c.post(a+'save', json=saved)).json()['revision'] == 1
        assert (await read(profile={'profile': 'b' * 64}))['records'] == {}
        assert (await read(b))['records']['texts.ui']['value'] == value
        results = await asyncio.gather(*(c.post(path+'save', json=write(revision=1,
            value={'edit': {'text': text}})) for path, text in [(a, 'newer'), (b, 'latest')]))
        assert sorted(r.status_code for r in results) == [200, 409]
        assert (await c.post(a+'save', json=write(revision=1))).status_code == 409
        assert (await c.post(b+'save', json=write(revision=2))).raise_for_status().json()['revision'] == 3
        assert (await c.post(a+'save', json=saved)).status_code == 409
        assert (await read())['records']['texts.ui'] == {'revision': 3, 'value': None, 'dirty': False}
        rt = state.workspaces.sessions[a.split('/')[1]].runtime
        assert not (await rt.db_call(rt.db.get_ui_text, 1))['translated_text'] == 'draft 1'
        await rt.db_call(rt.db.set_meta, 'tl_target_language', 'japanese')
        assert (await c.post(a+'save', json=saved)).status_code == 409
        assert (await read()) == {'language': 'japanese', 'records': {}}
        assert (await c.post(a+'save', json=write(language='japanese', value=value))).status_code == 200
        await c.delete(a[:-8])
        await c.delete(b[:-8])
        path = await project(c)
        assert (await read(path))['records']['texts.ui']['value'] == value
    with closing(sqlite3.connect(tmp_path / 'data' / 'drafts.db')) as db:
        assert db.execute("SELECT COUNT(*) FROM snapshots WHERE payload IS NOT NULL").fetchone()[0] == 1


async def test_draft_boundary_and_home(tmp_path):
    async with running(tmp_path) as (c, state):
        path = await project(c)
        home = 'home/drafts/'
        value = {'entries': [['id', {'text': 'draft', 'baseline': 'old'}]]}
        payload = write('prompts', value=value, language='')
        assert (await c.post(home+'save', json=payload)).status_code == 200
        assert (await c.post(home+'read', json=owner)).json()['records']['prompts']['value'] == value
        assert (await c.post(path+'read', json=owner)).json()['records'] == {}
        assert (await c.post(home+'save', json=write(language=''))).status_code == 400
        assert (await c.post(path+'save', json=write('layout'))).status_code == 400
        assert (await c.post(home+'save', json=write('layout', value=[], language='') | {'dirty': False})).status_code == 200
        for data in [write('model'), write(value={'x': [{'api_key': 'forbidden'}]}),
                     write(value={'x': 'x' * (2**21+1)}), write() | {'profile': 'short'}]:
            result = await c.post(path+'save', json=data)
            assert result.status_code == 400
            assert 'forbidden' not in result.text
        assert (await c.post(path+'read', json=owner, headers={'origin': 'https://invalid.example'})).status_code == 403
        assert (await c.post('drafts/read', json=owner)).status_code in (403, 404, 409)
        async with state._relocation_lock:
            assert (await c.post(home+'read', json=owner)).status_code == 409


async def test_style_guide_is_versioned_across_tabs(tmp_path):
    async with running(tmp_path) as (c, state):
        a, b = [(await project(c)).removesuffix('drafts/')+'style-guide' for _ in range(2)]
        before = (await c.get(a)).raise_for_status().json()
        assert (await c.put(b, json={'style_guide': 'one'})).status_code == 428
        for text in ('one', before['style_guide']):
            version = (await c.get(b)).json()['revision']
            assert (await c.put(b, json={'style_guide': text, 'expected_revision': version})).status_code == 200
        assert (await c.put(a, json={'style_guide': 'stale', 'expected_revision': before['revision']})).status_code == 409
        after = (await c.get(a)).raise_for_status().json()
        assert after['style_guide'] == before['style_guide'] and after['revision'] == before['revision'] + 2


async def test_delete_requires_explicit_retention_of_existing_drafts(tmp_path):
    from live_app import wait_job
    async with running(tmp_path) as (c, state):
        path = await project(c)
        sid = path.split('/')[1]
        project_id = state.workspaces.sessions[sid].runtime.workspace_id
        data = write(value={'edit': {'text': 'unsaved'}})
        (await c.post(path+'save', json=data)).raise_for_status()
        (await c.delete('sessions/' + sid)).raise_for_status()
        result = await c.delete('projects/sample')
        assert result.status_code == 409
        assert result.json()['error']['code'] == 'DRAFTS_PRESENT'
        guard = result.json()['error']['detail']
        assert 'unsaved' not in result.text
        assert state.project_manager.project_exists('sample')
        params = dict(project_id=project_id, generation=1, retain_drafts=guard)
        job = (await c.delete('projects/sample', params=params)).raise_for_status().json()
        await wait_job(c, job['job_id'], 'succeeded')
        records = (await c.post('home/drafts/archive', json=owner)).raise_for_status().json()['records']
        assert len(records) == 1
        assert records[0]['value'] == data['value']
        assert records[0]['project_id'] == project_id
        assert (await c.post('home/drafts/archive', json={'profile':'b'*64})).json()['records'] == []
        assert (await c.post(path+'read', json=owner)).status_code == 409
