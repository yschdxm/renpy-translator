"""真实双项目生命周期，独立客户端、移交和过期写入。"""
import asyncio
import httpx
import threading
from http.server import ThreadingHTTPServer
from scripts.smoke import Model

from live_app import conflict, running, running_project, text_edit, wait_job


def second(state):
    db = state.project_manager.create_project('second', '')
    db.insert_ui_texts([dict(file_path='game/ui.rpy', label='', line_number=1, original_text='Two')])
    db.update_ui_text(1, 'saved')
    db.close()


async def test_removed_routes_and_stale_save_cannot_touch_either_project(tmp_path):
    async with running_project(tmp_path) as (client, state):
        second(state)
        path = client.project
        assert (await client.get(path + '/texts/ui')).raise_for_status().json()['total'] == 65
        edit = await text_edit(client, 'ui', 1, 'stale')
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=client._transport.app),
                                     base_url=client.base_url) as other:
            assert (await other.post('session/open', json={'name': 'second'})).status_code == 404
            assert len(state.workspaces.sessions) == 1
            tab = (await other.post('sessions', json={'name': 'second'})).raise_for_status().json()
            other_path = 'sessions/' + tab['sid']
            for url in ('session', 'current/texts/ui', path + '/session', path + '/current/texts/ui'):
                assert (await client.get(url)).status_code == 404
            assert (await client.post('session/close')).status_code == 404
            assert (await client.patch('current/texts/ui/1', json=edit)).status_code == 404
            conflict(await other.patch(path + '/texts/ui/1', json=edit), 'STALE_SESSION')
            assert (await text_edit(client, 'ui', 1, 'stale')) == edit
            (await client.delete(path)).raise_for_status()
            conflict(await client.patch(path + '/texts/ui/1', json=edit), 'STALE_SESSION')
            assert set(state.workspaces.sessions) == {tab['sid']}
            page = (await other.get(other_path + '/texts/ui')).raise_for_status().json()
            assert page['rows'][0]['translated_text'] == 'saved'
            reopened = (await client.post('sessions', json={'name': 'sample'})).raise_for_status().json()
            client.project = 'sessions/' + reopened['sid']
            assert (await text_edit(client, 'ui', 1, 'stale')) == edit


async def test_separate_sessions_and_transfer(tmp_path):
    async with running(tmp_path) as (c, state):
        second(state)
        async def open_tab(name):
            data = (await c.post('sessions', json={'name': name})).raise_for_status().json()
            return 'sessions/' + data['sid']
        a, b = await asyncio.gather(open_tab('sample'), open_tab('second'))
        assert a != b
        for path, count in [(a, 65), (b, 1), (a, 65)]:
            assert (await c.get(path+'/texts/ui')).raise_for_status().json()['total'] == count
        target = (await c.get(b)).raise_for_status().json()
        conflict(await c.delete('projects/' + target['project_id'],
                                params={'generation': target['generation']}), 'PROJECT_BUSY')
        gate = asyncio.Event()
        rt = state.workspaces.sessions[b.split('/')[1]].runtime
        job = state.jobs.create('ui.hints-rebuild', 'fixture', {'_project': 'second'}, lambda j: gate.wait())
        try:
            (await c.delete(b)).raise_for_status()
            assert rt.db is not None
            conflict(await c.get(b), 'STALE_SESSION')
            ticket = (await c.post(a+'/transfer')).raise_for_status().json()
            conflict(await c.put(a+'/style-guide', json={'style_guide': 'old', 'expected_revision': 0}),
                     'MOVING')
            new = (await c.post('transfers/claim', json=ticket)).raise_for_status().json()
            assert (await c.post('transfers/claim', json=ticket)).status_code == 409
            conflict(await c.get(a), 'STALE_SESSION')
            assert (await c.get('sessions/'+new['sid'])).raise_for_status().json()['current_project'] == 'sample'
        finally:
            gate.set()
        await wait_job(c, job.id, 'succeeded')
        await state.workspaces.collect()
        assert rt.db is None


