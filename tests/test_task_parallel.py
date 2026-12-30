"""临时项目上交叉提交不同入口，拒绝不能创建任务或破坏原会话。"""
import asyncio
import threading

import pytest

from live_app import conflict, running_project, wait_job
from server.errors import ApiError
from server.scheduler import fire
from tests.test_names_batch import configure


@pytest.mark.parametrize('operation', ['delete', 'rename', 'hints', 'schedule'])
async def test_busy_project_refuses_destructive_or_duplicate_work(tmp_path, operation):
    async with running_project(tmp_path) as (client, state):
        db = state.db
        gate = asyncio.Event()
        handle = state.jobs.create('ui.hints-rebuild', '重建界面文本出处', {'_project': 'sample'}, lambda job: gate.wait())
        try:
            if operation == 'schedule':
                task = dict(name='定时', project='sample', kind='ui.hints-rebuild',
                            schedule_type='delay', schedule={'minutes': 5})
                task['id'] = state.app_db.add_scheduled_task(task)
                result = await fire(state, task)
                assert '重建界面文本出处' in result['error']
                assert '启动失败' in state.app_db.get_scheduled_task(task['id'])['last_status']
                assert not state._scheduled_runtimes
                conflict(await client.post(f"scheduled/{task['id']}/run-now"), 'JOB_ACTIVE')
            else:
                if operation == 'delete':
                    res = await client.delete('projects/sample')
                elif operation == 'rename':
                    res = await client.patch('projects/sample', json={'new_name': 'other'})
                else:
                    res = await client.post(client.project + '/texts/ui/hints/rebuild')
                conflict(res, 'JOB_ACTIVE')
                assert '重建界面文本出处' in res.json()['error']['message']
            assert [r['id'] for r in state.app_db.list_jobs()] == [handle.id]
            assert state.db is db and db.get_ui_text_count()['total'] > 0
        finally:
            gate.set()
        await wait_job(client, handle.id, 'succeeded')
        retry = await client.post(client.project + '/texts/ui/hints/rebuild')
        await wait_job(client, retry.raise_for_status().json()['job_id'], 'succeeded')


@pytest.mark.parametrize('first,second', [
    ('names.review', 'names.refresh-characters'),
    ('names.translate-all.both', 'names.prepare'),
    ('export.game', 'texts.translate-page.dialogue'),
    ('ui.hints-rebuild', 'texts.translate-all.ui'),
    ('embedded.auto', 'embedded.scan'),
    ('project.export-zip', 'embedded.scan'),
    ('graph.story-build', 'graph.relations-build'),
    ('texts.failed-retry.dialogue', 'texts.translate-all.dialogue'),
    ('project.update', 'project.export-zip'),
    ('project.create', 'project.create'),
])
async def test_conflicts_are_symmetric_through_wait_and_stop(tmp_path, first, second):
    async with running_project(tmp_path) as (client, state):
        async def ask(job):
            await job.ask('confirm', {})

        for kind, other in [(first, second), (second, first)]:
            handle = state.jobs.create(kind, '占用中', {'name': 'sample', '_project': 'sample'}, ask)
            await wait_job(client, handle.id, 'waiting_input')
            for stopping in (False, True):
                if stopping:
                    state.jobs.cancel(handle.id)
                with pytest.raises(ApiError, match='占用中'):
                    state.jobs.create(other, '冲突', {'name': 'sample', '_project': 'sample'}, ask)
            await wait_job(client, handle.id, 'cancelled')


async def test_single_request_and_independent_batches(tmp_path):
    async with running_project(tmp_path) as (client, state):
        gate = asyncio.Event()
        with state.jobs.claim_one('sample', 'ui', 1):
            tab = (await client.post('sessions', json={'name': 'sample'})).raise_for_status().json()
            assert tab['runtime_id'] == state.runtime_id
            (await client.delete('sessions/' + tab['sid'])).raise_for_status()
            assert state.db.connected
            conflict(await client.post(client.project + '/texts/ui/hints/rebuild'), 'JOB_ACTIVE')
        tasks = [state.jobs.create(f'texts.translate-all.{kind}', kind,
                                   {'_claim': (project, kind, [1])}, lambda job: gate.wait(),
                                   exclusive=True)
                 for project, kind in [('sample', 'ui'), ('sample', 'dialogue'), ('other', 'ui')]]
        with state.jobs.claim_one('sample', 'ui', 2):
            with pytest.raises(ApiError, match='ui'):
                state.jobs.create('export.game', '导出', {'_project': 'sample'}, lambda job: gate.wait())
        gate.set()
        for task in tasks:
            await wait_job(client, task.id, 'succeeded')


async def test_failed_batches_are_not_mutated_by_conflicting_retry_or_clear(tmp_path):
    async with running_project(tmp_path) as (client, state):
        db = state.db
        row = await state.db_call(db.get_dialogue, 1)
        for _ in range(2):
            await state.db_call(db.add_failed_batch, 'dialogue', [row])
        gate = asyncio.Event()
        handle = state.jobs.create('texts.translate-page.dialogue', '翻译本页', {'_project': 'sample'}, lambda job: gate.wait())
        path = client.project + '/texts/dialogue/failed-batches'
        try:
            assert (await client.post(path + '/retry')).status_code == 404
            with pytest.raises(ApiError) as error:
                with state.jobs.reserve('texts.failed-retry.dialogue', '重试', 'sample'):
                    pytest.fail('冲突的重试获得了项目占用')
            assert error.value.code == 'JOB_ACTIVE'
            assert (await client.get(path)).json()['count'] == 1
            conflict(await client.delete(path), 'JOB_ACTIVE')
            assert await state.db_call(db.count_failed_batches, 'dialogue') == 2
        finally:
            gate.set()
        await wait_job(client, handle.id, 'succeeded')
        (await client.delete(path)).raise_for_status()
        assert await state.db_call(db.count_failed_batches, 'dialogue') == 0


