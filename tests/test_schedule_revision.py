"""计划的持久绑定、过期命令、触发事务与模型选择。"""
from contextlib import closing

import pytest

from live_app import conflict, running
from server.appdb import AppDatabase
from server import scheduler


def plan(**fields):
    return dict(name='计划', kind='ui.hints-rebuild', project='sample',
                schedule_type='delay', schedule={'minutes': 45}) | fields


async def test_legacy_plan_paused_before_first_tick_and_cannot_rearm(tmp_path):
    with closing(AppDatabase(tmp_path / 'data/app.db')) as db:
        tid = db.add_scheduled_task(plan())
    async with running(tmp_path) as (client, state):
        saved = state.app_db.get_scheduled_task(tid)
        assert not saved['enabled'] and not saved['project_id'] and '身份' in saved['last_status']
        row, = (await client.get('scheduled')).json()['tasks']
        assert row['next_run_at'] is None and not row['target_available']
        url = f'scheduled/{tid}'
        assert (await client.put(url, json={'enabled': True, 'revision': row['revision']})).is_error
        assert (await client.post(url + '/run-now')).is_error
        assert state.app_db.get_scheduled_task(tid) == saved
        assert not state.app_db.list_jobs()


async def test_create_checks_identity_and_generation_at_insert(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        catalog = state.project_manager.catalog
        pid, gen = catalog.check('sample')
        db = state.app_db
        for target, version in [('unknown', gen), (pid, gen + 1)]:
            result = await client.post('scheduled', json=plan(project_id=target, generation=version))
            assert result.status_code == 409
        insert = db.add_scheduled_task

        def changed(task):
            with db._lock, db._conn as conn:
                conn.execute('UPDATE projects SET generation=generation+1 WHERE project_id=?', (pid,))
            return insert(task)

        monkeypatch.setattr(db, 'add_scheduled_task', changed)
        response = await client.post('scheduled', json=plan(project_id=pid, generation=gen))
        assert response.status_code == 409
        assert not db.list_scheduled_tasks()
        assert not db._conn.execute('SELECT * FROM project_schedule_targets').fetchall()


async def test_revision_rejects_aba_across_clients_and_trigger(tmp_path):
    async with running(tmp_path) as (client, state):
        pid, gen = state.project_manager.catalog.check('sample')
        result = await client.post('scheduled', json=plan(project_id=pid, generation=gen))
        tid = result.raise_for_status().json()['id']
        url = f'scheduled/{tid}'
        db = state.app_db
        initial = db.get_scheduled_task(tid)
        row, = (await client.get('scheduled')).json()['tasks']
        assert row['project_id'] == pid and row['revision'] == 1 and row['target_available']
        for rev, name in [(1, '新计划'), (2, '计划')]:
            (await client.put(url, json=dict(revision=rev, name=name))).raise_for_status()
        latest = db.get_scheduled_task(tid)
        assert latest == initial | dict(revision=3)
        conflict(await client.put(url, json=dict(revision=1, enabled=False)), 'SCOPE_CHANGED')
        conflict(await client.post(url + '/run-now?revision=1'), 'SCOPE_CHANGED')
        conflict(await client.delete(url + '?revision=1'), 'SCOPE_CHANGED')
        assert not db.create_job(initial['kind'], '过期', {}, project_id=pid, generation=gen,
                                 scheduled_start=lambda jid: (initial, dict(last_job_id=jid)))
        assert not db.list_jobs() and db.get_scheduled_task(tid) == latest
        bind = lambda jid: (latest, dict(last_job_id=jid))
        jid = db.create_job(latest['kind'], '触发', {}, project_id=pid, generation=gen, scheduled_start=bind)
        assert jid and not db.create_job(latest['kind'], '重复', {}, project_id=pid,
                                         generation=gen, scheduled_start=bind)
        assert db.get_scheduled_task(tid)['revision'] == 4
        assert db.get_job(jid)['schedule_id'] == tid and db.get_job(jid)['schedule_revision'] == 3
        (await client.delete(url + '?revision=4')).raise_for_status()
        assert not db.get_scheduled_task(tid)


@pytest.mark.parametrize('kind', ['texts.translate-all.ui', 'names.translate-all.both'])
async def test_scheduled_translation_does_not_refreeze_new_active_model(tmp_path, monkeypatch, kind):
    from config_manager import ModelConfig
    from dataclasses import replace
    from server.tasks.texts import _freeze_job_context

    async with running(tmp_path) as (_, state):
        selected = ModelConfig(name='first', model='one', api_base='http://127.0.0.1:1/v1',
                               api_key='fixture', max_context=32768, max_tokens=4096)
        assert state.config_manager.add_config(selected)
        assert state.config_manager.add_config(replace(selected, name='second', model='two'))
        db = state.app_db
        tid = db.add_scheduled_task(plan(kind=kind))
        seen = []

        async def switch(path):
            assert await state.config_call(lambda: state.config_manager.set_active('second'))
            state.quota.invalidate('first')

        async def inspect(rt, *args):
            service, _, owned = _freeze_job_context(rt)
            try:
                assert service.translator.config.model_revision == rt.translator.config.model_revision
                assert service.translator.config.quota_revision < state.quota.revision('first')
                seen.append((rt.translator.config.model, service.translator.config.model,
                             service.translator.config.cache_project))
            finally:
                if owned:
                    service.close()
            return {'job_id': None, 'message': '模拟完成'}

        monkeypatch.setattr(state.name_prep, 'wait_project_async', switch)
        monkeypatch.setattr('server.tasks.texts.start_translate_all', inspect)
        monkeypatch.setattr('server.tasks.names.start_names_all', inspect)
        result = await scheduler.fire(state, db.get_scheduled_task(tid))
        assert seen == [('one', 'one', 'sample')], result
        assert not db.list_jobs() and not state._scheduled_runtimes


def test_migrate_pre_revision_database_is_idempotent(tmp_path):
    import sqlite3

    path = tmp_path / 'app.db'
    with closing(AppDatabase(path)) as db:
        tid = db.add_scheduled_task(plan())
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute('DROP TRIGGER bump_schedule_revision')
        conn.execute('ALTER TABLE scheduled_tasks DROP COLUMN revision')
        conn.execute('DROP TABLE project_schedule_targets')
        conn.execute('DROP INDEX idx_schedule_trigger')
        conn.execute('ALTER TABLE jobs DROP COLUMN schedule_revision')
    with closing(AppDatabase(path)) as db:
        saved = db.get_scheduled_task(tid)
        assert not saved['enabled'] and saved['revision'] == 2 and not saved['project_id']
        assert db.list_scheduled_tasks(enabled_only=True) == []
    with closing(AppDatabase(path)) as db:
        assert db.get_scheduled_task(tid) == saved


async def test_replaced_disk_target_disabled_before_first_tick(tmp_path):
    from project_manager import ProjectManager
    from server.app import create_app

    async with running(tmp_path) as (_, state):
        pm = state.project_manager
        pm.create_project('target', '').close()
        tid = state.app_db.add_scheduled_task(plan(project='target'))
        before = state.app_db.get_scheduled_task(tid)
        pm.project_dir('target').rename(tmp_path / 'retained')
        ProjectManager().create_project('target', '').close()
    app = create_app(tmp_path)
    async with app.router.lifespan_context(app):
        state = app.state.app_state
        saved = state.app_db.get_scheduled_task(tid)
        assert not saved['enabled'] and saved['revision'] == before['revision'] + 1
        assert saved['project_id'] == before['project_id']
        assert not state.app_db.list_jobs()


async def test_cancel_during_model_construction_closes_runtime(tmp_path, monkeypatch):
    import asyncio
    import threading

    async with running(tmp_path) as (_, state):
        db = state.app_db
        tid = db.add_scheduled_task(plan())
        started, release = threading.Event(), threading.Event()
        opened = []
        build = state.project_runtime

        def construct(name):
            rt = build(name)
            opened.append(rt)
            started.set()
            assert release.wait(8)
            return rt

        monkeypatch.setattr(state, 'project_runtime', construct)
        task = asyncio.create_task(scheduler.fire(state, db.get_scheduled_task(tid)))
        try:
            assert await asyncio.to_thread(started.wait, 5)
            task.cancel()
            if state._config_lock.acquire(blocking=False):
                state._config_lock.release()
                pytest.fail('读取配置与撤销代次时应持有配置锁')
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert opened[0]._closed and not db.list_jobs()
        assert db.get_scheduled_task(tid)['revision'] == 1
        assert not state._scheduled_starting


@pytest.mark.parametrize('kind', ['texts.failed-retry.dialogue', 'texts.failed-retry.ui'])
async def test_legacy_retry_is_disabled_without_opening_target_or_changing_scope(tmp_path, monkeypatch, kind):
    from server.app import create_app

    legacy = plan(kind=kind, params={'chunk_size': 3})
    async with running(tmp_path) as (client, state):
        tid = state.app_db.add_scheduled_task(legacy)
    app = create_app(tmp_path)
    async with app.router.lifespan_context(app):
        import httpx
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url='http://127.0.0.1/api/') as client:
            state = app.state.app_state
            monkeypatch.setattr(state, 'project_runtime', lambda name: pytest.fail('旧失败列表不可定时重发'))
            data = (await client.get('scheduled')).json()
            assert kind not in data['kinds']
            saved, = data['tasks']
            assert not saved['enabled'] and not saved['target_available'] and '原任务' in saved['last_status']
            assert saved['params'] == legacy['params']
            url = f'scheduled/{tid}'
            assert (await client.post('scheduled', json=legacy)).status_code == 400
            assert (await client.put(url, json={'enabled': True})).is_error
            assert (await client.post(url + '/run-now')).is_error
            assert (await scheduler.fire(state, state.app_db.get_scheduled_task(tid)))['error']
            assert not state.app_db.list_jobs()
            (await client.delete(url + f"?revision={saved['revision']}")).raise_for_status()


