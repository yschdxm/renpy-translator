"""HTTP scope contracts on the real ASGI stack with synthetic SQLite projects."""
import httpx

from scripts.smoke import seed
from server.app import create_app


async def test_scope_routes(tmp_path):
    seed(tmp_path)
    app = create_app(tmp_path)
    async with app.router.lifespan_context(app):
        root = app.state.app_state
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url='http://127.0.0.1/api/') as c:
            assert (await c.get('current/texts/ui')).status_code == 404
            assert (await c.post('session/open', json={'name': 'sample'})).status_code == 404
            assert (await c.patch('current/texts/ui/1', json={'translated_text': 'bad'})).status_code == 404
            assert not root.workspaces.runtimes
            boot = (await c.get('bootstrap')).raise_for_status().json()
            assert not boot['current_project'] and boot['stats'] == {}
            tab = (await c.post('sessions', json={'name': 'sample'})).raise_for_status().json()
            path = 'sessions/' + tab['sid']
            info = (await c.get(path)).raise_for_status().json()
            assert info['current_project'] == 'sample' and info['stats']['ui'] == {'total': 65, 'translated': 0, 'untranslated': 65}
            assert info['runtime_id'] == tab['runtime_id']
            page = (await c.get(path + '/texts/ui')).raise_for_status().json()
            assert page['total'] == 65 and page['rows'][0]['translated_text'] != 'bad'
            assert (await c.get(path + '/current/texts/ui')).status_code == 404
            assert (await c.get(path + '/configs')).status_code == 404
            assert (await c.get('bootstrap')).json() == boot
            (await c.delete(path)).raise_for_status()
            assert (await c.get(path)).status_code == 409
            assert not root.workspaces.runtimes
    paths = app.openapi()['paths']
    assert 'post' in paths['/api/jobs/{job_id}/resume']
    assert 'get' in paths['/api/sessions/{sid}/style-guide']
    assert not any(p.startswith('/api/current/') or p == '/api/session' for p in paths)
    op = paths['/api/sessions/{sid}/texts/{content_type}']['get']
    assert any(p['name'] == 'sid' and p['in'] == 'path' for p in op['parameters'])


async def test_scoped_draft_dispatch(tmp_path):
    seed(tmp_path)
    app = create_app(tmp_path)
    seen = []

    async def record(scope, receive, send):
        seen.append((scope['path'], scope['rt_state'].current_project))
        await send({'type': 'http.response.start', 'status': 204, 'headers': []})
        await send({'type': 'http.response.body', 'body': b''})

    from server.workspaces import WorkspaceMiddleware
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url='http://127.0.0.1/api/') as c:
            tab = (await c.post('sessions', json={'name': 'sample'})).raise_for_status().json()
            target = 'sessions/' + tab['sid']
            async def dispatch(scope, receive, send):
                await WorkspaceMiddleware(record)(dict(scope, app=app), receive, send)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=dispatch),
                                         base_url=c.base_url, cookies=c.cookies) as probe:
                for prefix, expected in [('home', ''), (target, 'sample')]:
                    for suffix in ('/drafts', '/drafts/row1'):
                        assert (await probe.put(prefix + suffix)).status_code == 204
                        assert seen.pop() == ('/api' + suffix, expected)
                    assert (await probe.get(prefix + '/drafts/x/y')).status_code == 404
                    assert (await probe.get(prefix + '/drafts', headers={'Origin':'https://invalid.test'})).status_code == 403
                probe.cookies.clear()
                assert (await probe.get(target + '/drafts')).status_code == 409
                assert (await probe.put('drafts/row1')).status_code == 404
                assert not seen
