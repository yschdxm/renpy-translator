"""计划列表只缓存展示状态，编辑、启用和执行必须重新查验绑定。"""
import shutil
import sqlite3
from unittest.mock import AsyncMock

import pytest

from live_app import running
from server import scheduler
from server.api.scheduled import _checked_tasks
from test_schedule_revision import plan


@pytest.mark.parametrize('predicate', ['is_symlink', 'is_junction'])
@pytest.mark.parametrize('when', ['automatic', 'startup', 'manual'])
async def test_linked_directory_pauses_until_explicit_rearm(tmp_path, monkeypatch, predicate, when):
    async with running(tmp_path) as (client, state):
        db = state.app_db
        tid = db.add_scheduled_task(plan(kind='texts.translate-all.ui'))
        db.update_scheduled_task(tid, armed_at='2020-01-01T00:00:00')
        original = db.get_scheduled_task(tid)
        url = 'scheduled/' + tid
        path = state.project_manager.project_dir('sample')
        start = AsyncMock(return_value={})
        monkeypatch.setattr(scheduler, '_start', start)
        with monkeypatch.context() as patch:
            check = getattr(type(path), predicate)
            patch.setattr(type(path), predicate, lambda p: p == path or check(p))
            patch.setattr(state.project_manager.catalog, 'check', lambda *_: pytest.fail('禁止读取链接目标'))
            if when == 'automatic':
                await scheduler.schedule_tick(state)
            elif when == 'startup':
                await state.run_sync(_checked_tasks, state, startup=True)
            else:
                assert (await client.post(url + '/run-now')).is_error
            paused = db.get_scheduled_task(tid)
            assert (await client.put(url, json={'enabled': True})).is_error
        await scheduler.schedule_tick(state)
        start.assert_not_awaited()
        assert not paused['enabled'] and paused['last_status'] == scheduler.PAUSED_FOR_REVIEW
        assert paused['revision'] == original['revision'] + 1 and not paused['last_fired_at']
        assert db.get_scheduled_task(tid) == paused
        (await client.put(url, json={'enabled': True, 'revision': paused['revision']})).raise_for_status()
        restored = db.get_scheduled_task(tid)
        assert restored['enabled'] and not restored['last_status']
        assert restored['armed_at'] != original['armed_at']
        await scheduler.schedule_tick(state)
        start.assert_not_awaited()
        assert not db.list_jobs()


async def test_link_pause_rejects_superseded_plan(tmp_path, monkeypatch):
    async with running(tmp_path) as (_, state):
        db = state.app_db
        tid = db.add_scheduled_task(plan())
        stale = db.get_scheduled_task(tid)
        assert db.update_scheduled_task(tid, expected=stale, name='已调整')
        current = db.get_scheduled_task(tid)
        path = state.project_manager.project_dir('sample')
        original = type(path).is_junction
        monkeypatch.setattr(type(path), 'is_junction', lambda p: p == path or original(p))
        assert await scheduler.fire(state, stale) == {'error': 'schedule-changed'}
        assert db.get_scheduled_task(tid) == current
        assert current['enabled'] and not db.list_jobs()


