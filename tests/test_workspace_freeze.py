"""会话、确认票据和模型快照的归属。模型传输仅使用本地桩。"""
import asyncio
from dataclasses import replace
import json

import pytest

from live_app import running_project
from llm_client import FatalAPIError, bind_request_context, get_request_context
from server.errors import ApiError
from server.target_prompts import checked
from test_names_batch import configure
from test_production_quota import client as mock_client, result


async def test_stale_config_cannot_adopt_new_credential_revision(tmp_path):
    async with running_project(tmp_path) as (client, state):
        await configure(client)
        cfg = state.require_model_ready()
        original = state._build_translation_config(cfg)
        replacement = replace(cfg, api_key='rotated-fixture')
        assert await state.config_call(lambda: state.config_manager.update_config(cfg.name, replacement))
        # 文件更新已提交，但另一个实例的撤销通知尚未到达。
        assert original.usage_snapshot(cfg.name, cfg.model) == {}
        state.quota.invalidate(cfg.name)
        with pytest.raises(ApiError) as error:
            state._build_translation_config(cfg)
        assert error.value.code == 'SCOPE_CHANGED'
        fresh = state._build_translation_config(replacement)
        assert fresh.quota_revision > original.quota_revision
        assert state.quota.ledger()['total'] == 0


async def test_missing_project_marker_is_never_allocated_by_model(tmp_path):
    async with running_project(tmp_path) as (client, state):
        await configure(client)
        cfg = state.require_model_ready()
        await state.db_call(state.db.set_meta, 'translation_project_id', '')
        with pytest.raises(ApiError):
            state._build_translation_config(cfg)
        assert not state.db.get_meta('translation_project_id')


async def test_old_model_cannot_send_as_new_generation(tmp_path, monkeypatch):
    async with running_project(tmp_path) as (client, state):
        await configure(client)
        old = state.translator._llm
        calls = []
        monkeypatch.setattr(old.client.chat.completions, 'create', lambda **kw: calls.append(kw) or result())
        identity = state.workspace_id
        new = state.generation + 1
        with state.app_db._conn as db:
            db.execute('UPDATE projects SET generation=? WHERE project_id=?', (new, identity))
        for context in ({}, {'project_id': identity, 'generation': new}):
            with bind_request_context(extra=context), pytest.raises(FatalAPIError):
                await state.run_sync(old.chat_completion, [])
        assert not calls and not state.quota.ledger()['total']


async def test_deleted_config_id_is_not_replaced_by_same_name(tmp_path):
    async with running_project(tmp_path) as (client, state):
        await configure(client)
        cfg = state.require_model_ready()
        await state.db_call(state.db.set_meta, 'model_config_id', cfg.config_id)
        old = state._build_translation_config(cfg)
        assert await state.config_call(lambda: state.config_manager.delete_config(cfg.name))
        replacement = replace(cfg)
        assert await state.config_call(lambda: state.config_manager.add_config(replacement))
        assert replacement.config_id != cfg.config_id
        assert state._current_model_config() is None
        assert old.usage_snapshot(cfg.name, cfg.model) == {}
        for candidate in (cfg, replacement):
            with pytest.raises(ApiError):
                state._build_translation_config(candidate)


@pytest.mark.parametrize('prompts', [False, True])
async def test_session_propagates_identity_without_job_or_claim(tmp_path, prompts):
    async with running_project(tmp_path) as (client, state):
        sid = client.project.split('/')[1]
        calls = []
        foreign = mock_client(state.quota, lambda **kw: calls.append(kw) or result(), 'foreign')
        async with state.workspaces.use(sid, False, False, prompts=prompts):
            ctx = await state.run_sync(get_request_context)
            with pytest.raises(FatalAPIError):
                await state.run_sync(foreign.chat_completion, [])
            assert (ctx['project_id'], ctx['generation']) == (state.workspace_id, state.generation)
        assert not calls and not get_request_context() and state.quota.ledger()['total'] == 0


