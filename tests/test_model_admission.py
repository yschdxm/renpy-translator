"""两个页面在付费操作准备期间变更模型。只使用临时库和离线客户端。"""
import asyncio
from contextlib import asynccontextmanager, nullcontext
from dataclasses import replace

import pytest

from live_app import running_project, wait_job
from server.errors import ApiError
from server.jobs.scope import capture
from server.tasks import names, texts
from server.tasks.model_job import start_model_job


def config(name):
    return dict(name=name, api_base='http://127.0.0.1:1/v1', api_key='local-only',
                model=name, provider='custom', max_context=8192, max_tokens=1024)


@asynccontextmanager
async def pinned(tmp_path, monkeypatch):
    monkeypatch.setattr('llm_client.LLMClient._init_client', lambda self: setattr(self, 'client', None))
    async with running_project(tmp_path) as (client, state):
        for name in ('global', 'pin'):
            (await client.post('configs', json=config(name))).raise_for_status()
        other = (await client.post('sessions', json={'name': 'sample'})).raise_for_status().json()
        path = 'sessions/' + other['sid'] + '/model-binding'
        current = (await client.get(path)).raise_for_status().json()
        pin = next(item['id'] for item in current['models'] if item['name'] == 'pin')
        (await client.put(path, json=dict(binding=pin, expected_revision=0))).raise_for_status()
        assert state.translator.config.config_name == 'pin'
        yield client, state, path, pin


@pytest.mark.parametrize('action', ['all', 'selected', 'page', 'resume', 'names', 'roundtrip', 'edit', 'restore'])
async def test_binding_change_before_freeze_never_retargets(tmp_path, monkeypatch, action):
    async with pinned(tmp_path, monkeypatch) as (client, state, path, pin):
        url = client.project + '/texts/ui/translate-all'
        data = {}
        if action == 'selected':
            url, data = client.project + '/texts/ui/translate-selected', dict(project='sample', ids=[1])
        elif action == 'page':
            url, data = client.project + '/texts/ui/translate-page', dict(page=0, size=1)
        elif action == 'names':
            url, data = client.project + '/names/translate-all', dict(mode='name')
        elif action == 'resume':
            scope = capture(state.db, 'sample', 'ui', [state.db.get_ui_text(1)])
            jid = state.app_db.create_job('texts.translate-all.ui', '原范围', {'_scope': scope},
                project='sample', project_id=state.workspace_id, generation=state.generation)
            state.app_db.update_job(jid, status='failed')
            url = client.project + f'/jobs/{jid}/resume'
        module = names if action == 'names' else texts
        original = module.checked
        entered, resume = asyncio.Event(), asyncio.Event()
        frozen, registered = [], []
        build = state.build_frozen_translator

        async def pause(*args):
            snapshot = await original(*args)
            entered.set()
            await resume.wait()
            return snapshot

        def record(*args, **kwargs):
            model, cfg = build(*args, **kwargs)
            frozen.append(cfg.name)
            return model, cfg

        def intercept(kind, *args, **kwargs):
            registered.append(kind)
            raise ApiError(418, 'UNEXPECTED_JOB', '不应登记')

        monkeypatch.setattr(module, 'checked', pause)
        monkeypatch.setattr(state, 'build_frozen_translator', record)
        monkeypatch.setattr(state.app_db, 'create_job', intercept)
        request = asyncio.create_task(client.post(url, json=data))
        try:
            await asyncio.wait_for(entered.wait(), 12)
            if action in ('edit', 'restore'):
                (await client.put('configs/pin', json=config('pin') | {'temperature': .2})).raise_for_status()
                if action == 'restore':
                    (await client.put('configs/pin', json=config('pin'))).raise_for_status()
            else:
                (await client.put(path, json=dict(binding='', expected_revision=1))).raise_for_status()
                if action == 'roundtrip':
                    (await client.put(path, json=dict(binding=pin, expected_revision=2))).raise_for_status()
        finally:
            resume.set()
            response = await request
        assert (response.status_code, frozen, registered) == (409, [], [])
        assert state.quota.ledger()['total'] == 0


