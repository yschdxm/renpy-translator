"""多项目共用真实注册表，只有主页可跨项目处理任务。"""
import asyncio
import json
import sqlite3

import pytest

from live_app import running, wait_job
from server.api import jobs, system
from server.appdb import AppDatabase
from server.jobs import EventBus, JobRegistry
from server.jobs.progress import stage_fields


async def test_two_tabs_home_and_schedule_use_frozen_owner(tmp_path):
    async with running(tmp_path) as (client, state):
        state.project_manager.create_project('second', '').close()
        a, b = [(await client.post('sessions', json={'name': name})).raise_for_status().json()
                for name in ('sample', 'second')]
        first, second = (f"sessions/{tab['sid']}/" for tab in (a, b))
        async with state.workspaces.use(b['sid'], False, False) as rt:
            stream = (await system.app_events(rt)).body_iterator
        gate = asyncio.Event()
        other = state.jobs.create('sample', '私有', {'_project': 'sample'}, lambda _: gate.wait())
        async with state.workspaces.use(b['sid'], False, True):
            job = state.jobs.create('example', '检查', {}, lambda j: j.ask('confirm', {'id': 1}))
        try:
            row = await wait_job(client, job.id, 'waiting_input')
            assert (row['project'], row['project_id'], row['generation']) == (
                'second', b['project_id'], b['generation'])
            assert state.workspaces.sessions[a['sid']].runtime.current_project == 'sample'
            async with asyncio.timeout(2):
                notice = json.loads((await anext(stream))['data'])
                assert notice['job_id'] == job.id
            old = state.app_db.create_job('x', '旧代次', {}, project='second',
                                          project_id=b['project_id'], generation=b['generation'] - 1)
            state.app_db.update_job(old, status='failed')
            path = 'jobs/' + job.id
            for url in (first + path, first + path + '/events', second + 'jobs/' + old):
                assert (await client.get(url)).status_code == 404
            assert (await client.get(first + 'jobs?project_id=' + b['project_id'])).json() == []
            assert (await client.post(first + path + '/cancel')).status_code == 404
            assert [i['id'] for i in (await client.get(second + 'jobs')).json()] == [job.id]
            active = (await client.get(second.rstrip('/'))).raise_for_status().json()['active_jobs']
            assert [i['id'] for i in active] == [job.id]
            answer = dict(question_id=row['question']['question_id'], answer={'ok': True})
            responses = await asyncio.gather(*(client.post(base + path + '/answer', json=answer)
                                               for base in ('', second)))
            assert sorted(r.status_code for r in responses) == [200, 409]
            await wait_job(client, job.id, 'succeeded')
            assert 'event: status' in (await client.get(second + path + '/events')).text
            tid = state.app_db.add_scheduled_task(dict(name='计划', kind='embedded.auto',
                project='second', schedule_type='delay', schedule={'minutes': 5}))
            task = state.app_db.get_scheduled_task(tid)
            with state.jobs.reserve('scheduler.start', '计划', 'second',
                                    before_create=lambda jid: (task, {'last_job_id': jid})):
                scheduled = state.jobs.create('embedded.auto', '扫描', {}, lambda _: asyncio.sleep(0))
            saved = await wait_job(client, scheduled.id, 'succeeded')
            assert saved['project_id'] == b['project_id'] and saved['schedule_id'] == tid
        finally:
            gate.set()
            await stream.aclose()
            if not job.done:
                state.jobs.cancel(job.id)
            await wait_job(client, other.id, 'succeeded')


