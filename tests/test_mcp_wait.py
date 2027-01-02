"""真实 MCP 传输连接，模拟租约时钟，不启动模型。"""
import json
from types import SimpleNamespace

import pytest
from starlette.testclient import TestClient

from server.api.projects import _confirm_translation
from server.app import create_app
from test_mcp_endpoint import HEADERS, _rpc, _session


def call(client, owner, tool, *, error=False, **args):
    result = _rpc(client, owner, 'tools/call', dict(name=tool, arguments=args))[2]['result']
    assert result['isError'] is error, result
    if not error:
        return json.loads(result['content'][0]['text'])


def test_wait_renews_only_matching_live_connection(tmp_path, monkeypatch):
    now = 10.
    monkeypatch.setattr('server.workspaces.time', SimpleNamespace(monotonic=lambda: now))
    app = create_app(tmp_path)
    with TestClient(app, base_url='http://127.0.0.1:7861') as client:
        state = app.state.app_state
        for name in ('demo', 'other'):
            state.project_manager.create_project(name, '').close()
        pid, gen = state.project_manager.catalog.check('demo')
        other = state.project_manager.catalog.check('other')[0]
        owner, stranger = _session(client), _session(client)
        sid, foreign, unrelated = [
            call(client, who, 'open_project', project_id=target)['sid']
            for who, target in [(owner, pid), (stranger, pid), (owner, other)]]
        ws = state.workspaces
        job = state.app_db.create_job('example', '后台任务', {}, project='demo',
                                      project_id=pid, generation=gen)
        old = state.app_db.create_job('example', '旧代次', {}, project='demo',
                                      project_id=pid, generation=gen+1)
        now += 240
        call(client, owner, 'wait_job', job_id=old, timeout_seconds=0)
        assert ws.sessions[sid].expires == 310
        for _ in range(3):
            assert call(client, owner, 'wait_job', job_id=job, timeout_seconds=0)['timed_out']
            assert ws.sessions[foreign].expires == ws.sessions[unrelated].expires == 310
            now += 240
        assert call(client, owner, 'get_session', sid=sid)['current_project'] == 'demo'
        call(client, stranger, 'wait_job', job_id=job, timeout_seconds=0)
        assert ws.sessions[foreign].expires == 310
        client.delete('/mcp/', headers={**HEADERS, 'mcp-session-id': owner}).raise_for_status()
        assert sid not in ws.sessions
        assert state.app_db.get_job(job)['status'] == 'running'


@pytest.mark.parametrize('mode', ['full', 'curated'])
def test_advertised_wait_answer_works_in_current_mode(tmp_path, mode):
    app = create_app(tmp_path)
    with TestClient(app, base_url='http://127.0.0.1:7861') as client:
        state = app.state.app_state
        owner = _session(client)
        client.put('/api/settings/mcp', json={'tool_mode': mode}).raise_for_status()
        tools = {t['name']: t for t in _rpc(client, owner, 'tools/list')[2]['result']['tools']}
        answer = 'api_post_jobs_job_id_answer' if mode == 'full' else 'answer_job'
        assert answer in tools
        job = client.portal.call(state.jobs.create, 'example', '等待输入', {},
                                 lambda j: j.ask('confirm', {'title': '确认'}))
        try:
            result = call(client, owner, 'wait_job', job_id=job.id, timeout_seconds=3)
            assert result['status'] == 'waiting_input'
            assert answer in result['hint'] and answer in tools['wait_job']['description']
            assert 'keep|delete|cancel' in result['hint'] and 'selected' not in result['hint']
            body = dict(question_id=result['question']['question_id'], answer={'action': 'keep'})
            if mode == 'full':
                assert 'operation_id' in result['hint']
                call(client, owner, 'answer_job', error=True, job_id=job.id, **body)
                call(client, owner, answer, error=True, job_id=job.id, body=body)
                args = dict(body=body, operation_id='a' * 32)
            else:
                args = body
            assert call(client, owner, answer, job_id=job.id, **args)['ok']
            assert call(client, owner, 'wait_job', job_id=job.id, timeout_seconds=3)['status'] == 'succeeded'
            for name in ('wait_job', answer):
                description = tools[name]['description']
                for field in ('candidates', 'selected', 'can_delete', 'has_target', 'skip'):
                    assert field in description, (name, field, description)
        finally:
            if not job.done:
                client.portal.call(job.cancel)


@pytest.mark.parametrize('mode', ['curated', 'full'])
def test_wait_guides_candidate_selection_for_current_question(tmp_path, mode):
    app = create_app(tmp_path)
    with TestClient(app, base_url='http://127.0.0.1:7861') as client:
        state = app.state.app_state
        owner = _session(client)
        client.put('/api/settings/mcp', json={'tool_mode': mode}).raise_for_status()
        for n, (kinds, action, ids) in enumerate([
            (['exact', 'alias'], 'delete', ['0', '1']),
            (['alias', 'unknown'], 'keep', ['1']),
            (['unknown'], 'skip', []),
            ([], 'skip', []),
        ]):
            candidates = [dict(id=str(i), kind=kind, preview=['预览样本']) for i, kind in enumerate(kinds)]

            async def ask(job):
                answer = await _confirm_translation(
                    job, updating=False, candidates=candidates, can_delete=bool(kinds) and 'unknown' not in kinds,
                    other_layers=['custom'] if 'unknown' in kinds else [], has_target='alias' in kinds)
                return {'choice': answer}

            job = client.portal.call(state.jobs.create, 'example', '选择译本', {}, ask)
            try:
                waiting = call(client, owner, 'wait_job', job_id=job.id, timeout_seconds=3)
                assert waiting['status'] == 'waiting_input'
                question, hint = waiting['question'], waiting['hint']
                assert '预览样本' not in hint and 'cancel' in hint
                if kinds:
                    assert 'selected' in hint and 'candidates' in hint and 'keep' in hint
                else:
                    assert 'keep' not in hint and 'selected' not in hint
                assert ('delete' in hint) == (action == 'delete')
                assert ('skip' in hint) == (action == 'skip')
                if action == 'delete':
                    assert '全部' in hint and 'has_target' not in question['payload']
                answer = {'action': action}
                if ids:
                    answer['selected'] = ids
                body = dict(question_id=question['question_id'], answer=answer)
                if mode == 'full':
                    result = call(client, owner, 'api_post_jobs_job_id_answer', job_id=job.id,
                                  operation_id=f'{n+1:032x}', body=body)
                else:
                    result = call(client, owner, 'answer_job', job_id=job.id, **body)
                assert result['ok']
                final = call(client, owner, 'wait_job', job_id=job.id, timeout_seconds=3)
                assert final['status'] == 'succeeded'
                assert final['result']['choice'] == ('skip' if action == 'skip' else answer)
            finally:
                if not job.done:
                    client.portal.call(job.cancel)
