"""复核窗口必须只访问提问任务的候选和项目。"""
import asyncio
import threading
from types import SimpleNamespace

import pytest

from live_app import running, wait_job
from test_scheduled_local import create, second_project


@pytest.mark.parametrize('scheduled', [True, False])
async def test_embedded_review_scope(tmp_path, monkeypatch, scheduled):
    async with running(tmp_path) as (client, state):
        second_project(state)
        options = {'skip_ai_prescreen': True}
        if scheduled:
            tid = await create(client, 'embedded.scan', project='second', params=options)
            start = await client.post(f'scheduled/{tid}/run-now')
        else:
            await state.open_project('second')
            start = await client.post('current/embedded/scan', json=options)
        jid = start.raise_for_status().json()['job_id']
        job = await wait_job(client, jid, 'waiting_input', 'failed')
        question = job['question']
        qid = question['question_id']
        rid = question['payload']['rows'][0]['id']
        root = f'current/embedded/review/{jid}/{qid}/rows/{rid}'
        rt = state._scheduled_runtimes[jid] if scheduled else state
        calls = []

        def verdict(screener, batch):
            from llm_client import get_request_context
            calls.append((screener.translator, get_request_context()['job_id']))
            return {0: (False, 'mock verdict', '', '')}

        monkeypatch.setattr('ai_screener.AIScreener._refine_batch', verdict)
        monkeypatch.setattr(rt, 'translator', SimpleNamespace(config=None))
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
            response = await client.post(root + '/refine')
            assert response.raise_for_status().json()['ai_keep'] == 0
            assert calls == [(rt.translator, jid)]
            assert rt.db.get_embedded_candidate(rid)['ai_reason'] == 'mock verdict'
        finally:
            state.jobs.cancel(jid)
            await wait_job(client, jid, 'cancelled')
        assert (await client.get(root + '/snippet')).status_code == 409
        assert (await client.post(root + '/refine')).status_code == 409
        assert len(calls) == 1


@pytest.mark.parametrize('aborted', [False, True])
async def test_cancel_scheduled_review_drops_inflight_verdict(tmp_path, monkeypatch, aborted):
    async with running(tmp_path) as (client, state):
        second_project(state)
        tid = await create(client, 'embedded.scan', project='second',
                           params={'skip_ai_prescreen': True})
        await state.close_project()
        response = await client.post(f'scheduled/{tid}/run-now')
        jid = response.raise_for_status().json()['job_id']
        job = await wait_job(client, jid, 'waiting_input', 'failed')
        qid = job['question']['question_id']
        rid = job['question']['payload']['rows'][0]['id']
        root = f'current/embedded/review/{jid}/{qid}/rows/{rid}'
        rt = state._scheduled_runtimes[jid]
        assert (await client.get(root + '/snippet')).status_code == 200
        monkeypatch.setattr(rt, 'translator', None)
        assert (await client.post(root + '/refine')).json()['error']['code'] == 'NO_TRANSLATOR'
        monkeypatch.setattr(rt, 'translator', SimpleNamespace(config=None))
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
            assert (await client.post(root + '/refine')).status_code == 409
            answer = await client.post(f'jobs/{jid}/answer',
                                       json={'question_id': qid, 'answer': {'action': 'cancel'}})
            assert answer.status_code == 409
        finally:
            state.jobs.cancel(jid)
            finish.set()
        assert (await request).status_code == 409
        await wait_job(client, jid, 'cancelled')
        db = state.project_manager.open_project('second')
        try:
            assert db.get_embedded_candidate(rid)['ai_reason'] != 'late verdict'
        finally:
            db.close()
