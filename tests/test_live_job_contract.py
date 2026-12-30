"""同一进程中的生产 FastAPI 生命周期、项目库、任务注册表和 SSE 回放。"""
import asyncio
import json
import threading
from http.server import ThreadingHTTPServer

import pytest

from live_app import text_edit, conflict, running_project, wait_job
from scripts.smoke import Model
from server.errors import ApiError
from server.jobs.scope import capture


async def replay(client, ident, after=0):
    async with asyncio.timeout(5):
        res = await client.get(f'jobs/{ident}/events?after_seq={after}')
    assert res.headers['content-type'].startswith('text/event-stream')
    return [json.loads(line[6:]) for line in res.text.splitlines() if line.startswith('data: ')]


async def test_status_event_failure_preserves_saved_result_and_safe_progress(tmp_path, monkeypatch):
    async with running_project(tmp_path) as (client, state):
        add = state.app_db.add_event

        def broken_status(ident, kind, data):
            if kind == 'status':
                raise OSError('event unavailable')
            return add(ident, kind, data)

        async def body(job):
            job.emit_stage('读取 Bearer test-secret')
            job.emit_progress(1, '完成 Bearer test-secret')
            return {'saved': 1}

        monkeypatch.setattr(state.app_db, 'add_event', broken_status)
        task = state.jobs.create('test', '任务', {}, body)
        events = await replay(client, task.id)
        assert events[-1]['status'] == 'succeeded'
        assert events[-1]['result'] == {'saved': 1}
        assert 'test-secret' not in str(events)
        assert 'test-secret' not in str(state.app_db.get_job(task.id))


async def test_interrupted_questions_and_trimmed_replay(tmp_path, monkeypatch):
    async with running_project(tmp_path) as (client, state):
        monkeypatch.setattr('server.appdb.EVENT_KEEP', 4)
        db = state.app_db
        ident = db.create_job('x', '任务', {})
        db.update_job(ident, status='waiting_input', question={'question_id': 'old'})
        db.mark_interrupted()
        assert db.get_job(ident)['question'] is None
        for i in range(6):
            db.add_event(ident, 'log', {'text': str(i)})
        db.add_event(ident, 'status', {'status': 'interrupted'})
        events = await replay(client, ident)
        assert '清理' in events[0]['text']
        assert events[0]['seq'] == 3
        assert await replay(client, ident, after=3) == events[1:]


@pytest.mark.parametrize('cancel', [False, True])
async def test_await_answer_refuses_switch_and_releases_claims(tmp_path, cancel):
    async with running_project(tmp_path) as (client, state):
        writes = []

        async def translate(job):
            job.emit_stage('准备')
            job.emit_progress(.25, '等待确认')
            answer = await job.ask('confirm', {'count': 1})
            writes.append(answer['choice'])
            job.emit_progress(1, '已确认')
            return {'saved': True}

        reservation = dict(_claim=('sample', 'dialogue', [1, 2]))
        task = state.jobs.create('translate', '翻译', reservation, translate, exclusive=True)
        path = 'jobs/' + task.id
        row = await wait_job(client, task.id, 'waiting_input')
        assert row['progress'] == .25 and '_claim' not in row['payload']
        assert [item['id'] for item in (await client.get('jobs?active=true')).json()] == [task.id]
        with pytest.raises(ApiError) as exc:
            state.jobs.create('translate', '重复', {}, translate, exclusive=True)
        assert exc.value.code == 'JOB_ACTIVE'
        with pytest.raises(ApiError) as exc:
            state.jobs.create('batch', '交集', dict(_claim=('sample', 'dialogue', [2, 3])), translate)
        assert exc.value.code == 'ITEMS_ACTIVE'
        with state.jobs.claim_one('sample', 'dialogue', 3):
            with pytest.raises(ApiError, match='翻译'):
                with state.jobs.claim_one('sample', 'dialogue', 2):
                    pytest.fail('同一条目被并行提交')
        state.project_manager.create_project('other', '').close()
        other = (await client.post('sessions', json={'name': 'other'})).raise_for_status().json()
        assert other['name'] == 'other' and state.db.connected
        conflict(await client.post(path + '/resume'), 'NOT_RESUMABLE')
        payload = {'question_id': 'old', 'answer': {'choice': 'yes'}}
        conflict(await client.post(path + '/answer', json=payload), 'STALE_QUESTION')
        payload['question_id'] = row['question']['question_id']
        if cancel:
            assert (await client.post(path + '/cancel')).json() == {'ok': True}
        else:
            assert (await client.post(path + '/answer', json=payload)).json() == {'ok': True}
        status = 'cancelled' if cancel else 'succeeded'
        final = await wait_job(client, task.id, status)
        assert not final['question'] and writes == ([] if cancel else ['yes'])
        assert final['stage'] == ('' if cancel else '已确认')
        conflict(await client.post(path + '/answer', json=payload), 'STALE_QUESTION')
        conflict(await client.post(path + '/cancel'), 'NOT_CANCELLABLE')
        with state.jobs.claim_one('sample', 'dialogue', 2):
            events = await replay(client, task.id)
        assert [e['status'] for e in events if 'status' in e] == [status]
        assert (await replay(client, task.id, events[1]['seq'])) == events[2:]
        assert not (await client.get('jobs?active=true')).json()