async def test_transfer_preview_cannot_steal_or_lose_original(tmp_path):
    async with running(tmp_path) as (c, state):
        sid = (await c.post('sessions', json={'name': 'sample'})).raise_for_status().json()['sid']
        path = 'sessions/' + sid
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=c._transport.app),
                                     base_url=c.base_url) as other:
            conflict(await other.get(path), 'STALE_SESSION')
            ticket = (await c.post(path + '/transfer', json={'view': 'snapshot'})).json()
            preview = (await other.post('transfers/preview', json=ticket)).raise_for_status().json()
            assert preview['view'] == 'snapshot' and 'sid' not in preview
            (await c.post(path + '/abort')).raise_for_status()
            assert (await other.post('transfers/claim', json=ticket)).status_code == 409
            assert (await c.get(path)).raise_for_status().json()['current_project'] == 'sample'
            assert (await c.post(path + '/renew', headers={'Origin':'https://invalid.example'})).status_code == 403


async def test_two_batches_share_permits_and_disconnect_retries_are_metered(tmp_path):
    """A 的断流重试与 B 竞争一个许可。关闭 A 的标签不能撤销、串库或扩大请求。"""
    started, release = threading.Event(), threading.Event()

    class Interrupted(Model):
        def reply(self, req):
            if len(self.server.calls) == 1:
                started.set()
                if not release.wait(45):
                    return
                self.send_response(200)
                self.send_header('Content-Type', 'text/event-stream')
                self.end_headers()
                self.wfile.write(b'data: {"id":"m","choices":[{"index":0,"delta":{"content":"x"}}]}\n\n')
                return
            super().reply(req)

    async with running(tmp_path) as (c, state):
        second(state)
        db = state.project_manager.open_project('second')
        db.update_ui_text(1, '')
        db.set_meta('tl_target_language', 'chinese')
        db.close()
        with ThreadingHTTPServer(('127.0.0.1', 0), Interrupted) as model:
            model.calls = []
            threading.Thread(target=model.serve_forever, daemon=True).start()
            try:
                (await c.post('configs', json=dict(name='loopback', provider='custom', model='mock',
                    api_key='fixture', api_base=f'http://127.0.0.1:{model.server_port}/v1',
                    max_context=32768, max_tokens=4096))).raise_for_status()
                (await c.post('configs/loopback/activate')).raise_for_status()
                (await c.put('quota/policies', json=dict(version=0, concurrency=1, rpm=0, tpm=0,
                            groups={}, limits=[], budgets=[]))).raise_for_status()
                a, b = [(await c.post('sessions', json={'name': name})).raise_for_status().json()
                        for name in ('sample', 'second')]
                async def start(tab):
                    r = await c.post('sessions/' + tab['sid'] + '/texts/ui/translate-selected',
                                     json={'project':tab['name'], 'ids':[1]})
                    return r.raise_for_status().json()['job_id']
                first = await start(a)
                # 并行运行时首次构造模型可能较慢，任务提前结束要直接报错。
                async with asyncio.timeout(40):
                    while not started.is_set():
                        row = (await c.get('jobs/' + first)).raise_for_status().json()
                        assert row['status'] == 'running', row.get('error')
                        await asyncio.sleep(.02)
                other = await start(b)
                async with asyncio.timeout(40):
                    while not (await c.get('quota/policies')).json()['waiting']:
                        row = (await c.get('jobs/' + other)).raise_for_status().json()
                        assert row['status'] == 'running', row.get('error')
                        await asyncio.sleep(.02)
                assert len(model.calls) == 1
                (await c.delete('sessions/' + a['sid'])).raise_for_status()
                release.set()
                for jid, tab in [(first, a), (other, b)]:
                    job = await wait_job(c, jid, 'succeeded', 'failed')
                    assert job['status'] == 'succeeded', job.get('error')
                    assert job['project_id'] == tab['project_id']
                    rows = (await c.get('quota/ledger?project_id='+tab['project_id'])).json()['items']
                    assert len(rows) == (2 if jid == first else 1)
                    assert {r['job_id'] for r in rows} == {jid}
                    assert len({r['send_id'] for r in rows}) == len(rows)
                    db = state.project_manager.open_project(tab['name'])
                    assert db.get_ui_text(1)['translated_text'] == '港口一'
                    db.close()
                assert len(model.calls) == 3
                assert model.calls[0]['messages'] == model.calls[2]['messages']
                assert model.calls[0]['messages'] != model.calls[1]['messages']
            finally:
                release.set()
                model.shutdown()


