"""在选区已核对、模型尚未发送的窗口保存人工结果。"""
import asyncio
import threading

import pytest

from live_app import text_edit, conflict, running_project, wait_job
from server.api import names, texts
from server.tasks import texts as tasks
from tests.test_names_batch import configure, selection
from translator import AITranslator


@pytest.mark.parametrize('kind', ['dialogue', 'ui', 'name'])
async def test_single_keeps_edit_during_setup_but_allows_explicit_retranslation(tmp_path, monkeypatch, kind):
    async with running_project(tmp_path) as (client, state):
        await configure(client)
        is_name = kind == 'name'
        route = names if is_name else texts
        path = client.project + '/names/Anna1' if is_name else f'{client.project}/texts/{kind}/1'
        payload = {'mode': 'name', 'variable': 'a1'} if is_name else {}
        calls = []

        def model(*args, **kwargs):
            calls.append(kind)
            return '新译名' if is_name else ('新译文', [])

        monkeypatch.setattr(AITranslator, {'name': 'translate_name', 'ui': 'translate_ui',
                                          'dialogue': 'translate_text'}[kind], model)
        checked = route.checked
        entered, release = asyncio.Event(), asyncio.Event()

        async def pause(*args):
            entered.set()
            await release.wait()
            return await checked(*args)

        monkeypatch.setattr(route, 'checked', pause)
        request = asyncio.create_task(client.post(path + '/translate', json=payload))
        try:
            await asyncio.wait_for(entered.wait(), 5)
            edit = {'cn_name': '人工名', 'variable': 'a1'} if is_name else await text_edit(client, kind, 1, '人工')
            (await client.patch(path, json=edit)).raise_for_status()
        finally:
            release.set()
            response = await request
        conflict(response, 'SCOPE_CHANGED')
        assert not calls
        if is_name:
            assert (await state.db_call(state.db.get_character_by_name, 'a1'))['cn_name'] == '人工名'
        else:
            assert (await state.db_call(state.db.get_selected_texts, kind, [1]))[0]['translated_text'] == '人工'
        result = (await client.post(path + '/translate', json=payload)).raise_for_status().json()
        assert result['cn_name' if is_name else 'translated_text'] == ('新译名' if is_name else '新译文')
        assert calls == [kind]


@pytest.mark.parametrize('kind', ['dialogue', 'ui'])
@pytest.mark.parametrize('phase', ['manual', 'auto', 'planned'])
async def test_batch_omits_edited_rows_without_expanding_retry(tmp_path, monkeypatch, kind, phase):
    async with running_project(tmp_path) as (client, state):
        await configure(client)
        path = f'{client.project}/texts/{kind}/'
        rows = await state.db_call(state.db.get_selected_texts, kind, [1, 2])
        if phase == 'manual':
            await state.db_call(state.db.add_failed_batch, kind, rows)
        calls = []
        entered, release = asyncio.Event(), asyncio.Event()
        db_call = state.db_call

        async def pause(fn, *args, **kwargs):
            if fn is tasks._rehydrate_items:
                entered.set()
                await release.wait()
            return await db_call(fn, *args, **kwargs)

        async def plan(self, items, *args, **kwargs):
            if phase == 'planned':
                entered.set()
                await release.wait()
            return items

        def model(self, items, **kwargs):
            calls.append([row['id'] for row in items])
            if phase == 'auto' and len(calls) == 1:
                return {}, [], {}, {}
            return {i: '补译' for i in range(len(items))}, [], {}, {}

        monkeypatch.setattr(state, 'db_call', pause)
        monkeypatch.setattr(type(state.translation_service), 'plan_next_batch', plan)
        monkeypatch.setattr(AITranslator, 'translate_batch', model)
        if phase == 'manual':
            assert (await client.post(path + 'failed-batches/retry')).status_code == 404
            assert not calls
            # Exercise the internal worker with an explicitly seeded fixture.
            result = await tasks.start_failed_retry(state, kind, 10)
        else:
            res = await client.post(path + 'translate-selected', json={'project': 'sample', 'ids': [1, 2]})
        job = result['job_id'] if phase == 'manual' else res.raise_for_status().json()['job_id']
        try:
            await asyncio.wait_for(entered.wait(), 10)
            (await client.patch(path + '1', json=await text_edit(client, kind, 1, '人工'))).raise_for_status()
        finally:
            release.set()
        result = (await wait_job(client, job, 'succeeded'))['result']
        assert calls == ([[1, 2], [2]] if phase == 'auto' else [[2]])
        rows = await db_call(state.db.get_selected_texts, kind, [1, 2, 3])
        assert [row['translated_text'] for row in rows] == ['人工', '补译', '']
        assert not await db_call(state.db.list_failed_batches, kind)
        if phase == 'manual':
            assert result == {'retried': 1, 'failed': 0}
        else:
            assert result == {'translated': 1, 'total': 2, 'stashed': 0}