@pytest.mark.parametrize('action', ['answer', 'cancel'])
async def test_scoped_waiting_job_and_home(tmp_path, action):
    async with running(tmp_path) as (client, state):
        state.project_manager.create_project('second', '').close()
        owner, other = [(await client.post('sessions', json={'name': name})).raise_for_status().json()
                        for name in ('sample', 'second')]

        async def ask(job):
            return await job.ask('confirm', {'count': 1})

        async with state.workspaces.use(owner['sid'], False, True):
            job = state.jobs.create('embedded.scan', '选择', {'name': 'unrelated'}, ask)
        try:
            row = await wait_job(client, job.id, 'waiting_input')
            assert row['project'] == 'sample' and row['cancellable']
            assert (row['project_id'], row['generation']) == (owner['project_id'], owner['generation'])
            payload = dict(question_id=row['question']['question_id'], answer={'ok': True})
            (await client.delete('sessions/' + owner['sid'])).raise_for_status()
            scoped = f"sessions/{other['sid']}/jobs"
            assert (await client.get(scoped)).raise_for_status().json() == []
            for method, suffix in [('GET', ''), ('GET', '/events'), ('POST', '/cancel'),
                                   ('POST', '/resume'), ('POST', '/answer')]:
                # 越权事件流若误被打开，等待答复的任务不会自行结束。
                async with asyncio.timeout(5):
                    response = await client.request(method, f'{scoped}/{job.id}{suffix}',
                                                    json=payload if suffix == '/answer' else None)
                assert response.status_code == 404
                assert response.json()['error']['code'] == 'JOB_NOT_FOUND'
            path = f'jobs/{job.id}/'
            assert (await client.get('home/jobs')).status_code == 404
            assert (await client.get('home/jobs/' + job.id)).status_code == 404
            assert (await client.post('home/' + path + action, json=payload)).status_code == 404
            assert not job.cancel_event.is_set()
            assert (await client.get('jobs/' + job.id)).json()['question'] == row['question']
            response = await client.post(path + action, json=payload if action == 'answer' else None)
            assert response.raise_for_status().json() == {'ok': True}
            assert (await client.post(path + 'answer', json=payload)).status_code == 409
            result = await wait_job(client, job.id, 'cancelled' if action == 'cancel' else 'succeeded')
            assert not result['question'] and not result['cancellable']
        finally:
            if not job.done:
                state.jobs.cancel(job.id)


async def test_identity_before_limit_and_reopen(tmp_path):
    async with running(tmp_path) as (client, state):
        db = state.app_db
        ids = [db.create_job('x', name, {}, project=name, project_id=pid, generation=gen)
               for name, pid, gen in [('old', 'a', 1), ('same', 'a', 2), ('same', 'b', 1)]]
        db.create_job('unknown', '旧记录', {'name': 'same'})
        for i, ident in enumerate(reversed(ids[:2])):
            rows = (await client.get(f'jobs?project_id=a&offset={i}&limit=1')).raise_for_status().json()
            assert [r['id'] for r in rows] == [ident]
        for ident in ids:
            db.update_job(ident, status='failed')
        db.mark_interrupted()
    reopened = AppDatabase(tmp_path / 'data/app.db')
    try:
        assert [r['id'] for r in reopened.list_jobs(project_id='a', generation=2)] == [ids[1]]
        assert reopened.get_job(ids[0])['owner_kind'] == 'project'
    finally:
        reopened.close()


async def test_scheduled_owner_and_notification(tmp_path):
    async with running(tmp_path) as (_, state):
        state.project_manager.create_project('second', '').close()
        db = state.app_db
        tid = db.add_scheduled_task(dict(name='自动', kind='backup.verify', project='second',
                                         schedule_type='delay', schedule={'minutes': 60}))
        task = db.get_scheduled_task(tid)
        stream = (await system.app_events(state)).body_iterator
        filtered = (await system.app_events(state, project_id='elsewhere')).body_iterator
        with state.jobs.reserve('scheduler.start', '计划', 'second',
                                before_create=lambda jid: (task, {'last_job_id': jid})):
            job = state.jobs.create('backup.verify', 'private-label', {},
                                    lambda _: asyncio.sleep(0, {'private': 1}))
        try:
            async with asyncio.timeout(2):
                while not job.done:
                    await asyncio.sleep(0)
                row = db.get_job(job.id)
                assert row['project'] == 'second' and row['schedule_id'] == tid
                assert row['project_id'] == task['project_id'] and row['schedule_revision'] == task['revision']
                assert db.get_scheduled_task(tid)['last_job_id'] == job.id
                while True:
                    item = await anext(stream)
                    data = json.loads(item['data'])
                    assert item['event'] == 'job' and 'private' not in item['data']
                    assert data['job_id'] == job.id and data['project'] == 'second'
                    if data['seq'] == row['last_seq']:
                        assert data['status'] == 'succeeded'
                        break
                state.bus.publish(system.APP_CHANNEL, dict(kind='app', data={'type': 'shutdown'}))
                assert [ev['event'] async for ev in filtered] == ['app']
        finally:
            await stream.aclose()
            await filtered.aclose()