async def test_home_explicit_resume_uses_frozen_project(tmp_path):
    async with running(tmp_path) as (c, state):
        second(state)
        with ThreadingHTTPServer(('127.0.0.1', 0), Model) as model:
            model.calls = []
            threading.Thread(target=model.serve_forever, daemon=True).start()
            try:
                (await c.post('configs', json=dict(name='offline', provider='custom', model='mock',
                    api_key='fixture', api_base=f'http://127.0.0.1:{model.server_port}/v1',
                    max_context=32768, max_tokens=4096))).raise_for_status()
                (await c.post('configs/offline/activate')).raise_for_status()
                tab = (await c.post('sessions', json={'name': 'sample'})).raise_for_status().json()
                path = 'sessions/' + tab['sid']
                res = await c.post(path + '/texts/ui/translate-page', json={'size':1})
                first = res.raise_for_status().json()['job_id']
                await wait_job(c, first, 'failed')
                for prefix in ('current', path):
                    assert (await c.post(prefix + '/texts/ui/failed-batches/retry')).status_code == 404
                (await c.delete(path)).raise_for_status()
                other = (await c.post('sessions', json={'name': 'second'})).raise_for_status().json()
                other_path = 'sessions/' + other['sid']
                resume = 'jobs/' + first + '/resume'
                assert (await c.post('home/' + resume)).status_code == 404
                assert (await c.post(other_path + '/' + resume)).status_code == 404
                assert len(model.calls) == 1
                assert [j['id'] for j in (await c.get('jobs')).raise_for_status().json()] == [first]
                again = (await c.post(resume)).raise_for_status().json()['job_id']
                row = await wait_job(c, again, 'succeeded')
                assert (row['project_id'], row['generation']) == (tab['project_id'], tab['generation'])
                assert (await c.post(resume)).raise_for_status().json()['job_id'] is None
                assert set(state.workspaces.sessions) == {other['sid']}
                assert (await c.get(other_path)).raise_for_status().json()['current_project'] == 'second'
                page = (await c.get(other_path + '/texts/ui')).raise_for_status().json()
                assert page['rows'][0]['translated_text'] == 'saved'
                assert len(model.calls) == 2
                assert model.calls[0]['messages'] == model.calls[1]['messages']
            finally:
                model.shutdown()


async def test_tab_prompts_are_private_and_cannot_change_the_global_scope(tmp_path):
    async with running(tmp_path) as (c, state):
        second(state)
        async def connect(name):
            tab = (await c.post('sessions', json={'name': name})).raise_for_status().json()
            return 'sessions/' + tab['sid']
        first, other = await connect('sample'), await connect('second')
        for path in ('home/session', 'home/projects', 'home/prompts'):
            assert (await c.get(path)).status_code == 404
        assert (await c.get('bootstrap')).raise_for_status().json()['current_project'] == ''
        projects = (await c.get('projects')).raise_for_status().json()
        assert len(projects) == 2 and not any(row['is_current'] for row in projects)
        async def layer(path):
            data = (await c.get(path)).raise_for_status().json()
            return next(r for r in data['prompts'] if r['id'] == 'name.user')
        template = 'fixture [[name]]'
        body = dict(scope='project', project='sample', text=template)
        (await c.put(first + '/prompts/name.user',json=body)).raise_for_status()
        assert (await layer(first + '/prompts'))['project_override'] == template
        for path, code in [('prompts', 'BAD_SCOPE'), (other + '/prompts', 'PROJECT_CHANGED')]:
            assert (await layer(path))['project_override'] is None
            conflict(await c.put(path + '/name.user', json=body), code)
        conflict(await c.put(first+'/prompts/name.user', json=dict(body,scope='global')), 'BAD_SCOPE')
        # 装有前端静态资源时，未注册的 POST 可能匹配只读的 SPA 兜底路由。
        removed = await c.post(first + '/session/open', json={'name': 'second'})
        if removed.status_code == 405:
            assert removed.headers['allow'] == 'GET'
        else:
            assert removed.status_code == 404
        assert (await c.get(first)).raise_for_status().json()['current_project'] == 'sample'
        tab = state.workspaces.sessions[first.split('/')[1]]
        assert tab.runtime.db.get_meta('prompt_overrides')
        assert (await c.post('sessions', json={'name':'sample', 'generation':2})).status_code == 409
        tab.expires = 0
        await state.workspaces.collect()
        assert tab.runtime.db is None
        conflict(await c.get(first), 'STALE_SESSION')
        assert (await c.get(other)).raise_for_status().json()['current_project'] == 'second'