async def test_direct_batch_keeps_first_selection(tmp_path, monkeypatch):
    async with pinned(tmp_path, monkeypatch) as (client, state, path, _):
        async def change(*args):
            (await client.put(path, json=dict(binding='', expected_revision=1))).raise_for_status()
            return nullcontext()

        def unexpected(*args, **kwargs):
            raise AssertionError('过期请求不应登记任务')

        monkeypatch.setattr(texts, 'checked', change)
        monkeypatch.setattr(state.app_db, 'create_job', unexpected)
        with pytest.raises(ApiError) as exc:
            await texts.start_translate_all(state, 'ui')
        assert exc.value.status == 409


@pytest.mark.parametrize('change', ['unbind', 'revision', 'config'])
async def test_binding_changes_after_freeze_and_other_project_can_run(tmp_path, monkeypatch, change):
    async with pinned(tmp_path, monkeypatch) as (client, state, path, pin):
        state.project_manager.create_project('independent', '').close()
        second = (await client.post('sessions', json={'name': 'independent'})).raise_for_status().json()
        entered, resume = asyncio.Event(), asyncio.Event()
        ran = []

        async def pause(translator):
            assert translator.config.config_name == 'pin'
            entered.set()
            await resume.wait()
            return nullcontext()

        async def run(job, translator):
            ran.append(translator.config.config_name)

        async def launch():
            async with state.workspaces.use(client.project.split('/')[1], False, True) as rt:
                return await start_model_job(rt, 'names.review', '核对', {}, run, prompt_check=pause)

        request = asyncio.create_task(launch())
        try:
            await asyncio.wait_for(entered.wait(), 12)
            async with state.workspaces.use(second['sid'], False, True) as rt:
                result = await start_model_job(rt, 'names.review', '独立', {}, run)
                await wait_job(client, result['job_id'], 'succeeded')
            if change == 'revision':
                await state.db_call(state.db.set_meta, 'model_binding_revision', '2')
            elif change == 'config':
                def edit():
                    cfg = state.config_manager.get_config_by_name('pin')
                    assert state.config_manager.update_config('pin', replace(cfg, temperature=.2))
                await state.config_call(edit)
            else:
                (await client.put(path, json=dict(binding='', expected_revision=1))).raise_for_status()
        finally:
            resume.set()
        with pytest.raises(ApiError) as exc:
            await request
        assert exc.value.status == 409 and ran == ['global']
        assert len(state.app_db.list_jobs()) == 1 and not state.quota.ledger()['total']


@pytest.mark.parametrize('endpoint', ['names/Anna1/translate', 'style-guide/generate',
                                      'embedded/refine/1', 'texts/ui/1/translate'])
async def test_single_request_changed_during_initial_snapshot(tmp_path, monkeypatch, endpoint):
    import prompt_store
    async with pinned(tmp_path, monkeypatch) as (client, state, path, _):
        entered, resume = asyncio.Event(), asyncio.Event()
        db_call = state.db_call
        calls = []

        async def pause(fn, *args, **kwargs):
            result = await db_call(fn, *args, **kwargs)
            if fn is prompt_store.request_snapshot and not entered.is_set():
                entered.set()
                await resume.wait()
            return result

        def unexpected(*args, **kwargs):
            calls.append(state.translator.config.config_name)
            raise ApiError(418, 'UNEXPECTED_CALL', '不应调用')

        monkeypatch.setattr(state, 'db_call', pause)
        monkeypatch.setattr(state, 'get_name_service', unexpected)
        monkeypatch.setattr('server.api.embedded._pipeline', unexpected)
        monkeypatch.setattr(state.translator, 'generate_style_guide', unexpected)
        data = {'mode': 'name', 'variable': 'a1'} if endpoint.startswith('names/') else {}
        request = asyncio.create_task(client.post(client.project + '/' + endpoint, json=data))
        try:
            await asyncio.wait_for(entered.wait(), 12)
            (await client.put(path, json=dict(binding='', expected_revision=1))).raise_for_status()
        finally:
            resume.set()
            response = await request
        assert (response.status_code, calls) == (409, [])
        assert response.json()['error']['code'] == 'SCOPE_CHANGED'
        assert not state.quota.ledger()['total']