async def test_list_shares_checks_and_detects_disappearing_target(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        now = 100.
        monkeypatch.setattr('server.api.scheduled.monotonic', lambda: now)
        db = state.app_db
        first, second = [db.add_scheduled_task(plan(name=n)) for n in ('one', 'two')]
        catalog = state.project_manager.catalog
        check = catalog.check
        checked = []

        def record(name):
            checked.append(name)
            return check(name)

        monkeypatch.setattr(catalog, 'check', record)
        for _ in range(3):
            rows = (await client.get('scheduled')).raise_for_status().json()['tasks']
            assert {row['id'] for row in rows if row['target_available']} == {first, second}
        assert checked == ['sample']
        (await client.get('scheduled?refresh=true')).raise_for_status()
        assert checked == ['sample', 'sample']
        now += 61
        (await client.get('scheduled')).raise_for_status()
        assert checked == ['sample'] * 3
        directory = state.project_manager.project_dir('sample')
        saved = tmp_path / 'offline'
        directory.rename(saved)
        try:
            rows = (await client.get('scheduled')).raise_for_status().json()['tasks']
            assert all(t['enabled'] and not t['target_available'] and not t['next_run_at'] for t in rows)
            url = 'scheduled/' + first
            assert (await client.put(url, json=dict(name='不能编辑', revision=1))).is_error
            (await client.put(url, json=dict(enabled=False, revision=1))).raise_for_status()
            assert not db.get_scheduled_task(first)['enabled']
        finally:
            saved.rename(directory)
        rows = (await client.get('scheduled')).raise_for_status().json()['tasks']
        assert all(t['target_available'] for t in rows)
        assert not db.get_scheduled_task(first)['enabled'] and db.get_scheduled_task(second)['enabled']
        (await client.delete('scheduled/' + first)).raise_for_status()
        (await client.delete('scheduled/' + second)).raise_for_status()
        assert (await client.get('scheduled')).json()['tasks'] == []
        assert not state._schedule_targets


async def test_duplicate_scan_invalidates_cached_availability_without_manual_refresh(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        monkeypatch.setattr('server.api.scheduled.monotonic', lambda: 100.)
        manager = state.project_manager
        catalog = manager.catalog
        tid = state.app_db.add_scheduled_task(plan())
        saved = state.app_db.get_scheduled_task(tid)

        async def row():
            task, = (await client.get('scheduled')).raise_for_status().json()['tasks']
            return task

        assert (await row())['target_available']
        duplicate = manager.project_dir('duplicate')
        shutil.copytree(manager.project_dir('sample'), duplicate)
        await state.run_sync(catalog.refresh_duplicates)
        assert saved['project_id'] in catalog.duplicates
        conflict = await row()
        assert not conflict['target_available'] and not conflict['next_run_at']
        assert state.app_db.get_scheduled_task(tid) == saved

        duplicate.rename(tmp_path / 'detached')
        await state.run_sync(catalog.refresh_duplicates)
        assert saved['project_id'] not in catalog.duplicates
        recovered = await row()
        assert recovered['target_available'] and recovered['next_run_at']
        assert state.app_db.get_scheduled_task(tid) == saved and not state.app_db.list_jobs()


@pytest.mark.parametrize('when', ['startup', 'automatic', 'manual', 'enable', 'edit'])
async def test_transient_read_failure_requires_explicit_recheck(tmp_path, monkeypatch, when):
    async with running(tmp_path) as (client, state):
        db = state.app_db
        tid = db.add_scheduled_task(plan(kind='texts.translate-all.ui', params={'search': 'fixed'}))
        url = 'scheduled/' + tid
        if when == 'enable':
            (await client.put(url, json={'enabled': False})).raise_for_status()
        task = db.get_scheduled_task(tid)
        assert (await client.get('scheduled')).json()['tasks'][0]['target_available']

        def locked(path):
            raise sqlite3.OperationalError('database is locked')

        with monkeypatch.context() as patch:
            patch.setattr('server.project_catalog.read_identity', locked)
            patch.setattr(state, 'project_runtime', lambda *a: pytest.fail('不可打开付费任务'))
            if when == 'startup':
                await state.run_sync(_checked_tasks, state, startup=True)
            elif when == 'automatic':
                result = await scheduler.fire(state, task)
                assert result.get('error') and not result.get('job_id')
            elif when == 'manual':
                response = await client.post(url + '/run-now')
                assert response.status_code == 409
            else:
                change = {'enabled': True} if when == 'enable' else {'name': '不能改名'}
                response = await client.put(url, json=change)
                assert response.status_code == 409
            saved = db.get_scheduled_task(tid)
            assert saved['name'] == task['name'] and saved['params'] == task['params']
            assert not db.list_jobs() and not saved['last_job_id']
            if when not in ('enable', 'edit'):
                assert not saved['enabled'] and saved['last_status'] == '已暂停待复核'
            row, = (await client.get('scheduled')).json()['tasks']
            assert not row['target_available']
        row, = (await client.get('scheduled?refresh=true')).json()['tasks']
        assert row['target_available'] and row['enabled'] == saved['enabled']
        (await client.put(url, json={'enabled': True, 'revision': saved['revision']})).raise_for_status()
        restored = db.get_scheduled_task(tid)
        assert restored['enabled'] and restored['project_id'] == task['project_id']
        assert restored['last_status'] != '已暂停待复核' and not db.list_jobs()


async def test_cached_target_cannot_authorize_replaced_project(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        db = state.app_db
        tid = db.add_scheduled_task(plan())
        url = 'scheduled/' + tid
        assert (await client.get('scheduled')).json()['tasks'][0]['target_available']
        monkeypatch.setattr('server.project_catalog.read_identity', lambda path: ('other', 1))
        assert (await client.put(url, json={'params': {}})).is_error
        assert (await client.post(url + '/run-now')).is_error
        saved = db.get_scheduled_task(tid)
        assert not saved['enabled'] and '重新创建计划' in saved['last_status']
        assert (await client.put(url, json={'enabled': True})).is_error
        assert not db.list_jobs()


async def test_pausing_unavailable_target_cannot_overwrite_concurrent_edit(tmp_path, monkeypatch):
    async with running(tmp_path) as (client, state):
        db = state.app_db
        tid = db.add_scheduled_task(plan())
        revision = db.get_scheduled_task(tid)['revision']

        def changed(task):
            assert db.update_scheduled_task(tid, expected=task, name='新计划')
            return False

        monkeypatch.setattr(state.project_manager.catalog, 'schedule_matches', changed)
        result = await client.post(f'scheduled/{tid}/run-now?revision={revision}')
        assert result.status_code == 409 and result.json()['error']['code'] == 'SCOPE_CHANGED'
        saved = db.get_scheduled_task(tid)
        assert saved['name'] == '新计划' and saved['enabled'] and not db.list_jobs()
