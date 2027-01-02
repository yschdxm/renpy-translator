"""译本选择的正文只属于当前待答问题，刷新、回放和跨项目访问均使用真实任务库。"""
import asyncio
import json
from types import SimpleNamespace

import pytest

from live_app import running, wait_job
from server.api import jobs


def choices(sample):
    return {'title': '选择译本', 'candidates': [
        {'id': '1', 'layer': 'xx', 'preview': [sample], 'count': 3},
        {'id': '2', 'layer': 'yy', 'preview': []},
        {'id': '3', 'layer': 'zz'},
    ]}


def stored(db, jid):
    with db._lock:
        row = db._conn.execute('SELECT * FROM jobs WHERE id=?', (jid,)).fetchone()
        events = db._conn.execute('SELECT * FROM job_events WHERE job_id=?', (jid,)).fetchall()
    return json.dumps([dict(row), *map(dict, events)], ensure_ascii=False)


async def questions(state, jid, count):
    stream = (await jobs.job_events(jid, state=state)).body_iterator
    found = []
    try:
        async with asyncio.timeout(4):
            async for event in stream:
                if event['event'] == 'question':
                    found.append(json.loads(event['data']))
                    if len(found) == count:
                        break
    finally:
        await stream.aclose()
    assert len(found) == count
    return found


@pytest.mark.parametrize('stop', ['answer', 'choice', 'cancel'])
async def test_preview_waiting_only(tmp_path, stop):
    async with running(tmp_path) as (client, state):
        sample = 'offline-candidate-secret'
        payload = choices(sample)
        job = state.jobs.create('project.create', '新项目', {'name': 'pending'},
                                lambda j: j.ask('confirm', payload))
        jid, db = job.id, state.app_db
        try:
            row = await wait_job(client, jid, 'waiting_input')
            q = row['question']
            assert q['payload'] == payload == choices(sample)
            assert sample not in stored(db, jid)
            clean = choices(sample)
            for candidate in clean['candidates']:
                candidate.pop('preview', None)
            assert db.get_job(jid)['question']['payload'] == clean
            assert [e['data']['payload'] for e in db.get_events(jid) if e['kind'] == 'question'] == [clean]
            payload['candidates'][0]['preview'].clear()
            refreshed = await client.get('jobs/' + jid)
            assert refreshed.json()['question'] == q
            assert refreshed.headers['cache-control'] == 'no-store'
            for active in (False, True):
                response = await client.get('jobs', params={'active': active})
                assert response.headers['cache-control'] == 'no-store'
                rows = response.json()
                assert next(r for r in rows if r['id'] == jid)['question'] == q
            for cursor in (0, row['last_seq']):
                page, = (await client.get('jobs/events/replay', params={'cursor': f'{jid}:{cursor}'})).json()
                assert page['snapshot']['question'] == q
            event, = await questions(state, jid, 1)
            assert event['payload'] == q['payload']
            assert not job.try_answer('stale', {})
            assert (await jobs.get_job(jid, state))['question'] == q
            if stop == 'cancel':
                assert job.cancel()
            elif stop == 'choice':
                assert job.try_answer(q['question_id'], q['payload']['candidates'][0])
            else:
                assert job.try_answer(q['question_id'], {'id': '1', **q['payload']})
            # 回答/取消已接受，ask 的 finally 还没运行。
            assert sample not in str(jobs._snapshot(state, db.get_job(jid)))
            await wait_job(client, jid, 'cancelled' if stop == 'cancel' else 'succeeded')
            if stop != 'cancel':
                assert db.get_job(jid)['result']['id'] == '1'
            assert sample not in stored(db, jid)
            assert sample not in str(await questions(state, jid, 1))
            for path in ('jobs', 'jobs/' + jid, f'jobs/events/replay?cursor={jid}:0'):
                assert sample not in (await client.get(path)).raise_for_status().text
        finally:
            if not job.done:
                job.cancel()


async def test_previous_question_cannot_replay_current_preview(tmp_path):
    async with running(tmp_path) as (client, state):
        async def body(job):
            await job.ask('confirm', choices('first-private'))
            return await job.ask('confirm', choices('second-private'))

        job = state.jobs.create('project.update', '选择译本', {'name': 'sample'}, body)
        try:
            first = (await wait_job(client, job.id, 'waiting_input'))['question']
            assert job.try_answer(first['question_id'], {'id': '1'})
            async with asyncio.timeout(5):
                while not job._question_id or job._question_id == first['question_id']:
                    await asyncio.sleep(.01)
            earlier, current = await questions(state, job.id, 2)
            assert 'preview' not in earlier['payload']['candidates'][0]
            assert current['payload'] == choices('second-private')
            assert current['question_id'] == job._question_id
            assert 'private' not in stored(state.app_db, job.id)
        finally:
            job.cancel()


async def test_same_question_id_in_different_projects(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        state.project_manager.create_project('second', '').close()
        monkeypatch.setattr('server.jobs.registry.uuid', SimpleNamespace(
            uuid4=lambda: SimpleNamespace(hex='abcd1234')))
        active = []
        try:
            for name in ('sample', 'second'):
                tab = (await client.post('sessions', json={'name': name})).raise_for_status().json()
                async with state.workspaces.use(tab['sid'], False, True):
                    job = state.jobs.create('project.update', '选择译本', {'name': name},
                                            lambda j, n=name: j.ask('confirm', choices(n + '-private')))
                active.append((job, tab['sid'], name))
                await wait_job(client, job.id, 'waiting_input')
            cursor = ','.join(job.id + ':0' for job, _, _ in active)
            for job, sid, name in active:
                prefix = f'sessions/{sid}/jobs'
                other = next(j for j, _, _ in active if j is not job)
                assert (await client.get(prefix + '/' + other.id)).status_code == 404
                page, = (await client.get(prefix + '/events/replay', params={'cursor': cursor})).json()
                assert page['id'] == job.id
                assert page['snapshot']['question']['payload'] == choices(name + '-private')
                assert 'private' not in stored(state.app_db, job.id)
        finally:
            for job, _, _ in active:
                job.cancel()


async def test_historical_question_not_restored_without_live_handle(tmp_path):
    async with running(tmp_path) as (client, state):
        db = state.app_db
        jid = db.create_job('project.create', '旧记录', {})
        db.add_event(jid, 'question', {'question_id': 'old', 'type': 'confirm',
                                       'payload': choices('obsolete-preview')})
        db.update_job(jid, status='interrupted')
        old, = await questions(state, jid, 1)
        assert 'obsolete-preview' not in str(old)
        assert old['payload']['candidates'][0]['layer'] == 'xx'