async def _ticket(state, sid, key):
    async with state.workspaces.use(sid, False, False):
        with pytest.raises(ApiError) as exc:
            await checked(state, key)
    assert exc.value.code == 'PROMPT_CONFIRM_REQUIRED'
    return dict(project='sample', ticket=json.loads(exc.value.detail)['ticket'], choice='continue')


@pytest.mark.parametrize('locale', ['zh-Hans', 'en'])
async def test_parallel_prompt_decisions_do_not_overwrite_each_other(tmp_path, monkeypatch, locale):
    monkeypatch.setattr('server.api.preferences._system_locale', lambda: locale)
    async with running_project(tmp_path) as (client, state):
        sid = client.project.split('/')[1]
        keys = ['ui.system', 'dialogue.system']
        for key in keys:
            (await client.put(client.project + '/prompts/' + key, json=dict(
                project='sample', scope='project', text='legacy'))).raise_for_status()
        tickets = await asyncio.gather(*(_ticket(state, sid, key) for key in keys))
        url = client.project + '/prompts/confirm-target'
        responses = await asyncio.gather(*(client.post(url, json=t) for t in tickets))
        assert [r.status_code for r in responses] == [200, 200]
        assert (await client.post(url, json=tickets[0])).status_code == 409
        with await checked(state, *keys):
            snapshot = get_request_context()
            assert snapshot['template_locale'] == locale
            prefix = '' if locale == 'zh-Hans' else 'en:'
            for key in keys:
                assert snapshot['prompt_layers'][0][prefix + key] == 'legacy'


async def test_confirmation_rechecks_generation_and_never_repairs_identity(tmp_path):
    async with running_project(tmp_path) as (client, state):
        sid = client.project.split('/')[1]
        (await client.put(client.project + '/prompts/ui.system', json=dict(
            project='sample', scope='project', text='legacy'))).raise_for_status()
        ticket = await _ticket(state, sid, 'ui.system')
        await state.db_call(state.db.set_meta, 'workspace_generation', str(state.generation + 1))
        response = await client.post(client.project + '/prompts/confirm-target', json=ticket)
        assert response.status_code == 409 and not state.db.get_meta('target_prompt_decisions')
        await state.db_call(state.db.set_meta, 'translation_project_id', '')
        with pytest.raises(ApiError) as exc:
            async with state.workspaces.use(sid, False, False):
                await checked(state, 'ui.system')
        assert exc.value.code == 'SCOPE_CHANGED' and not state.db.get_meta('translation_project_id')


async def test_ticket_expiry_cancel_and_failed_write_are_independent(tmp_path, monkeypatch):
    async with running_project(tmp_path) as (client, state):
        sid = client.project.split('/')[1]
        url = client.project + '/prompts/confirm-target'
        (await client.put(client.project + '/prompts/ui.system', json=dict(
            project='sample', scope='project', text='legacy'))).raise_for_status()
        with monkeypatch.context() as patch:
            patch.setattr('server.target_prompts._TICKET_SECONDS', 0)
            expired = await _ticket(state, sid, 'ui.system')
        assert (await client.post(url, json=expired)).status_code == 409
        monkeypatch.setattr('server.target_prompts._MAX_TICKETS', 2)
        first, cancel, keep = [await _ticket(state, sid, 'ui.system') for _ in range(3)]
        assert (await client.post(url, json=first)).status_code == 409
        assert (await client.post(url, json=cancel | {'choice': 'cancel'})).status_code == 200
        assert (await client.post(url, json=cancel)).status_code == 409

        def fail(updates):
            raise ApiError(409, 'WRITE_FAILED', '模拟写入失败')

        with monkeypatch.context() as patch:
            patch.setattr(state.db, 'set_meta_many', fail)
            assert (await client.post(url, json=keep)).json()['error']['code'] == 'WRITE_FAILED'
        assert not state.db.get_meta('target_prompt_decisions')
        assert (await client.post(url, json=keep)).status_code == 200
        assert (await client.post(url, json=keep)).status_code == 409
