"""复核窗口必须只访问提问任务的候选和项目。"""
import asyncio
import threading
from types import SimpleNamespace

import pytest

from live_app import running_project, wait_job
from test_names_batch import configure
from test_scheduled_local import create, second_project


@pytest.mark.parametrize('scheduled', [True, False])
async def test_embedded_review_scope(tmp_path, monkeypatch, scheduled):
    from llm_client import get_request_context
    from services.embedded_pipeline import EmbeddedPipeline

    frozen = []
    screen = EmbeddedPipeline.screen_undecided

    async def capture(pipe, *args, **kwargs):
        frozen.append((pipe.translator, get_request_context().copy()))
        return await screen(pipe, *args, **kwargs)

    monkeypatch.setattr(EmbeddedPipeline, 'screen_undecided', capture)
    async with running_project(tmp_path) as (client, state):
        second_project(state)
        await configure(client)
        options = {'skip_ai_prescreen': True}
        if scheduled:
            tid = await create(client, 'embedded.scan', project='second', params=options)
            start = await client.post(f'scheduled/{tid}/run-now')
        else:
            tab = (await client.post('sessions', json={'name': 'second'})).raise_for_status().json()
            sid = tab['sid']
            start = await client.post(f'sessions/{sid}/embedded/scan', json=options)
        jid = start.raise_for_status().json()['job_id']
        job = await wait_job(client, jid, 'waiting_input', 'failed')
        question = job['question']
        qid = question['question_id']
        rid = question['payload']['rows'][0]['id']
        root = f'jobs/{jid}/questions/{qid}/embedded/rows/{rid}'
        rt = state._scheduled_runtimes[jid] if scheduled else state.workspaces.sessions[sid].runtime
        wrong = client.project + '/' + root
        assert (await client.get(wrong + '/snippet')).status_code == 409
        assert (await client.post(wrong + '/refine')).status_code == 409
        calls = []

        def verdict(screener, batch):
            calls.append((screener.translator, get_request_context().copy()))
            return {0: (False, 'mock verdict', '', '')}

        monkeypatch.setattr('ai_screener.AIScreener._refine_batch', verdict)
        await rt.db_call(rt.db.set_meta, 'prompt_overrides', '{"ui.system":"new template"}')
        try:
            data = (await client.get(root + '/snippet')).raise_for_status().json()
            assert 'Synthetic label' in data['lines'][1]['text']
            for stale in (root.replace(qid, 'old'), root + '9'):
                assert (await client.get(stale + '/snippet')).status_code == 409
                assert (await client.post(stale + '/refine')).status_code == 409
            if scheduled:
                with monkeypatch.context() as patch:
                    patch.delitem(state._scheduled_runtimes, jid)
                    assert (await client.post(root + '/refine')).status_code == 409
                assert not state.db.embedded_review(all_rows=True)
            assert not calls
            with monkeypatch.context() as patch:
                patch.setattr(rt, 'translator', SimpleNamespace(config=None))
                response = await client.post(root + '/refine')
            assert response.raise_for_status().json()['ai_keep'] == 0
            model, actual = calls[0]
            original, expected = frozen[0]
            assert model is original and original is not None
            assert actual['job_id'] == jid
            for key in ('prompt_layers', 'target_lang', 'template_locale', 'project_id',
                        'generation', 'cache_scope', 'scheduled', 'cancel_event'):
                assert actual[key] == expected[key]
            assert rt.db.get_embedded_candidate(rid)['ai_reason'] == 'mock verdict'
        finally:
            state.jobs.cancel(jid)
            await wait_job(client, jid, 'cancelled')
        assert (await client.get(root + '/snippet')).status_code == 409
        assert (await client.post(root + '/refine')).status_code == 409
        assert len(calls) == 1


@pytest.mark.parametrize('aborted,disconnect', [(False, False), (True, False), (False, True)])
async def test_cancel_scheduled_review_drops_inflight_verdict(tmp_path, monkeypatch, aborted, disconnect):
    async with running_project(tmp_path) as (client, state):
        second_project(state)
        await configure(client)
        tid = await create(client, 'embedded.scan', project='second',
                           params={'skip_ai_prescreen': True})
        (await client.delete(client.project)).raise_for_status()
        response = await client.post(f'scheduled/{tid}/run-now')
        jid = response.raise_for_status().json()['job_id']
        job = await wait_job(client, jid, 'waiting_input', 'failed')
        qid = job['question']['question_id']
        rid = job['question']['payload']['rows'][0]['id']
        root = f'jobs/{jid}/questions/{qid}/embedded/rows/{rid}'
        rt = state._scheduled_runtimes[jid]
        assert (await client.get(root + '/snippet')).status_code == 200
        started, finish = threading.Event(), threading.Event()

        def slow_verdict(screener, batch):
            started.set()
            assert finish.wait(10)
            if aborted:
                from llm_client import RequestCancelledError
                raise RequestCancelledError('cancelled')
            return {0: (False, 'late verdict', '', '')}

        monkeypatch.setattr('ai_screener.AIScreener._refine_batch', slow_verdict)
        request = asyncio.create_task(client.post(root + '/refine'))
        try:
            assert await asyncio.to_thread(started.wait, 5)
            if disconnect:
                request.cancel()
                await asyncio.sleep(0)
            assert (await client.post(root + '/refine')).status_code == 409
            answer = await client.post(f'jobs/{jid}/answer',
                                       json={'question_id': qid, 'answer': {'action': 'cancel'}})
            assert answer.status_code == 409
            state.jobs.cancel(jid)
            await asyncio.sleep(.05)
            assert not state.jobs.get(jid).done and rt.db.connected
        finally:
            state.jobs.cancel(jid)
            finish.set()
        if disconnect:
            with pytest.raises(asyncio.CancelledError):
                await request
        else:
            assert (await request).status_code == 409
        await wait_job(client, jid, 'cancelled')
        db = state.project_manager.open_project('second')
        try:
            assert db.get_embedded_candidate(rid)['ai_reason'] != 'late verdict'
        finally:
            db.close()


async def test_review_cannot_adopt_model_activated_after_local_scan(tmp_path, monkeypatch):
    async with running_project(tmp_path) as (client, state):
        second_project(state)
        tab = (await client.post('sessions', json={'name': 'second'})).raise_for_status().json()
        base = 'sessions/' + tab['sid']
        start = await client.post(base + '/embedded/scan', json={'skip_ai_prescreen': True})
        jid = start.raise_for_status().json()['job_id']
        try:
            job = await wait_job(client, jid, 'waiting_input')
            qid = job['question']['question_id']
            rid = job['question']['payload']['rows'][0]['id']
            rt = state.workspaces.sessions[tab['sid']].runtime
            monkeypatch.setattr(rt, 'translator', SimpleNamespace(config=None))
            monkeypatch.setattr('ai_screener.AIScreener._refine_batch',
                                lambda *args: {0: (False, 'unexpected', '', '')})
            path = f'{base}/jobs/{jid}/questions/{qid}/embedded/rows/{rid}/refine'
            response = await client.post(path)
            assert response.status_code == 409 and response.json()['error']['code'] == 'NO_TRANSLATOR'
            assert rt.db.get_embedded_candidate(rid)['ai_reason'] != 'unexpected'
        finally:
            state.jobs.cancel(jid)
            await wait_job(client, jid, 'cancelled')
