"""Project startup reads are scoped to one runtime and one session snapshot."""
from unittest.mock import patch

from live_app import running
from server.workspaces import ProjectState


async def test_open_resolves_selected_model_once(tmp_path):
    async with running(tmp_path) as (client, state):
        original = ProjectState._current_model_config
        with patch.object(ProjectState, '_current_model_config', autospec=True, side_effect=original) as resolve:
            result = (await client.post('sessions', json={'name': 'sample'})).raise_for_status().json()
            assert result['name'] == 'sample'
            assert resolve.call_count == 1
        second = (await client.post('sessions', json={'name': 'sample'})).raise_for_status().json()
        assert result['runtime_id'] == second['runtime_id']
        assert result['sid'] != second['sid']


async def test_session_summary_reads_project_fields_in_one_db_call(tmp_path):
    async with running(tmp_path) as (client, state):
        opened = (await client.post('sessions', json={'name': 'sample'})).raise_for_status().json()
        runtime = state.workspaces.sessions[opened['sid']].runtime
        with (patch.object(runtime, 'db_call', wraps=runtime.db_call) as calls,
              patch('prompt_store.request_snapshot') as prompts):
            data = (await client.get('sessions/' + opened['sid'])).raise_for_status().json()
        assert data['project_version'] == opened['project_version']
        assert data['stats']['ui']['total'] == 65
        assert data['current_project'] == 'sample'
        # Opening the repair UI must not depend on prompt or language validation.
        prompts.assert_not_called()
        assert calls.await_count == 1
