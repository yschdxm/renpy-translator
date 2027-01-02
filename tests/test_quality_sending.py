"""质量草稿出站边界。使用临时项目，替换 SDK 客户端，禁止加载远端词表。"""
import asyncio
import json
import threading
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import llm_client
from live_app import conflict, running_project
from test_names_batch import configure


@asynccontextmanager
async def setup_draft(tmp_path, monkeypatch):
    monkeypatch.setattr('token_budget._ENC_FAILED', True)
    sends = []
    clients = []
    behavior = SimpleNamespace(retry=False)

    def init(model):
        def create(**kwargs):
            sends.append((model.config.config_name, kwargs['model']))
            text = None if behavior.retry and len(sends) == 1 else '模拟草稿'
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=text), finish_reason='stop')],
                model_dump=lambda: {'usage': {'prompt_tokens': 8, 'completion_tokens': 2}})

        model.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)),
                                       close=Mock())
        clients.append(model.client)

    monkeypatch.setattr(llm_client.LLMClient, '_init_client', init)
    async with running_project(tmp_path) as (client, state):
        await configure(client)
        db = state.db
        await state.db_call(db.update_ui_text, 1, 'Harbor 1')
        snapshot = (await client.get(client.project + '/quality/ui')).raise_for_status().json()
        row, = snapshot['rows']
        body = dict(project='sample', revision=row['revision'], action='suggest',
                    model_revision=snapshot['model_revision'])

        async def submit():
            async with asyncio.timeout(10):
                return await client.post(client.project + '/quality/ui/1', json=body)

        try:
            yield SimpleNamespace(client=client, state=state, db=db, body=body, submit=submit, sends=sends,
                                  clients=clients, behavior=behavior, service=state.translation_service)
        finally:
            if db is not state.db and db.connected:
                db.close()


async def invalidate(draft):
    # 模拟运行时失效。正常关闭不能越过在途写请求的保护。
    draft.state.db = None
    await draft.state.run_sync(draft.db.close)


async def queued(draft, monkeypatch, change):
    """占满项目并发配额，确认草稿进入同一队列后再切换。"""
    entered = asyncio.Event()
    slots = draft.service._semaphore
    acquire = slots.acquire
    for _ in range(draft.service.max_concurrent):
        await acquire()

    async def wait():
        entered.set()
        return await acquire()

    monkeypatch.setattr(slots, 'acquire', wait)
    task = asyncio.create_task(draft.submit())
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert not draft.sends
        await change()
    finally:
        for _ in range(draft.service.max_concurrent):
            slots.release()
    return await task


async def test_queued_draft_keeps_model_and_releases_client(tmp_path, monkeypatch):
    async with setup_draft(tmp_path, monkeypatch) as draft:
        async def switch():
            cfg = dict(name='second', provider='custom', api_base='http://127.0.0.1:1/v1',
                       api_key='fixture-only', model='other', max_context=8192, max_tokens=2048)
            (await draft.client.post('configs', json=cfg)).raise_for_status()
            (await draft.client.post('configs/second/activate', json={})).raise_for_status()
            assert draft.state.translator.config.model == 'other'

        response = await queued(draft, monkeypatch, switch)
        assert response.raise_for_status().json() == {'draft': '模拟草稿'}
        assert draft.sends == [('offline', 'mock')]
        draft.state.translator.client.close.assert_not_called()
        assert draft.db.get_ui_text(1)['translated_text'] == 'Harbor 1'
        # 下一条仍持有同一次确认的模型版本，不得自动改投新的接收端。
        await draft.state.db_call(draft.db.update_ui_text, 2, 'Harbor 2')
        fresh = (await draft.client.get(draft.client.project + '/quality/ui')).raise_for_status().json()
        row = next(r for r in fresh['rows'] if r['id'] == 2)
        body = draft.body | dict(revision=row['revision'])
        url = draft.client.project + '/quality/ui/2'
        conflict(await draft.client.post(url, json=body), 'SCOPE_CHANGED')
        assert draft.sends == [('offline', 'mock')]
        body.update(model_revision=fresh['model_revision'])
        assert (await draft.client.post(url, json=body)).raise_for_status().json() == {'draft': '模拟草稿'}
        assert draft.sends == [('offline', 'mock'), ('second', 'other')]
        draft.clients[-1].close.assert_called_once()


async def test_queued_draft_cannot_reopen_project(tmp_path, monkeypatch):
    async with setup_draft(tmp_path, monkeypatch) as draft:
        async def close():
            conflict(await draft.client.delete(draft.client.project), 'PROJECT_BUSY')
            await invalidate(draft)
            assert not draft.db.connected

        conflict(await queued(draft, monkeypatch, close), 'SCOPE_CHANGED')
        assert not draft.db.connected
        assert not draft.sends