async def test_close_during_job_preserves_session(tmp_path):
    async with running_project(tmp_path) as (client, state):
        release = asyncio.Event()

        async def worker(job):
            await release.wait()
            return {'count': await state.db_call(state.db.get_dialogue_count)}

        task = state.jobs.create('translate', '翻译', {'_project': 'sample'}, worker)
        try:
            response = await client.delete(client.project)
            assert response.raise_for_status().json()['closed']
            assert state.db.connected
            conflict(await client.get(client.project), 'STALE_SESSION')
        finally:
            release.set()
        row = await wait_job(client, task.id, 'succeeded', 'failed')
        assert row['status'] == 'succeeded' and row['result']['count']['total'] == 65
        await state.workspaces.collect()
        assert state.db is None
        conflict(await client.post(f'jobs/{task.id}/resume'), 'NOT_RESUMABLE')
        assert (await client.get('bootstrap')).json()['stats'] == {}


async def test_cancel_and_answer_same_turn_no_double_completion(tmp_path):
    async with running_project(tmp_path) as (client, state):

        async def worker(job):
            return await job.ask('confirm', {})

        task = state.jobs.create('waiting', '等待', {}, worker)
        row = await wait_job(client, task.id, 'waiting_input')
        assert state.jobs.cancel(task.id)
        assert state.jobs.cancel(task.id)
        accepted = state.jobs.answer(task.id, row['question']['question_id'], {'choice': 'yes'})
        await wait_job(client, task.id, 'cancelled')
        assert not accepted
        assert len([e for e in await replay(client, task.id) if 'status' in e]) == 1


@pytest.mark.parametrize('kind, prefix', [('ui', 'Harbor'), ('dialogue', 'Welcome')])
async def test_translate_selected_only_untranslated_across_pages(tmp_path, monkeypatch, kind, prefix):
    async with running_project(tmp_path) as (client, state):
        base = f'{client.project}/texts/{kind}/'
        path = base + 'translate-selected'
        body = {'project': 'sample', 'ids': [61, 2, 4]}
        for ids in ([], None, [0], [True], ['1']):
            assert (await client.post(path, json=dict(body, ids=ids))).status_code == 422
        conflict(await client.post(path, json=body), 'NO_TRANSLATOR')
        config = dict(name='offline', provider='custom', api_base='http://127.0.0.1:1/v1',
                      api_key='fixture-only', model='mock', max_context=32768, max_tokens=4096)
        (await client.post('configs', json=config)).raise_for_status()
        (await client.post('configs/offline/activate', json={})).raise_for_status()
        sent = []

        def translate(self, items, **kwargs):
            sent.extend(item['original_text'] for item in items)
            return {i: '已翻译' for i in range(len(items))}, [], {}, {}

        (await client.get(client.project)).raise_for_status()
        monkeypatch.setattr(type(state.translation_service.translator), 'translate_batch', translate)
        conflict(await client.post(path, json=dict(body, project='other')), 'SCOPE_CHANGED')
        conflict(await client.post(path, json=dict(body, ids=[1, 9999])), 'SCOPE_CHANGED')
        (await client.patch(base + '2', json=await text_edit(client, kind, 2, '人工'))).raise_for_status()
        job = (await client.post(path, json=body)).raise_for_status().json()['job_id']
        result = await wait_job(client, job, 'succeeded', 'failed')
        assert result['status'] == 'succeeded' and result['result']['translated'] == 2
        assert '翻译选中' in result['label']
        assert (await client.post(path, json=body)).raise_for_status().json()['job_id'] is None
        assert sent == [f'{prefix} 4', f'{prefix} 61']
        rows = (await client.get(base[:-1] + '?size=100')).json()['rows']
        assert {r['id']: r['translated_text'] for r in rows if r['translated_text']} == {
            2: '人工', 4: '已翻译', 61: '已翻译'}