async def test_structured_progress_gap_and_cursor(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        monkeypatch.setattr('server.appdb.EVENT_KEEP', 3)
        async def body(job):
            job.emit_progress(.2, '接收', stage_id='receive', unit='bytes', completed=100)
            job.emit_stage('验证', stage_id='verify', unit='files', completed=0, total=2)
            job.emit_progress(.1, '验证', stage_id='verify', unit='files', completed=2, total=2)
            raise ValueError('验证失败')

        job = state.jobs.create('test', '文件', {}, body)
        row = await wait_job(client, job.id, 'failed')
        assert row['stage_id'] == 'verify' and row['unit'] == 'files'
        assert row['overall'] == row['progress'] == .2
        assert row['completed'] == row['total'] == 2
        assert row['activity_version'] == job.activity_version
        events = state.app_db.get_events(job.id)
        assert events[-1]['seq'] == row['last_seq']
        assert events[-1]['data']['stage_revision'] == row['stage_revision']
        stream = (await jobs.job_events(job.id, state=state)).body_iterator
        gap, *rest = [item async for item in stream]
        assert gap['event'] == 'gap'
        info = json.loads(gap['data'])
        assert info['from_seq'] == 1 and info['to_seq'] == events[0]['seq'] - 1
        assert info['last_seq'] == row['last_seq']
        assert [json.loads(it['data'])['seq'] for it in rest] == [ev['seq'] for ev in events]
        assert rest[-1]['event'] == 'status'
        stream = (await jobs.job_events(job.id, after_seq=row['last_seq'], state=state)).body_iterator
        fallback, = [json.loads(ev['data']) async for ev in stream]
        assert fallback['status'] == 'failed' and fallback['last_seq'] == row['last_seq']
        assert fallback['stage_revision'] == row['stage_revision']
        assert 'seq' not in fallback


async def test_progress_unknown_total_and_activity_separate(tmp_path):
    db = AppDatabase(tmp_path / 'app.db')
    registry = JobRegistry(db, EventBus())
    try:
        async def body(job):
            job.emit_progress(.1, '接收', stage_id='receive', unit='bytes', completed=10)
            job.make_activity_callback()(dict(kind='waiting', seq=90))

        job = registry.create('test', '文件', {}, body)
        while not job.done:
            await asyncio.sleep(0)
        events = db.get_events(job.id)
        progress = next(ev['data'] for ev in events if ev['kind'] == 'progress')
        assert progress['total'] is None and progress['completed'] == 10
        assert progress['value'] == .1 and progress['text'] == '接收'
        assert not any(ev['kind'] == 'activity' for ev in events)
        assert db.get_job(job.id)['last_seq'] == len(events)
    finally:
        db.close()


def test_legacy_migration_watermark_and_transaction(tmp_path):
    path = tmp_path / 'app.db'
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE jobs(id TEXT PRIMARY KEY,kind TEXT,label TEXT,status TEXT,progress REAL,
            stage TEXT,payload_json TEXT,question_json TEXT,result_json TEXT,error TEXT,
            created_at TEXT,updated_at TEXT);
        CREATE TABLE job_events(job_id TEXT,seq INTEGER,kind TEXT,data_json TEXT,
                                PRIMARY KEY(job_id,seq));
        INSERT INTO jobs VALUES ('old','test','old','running',0,'','{"name":"sample"}',
                                 NULL,NULL,NULL,'1','1');
        INSERT INTO job_events VALUES ('old',11,'log','{}');
    """)
    conn.close()
    for _ in range(2):
        db = AppDatabase(path)
        row = db.get_job('old')
        assert row['last_seq'] == 11 and row['owner_kind'] == 'unknown'
        assert row['project'] == row['project_id'] == ''
        assert db.list_jobs(project='sample') == []
        with pytest.raises(TypeError):
            db.add_event('old', 'log', {'bad': object()})
        assert db.get_job('old')['last_seq'] == 11
        db.close()


async def test_internal_and_tail_gaps_do_not_reuse_sequence(tmp_path, monkeypatch):
    async with running(tmp_path) as (_, state):
        monkeypatch.setattr(jobs, '_DB_POLL_INTERVAL', .001)
        db = state.app_db
        jid = db.create_job('test', '文件', {})
        for _ in range(4):
            db.add_event(jid, 'log', {'text': 'log'})
        db.update_job(jid, status='failed')
        with db._lock, db._conn:
            db._conn.execute('DELETE FROM job_events WHERE job_id=? AND seq IN (2,4)', (jid,))
        stream = (await jobs.job_events(jid, state=state)).body_iterator
        events = [(it['event'], json.loads(it['data'])) async for it in stream]
        gaps = [info for kind, info in events if kind == 'gap']
        assert [(g['from_seq'], g['to_seq'], g['last_seq']) for g in gaps] == [(2, 2, 4), (4, 4, 4)]
        assert events[-1][1]['status'] == 'failed'
        assert db.add_event(jid, 'status', {'status': 'failed'}) == 5


async def test_publish_and_global_are_not_bound_to_active_tab(tmp_path):
    async with running(tmp_path) as (client, state):
        tab = (await client.post('sessions', json={'name': 'sample'})).raise_for_status().json()
        db = state.project_manager.create_project('target', '')
        db.set_meta_many({'translation_project_id': 'target-id', 'workspace_generation': '3'})
        db.close()
        async with state.workspaces.use(tab['sid'], False, True):
            sdk = state.jobs.create('settings.sdk-download', '下载', {}, lambda _: asyncio.sleep(0))
            await wait_job(client, sdk.id, 'succeeded')
            job = state.jobs.create('project.import', '导入', {'_project': '', '_operation_id': 'op'},
                                    lambda _: asyncio.sleep(0, {'project_name': 'target'}))
            assert state.app_db.get_job(job.id)['owner_kind'] == 'pending'
        row = await wait_job(client, job.id, 'succeeded')
        assert row['operation_id'] == 'op' and row['payload'] == {}
        assert (row['project'], row['project_id'], row['generation']) == ('target', 'target-id', 3)
        assert state.app_db.get_job(sdk.id)['owner_kind'] == 'application'
        assert (await client.get(f"sessions/{tab['sid']}/jobs")).json() == []


@pytest.mark.parametrize(('text', 'unit', 'done', 'total'), [
    ('正在复制文件... (2/9)', 'files', 2, 9),
    ('正在读取... (25 B)', 'bytes', 25, None),
    ('正在复制... (1.23/2.34 MiB)', 'bytes', None, None),
    ('已处理 3/7，已保存 2 条', 'items', 3, 7),
    ('本次生成 2/3 个平台包，失败 1 个', 'platforms', 2, 3),
])
def test_legacy_counters(text, unit, done, total):
    fields = stage_fields('task', text, '', '', None, None)
    assert (fields['unit'], fields['completed'], fields['total']) == (unit, done, total)


async def test_workspace_batch_replay_scopes_pages_and_recovers_gaps(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        tab = (await client.post('sessions', json={'name': 'sample'})).raise_for_status().json()
        url = f"sessions/{tab['sid']}/jobs/events/replay"
        db = state.app_db
        other = db.create_job('other', 'private', {}, project_id='elsewhere', generation=1)
        db.update_job(other, status='failed')
        monkeypatch.setattr('server.appdb.EVENT_KEEP', 70)
        async with state.workspaces.use(tab['sid'], False, True):
            async def body(job):
                for i in range(80):
                    job.emit_log(str(i))
                return await job.ask('confirm', {'count': 1})
            job = state.jobs.create('example', '记录', {}, body)
        try:
            row = await wait_job(client, job.id, 'waiting_input')
            job.make_activity_callback()(dict(kind='waiting', seq=10))
            response = await client.get(url, params={'cursor': f'{job.id}:0,{other}:0'})
            page, = response.raise_for_status().json()
            assert page['id'] == job.id and 'private' not in response.text
            assert page['gap'] and page['more'] and len(page['logs']) == 64
            assert page['snapshot']['question'] == row['question']
            assert page['activity'] is None  # 等待确认时不覆盖问题
            assert page['snapshot']['activity_version'] == job.activity_version
            last = page['next_seq']
            assert last == page['logs'][-1]['seq'] < row['last_seq']
            tail, = (await client.get(url, params={'cursor': f'{job.id}:{last}'})).json()
            assert not tail['gap'] and not tail['more']
            assert tail['logs'][0]['seq'] == last + 1
            assert tail['next_seq'] == row['last_seq']
            quiet, = (await client.get(url, params={'cursor': f"{job.id}:{row['last_seq']}"})).json()
            assert quiet['logs'] == [] and quiet['snapshot']['status'] == 'waiting_input'
            assert 'question' not in quiet['snapshot'] and 'payload' not in quiet['snapshot']
            assert (await client.get(url, params={'cursor': f'{job.id}:-1'})).status_code == 422
            assert (await client.get(url, params={'cursor': ','.join([job.id+':0']*17)})).status_code == 422
            (await client.post(f'jobs/{job.id}/cancel')).raise_for_status()
            await wait_job(client, job.id, 'cancelled')
            final, = (await client.get(url, params={'cursor': f'{job.id}:{last}'})).json()
            assert final['snapshot']['status'] == 'cancelled' and final['activity'] is None
        finally:
            if not job.done:
                state.jobs.cancel(job.id)
