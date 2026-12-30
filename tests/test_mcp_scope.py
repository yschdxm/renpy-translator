"""Tool mode and session handles are checked on calls as well as discovery."""
import json

from starlette.testclient import TestClient

from server.app import create_app
from server.mcp_service.generate import build_full_tools
from test_mcp_endpoint import _session, _rpc


def test_mcp_scope_and_direct_invocation(tmp_path):
    app = create_app(tmp_path)

    @app.get('/api/new-route')
    def extra():
        return {}

    _, table = build_full_tools(app)
    assert 'api_get_new_route' not in table
    assert not any(x['path'].startswith(('/api/drafts', '/api/settings/mcp')) for x in table.values())
    with TestClient(app, base_url='http://127.0.0.1:7861') as client:
        state = app.state.app_state
        db = state.project_manager.create_project('demo', '')
        project = db.get_meta('translation_project_id')
        db.close()
        a, b = _session(client), _session(client)

        def call(owner, tool, error=False, **kwargs):
            result = _rpc(client, owner, 'tools/call', dict(name=tool, arguments=kwargs))[2]['result']
            assert result['isError'] is error
            if not error:
                return json.loads(result['content'][0]['text'])

        call(a, 'api_get_projects', True)
        sid = call(a, 'open_project', project_id=project)['sid']
        call(a, 'list_texts', True, content_type='ui')
        call(b, 'list_texts', True, sid=sid, content_type='ui')
        assert call(a, 'list_texts', sid=sid, content_type='ui')['total'] == 0
        assert call(a, 'get_session')['current_project'] == ''
        client.put('/api/settings/mcp', json={'tool_mode': 'full'}).raise_for_status()
        call(a, 'list_texts', True, sid=sid, content_type='ui')
        call(a, 'api_get_settings_mcp', True)
        call(a, 'api_delete_projects_name', True, name='demo', confirm='false')
        assert call(a, 'api_get_sessions_sid', sid=sid)['current_project'] == 'demo'
        call(b, 'api_get_sessions_sid', True, sid=sid)
        assert call(a, 'close_project', sid=sid)['closed']
        call(a, 'api_get_sessions_sid', True, sid=sid)
        assert not state.workspaces.sessions