async def test_resume_interrupted_only_requests_unfinished_original_ids(tmp_path):
    async with running_project(tmp_path) as (client, state):
        db = state.db
        rows = await state.db_call(db.get_ui_texts_filtered)
        scope = capture(db, 'sample', 'ui', rows[:3])
        old = state.app_db.create_job('texts.translate-all.ui', '之前', {'_scope': scope},
                                      project='sample', project_id=state.workspace_id, generation=state.generation)
        state.app_db.record_completed(old, [1])
        state.app_db.mark_interrupted()
        path = 'jobs/' + old + '/resume'
        assert (await client.patch(client.project + '/texts/ui/2', json=await text_edit(client, 'ui', 2, '人工'))).is_success
        await state.db_call(db.set_meta, 'tl_target_language', 'japanese')
        conflict(await client.post(path), 'SCOPE_CHANGED')
        await state.db_call(db.set_meta, 'tl_target_language', 'chinese')
        # 禁用只读前文，这样请求出现的每个原文都应是翻译目标。
        options = await client.put(client.project + '/translate-options', json={'context_lines': 0, 'expected_revision': 0})
        assert options.raise_for_status().json()['context_lines'] == 0
        with ThreadingHTTPServer(('127.0.0.1', 0), Model) as model:
            model.calls = []
            thread = threading.Thread(target=model.serve_forever, daemon=True)
            thread.start()
            try:
                res = await client.post('configs', json=dict(name='fixture', provider='custom',
                                        api_base=f'http://127.0.0.1:{model.server_port}/v1',
                                        api_key='fixture-only', model='mock',
                                        max_context=32768, max_tokens=4096))
                res.raise_for_status()
                (await client.post('configs/fixture/activate', json={})).raise_for_status()
                first = (await client.post(path)).raise_for_status().json()['job_id']
                await wait_job(client, first, 'failed')
                retry = (await client.post('jobs/' + first + '/resume')).raise_for_status().json()['job_id']
                await wait_job(client, retry, 'succeeded')
                assert (await client.post(path)).json()['job_id'] is None
                assert len(model.calls) == 2
                assert model.calls[0]['messages'] == model.calls[1]['messages']
                sent = json.dumps(model.calls[0]['messages'])
                assert 'Harbor 3' in sent
                assert all(f'Harbor {i}' not in sent for i in (1, 2, 4))
                result = (await client.get(client.project + '/texts/ui?size=100')).json()['rows']
                assert {r['id']: r['translated_text'] for r in result if r['translated_text']} == {
                    2: '人工', 3: '港口一'}
            finally:
                model.shutdown()
                thread.join(timeout=3)


async def test_unknown_scope_missing_event_and_missing_job(tmp_path):
    async with running_project(tmp_path) as (client, state):
        for suffix in ('', '/events'):
            assert (await client.get('jobs/absent' + suffix)).status_code == 404
        conflict(await client.post('jobs/absent/cancel'), 'NOT_CANCELLABLE')
        conflict(await client.post('jobs/absent/answer', json={'question_id': 'x', 'answer': {}}),
                 'STALE_QUESTION')
        old = state.app_db.create_job('texts.translate-all.ui', '旧版本', {}, project='sample',
                                      project_id=state.workspace_id, generation=state.generation)
        state.app_db.update_job(old, status='failed', stage='断电', progress=.42)
        conflict(await client.post('jobs/' + old + '/resume'), 'NO_SCOPE')
        assert await replay(client, old) == [{'seq': 1, 'status': 'failed', 'stage': '断电', 'progress': .42}]
        assert not (await client.get('jobs?active=true')).json()