async def test_name_batch_skips_later_manual_name(tmp_path, monkeypatch):
    async with running_project(tmp_path) as (client, state):
        await configure(client)
        entered, release = threading.Event(), threading.Event()
        calls = []

        def model(self, name, **kwargs):
            calls.append(name)
            entered.set()
            assert release.wait(10)
            return '安娜'

        monkeypatch.setattr(AITranslator, 'translate_name', model)
        res = await client.post(client.project + '/names/translate-all', json=dict(selection(1, 2), mode='name'))
        job = res.raise_for_status().json()['job_id']
        try:
            assert await asyncio.to_thread(entered.wait, 10)
            (await client.patch(client.project + '/names/Anna2', json={'cn_name': '人工名', 'variable': 'a2'})).raise_for_status()
        finally:
            release.set()
        await wait_job(client, job, 'succeeded')
        assert calls == ['Anna1']
        assert (await state.db_call(state.db.get_character_by_name, 'a2'))['cn_name'] == '人工名'


@pytest.mark.parametrize('phase', ['auto', 'planned', 'prepared', 'all_skipped', 'partial'])
async def test_retry_stage_matches_saved_ids_and_model_calls(tmp_path, monkeypatch, phase):
    import translation_service

    async with running_project(tmp_path) as (client, state):
        await configure(client)
        kind = 'dialogue' if phase == 'auto' else 'ui'
        path = f'{client.project}/texts/{kind}/'
        ids = [1] if phase in ('auto', 'all_skipped') else [1, 2]
        calls = []
        entered, release = asyncio.Event(), asyncio.Event()
        prepare = translation_service.prepare_request

        async def plan(self, batch, *args, **kwargs):
            if phase in ('planned', 'all_skipped', 'partial'):
                entered.set()
                await release.wait()
            return batch

        async def paused_prepare(*args):
            payload = await prepare(*args)
            if phase == 'prepared':
                entered.set()
                await release.wait()
            return payload

        def model(self, items, **kwargs):
            calls.append([row['id'] for row in items])
            if phase == 'partial' or (phase == 'auto' and len(calls) == 1):
                return {}, [], {}, {}
            return {i: '补译' for i in range(len(items))}, [], {}, {}

        monkeypatch.setattr(translation_service, 'prepare_request', paused_prepare)
        monkeypatch.setattr(translation_service.TranslationService, 'plan_next_batch', plan)
        monkeypatch.setattr(AITranslator, 'translate_batch', model)
        if phase == 'auto':
            response = await client.post(path + 'translate-selected', json={'project': 'sample', 'ids': ids})
        else:
            rows = await state.db_call(state.db.get_selected_texts, kind, ids)
            await state.db_call(state.db.add_failed_batch, kind, rows)
            result = await tasks.start_failed_retry(state, kind, 10)
            try:
                await asyncio.wait_for(entered.wait(), 10)
                (await client.patch(path + '1', json=await text_edit(client, kind, 1, '人工'))).raise_for_status()
            finally:
                release.set()
        ident = response.raise_for_status().json()['job_id'] if phase == 'auto' else result['job_id']
        job = await wait_job(client, ident, 'succeeded')
        events = state.app_db.get_events(ident)
        logs = [e['data']['text'] for e in events if e['kind'] == 'log']
        pending = int(phase == 'partial')
        batches = await state.db_call(state.db.list_failed_batches, kind)
        assert [r['id'] for b in batches for r in b['items']] == ([2] if pending else [])
        if phase == 'auto':
            assert calls == [[1], [1]]
            assert job['result'] == dict(translated=1, total=1, stashed=0)
            assert '自动重试第 1 批，成功 1/1' in logs
            assert '待重试' not in job['stage']
            assert '已翻译 1 条' in job['stage']
        else:
            assert calls == ([] if phase == 'all_skipped' else [[2]])
            # retried 保持原有的核验范围；日志单独统计真正补译成功的条目。
            assert job['result'] == dict(retried=len(ids), failed=pending)
            saved = len(calls) - pending
            rows = await state.db_call(state.db.get_selected_texts, kind, ids)
            assert [r['translated_text'] for r in rows] == ['人工'] + ['补译'] * saved + [''] * pending
            if calls:
                assert any(f'第 1 批，成功 {saved}/1' in line for line in logs)
            assert f'重试成功 {saved} 条，跳过 1 条，剩余暂存 {pending} 条' in logs
            assert '重试成功 2/2' not in ' '.join(logs)
            assert f'重试成功 {saved} 条，跳过 1 条' in job['stage']
        assert job['progress'] == 1 and f'剩余暂存 {pending} 条' in job['stage']
        assert events[-1]['kind'] == 'status' and events[-1]['data']['stage'] == job['stage']
        assert [e['data']['text'] for e in events if e['kind'] == 'progress'][-1] == job['stage']
