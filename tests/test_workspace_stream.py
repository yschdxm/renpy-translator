"""工作区只向订阅窗口发送瞬时活动，重连按独立序号补查。"""
import asyncio
import json

from live_app import running
from server.api import system
from server.appdb import AppDatabase


async def test_stream_subscription_scope_and_tail(tmp_path):
    async with running(tmp_path) as (client, state):
        hold = asyncio.Event()
        stream = (await system.app_events(state, workspace=True)).body_iterator
        other = (await system.app_events(state, workspace=True)).body_iterator
        async with asyncio.timeout(3):
            token = json.loads((await anext(stream))['data'])['stream']
            await anext(other)
            job = state.jobs.create('example', 'test', {}, lambda _: hold.wait())
            try:
                assert (await anext(stream))['event'] == 'job'
                assert (await anext(other))['event'] == 'job'
                async def select(ids, revision):
                    return await client.put('events/subscriptions', json={
                        'stream': token, 'revision': revision, 'ids': ids})
                assert (await select([job.id], 2)).status_code == 200
                await select([], 1)
                emit = job.make_activity_callback()
                emit(dict(seq=1, kind='thinking', text='one'))
                initial = await anext(stream)
                assert initial['event'] == 'activity'
                assert json.loads(initial['data'])['text'] == 'one'
                emit(dict(seq=2, kind='thinking', text='two'))
                tail = json.loads((await anext(stream))['data'])
                assert tail['text'] == 'onetwo'
                assert tail['version'] > json.loads(initial['data'])['version']
                await select([], 3)
                await select([job.id], 4)
                state.bus.publish('_app', dict(kind='app', data={'type': 'ping'}))
                assert (await anext(stream))['event'] == 'activity'
                assert (await anext(stream))['event'] == 'app'
                assert (await anext(other))['event'] == 'app'
                job.clear_activity()
                assert json.loads((await anext(stream))['data'])['kind'] == 'clear'
                job.emit_log('private')
                for client_stream in (other, stream):
                    item = await anext(client_stream)
                    assert item['event'] == 'job' and 'private' not in item['data']
                await select([], 5)
                emit(dict(seq=3, kind='content', text='ignored'))
                job.emit_progress(.6, 'progress')
                assert (await anext(stream))['event'] == 'job'
            finally:
                hold.set()
                await stream.aclose()
                await other.aclose()
            assert (await select([], 4)).status_code == 404


def test_startup_interruptions_scoped_by_generation(tmp_path):
    db = AppDatabase(tmp_path / 'app.db')
    try:
        db.create_job('a', 'app', {})
        db.create_job('p', 'project', {}, project_id='p', generation=3, owner_kind='project')
        assert db.mark_interrupted() == 2
        assert db.interrupted_for('p', 3) == 1
        assert db.interrupted_for('p', 4) == db.interrupted_for('other', 3) == 0
        assert db.mark_interrupted() == db.interrupted_for('p', 3) == 0
    finally:
        db.close()


async def test_overflow_and_failed_terminal_notification_recover(tmp_path, monkeypatch):
    async with running(tmp_path) as (_, state):
        stream = (await system.app_events(state, workspace=True)).body_iterator
        await anext(stream)
        state.bus.publish('_app', dict(kind='app', data={'type': 'ping'}))
        for _ in range(1000):
            state.bus.publish('_app', dict(kind='job', data={'job_id': 'old', 'overall': .6}))
        assert (await anext(stream))['event'] == 'gap'
        state.bus.publish('_app', dict(kind='app', data={'type': 'shutdown'}))
        assert [json.loads(event['data']).get('type') async for event in stream] == ['ping', 'shutdown']
        await stream.aclose()
        stream = (await system.app_events(state, workspace=True)).body_iterator
        await anext(stream)
        add = state.app_db.add_event

        def fail_terminal(ident, kind, data):
            if kind == 'status':
                raise OSError('simulated missing event')
            return add(ident, kind, data)

        monkeypatch.setattr(state.app_db, 'add_event', fail_terminal)
        task = state.jobs.create('sample', 'test', {}, lambda _: asyncio.sleep(0, {'private': 1}))
        try:
            async with asyncio.timeout(3):
                async for message in stream:
                    summary = json.loads(message['data'])
                    if summary.get('status') == 'succeeded':
                        assert 'private' not in message['data']
                        assert summary['job_id'] == task.id and summary['seq'] is None
                        assert state.app_db.get_job(task.id)['status'] == 'succeeded'
                        break
        finally:
            await stream.aclose()


async def test_scoped_stream_cannot_subscribe_to_another_project(tmp_path):
    async with running(tmp_path) as (client, state):
        tab = (await client.post('sessions', json={'name':'sample'})).json()
        async with state.workspaces.use(tab['sid'], False, False) as rt:
            stream = (await system.app_events(rt, workspace=True)).body_iterator
        gate = asyncio.Event()
        try:
            token = json.loads((await anext(stream))['data'])['stream']
            task = state.jobs.create('example', 'other', {}, lambda _: gate.wait())
            task.make_activity_callback()(dict(kind='thinking', text='unrelated'))
            assert state.bus.select(token, 1, {task.id})
            state.bus.publish('_app', dict(kind='app', data={'type':'shutdown'}))
            assert [event['event'] async for event in stream] == ['app']
        finally:
            gate.set()
            await stream.aclose()