async def test_single_translation_conflict_and_manual_edit_during_inference(tmp_path, monkeypatch):
    async with running_project(tmp_path) as (client, state):
        url = client.project + '/texts/'
        conflict(await client.post(url + 'ui/1/translate'), 'NO_TRANSLATOR')
        config = dict(name='offline', provider='custom', api_base='http://127.0.0.1:1/v1',
                      api_key='fixture-only', model='mock', max_context=32768, max_tokens=4096)
        (await client.post('configs', json=config)).raise_for_status()
        (await client.post('configs/offline/activate', json={})).raise_for_status()
        (await client.put(client.project + '/translate-options', json={'context_lines': 0, 'expected_revision': 0})).raise_for_status()

        entered = threading.Event()
        release = threading.Event()

        def translate(text, **options):
            if text == 'Welcome 1':
                entered.set()
                assert release.wait(10)
            return '模型译文', []

        def translate_ui(text, **options):
            return ('港口', []) if text == 'Harbor 1' else ('', [])

        translator = state.translation_service.translator
        monkeypatch.setattr(translator, 'translate_text', translate)
        monkeypatch.setattr(translator, 'translate_ui', translate_ui)
        assert (await client.post(url + 'ui/999/translate')).status_code == 404
        assert (await client.post(url + 'ui/1/translate')).json()['translated_text'] == '港口'
        failure = await client.post(url + 'ui/2/translate')
        assert failure.status_code == 502 and failure.headers['x-error-id']
        assert failure.json()['error']['code'] == 'TRANSLATE_FAILED'

        pending = asyncio.create_task(client.post(url + 'dialogue/1/translate'))
        try:
            assert await asyncio.to_thread(entered.wait, 5)
            conflict(await client.post(url + 'dialogue/1/translate'), 'JOB_ACTIVE')
            (await client.patch(url + 'dialogue/1', json=await text_edit(client, 'dialogue', 1, '人工保留'))).raise_for_status()
        finally:
            release.set()
            outcome = await pending
        assert outcome.raise_for_status().json()['translated_text'] == '人工保留'
        page = await client.post(url + 'dialogue/translate-page', json={'size': 1, 'character': 'a1'})
        assert page.json()['job_id'] is None
        assert (await client.post(url + 'dialogue/2/translate')).json()['translated_text'] == '模型译文'
        rows = (await client.get(url + 'dialogue?size=2')).json()['rows']
        assert [row['translated_text'] for row in rows] == ['人工保留', '模型译文']


@pytest.mark.parametrize('stop_preparing', [True, False])
async def test_all_names_preparation_then_live_output(tmp_path, monkeypatch, stop_preparing):
    """全量入口区分本地准备和模型输出。第二个角色复用词频，普通停止仍收完本次请求。"""
    import line_sampling

    scans = []
    started, proceed = threading.Event(), threading.Event()
    finish = threading.Event()
    background = line_sampling.corpus_background

    def scan(rows, **kwargs):
        scans.append(len(rows))
        started.set()
        assert proceed.wait(10)
        return background(rows, **kwargs)

    class NamesModel(Model):
        def reply(self, req):
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.end_headers()
            for part in ['【人名翻译】\n中文名：安娜', '\n性格特点：沉稳', '']:
                event = dict(id='test', model='mock', created=0, object='chat.completion.chunk',
                             choices=[dict(index=0, delta=dict(content=part),
                                           finish_reason=None if part else 'stop')])
                self.wfile.write(('data: ' + json.dumps(event) + '\n\n').encode())
                self.wfile.flush()
                if len(self.server.calls) == 2 and '中文名' in part:
                    assert finish.wait(10)
            self.wfile.write(b'data: [DONE]\n\n')

    monkeypatch.setattr(line_sampling, 'corpus_background', scan)
    async with running_project(tmp_path) as (client, state):
        with ThreadingHTTPServer(('127.0.0.1', 0), NamesModel) as model:
            model.calls = []
            threading.Thread(target=model.serve_forever, daemon=True).start()
            try:
                (await client.post('configs', json=dict(name='local', provider='custom', model='mock',
                    api_key='fixture', api_base=f'http://127.0.0.1:{model.server_port}/v1',
                    max_context=32768, max_tokens=4096))).raise_for_status()
                (await client.post('configs/local/activate')).raise_for_status()
                ident = (await client.post(client.project + '/names/translate-all',
                         json={'mode': 'both'})).raise_for_status().json()['job_id']
                job = state.jobs.get(ident)
                assert await asyncio.to_thread(started.wait, 5)
                stage = (await client.get('jobs/' + ident)).json()['stage']
                assert '统计' in stage and '词频' in stage and '1/65' in stage
                assert not model.calls and job.get_activity_snapshot() is None
                if stop_preparing:
                    (await client.post('jobs/' + ident + '/cancel')).raise_for_status()
                    proceed.set()
                    await wait_job(client, ident, 'cancelled')
                    assert not model.calls
                    assert not any(r['cn_name'] for r in await state.db_call(state.db.get_characters))
                    return
                proceed.set()
                async with asyncio.timeout(15):
                    while len(model.calls) < 2 or '安娜' not in (job.get_activity_snapshot() or {}).get('text', ''):
                        await asyncio.sleep(.01)
                assert scans == [65]
                assert all(req['stream'] for req in model.calls)
                assert '2/65' in (await client.get('jobs/' + ident)).json()['stage']
                (await client.post('jobs/' + ident + '/cancel')).raise_for_status()
                finish.set()
                await wait_job(client, ident, 'cancelled')
                assert len(model.calls) == 2 and job.get_activity_snapshot() is None
                rows = await state.db_call(state.db.get_characters)
                assert len([r for r in rows if r['cn_name'] == '安娜' and r['profile_json']]) == 2
            finally:
                proceed.set()
                finish.set()
                model.shutdown()