async def test_schedule_releases_connection_on_completion_and_skips_deleting_project(tmp_path, monkeypatch):
    async with running_project(tmp_path) as (client, state):
        task = dict(name='定时', project='sample', kind='ui.hints-rebuild',
                    schedule_type='delay', schedule={'minutes': 5})
        task['id'] = state.app_db.add_scheduled_task(task)
        result = await fire(state, task)
        await wait_job(client, result['job_id'], 'succeeded')
        assert not state._scheduled_runtimes
        monkeypatch.setattr(state, 'project_runtime', lambda _: pytest.fail('不能打开正在删除的项目'))
        gate = asyncio.Event()
        handle = state.jobs.create('project.delete', '删除项目', {'name': 'sample'}, lambda job: gate.wait())
        try:
            assert '删除项目' in (await fire(state, task))['error']
        finally:
            gate.set()
        await wait_job(client, handle.id, 'succeeded')


async def test_model_requests_blocked_before_sending_and_release_on_error(tmp_path, monkeypatch):
    from services.embedded_pipeline import EmbeddedPipeline

    async with running_project(tmp_path) as (client, state):
        await configure(client)
        calls = []

        async def refine(pipe, row_id):
            calls.append(row_id)
            raise KeyError(row_id)

        monkeypatch.setattr(EmbeddedPipeline, 'refine_by_id', refine)
        monkeypatch.setattr(state.translator, 'generate_style_guide', lambda _: calls.append('style') or 'ok')
        with state.jobs.reserve('style.generate', '生成风格指南', 'sample'):
            conflict(await client.post(client.project + '/style-guide/generate'), 'JOB_ACTIVE')
        with state.jobs.claim_one('sample', 'embedded', 1):
            conflict(await client.post(client.project + '/embedded/refine/1'), 'JOB_ACTIVE')
        assert not calls
        assert (await client.post(client.project + '/embedded/refine/1')).status_code == 404
        assert (await client.post(client.project + '/style-guide/generate')).json()['style_guide'] == 'ok'
        assert calls == [1, 'style']
        (await client.delete(client.project)).raise_for_status()


async def test_project_alias_does_not_bypass_directory_guard(tmp_path):
    async with running_project(tmp_path) as (client, state):
        with state.jobs.claim_one('sample', 'dialogue', 1):
            assert state.project_manager.project_dir('sample!') == state.project_manager.project_dir('sample')
            with pytest.raises(ApiError, match='有条目正在处理'):
                with state.jobs.reserve('project.delete', '删除项目', 'sample!'):
                    pass
            conflict(await client.delete('projects/sample'), 'JOB_ACTIVE')
            assert (await client.delete('projects/sample!')).status_code == 400
        assert state.db.connected


async def test_embedded_review_cannot_resume_during_single_refinement(tmp_path):
    async with running_project(tmp_path) as (client, state):
        async def review(job):
            await job.ask('embedded_review', {})

        job = state.jobs.create('embedded.scan', '提取内嵌文本', {'_project': 'sample'}, review)
        row = await wait_job(client, job.id, 'waiting_input')
        path = f'jobs/{job.id}/answer'
        body = {'question_id': row['question']['question_id'], 'answer': {'action': 'done'}}
        with state.jobs.claim_one('sample', 'embedded', 1):
            conflict(await client.post(path, json=body), 'JOB_ACTIVE')
            assert state.app_db.get_job(job.id)['status'] == 'waiting_input'
        (await client.post(path, json=body)).raise_for_status()
        await wait_job(client, job.id, 'succeeded')
        logs = [e['data']['text'] for e in state.app_db.get_events(job.id) if e['kind'] == 'log']
        assert logs == ['提取内嵌文本', '等待确认', '已确认', '已完成']


async def test_busy_ui_rejects_overlapping_and_disjoint_batches_before_model(tmp_path, monkeypatch):
    entered, finish = threading.Event(), threading.Event()
    calls = []

    def translate(self, items, **kwargs):
        calls.append(len(items))
        entered.set()
        assert finish.wait(15)
        return {0: '已翻译'}, [], {}, {}

    async with running_project(tmp_path) as (client, state):
        await configure(client)
        monkeypatch.setattr(type(state.translator), 'translate_batch', translate)
        url = client.project + '/texts/ui/'
        started = await client.post(url + 'translate-selected', json={'project': 'sample', 'ids': [1]})
        job = started.raise_for_status().json()['job_id']
        try:
            assert await asyncio.to_thread(entered.wait, 10)
            conflict(await client.post(url + 'translate-page', json={'size': 1}), 'ITEMS_ACTIVE')
            conflict(await client.post(url + 'translate-page', json={'page': 1, 'size': 1}), 'JOB_ACTIVE')
            conflict(await client.post(url + 'hints/rebuild'), 'JOB_ACTIVE')
            assert [rec['id'] for rec in state.app_db.list_jobs()] == [job]
            logs = [e['data'] for e in state.app_db.get_events(job) if e['kind'] == 'log']
            assert logs[-1]['category'] == 'batch' and '第 1 批' in logs[-1]['text']
        finally:
            finish.set()
        await wait_job(client, job, 'succeeded')
        assert calls == [1]
        assert (await state.db_call(state.db.get_ui_text, 1))['translated_text'] == '已翻译'
        assert not (await state.db_call(state.db.get_ui_text, 2))['translated_text']