async def test_lease_write_barrier_and_invalid_identifiers(tmp_path):
    async with running(tmp_path) as (client, state):
        for name in ('..','.', 'bad/name'):
            assert (await client.post('sessions', json={'name':name})).status_code == 400
        missing = await client.post('sessions',json={'name':'unknown'})
        assert missing.status_code == 404
        assert not state.workspaces.runtimes
        assert (await client.post('sessions', json={'name':'sample','project_id':'unknown'})).status_code == 409
        assert not state.workspaces.runtimes
        tab = (await client.post('sessions', json={'name':'sample'})).json()
        path = 'sessions/' + tab['sid']
        ws = state.workspaces
        async with ws.use(tab['sid'], False, True):
            assert (await client.post(path+'/transfer')).status_code == 409
            assert (await client.delete(path)).status_code == 409
        assert (await client.post(path+'/renew')).json() == tab
        transfer = (await client.post(path+'/transfer')).raise_for_status().json()
        assert (await client.delete(path)).status_code == 409
        ws.sessions[tab['sid']].pending_until = 0
        assert (await client.post('transfers/claim', json=transfer)).status_code == 409
        assert (await client.get(path)).raise_for_status().json()['current_project'] == 'sample'
        assert (await client.get('home/current/texts/ui')).status_code == 404
        assert (await client.post('home/jobs/unknown/resume')).status_code == 404
        assert (await client.get(path+'/configs')).status_code == 404
        second(state)
        db = state.project_manager.open_project('second')
        db.set_meta('translation_project_id',tab['project_id'])
        db.close()
        clash = await client.post('sessions', json={'name':'second'})
        assert clash.status_code == 409 and clash.json()['error']['code'] == 'DUPLICATE_PROJECT'
        assert (await client.delete(path)).raise_for_status().json() == {'closed':True}
        assert not ws.runtimes


async def test_two_views_share_only_their_runtime_and_refresh_model_on_idle(tmp_path):
    async with running(tmp_path) as (client, state):
        async def open_view():
            tab = (await client.post('sessions', json={'name':'sample'})).raise_for_status().json()
            return 'sessions/' + tab['sid']
        a,b = await asyncio.gather(open_view(),open_view())
        assert a != b and len(state.workspaces.runtimes) == 1
        runtime, = state.workspaces.runtimes.values()
        assert runtime.db is not None and runtime.translator is None
        assert not hasattr(state, 'db')
        (await client.post('configs',json=dict(name='mock', model='mock', provider='custom',
            api_base='http://127.0.0.1:1/v1', api_key='fixture',max_context=32768,max_tokens=4096))).raise_for_status()
        (await client.post('configs/mock/activate')).raise_for_status()
        info = (await client.get(a)).raise_for_status().json()
        assert info['has_translator'] and info['runtime_id'] == runtime.runtime_id
        assert not hasattr(state, 'translator')
        assert not (await client.get('bootstrap')).raise_for_status().json()['has_translator']
        assert runtime.translator.config.quota is state.quota
        (await client.delete(a)).raise_for_status()
        assert runtime.db is not None
        info = (await client.get(b)).raise_for_status().json()
        assert info['current_project'] == 'sample' and info['runtime_id'] == runtime.runtime_id
        (await client.delete(b)).raise_for_status()
        assert runtime.db is None