@pytest.mark.parametrize('stage', ['budget', 'price', 'retry', 'dispatch', 'remove_model'])
async def test_stale_draft_stops_before_cache_and_sdk(tmp_path, monkeypatch, stage):
    async with setup_draft(tmp_path, monkeypatch) as draft:
        import token_budget
        from prompt_cache import PromptCache
        loop = asyncio.get_running_loop()
        prices, caches = [], []
        price = llm_client._usage_snapshot
        budget = token_budget.compute_effective_max_tokens
        dispatch = llm_client._call_with_abort_monitor

        def intervene():
            if stage == 'remove_model':
                action = draft.client.delete('configs/offline')
            elif stage == 'price':
                action = invalidate(draft)
            else:
                action = draft.state.db_call(draft.db.update_ui_text, 1, '人工修订')
            asyncio.run_coroutine_threadsafe(action, loop).result(timeout=5)

        def estimate(*args, **kwargs):
            if stage == 'budget':
                intervene()
            return budget(*args, **kwargs)

        def lookup(*args):
            prices.append(1)
            if stage in ('price', 'remove_model') or (stage == 'retry' and len(prices) == 2):
                intervene()
            return price(*args)

        def start(*args, **kwargs):
            if stage == 'dispatch':
                intervene()
            return dispatch(*args, **kwargs)

        monkeypatch.setattr(token_budget, 'compute_effective_max_tokens', estimate)
        monkeypatch.setattr(PromptCache, 'prepare', lambda *args: caches.append(1) or '')
        monkeypatch.setattr(llm_client, '_usage_snapshot', lookup)
        monkeypatch.setattr(llm_client, '_call_with_abort_monitor', start)
        draft.behavior.retry = stage == 'retry'

        response = await draft.submit()
        assert len(draft.sends) == int(stage == 'retry')
        assert len(draft.state.app_db.list_api_log_entries(summary=True)) == len(draft.sends)
        draft.clients[-1].close.assert_called_once()
        conflict(response, 'SCOPE_CHANGED' if stage in ('price', 'remove_model') else 'QUALITY_CONFLICT')
        if stage == 'budget':
            assert not caches
        if stage == 'price':
            assert not draft.db.connected
        elif stage == 'remove_model':
            assert draft.state.translation_service is None
        else:
            assert draft.db.get_ui_text(1)['translated_text'] == '人工修订'


@pytest.mark.parametrize('read', ['prompt', 'terms'])
async def test_close_while_waiting_for_db_lock(tmp_path, monkeypatch, read):
    async with setup_draft(tmp_path, monkeypatch) as draft:
        db_call = draft.state.db_call
        closed = False

        async def close_first(fn, *args, **kwargs):
            nonlocal closed
            if not closed and (read == 'prompt' or draft.service._semaphore.locked()):
                closed = True
                await invalidate(draft)
            return await db_call(fn, *args, **kwargs)

        if read == 'prompt':
            from server.api import quality
            checked = quality.checked

            async def queued_check(*args):
                monkeypatch.setattr(draft.state, 'db_call', close_first)
                return await checked(*args)

            monkeypatch.setattr(quality, 'checked', queued_check)
        else:
            monkeypatch.setattr(draft.service, '_semaphore', asyncio.Semaphore(1))
            monkeypatch.setattr(draft.state, 'db_call', close_first)
        conflict(await draft.submit(), 'SCOPE_CHANGED')
        assert closed and not draft.db.connected
        assert not draft.sends


async def test_list_cannot_reopen_closed_project(tmp_path, monkeypatch):
    async with setup_draft(tmp_path, monkeypatch) as draft:
        db_call = draft.state.db_call

        async def close_first(fn, *args, **kwargs):
            if fn.__name__ == 'snapshot':
                await invalidate(draft)
            return await db_call(fn, *args, **kwargs)

        monkeypatch.setattr(draft.state, 'db_call', close_first)
        conflict(await draft.client.get(draft.client.project + '/quality/ui'), 'SCOPE_CHANGED')
        assert not draft.db.connected


async def test_draft_prompt_confirmation_belongs_to_live_session(tmp_path, monkeypatch):
    async with setup_draft(tmp_path, monkeypatch) as draft:
        (await draft.client.put(draft.client.project + '/prompts/ui.system', json=dict(
            project='sample', scope='project', text='old template'))).raise_for_status()
        blocked = await draft.submit()
        conflict(blocked, 'PROMPT_CONFIRM_REQUIRED')
        assert not draft.sends
        ticket = json.loads(blocked.json()['error']['detail'])['ticket']
        (await draft.client.post(draft.client.project + '/prompts/confirm-target', json=dict(
            project='sample', choice='builtin', ticket=ticket))).raise_for_status()
        assert (await draft.submit()).raise_for_status().json() == {'draft': '模拟草稿'}
        assert draft.sends == [('offline', 'mock')]


async def test_cancel_during_price_lookup_releases_only_draft(tmp_path, monkeypatch):
    async with setup_draft(tmp_path, monkeypatch) as draft:
        loop = asyncio.get_running_loop()
        entered, closed = asyncio.Event(), asyncio.Event()
        release = threading.Event()
        lookup = llm_client._usage_snapshot

        def hold(*args):
            draft.clients[-1].close.side_effect = lambda: loop.call_soon_threadsafe(closed.set)
            loop.call_soon_threadsafe(entered.set)
            assert release.wait(5)
            return lookup(*args)

        monkeypatch.setattr(llm_client, '_usage_snapshot', hold)
        task = asyncio.create_task(draft.submit())
        try:
            await asyncio.wait_for(entered.wait(), 5)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        finally:
            release.set()
        await asyncio.wait_for(closed.wait(), 5)
        assert not draft.sends and not draft.state.app_db.list_api_log_entries(summary=True)
        draft.state.translator.client.close.assert_not_called()
        monkeypatch.setattr(llm_client, '_usage_snapshot', lookup)
        assert (await draft.submit()).raise_for_status().json() == {'draft': '模拟草稿'}
        assert draft.sends == [('offline', 'mock')]
