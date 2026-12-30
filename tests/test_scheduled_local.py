"""合成项目上的无模型计划、任务窗口回放和付费范围保护。"""
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock

import pytest

from live_app import conflict, running, running_project, wait_job
from server import originals, scheduler
from server.api.embedded import schedule_local_scan
from server.errors import ApiError


def plan(kind, **options):
    return dict(name='本地任务', project='sample', kind=kind,
                schedule_type='delay', schedule={'minutes': 60}) | options


async def create(client, kind, **options):
    response = await client.post('scheduled', json=plan(kind, **options))
    return response.raise_for_status().json()['id']


def logs(state, job_id):
    events = state.app_db.get_events(job_id)
    return [e['data']['text'] for e in events if e['kind'] == 'log']


def second_project(state):
    db = state.project_manager.create_project('second', '')
    db.close()
    folder = state.project_manager.project_dir('second') / 'game' / 'game'
    folder.mkdir(parents=True)
    (folder / 'local.rpy').write_text('screen test():\n    text "Synthetic label"\n', encoding='utf8')


@pytest.mark.parametrize('source', ['update', 'timer'])
async def test_local_scan_persists_stages_and_rules_only_in_target(tmp_path, monkeypatch, source):
    async with running_project(tmp_path) as (client, state):
        second_project(state)
        monkeypatch.setattr(state, 'project_runtime', lambda _: pytest.fail('本地任务不能创建模型'))
        if source == 'update':
            parent = Mock(id='update')
            schedule_local_scan(state, 'second', parent)
            parent.emit_log.assert_not_called()
            job_id = state.app_db.list_jobs(active_only=True)[0]['id']
        else:
            tid = await create(client, 'embedded.auto', project='second')
            state.app_db.update_scheduled_task(tid, armed_at=(datetime.now() - timedelta(hours=2)).isoformat())
            await scheduler.schedule_tick(state)
            saved = state.app_db.get_scheduled_task(tid)
            assert not saved['enabled'] and saved['last_status'] == '已触发'
            job_id = saved['last_job_id']
        job = await wait_job(client, job_id, 'succeeded', 'waiting_input', 'failed')
        assert job['kind'] == 'embedded.auto' and job['status'] == 'succeeded'
        assert job['result']['count'] == 1
        assert job['payload'] == {'name': 'second'}
        lines = logs(state, job_id)
        for stage in ('扫描内嵌文本', '扫描内嵌插值文本', '扫描模块内嵌文本', '合并内嵌文本',
                      '本地规则初筛（不调用模型） · 规则分流', '保存判定… (1/1)', '本地扫描完成'):
            assert any(stage in line for line in lines), lines
        assert 'Synthetic label' not in str(lines)
        assert state.current_project == 'sample' and not state.db.embedded_review(all_rows=True)
        db = state.project_manager.open_project('second')
        try:
            assert db.embedded_review(all_rows=True)[0]['ai_keep'] == 1
        finally:
            db.close()
        assert not state._scheduled_runtimes


async def test_verify_resolves_only_current_target_link_at_execution(tmp_path, monkeypatch):
    async with running_project(tmp_path) as (client, state):
        second_project(state)
        source = tmp_path / 'synthetic' / 'game'
        source.mkdir(parents=True)

        def archive(content):
            (source / 'data.txt').write_text(content, encoding='utf8')
            return originals.archive(state, source.parent, 'sample', '', Mock())

        old, new = archive('old'), archive('new')
        originals.link(state.db, old)
        db = state.project_manager.open_project('second')
        try:
            originals.link(db, old)
            tid = await create(client, 'backup.verify', project='second')
            originals.link(db, new)
        finally:
            db.close()
        monkeypatch.setattr(state, 'project_runtime', lambda _: pytest.fail('不能构建翻译器'))
        url = f'scheduled/{tid}/run-now'
        job_id = (await client.post(url)).raise_for_status().json()['job_id']
        job = await wait_job(client, job_id, 'succeeded', 'failed')
        assert job['kind'] == 'backup.verify' and job['result'] == {'verified': True}
        lines = logs(state, job_id)
        assert any('正在读取备份记录' in line for line in lines)
        assert any('正在校验原游戏备份' in line for line in lines)
        assert '原游戏备份校验通过' in lines
        assert originals.catalog(state)[new]['verified'] is True
        (originals.folder(state, '') / (new + '.zip')).write_bytes(b'broken')
        retry = (await client.post(url)).raise_for_status().json()['job_id']
        assert (await wait_job(client, retry, 'succeeded', 'failed'))['status'] == 'failed'
        assert '原游戏备份校验通过' not in logs(state, retry)
        rows = originals.catalog(state)
        assert rows[new]['verified'] is False and rows[old]['verified'] is None
        assert not state._scheduled_runtimes