@pytest.mark.parametrize('kind', ['ui.hints-rebuild', 'embedded.auto'])
async def test_window_deadline_inherited_by_job_and_worker_at_admission(tmp_path, monkeypatch, kind):
    from datetime import datetime
    from unittest.mock import Mock
    from live_app import wait_job
    from llm_client import get_request_context, RequestCancelledError
    from test_production_quota import client as model_client, result

    async with running(tmp_path) as (client, state):
        clock = Mock(wraps=datetime)
        clock.now.return_value = datetime(2026, 10, 17, 23, 59)
        monkeypatch.setattr(scheduler, 'datetime', clock)
        end = datetime(2026, 10, 18, 1)
        saved, sent = [], []

        async def body(job):
            ctx = await state.run_sync(get_request_context)
            saved.append((ctx.get('stop_at'), ctx['scheduled']))
            llm = model_client(state.quota, lambda **kw: sent.append(kw) or result(), project=ctx['project_id'])
            try:
                with monkeypatch.context() as patch:
                    patch.setattr('server.quota.time', Mock(time=lambda: end.timestamp()))
                    try:
                        await state.run_sync(llm.chat_completion, [])
                    except RequestCancelledError:
                        return
                    raise AssertionError('窗口已结束，模型传输不能获得准入')
            finally:
                llm.close()

        def launch(*args):
            return {'job_id': state.jobs.create(kind, '模拟', {}, body).id}

        async def hints(*args):
            return launch()

        monkeypatch.setattr('server.tasks.texts.start_hints_rebuild', hints)
        monkeypatch.setattr('server.tasks.scheduled_local.start_local_scan', launch)
        tid = state.app_db.add_scheduled_task(plan(kind=kind, schedule_type='window',
            schedule={'start': '22:00', 'end': '01:00'}, repeat_policy='daily'))
        await scheduler.schedule_tick(state)
        jid = state.app_db.get_scheduled_task(tid)['last_job_id']
        await wait_job(client, jid, 'succeeded', 'failed')
        assert saved == [(end, True)]
        assert state.app_db.get_job(jid)['status'] == 'succeeded'
        assert not sent and not state.quota.ledger()['total']
        assert 'stop_at' not in get_request_context()


async def test_legacy_name_reused_between_lookup_and_reservation(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        pm = state.project_manager
        pm.create_project('reused', '').close()
        run_sync = state.run_sync
        changed = False

        async def intercept(fn, *args, **kwargs):
            nonlocal changed
            result = await run_sync(fn, *args, **kwargs)
            if fn == pm.catalog.resolve and not changed:
                changed = True
                assert pm.delete_project('reused')
                pm.create_project('reused', '').close()
            return result

        monkeypatch.setattr(state, 'run_sync', intercept)
        conflict(await client.post('scheduled', json=plan(project='reused')), 'SCOPE_CHANGED')
        assert changed and not state.app_db.list_scheduled_tasks()
        pid, gen = pm.catalog.check('reused')
        by_id = plan(project_id=pid, generation=gen)
        del by_id['project']
        result = (await client.post('scheduled', json=by_id)).raise_for_status().json()
        saved = state.app_db.get_scheduled_task(result['id'])
        assert saved['project_id'] == pid and saved['project'] == 'reused'