async def test_live_names_stream_only_during_request(tmp_path, monkeypatch):
    from server.api.jobs import job_events
    from llm_client import get_request_context

    # 故意拉长普通任务轮询，确保流式输出不依赖数据库下一次轮询。
    monkeypatch.setattr('server.api.jobs._DB_POLL_INTERVAL', 10)
    release = asyncio.Event()
    ready = asyncio.Event()

    async def body(job):
        emit = get_request_context()['on_activity']
        await asyncio.to_thread(emit, dict(kind='waiting', request_id='n', seq=1))
        ready.set()
        await release.wait()

    async with running_project(tmp_path) as (client, state):
        job = state.jobs.create('names.translate-all.name', '批量译名', {'_project': 'sample'}, body)
        await ready.wait()
        stream = (await job_events(job.id, state=state)).body_iterator
        assert json.loads((await anext(stream))['data'])['kind'] == 'waiting'
        start = await anext(stream)
        assert start['event'] == 'log' and json.loads(start['data'])['category'] == 'start'
        try:
            # 在进度的数据库轮询间隙，模型线程送出首个片段，订阅方应立即收到。
            read = asyncio.create_task(anext(stream))
            await asyncio.sleep(.02)
            await asyncio.to_thread(job.make_activity_callback(),
                                    dict(kind='content', request_id='n', seq=2, text='安'))
            event = await asyncio.wait_for(read, 2)
            assert event['event'] == 'activity' and json.loads(event['data'])['text'] == '安'
            emit = job.make_activity_callback()
            await asyncio.to_thread(emit, dict(kind='content', request_id='n', seq=3, text='娜'))
            second = await asyncio.wait_for(anext(stream), 2)
            assert json.loads(second['data'])['text'] == '安娜'
            await asyncio.to_thread(emit, dict(kind='done', request_id='n', seq=4))
            clear = await asyncio.wait_for(anext(stream), 2)
            assert json.loads(clear['data'])['kind'] == 'clear'
            assert not job.done and job.get_activity_snapshot() is None
        finally:
            release.set()
            await stream.aclose()
        await wait_job(client, job.id, 'succeeded')
        assert job.get_activity_snapshot() is None
        assert '安' not in str(await replay(client, job.id))