async def test_missing_link_and_conflict_surface_without_fallback(tmp_path):
    async with running(tmp_path) as (client, state):
        tid = await create(client, 'backup.verify')
        conflict(await client.post(f'scheduled/{tid}/run-now'), 'NO_BACKUP')
        assert '未关联' in state.app_db.get_scheduled_task(tid)['last_status']
        assert not state.app_db.list_jobs()
        scan = await create(client, 'embedded.auto')
        gate = asyncio.Event()
        handle = state.jobs.create('embedded.scan', '手动扫描', {}, lambda job: gate.wait())
        try:
            conflict(await client.post(f'scheduled/{scan}/run-now'), 'JOB_ACTIVE')
            assert '手动扫描' in state.app_db.get_scheduled_task(scan)['last_status']
            assert not state._scheduled_runtimes
        finally:
            gate.set()
            await wait_job(client, handle.id, 'succeeded')


async def test_link_lookup_cannot_overlap_backup_replacement(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        tid = await create(client, 'backup.verify')
        original = state.db_call
        conflicts = []

        async def try_replacing_link(fn, *args, **kwargs):
            result = await original(fn, *args, **kwargs)
            try:
                with state.jobs.reserve('backup.attach', '补备份', 'sample'):
                    conflicts.append('allowed')
            except ApiError as exc:
                conflicts.append(exc.code)
            return result

        monkeypatch.setattr(state, 'db_call', try_replacing_link)
        conflict(await client.post(f'scheduled/{tid}/run-now'), 'NO_BACKUP')
        assert conflicts == ['JOB_ACTIVE']


async def test_reject_ignored_or_ambiguous_params_before_save_and_dispatch(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        for kind, params in [
            ('texts.translate-all.ui', {'character': 'a1'}),
            ('texts.translate-all.dialogue', {'filter_mode': 'invalid'}),
            ('texts.translate-all.dialogue', {'ids': [1]}),
            ('names.translate-all.both', {'mode': 'name'}),
            ('texts.translate-all.ui', {'chunk_size': 10}),
            ('embedded.auto', {'skip_ai_prescreen': False}),
            ('backup.verify', {'key': 'user-specified'}),
            ('embedded.scan', {'skip_ai_prescreen': 'false'}),
            ('export.game', {'shell': 'false'}),
        ]:
            response = await client.post('scheduled', json=plan(kind, params=params))
            assert response.status_code == 400 and response.json()['error']['code'] == 'BAD_PARAMS', kind
        tid = await create(client, 'texts.translate-all.ui', params={'search': 'one'})
        url = f'scheduled/{tid}'
        for change in ({'params': {'ids': []}}, {'kind': 'embedded.auto'}, {'project': 'other'}):
            assert (await client.put(url, json=change)).status_code == 400
        assert state.app_db.get_scheduled_task(tid)['params'] == {'search': 'one'}
        state.app_db.update_scheduled_task(tid, params={'ids': []})
        monkeypatch.setattr(state, 'project_runtime', lambda _: pytest.fail('拒绝扩大付费范围'))
        assert (await client.post(url + '/run-now')).status_code == 400
        assert '启动失败' in state.app_db.get_scheduled_task(tid)['last_status']


async def test_scope_must_not_be_ignored_outside_params(tmp_path):
    async with running(tmp_path) as (client, state):
        bad = plan('texts.translate-all.ui', ids=[1])
        assert (await client.post('scheduled', json=bad)).status_code == 422
        assert not state.app_db.list_scheduled_tasks()
        tid = await create(client, 'texts.translate-all.ui', armed_at='2000-01-01T00:00:00')
        reply = await client.put(f'scheduled/{tid}', json={'search': 'single'})
        assert reply.status_code == 422
        assert state.app_db.get_scheduled_task(tid)['armed_at'] != '2000-01-01T00:00:00'


async def test_waiting_for_name_prep_cannot_run_previous_paid_scope(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        tid = await create(client, 'texts.translate-all.dialogue')
        state.app_db.update_scheduled_task(tid, armed_at=(datetime.now() - timedelta(hours=2)).isoformat())

        async def edit_while_waiting(path):
            state.app_db.update_scheduled_task(tid, params={'character': 'a1'})

        async def launch(*args):
            pytest.fail('等待人名准备期间用户缩小了翻译范围')

        monkeypatch.setattr(state.name_prep, 'wait_project_async', edit_while_waiting)
        monkeypatch.setattr('server.tasks.texts.start_translate_all', launch)
        await scheduler.schedule_tick(state)
        saved = state.app_db.get_scheduled_task(tid)
        assert saved['enabled'] and saved['params'] == {'character': 'a1'}
        assert not saved['last_job_id'] and not state._scheduled_runtimes


async def test_scope_shrinks_after_name_check_before_job_registration(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        tid = await create(client, 'texts.translate-all.dialogue')
        sent = []

        async def launch(rt, kind, scope):
            state.app_db.update_scheduled_task(tid, params={'search': '范围收紧'})
            async def send(job):
                sent.append(job.id)
            task = rt.jobs.create('texts.translate-all.dialogue', '批译', {'_project': 'sample'}, send)
            return {'job_id': task.id}

        monkeypatch.setattr('server.tasks.texts.start_translate_all', launch)
        response = await client.post(f'scheduled/{tid}/run-now')
        conflict(response, 'SCOPE_CHANGED')
        assert not sent and not state.app_db.list_jobs()
        assert not state._scheduled_runtimes
        assert state.app_db.get_scheduled_task(tid)['params'] == {'search': '范围收紧'}


async def test_scope_changed_at_job_insert_cannot_start_old_plan(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        tid = await create(client, 'texts.translate-all.dialogue')
        db = state.app_db
        insert = db.create_job
        sends = []

        def edit_at_insert(*args, **kwargs):
            db.update_scheduled_task(tid, params={'search': '缩小范围'})
            return insert(*args, **kwargs)

        async def launch(rt, kind, scope):
            async def body(job):
                sends.append(job.id)
            return {'job_id': rt.jobs.create('texts.translate-all.dialogue', '模拟批译', {}, body).id}

        monkeypatch.setattr(db, 'create_job', edit_at_insert)
        monkeypatch.setattr('server.tasks.texts.start_translate_all', launch)
        conflict(await client.post(f'scheduled/{tid}/run-now'), 'SCOPE_CHANGED')
        assert not sends and not db.list_jobs() and not state._scheduled_runtimes
        assert not db.get_scheduled_task(tid)['last_job_id']


async def test_failed_scope_write_rolls_back_trigger_and_job(tmp_path):
    async with running(tmp_path) as (client, state):
        tid = await create(client, 'texts.translate-all.dialogue')
        db = state.app_db
        expected = db.get_scheduled_task(tid)

        def bind(ident):
            return expected, {'enabled': False, 'last_job_id': ident}

        identity, generation = state.project_manager.catalog.check('sample')
        with pytest.raises(TypeError):
            db.create_job(expected['kind'], '批译', {'_scope': {'invalid': object()}}, scheduled_start=bind,
                          project='sample', project_id=identity, generation=generation, owner_kind='project')
        assert db.get_scheduled_task(tid) == expected
        assert db.list_jobs() == []
        scope = {'project_id': identity, 'generation': generation, 'content': 'dialogue',
                 'entries': {'1': ['fixture', 'translate']}}
        jid = db.create_job(expected['kind'], '批译', {'_scope': scope}, scheduled_start=bind,
                            project='sample', project_id=identity, generation=generation)
        assert db.job_scope(jid) == scope
        assert db.get_job(jid)['schedule_revision'] == expected['revision']
        assert db.get_scheduled_task(tid)['last_job_id'] == jid


async def test_window_requests_stop_without_another_scheduler_tick(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        clock = Mock(wraps=datetime)
        clock.now.return_value = datetime(2026, 10, 17, 23, 59, 59, 920000)
        monkeypatch.setattr(scheduler, 'datetime', clock)
        tid = await create(client, 'ui.hints-rebuild', schedule_type='window',
                           schedule={'start': '22:00', 'end': '00:00'}, repeat_policy='daily')
        gate = asyncio.Event()

        async def launch(rt):
            handle = rt.jobs.create('ui.hints-rebuild', '测试', {}, lambda job: gate.wait())
            return {'job_id': handle.id}

        monkeypatch.setattr('server.tasks.texts.start_hints_rebuild', launch)
        await scheduler.schedule_tick(state)
        jid = state.app_db.get_scheduled_task(tid)['last_job_id']
        try:
            assert await asyncio.to_thread(state.jobs.get(jid).cancel_event.wait, 2)
        finally:
            gate.set()
        await wait_job(client, jid, 'cancelled')
        assert jid not in state._scheduled_runtimes


async def test_window_deadline_during_preparation_prevents_paid_start(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        clock = Mock(wraps=datetime)
        clock.now.return_value = datetime(2026, 10, 17, 23, 59)
        monkeypatch.setattr(scheduler, 'datetime', clock)
        tid = await create(client, 'texts.translate-all.ui', schedule_type='window',
                           schedule={'start': '22:00', 'end': '01:00'}, repeat_policy='daily')

        async def wait(path):
            clock.now.return_value = datetime(2026, 10, 18, 1)

        async def launch(*args):
            pytest.fail('时间段已结束，不得再发起付费任务')

        monkeypatch.setattr(state.name_prep, 'wait_project_async', wait)
        monkeypatch.setattr('server.tasks.texts.start_translate_all', launch)
        await scheduler.schedule_tick(state)
        saved = state.app_db.get_scheduled_task(tid)
        assert '时间段已结束' in saved['last_status']
        assert not saved['last_job_id'] and not state._scheduled_runtimes


def test_daily_window_runs_only_once_even_across_midnight():
    task = plan('texts.translate-all.ui', enabled=True, schedule_type='window', repeat_policy='daily',
                schedule={'start': '22:00', 'end': '03:00'}, last_fired_at='2026-10-17T22:01:00')
    now = datetime(2026, 10, 18, 1)
    assert scheduler.due_action(task, now, False) is None
    assert scheduler.next_run_at(task, now) == datetime(2026, 10, 18, 22)
    assert scheduler.due_action(task, now.replace(hour=22), False) == 'fire'


@pytest.mark.parametrize('manual_first', [True, False])
async def test_one_start_per_plan_id_during_manual_and_tick(tmp_path, monkeypatch, manual_first):
    async with running(tmp_path) as (client, state):
        tid = await create(client, 'ui.hints-rebuild')
        url = f'scheduled/{tid}/run-now'
        state.app_db.update_scheduled_task(tid, armed_at=(datetime.now() - timedelta(hours=2)).isoformat(),
                                           last_status='前次状态')
        initial = state.app_db.get_scheduled_task(tid)
        started, release = asyncio.Event(), asyncio.Event()
        calls = []

        async def hold(rt):
            calls.append(rt)
            if len(calls) == 1:
                started.set()
                await release.wait()
            return {'job_id': None, 'message': '无需处理'}

        monkeypatch.setattr('server.tasks.texts.start_hints_rebuild', hold)
        first = asyncio.create_task(client.post(url) if manual_first else scheduler.schedule_tick(state))
        try:
            await asyncio.wait_for(started.wait(), 3)
            duplicate = await client.post(url)
            await scheduler.schedule_tick(state)
            conflict(duplicate, 'JOB_ACTIVE')
            assert len(calls) == 1 and state.app_db.get_scheduled_task(tid) == initial
        finally:
            release.set()
            await first
        saved = state.app_db.get_scheduled_task(tid)
        assert saved['enabled'] is manual_first and saved['last_status'] == '无需处理'
        assert bool(saved['last_fired_at']) is not manual_first
        await scheduler.schedule_tick(state)
        assert len(calls) == 1 + int(manual_first)


async def test_manual_does_not_move_or_erase_previous_automatic_trigger(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        tid = await create(client, 'ui.hints-rebuild')
        previous = (datetime.now() - timedelta(days=1)).isoformat()
        state.app_db.update_scheduled_task(tid, last_fired_at=previous)
        url = f'scheduled/{tid}/run-now'
        job_id = (await client.post(url)).raise_for_status().json()['job_id']
        await wait_job(client, job_id, 'succeeded')
        saved = state.app_db.get_scheduled_task(tid)
        assert saved['last_job_id'] == job_id and saved['last_fired_at'] == previous
        monkeypatch.setattr(state, 'project_runtime', Mock(return_value=None))
        assert (await client.post(url)).status_code == 404
        assert state.app_db.get_scheduled_task(tid)['last_fired_at'] == previous


async def test_expired_window_rejected_at_final_registration(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        clock = Mock(wraps=datetime)
        clock.now.return_value = datetime(2026, 10, 17, 23, 59)
        monkeypatch.setattr(scheduler, 'datetime', clock)
        tid = await create(client, 'ui.hints-rebuild', schedule_type='window',
                           schedule={'start': '22:00', 'end': '01:00'}, repeat_policy='daily')

        async def launch(rt):
            clock.now.return_value = datetime(2026, 10, 18, 1)
            job = rt.jobs.create('ui.hints-rebuild', '测试', {}, lambda job: asyncio.sleep(0))
            return {'job_id': job.id}

        monkeypatch.setattr('server.tasks.texts.start_hints_rebuild', launch)
        await scheduler.schedule_tick(state)
        assert not state.app_db.list_jobs() and not state._scheduled_runtimes
        assert '时间段已结束' in state.app_db.get_scheduled_task(tid)['last_status']


@pytest.mark.parametrize('change', ['disable', 'delete', 'edit'])
async def test_daily_window_preserves_original_deadline(tmp_path, monkeypatch, change):
    async with running(tmp_path) as (client, state):
        clock = Mock(wraps=datetime)
        clock.now.return_value = datetime(2026, 10, 17, 23, 59)
        monkeypatch.setattr(scheduler, 'datetime', clock)
        tid = await create(client, 'ui.hints-rebuild', schedule_type='window',
                           schedule={'start': '22:00', 'end': '01:00'}, repeat_policy='daily')
        gate = asyncio.Event()

        async def launch(rt):
            job = rt.jobs.create('ui.hints-rebuild', '测试', {}, lambda job: gate.wait())
            return {'job_id': job.id}

        monkeypatch.setattr('server.tasks.texts.start_hints_rebuild', launch)
        await scheduler.schedule_tick(state)
        jid = state.app_db.get_scheduled_task(tid)['last_job_id']
        job = state.jobs.get(jid)
        try:
            assert state._scheduled_runtimes[jid].stop_at == datetime(2026, 10, 18, 1)
            if change == 'disable':
                (await client.put(f'scheduled/{tid}', json={'enabled': False})).raise_for_status()
            elif change == 'delete':
                (await client.delete(f'scheduled/{tid}')).raise_for_status()
            else:
                (await client.put(f'scheduled/{tid}', json={
                    'schedule': {'start': '03:00', 'end': '04:00'}})).raise_for_status()
            clock.now.return_value = datetime(2026, 10, 18, 0, 59)
            await scheduler.schedule_tick(state)
            assert not job.cancel_event.is_set()
            clock.now.return_value = datetime(2026, 10, 18, 1)
            await scheduler.schedule_tick(state)
            assert job.cancel_event.is_set()
        finally:
            gate.set()
            await wait_job(client, jid, 'succeeded', 'cancelled')
        assert not state._scheduled_runtimes


def test_runtime_releases_only_owned_model_once():
    state = Mock()
    model, service, db = Mock(), Mock(), Mock()
    service.close.side_effect = RuntimeError('ignored')
    rt = scheduler.ProjectRuntime(state, 'sample', db, model, service)
    rt.close()
    rt.close()
    model._llm.close.assert_called_once_with()
    service.close.assert_called_once_with()
    db.close.assert_called_once_with()
    scheduler.ProjectRuntime(state, 'sample', None, state.translator, None).close()
    state.translator._llm.close.assert_not_called()


async def test_schedule_edit_protects_project_through_insert(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        run_sync = state.run_sync
        blocked = []

        async def intercept(fn, *args, **kwargs):
            if fn in (state.project_manager.project_exists, state.app_db.add_scheduled_task):
                try:
                    with state.jobs.reserve('project.delete', '删除项目', 'sample'):
                        blocked.append('allowed')
                except ApiError as exc:
                    blocked.append(exc.code)
            return await run_sync(fn, *args, **kwargs)

        monkeypatch.setattr(state, 'run_sync', intercept)
        tid = await create(client, 'embedded.auto')
        assert blocked == ['JOB_ACTIVE', 'JOB_ACTIVE']
        assert state.app_db.get_scheduled_task(tid)['project'] == 'sample'
        with state.jobs.reserve('project.rename', '重命名项目', 'sample'):
            conflict(await client.post('scheduled', json=plan('embedded.auto')), 'JOB_ACTIVE')
        assert len(state.app_db.list_scheduled_tasks()) == 1


async def test_unbound_schedule_never_uses_open_project(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        tid = await create(client, 'ui.hints-rebuild')
        state.app_db.update_scheduled_task(tid, project='', enabled=False, last_status='项目已删除')
        monkeypatch.setattr(state.project_manager, 'project_exists', Mock(return_value=True))
        monkeypatch.setattr(state, 'project_runtime', lambda _: pytest.fail('不能打开空项目'))
        for project in ('', '   '):
            reply = await client.post('scheduled', json=plan('embedded.auto', project=project))
            assert reply.status_code == 404 and reply.json()['error']['code'] == 'PROJECT_NOT_FOUND'
        state.project_manager.project_exists.assert_not_called()
        url = f'scheduled/{tid}'
        assert (await client.put(url, json={'enabled': True})).status_code == 404
        assert (await client.post(url + '/run-now')).status_code == 404
        saved = state.app_db.get_scheduled_task(tid)
        assert not saved['enabled']
        assert await scheduler.fire(state, saved) == {'error': 'project-missing'}
        assert state.app_db.get_scheduled_task(tid) == saved
        assert not state.app_db.list_jobs()


def test_daily_at_respects_first_date_and_seconds():
    task = plan('embedded.auto', enabled=True, schedule_type='at', repeat_policy='daily',
                schedule={'at': '2026-10-18T09:00:45'})
    for now in [datetime(2026, 10, 17, 9), datetime(2026, 10, 18, 9)]:
        assert scheduler.due_action(task, now, False) is None
        assert scheduler.next_run_at(task, now) == datetime(2026, 10, 18, 9, 0, 45)
    assert scheduler.due_action(task, datetime(2026, 10, 18, 9, 1), False) == 'fire'


async def test_bad_times_and_empty_name_cannot_be_saved_or_rearmed(tmp_path):
    async with running(tmp_path) as (client, state):
        for invalid in [
            {'name': '   '}, {'schedule': {'minutes': 'NaN'}}, {'schedule': {'minutes': 1e100}},
            {'schedule_type': 'window', 'schedule': {'start': '4:30', 'end': '04:30'},
             'repeat_policy': 'daily'},
        ]:
            assert (await client.post('scheduled', json=plan('ui.hints-rebuild', **invalid))).status_code == 400
        tid = await create(client, 'ui.hints-rebuild')
        url = f'scheduled/{tid}'
        state.app_db.update_scheduled_task(tid, enabled=False, schedule_type='at',
                                           schedule={'at': '2000-01-01T00:00:00'})
        assert (await client.put(url, json={'enabled': True})).status_code == 400
        assert not state.app_db.get_scheduled_task(tid)['enabled']


async def test_start_failure_does_not_skip_next_task_or_leak_details(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        tid = await create(client, 'ui.hints-rebuild')
        monkeypatch.setattr(state, 'project_runtime', Mock(side_effect=RuntimeError('private detail')))
        result = await scheduler.fire(state, state.app_db.get_scheduled_task(tid))
        assert 'error' in result and 'private detail' not in str(result)
        saved = state.app_db.get_scheduled_task(tid)
        assert '启动失败' in saved['last_status'] and 'private detail' not in saved['last_status']


async def test_tick_skips_plans_disabled_while_previous_task_started(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        for _ in range(2):
            tid = await create(client, 'texts.translate-all.ui')
            state.app_db.update_scheduled_task(tid, armed_at=(datetime.now() - timedelta(hours=2)).isoformat())
        first, second = state.app_db.list_scheduled_tasks()
        calls = []

        async def launch(state, task):
            calls.append(task['id'])
            state.app_db.update_scheduled_task(second['id'], enabled=False)
            return {'job_id': None}

        monkeypatch.setattr(scheduler, 'fire', launch)
        await scheduler.schedule_tick(state)
        assert calls == [first['id']]


async def test_noop_must_not_disable_rearmed_schedule(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        tid = await create(client, 'embedded.scan')
        db = state.app_db
        db.update_scheduled_task(tid, armed_at=(datetime.now() - timedelta(hours=2)).isoformat())

        async def scan(rt, **kwargs):
            (await client.put(f'scheduled/{tid}', json={'schedule': {'minutes': 45}})).raise_for_status()
            return {'job_id': None, 'message': '无候选'}

        monkeypatch.setattr('server.tasks.embedded.start_embedded_scan', scan)
        await scheduler.schedule_tick(state)
        saved = db.get_scheduled_task(tid)
        assert saved['enabled'] and saved['schedule'] == {'minutes': 45}
        assert not saved['last_fired_at'] and not saved['last_status']


async def test_run_now_returns_noop_reason_and_respects_explicit_skip(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        calls = []

        async def scan(rt, skip_ai_prescreen=False):
            calls.append((rt.current_project, skip_ai_prescreen))
            return {'job_id': None, 'message': '无候选'}

        monkeypatch.setattr('server.tasks.embedded.start_embedded_scan', scan)
        tid = await create(client, 'embedded.scan', params={'skip_ai_prescreen': True})
        reply = (await client.post(f'scheduled/{tid}/run-now')).raise_for_status().json()
        assert calls == [('sample', True)]
        assert reply == {'job_id': None, 'message': '无候选'}
        assert not state._scheduled_runtimes


async def test_cancel_scan_between_stages_no_merge_and_release(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        second_project(state)
        started = asyncio.Event()
        resume = asyncio.Event()

        async def scan(pipe, *, on_stage):
            on_stage(0, '扫描开始')
            started.set()
            await resume.wait()
            on_stage(1, '下一阶段')
            pytest.fail('取消后不应进入下一阶段')

        monkeypatch.setattr('services.embedded_pipeline.EmbeddedPipeline.scan_and_merge', scan)
        tid = await create(client, 'embedded.auto', project='second')
        url = f'scheduled/{tid}/run-now'
        job_id = (await client.post(url)).raise_for_status().json()['job_id']
        try:
            await asyncio.wait_for(started.wait(), 3)
            state.jobs.cancel(job_id)
            conflict(await client.post(url), 'JOB_ACTIVE')
        finally:
            resume.set()
        assert (await wait_job(client, job_id, 'cancelled', 'failed'))['status'] == 'cancelled'
        assert '下一阶段' not in logs(state, job_id)
        assert not state._scheduled_runtimes
        db = state.project_manager.open_project('second')
        try:
            assert not db.embedded_review(all_rows=True)
        finally:
            db.close()