@pytest.mark.parametrize('mode', ['finish', 'abort', 'escalate'])
async def test_stop_paid_batch_during_first_response(tmp_path, monkeypatch, mode):
    """在真实 HTTP 请求到达、模型尚未返回时停止。强停必须在放行前终结。"""
    started, release, resume_stream = threading.Event(), threading.Event(), threading.Event()

    class SlowModel(Model):
        def chunk(self, delta, finish=None):
            data = dict(id='slow', model='mock', created=0, object='chat.completion.chunk',
                        choices=[dict(index=0, delta=delta, finish_reason=finish)])
            self.wfile.write(('data: ' + json.dumps(data) + '\n\n').encode())
            self.wfile.flush()

        def reply(self, req):
            started.set()
            try:
                if mode == 'abort':
                    if release.wait(12):
                        super().reply(req)
                    return
                self.send_response(200)
                self.send_header('Content-Type', 'text/event-stream')
                self.end_headers()
                self.chunk(dict(role='assistant', content='港口'))
                if not resume_stream.wait(12):
                    return
                self.chunk(dict(content='一'))
                if release.wait(12):
                    args = dict(translations=[dict(id=1, translation='港口一')], terms=[])
                    tool = dict(index=0, id='t', type='function',
                                function=dict(name='submit_translations', arguments=json.dumps(args)))
                    self.chunk(dict(tool_calls=[tool]), 'tool_calls')
                    self.wfile.write(b'data: [DONE]\n\n')
            except OSError:
                pass  # 主动关闭的客户端

    async with running_project(tmp_path) as (client, state):
        with ThreadingHTTPServer(('127.0.0.1', 0), SlowModel) as model:
            model.calls = [None]  # 跳过 smoke 夹具故意返回的首个 401
            threading.Thread(target=model.serve_forever, daemon=True).start()
            try:
                (await client.post('configs', json=dict(name='slow', provider='custom', model='mock',
                    api_key='fixture', api_base=f'http://127.0.0.1:{model.server_port}/v1',
                    max_context=32768, max_tokens=4096))).raise_for_status()
                (await client.post('configs/slow/activate')).raise_for_status()
                (await client.get(client.project)).raise_for_status()

                async def one_per_batch(self, items, *args, **kwargs):
                    return items[:1]

                monkeypatch.setattr(type(state.translation_service), 'plan_next_batch', one_per_batch)
                ident = (await client.post(client.project + '/texts/ui/translate-selected',
                    json={'project': 'sample', 'ids': [1, 2]})).raise_for_status().json()['job_id']
                assert await asyncio.to_thread(started.wait, 5)
                url = f'jobs/{ident}/cancel'
                job = state.jobs.get(ident)
                if mode != 'abort':
                    async with asyncio.timeout(4):
                        while (job.get_activity_snapshot() or {}).get('text') != '港口':
                            await asyncio.sleep(.02)
                    snapshot = job.get_activity_snapshot()
                    (await client.post(url)).raise_for_status()
                    assert job.get_activity_snapshot() == snapshot
                    resume_stream.set()
                    async with asyncio.timeout(4):
                        while (job.get_activity_snapshot() or {}).get('text') != '港口一':
                            await asyncio.sleep(.02)
                    assert job.get_activity_snapshot()['request_id'] == snapshot['request_id']
                    assert (await client.get('jobs/' + ident)).json()['status'] == 'running'
                if mode == 'finish':
                    release.set()
                else:
                    (await client.post(url + '?immediate=true')).raise_for_status()
                async with asyncio.timeout(4):
                    await wait_job(client, ident, 'cancelled')
                assert job.get_activity_snapshot() is None
                rows = (await client.get(client.project + '/texts/ui?size=100')).json()['rows']
                saved = {r['id']: r['translated_text'] for r in rows if r['translated_text']}
                assert saved == ({1: '港口一'} if mode == 'finish' else {})
                assert len(model.calls) == 2
                events = await replay(client, ident)
                stops = [e['immediate'] for e in events if 'immediate' in e]
                assert stops == {'finish': [False], 'abort': [True], 'escalate': [False, True]}[mode]
            finally:
                resume_stream.set()
                release.set()
                await asyncio.to_thread(model.shutdown)


async def test_open_during_dedicated_local_scan_keeps_other_job_guards(tmp_path):
    async with running_project(tmp_path) as (client, state):
        gate = asyncio.Event()

        async def scan(job):
            db = await state.run_sync(state.project_manager.open_project, 'sample')
            try:
                await gate.wait()
                return {'count': (await state.run_sync(db.get_dialogue_count))['total']}
            finally:
                await state.run_sync(db.close)

        task = state.jobs.create('embedded.auto', 'scan', {'name': 'sample'}, scan)
        try:
            opened = await client.post('sessions', json={'name': 'sample'})
            assert opened.status_code == 200
            assert opened.json()['name'] == 'sample'
            assert (await client.post('projects/sample/update', json={'game_dir': str(tmp_path)})).status_code == 409
            guard = state.jobs.create('translate.dialogue', 'translate', {}, lambda job: gate.wait())
            state.project_manager.create_project('other', '').close()
            other = (await client.post('sessions', json={'name': 'other'})).raise_for_status().json()
            assert other['name'] == 'other' and not guard.done
        finally:
            gate.set()
        await wait_job(client, guard.id, 'succeeded')
        await wait_job(client, task.id, 'succeeded')
        assert (await client.get(client.project)).json()['current_project'] == 'sample'
