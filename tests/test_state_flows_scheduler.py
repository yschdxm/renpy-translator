"""定时任务调度器深度流程测试：ProjectRuntime、判定边界、fire 分发与 schedule_tick。"""
import asyncio
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from server import scheduler
from server.appdb import AppDatabase
from server.errors import ApiError
from server.state import AppState


def _task(stype, sch, repeat='once', enabled=True, armed='2026-10-17T08:00:00',
          last_fired=None, kind='texts.translate-all.dialogue', project='demo',
          params=None, tid='t1'):
    return {
        'id': tid, 'name': '计划任务', 'kind': kind, 'project': project,
        'params': params or {}, 'schedule_type': stype, 'schedule': sch,
        'repeat_policy': repeat, 'enabled': enabled,
        'armed_at': armed, 'last_fired_at': last_fired,
    }


@pytest.fixture
def appdb(tmp_path):
    db = AppDatabase(tmp_path / 'data' / 'app.db')
    try:
        yield db
    finally:
        db.close()


# ---- ProjectRuntime ----

async def test_project_runtime_delegates_db_call_caches_name_service_and_closes_safely(tmp_path):
    """ProjectRuntime 委托 base 属性、共享 db_lock 执行 db_call、按需缓存 name_service，且 close 吞掉关闭异常。"""
    state = AppState(tmp_path)
    try:
        db = Mock()
        db.close.side_effect = RuntimeError('db close boom')
        rt_no_model = scheduler.ProjectRuntime(state, 'demo', db, None, None)

        # __getattr__ 委托 AppState
        assert rt_no_model.app_db is state.app_db
        # db_call 经 base.db_lock + run_sync 执行
        assert await rt_no_model.db_call(lambda x, y=0: x + y, 2, y=3) == 5

        # 未配置翻译器时 get_name_service 抛出 409 NO_TRANSLATOR
        with pytest.raises(ApiError) as exc_info:
            rt_no_model.get_name_service()
        assert exc_info.value.status == 409
        assert exc_info.value.code == 'NO_TRANSLATOR'

        # 有翻译器与服务时缓存复用 NameTranslationService
        translator = SimpleNamespace(config=SimpleNamespace(max_context=4096))
        tsvc = Mock()
        tsvc.close.side_effect = RuntimeError('tsvc close boom')
        rt = scheduler.ProjectRuntime(state, 'demo', db, translator, tsvc)
        ns1 = rt.get_name_service()
        ns2 = rt.get_name_service()
        assert ns1 is ns2

        # close 依次关闭 name_service、translation_service、db 且不因单个异常中断
        ns1_close = Mock(side_effect=RuntimeError('ns close boom'))
        ns1.close = ns1_close
        rt.close()
        ns1_close.assert_called_once()
        tsvc.close.assert_called_once()
        db.close.assert_called_once()
    finally:
        state.app_db.close()


# ---- next_run_at / due_action 边界 ----

def test_next_run_at_edge_cases():
    now = datetime(2026, 10, 17, 10, 0)
    # 停用任务 → None
    assert scheduler.next_run_at(_task('delay', {'minutes': 5}, enabled=False), now) is None
    # window once 次日已过期 → None
    t_exp = _task('window', {'start': '01:00', 'end': '02:00'},
                  repeat='once', armed='2026-10-16T08:00:00')
    assert scheduler.next_run_at(t_exp, now) is None
    # window 处于活跃窗口 → 返回 now
    t_active = _task('window', {'start': '09:00', 'end': '11:00'}, repeat='daily')
    assert scheduler.next_run_at(t_active, now) == now
    # window 尚未开始 → 当天 start；已过当天 start → 次日 start
    t_future = _task('window', {'start': '12:30', 'end': '14:00'}, repeat='daily')
    assert scheduler.next_run_at(t_future, now) == datetime(2026, 10, 17, 12, 30)
    t_past = _task('window', {'start': '08:15', 'end': '09:00'}, repeat='daily')
    assert scheduler.next_run_at(t_past, now) == datetime(2026, 10, 18, 8, 15)
    # 非法参数或未知调度类型 → None
    assert scheduler.next_run_at(_task('window', {'start': 'bad', 'end': '09:00'}), now) is None
    assert scheduler.next_run_at(_task('delay', {}), now) is None
    assert scheduler.next_run_at(_task('unknown', {}), now) is None


def test_due_action_invalid_timestamps_and_malformed_schedule():
    now = datetime(2026, 10, 17, 9, 5)
    # last_fired_at 损坏时忽略防抖，按正常计划判定
    t = _task('at', {'at': '2026-10-17T09:00:00'}, last_fired='not-a-date')
    assert scheduler.due_action(t, now, False) == 'fire'

    # 非法 schedule（缺字段或格式错误）→ None，不崩溃
    assert scheduler.due_action(_task('delay', {}), now, False) is None
    assert scheduler.due_action(_task('window', {'start': 'xx', 'end': 'yy'}), now, False) is None
    assert scheduler.due_action(_task('unknown', {}), now, False) is None

    # daily 任务若前一日已触发，次日窗口应重新触发
    t_daily = _task('at', {'at': '2026-10-17T09:00:00'}, repeat='daily',
                    last_fired='2026-10-16T09:02:00')
    assert scheduler.due_action(t_daily, now, False) == 'fire'

    # daily 任务当天同一小时触发且刚过 20 分钟防抖边界（09:20:00）时仍不得重复触发
    t_same_hour = _task('at', {'at': '2026-10-17T09:00:00'}, repeat='daily',
                        last_fired='2026-10-17T09:00:00')
    assert scheduler.due_action(t_same_hour, datetime(2026, 10, 17, 9, 20), False) is None


# ---- fire ----

async def test_fire_missing_project_records_status(appdb):
    state = SimpleNamespace(
        app_db=appdb, _scheduled_runtimes={},
        project_runtime=Mock(return_value=None),
    )
    tid = appdb.add_scheduled_task(_task('delay', {'minutes': 1}, project='ghost'))
    task = appdb.get_scheduled_task(tid)

    res = await scheduler.fire(state, task)
    assert res == {'error': 'project-missing'}
    saved = appdb.get_scheduled_task(tid)
    assert '项目不存在: ghost' in saved['last_status']
    assert saved['last_fired_at']


@pytest.mark.parametrize('prep_outcome,expect_error', [
    ({'state': 'running', 'issues': []}, True),
    ({'state': 'ready', 'issues': [{'code': 'source_changed_during_commit'}]}, True),
    ({'state': 'ready', 'issues': []}, False),
])
async def test_fire_name_prep_readiness_gates(
    appdb, tmp_path, monkeypatch, prep_outcome, expect_error,
):
    """需要人名数据的定时任务在准备未完成或源码变化时必须中止并释放运行时。"""
    db = Mock(db_path=tmp_path / 'project.db')
    rt = scheduler.ProjectRuntime(SimpleNamespace(), 'demo', db, None, None)
    prep = SimpleNamespace(wait_project_async=AsyncMock(return_value=prep_outcome))
    state = SimpleNamespace(
        app_db=appdb, _scheduled_runtimes={}, name_prep=prep,
        project_runtime=Mock(return_value=rt),
    )
    launch = AsyncMock(return_value={'job_id': 'j-ready'})
    monkeypatch.setattr('server.tasks.texts.start_translate_all', launch)

    tid = appdb.add_scheduled_task(_task('delay', {'minutes': 1}, kind='texts.translate-all.dialogue'))
    res = await scheduler.fire(state, appdb.get_scheduled_task(tid))
    if expect_error:
        assert 'error' in res
        db.close.assert_called_once()
        launch.assert_not_awaited()
        assert '人名数据准备失败' in appdb.get_scheduled_task(tid)['last_status']
    else:
        assert res == {'job_id': 'j-ready'}
        db.invalidate_name_caches.assert_called_once()
        launch.assert_awaited_once()
        assert state._scheduled_runtimes['j-ready'] is rt


async def test_fire_name_prep_cancelled_closes_runtime_and_reraises(appdb, tmp_path):
    db = Mock(db_path=tmp_path / 'project.db')
    rt = scheduler.ProjectRuntime(SimpleNamespace(), 'demo', db, None, None)
    prep = SimpleNamespace(wait_project_async=AsyncMock(side_effect=asyncio.CancelledError()))
    state = SimpleNamespace(
        app_db=appdb, _scheduled_runtimes={}, name_prep=prep,
        project_runtime=Mock(return_value=rt),
    )
    tid = appdb.add_scheduled_task(_task('delay', {'minutes': 1}, kind='export.game'))
    with pytest.raises(asyncio.CancelledError):
        await scheduler.fire(state, appdb.get_scheduled_task(tid))
    db.close.assert_called_once()


@pytest.mark.parametrize('kind,target_patch,return_val', [
    ('names.translate-all.character', 'server.tasks.names.start_names_all', {'job_id': 'j1'}),
    ('texts.failed-retry.dialogue', 'server.tasks.texts.start_failed_retry', {'job_id': 'j2'}),
    ('ui.hints-rebuild', 'server.tasks.texts.start_hints_rebuild', {'job_id': 'j3'}),
    ('export.game', 'server.tasks.export.start_export_game', {'job_id': 'j4'}),
    ('graph.story-build', 'server.tasks.graph.start_story_build', {'job_id': 'j5'}),
    ('graph.relations-build', 'server.tasks.graph.start_relations_build', {'job_id': 'j6'}),
    ('embedded.scan', 'server.tasks.embedded.start_embedded_scan', {'job_id': 'j7'}),
    ('project.export-zip', 'server.tasks.projects.start_export_zip', {'job_id': 'j8'}),
    ('texts.translate-all.dialogue', 'server.tasks.texts.start_translate_all', {'job_id': None, 'message': '已全部翻译'}),
    ('custom.unknown', None, None),
])
async def test_fire_dispatches_all_task_kinds_and_handles_noop(
    appdb, monkeypatch, kind, target_patch, return_val,
):
    db = Mock(db_path=':memory:')
    rt = scheduler.ProjectRuntime(SimpleNamespace(), 'demo', db, None, None)
    state = SimpleNamespace(
        app_db=appdb, _scheduled_runtimes={},
        project_runtime=Mock(return_value=rt),
    )
    if target_patch:
        monkeypatch.setattr(target_patch, AsyncMock(return_value=return_val))

    tid = appdb.add_scheduled_task(_task('delay', {'minutes': 1}, kind=kind))
    res = await scheduler.fire(state, appdb.get_scheduled_task(tid))
    saved = appdb.get_scheduled_task(tid)
    if return_val and return_val.get('job_id'):
        assert res == {'job_id': return_val['job_id']}
        assert saved['last_status'] == '已触发'
        assert saved['last_job_id'] == return_val['job_id']
        assert state._scheduled_runtimes[return_val['job_id']] is rt
    else:
        assert res == {'job_id': None}
        db.close.assert_called_once()
        assert saved['last_job_id'] == ''
        assert saved['last_status']


@pytest.mark.parametrize('exc', [
    ApiError(409, 'NO_TRANSLATOR', '请先配置模型'),
    RuntimeError('磁盘不可写'),
])
async def test_fire_handler_errors_close_runtime_and_record_status(appdb, monkeypatch, exc):
    db = Mock(db_path=':memory:')
    rt = scheduler.ProjectRuntime(SimpleNamespace(), 'demo', db, None, None)
    state = SimpleNamespace(
        app_db=appdb, _scheduled_runtimes={},
        project_runtime=Mock(return_value=rt),
    )
    monkeypatch.setattr('server.tasks.texts.start_translate_all', AsyncMock(side_effect=exc))
    tid = appdb.add_scheduled_task(_task('delay', {'minutes': 1}))
    res = await scheduler.fire(state, appdb.get_scheduled_task(tid))
    assert 'error' in res
    db.close.assert_called_once()
    assert '启动失败' in appdb.get_scheduled_task(tid)['last_status']


# ---- schedule_tick ----

async def test_schedule_tick_retries_deadline_cancel_and_stops_window_cross_midnight(
    appdb, monkeypatch,
):
    """stop_at 取消失败时保留截止时间等待下轮重试；跨午夜一次性窗口正确计算次日截止时间；stop 异常不中断循环。"""
    clock = Mock(wraps=datetime)
    clock.now.return_value = datetime(2026, 10, 17, 23, 10)
    monkeypatch.setattr(scheduler, 'datetime', clock)

    # 1) 已注册运行时到达 stop_at 但 cancel 抛错 → 保留 stop_at 与运行时
    db_old = Mock()
    rt_old = scheduler.ProjectRuntime(SimpleNamespace(), 'p_old', db_old, None, None)
    rt_old.stop_at = datetime(2026, 10, 17, 23, 0)
    cancel_mock = Mock(side_effect=[RuntimeError('temp busy'), True, RuntimeError('stop err')])
    state = SimpleNamespace(
        app_db=appdb,
        _scheduled_runtimes={'j_old': rt_old},
        jobs=Mock(cancel=cancel_mock),
    )
    jid_old = appdb.create_job('translate', 'old', {})
    state._scheduled_runtimes = {jid_old: rt_old}

    # 2) 跨午夜一次性窗口 23:00-02:00 应触发并设次日 02:00 stop_at
    tid_cross = appdb.add_scheduled_task(_task(
        'window', {'start': '23:00', 'end': '02:00'},
        repeat='once', armed='2026-10-17T22:00:00',
    ))
    db_new = Mock(db_path=':memory:')
    rt_new = scheduler.ProjectRuntime(state, 'demo', db_new, None, None)
    state.project_runtime = Mock(return_value=rt_new)
    monkeypatch.setattr('server.tasks.texts.start_translate_all', AsyncMock(return_value={'job_id': 'j_new'}))

    await scheduler.schedule_tick(state)
    # 第一次 cancel 失败 → stop_at 保留
    assert rt_old.stop_at == datetime(2026, 10, 17, 23, 0)
    # 跨午夜窗口截止时间落在次日 02:00，且一次性任务已停用
    assert state._scheduled_runtimes['j_new'].stop_at == datetime(2026, 10, 18, 2, 0)
    assert appdb.get_scheduled_task(tid_cross)['enabled'] is False

    # 下一轮重试 cancel 成功 → 清除 stop_at；同时测试 due_action == 'stop' 且 cancel 失败不崩溃
    tid_stop = appdb.add_scheduled_task(_task(
        'window', {'start': '09:00', 'end': '10:00'},
        repeat='daily', armed='2026-10-17T08:00:00', tid='t_stop',
    ))
    jid_stop = appdb.create_job('translate', 'stop_me', {})
    appdb.update_scheduled_task(tid_stop, last_job_id=jid_stop)

    await scheduler.schedule_tick(state)
    assert rt_old.stop_at is None
    assert [call.args[0] for call in cancel_mock.call_args_list] == [jid_old, jid_old, jid_stop]

    # jid_old 记录变为终态 → 运行时被释放
    appdb.update_job(jid_old, status='succeeded')
    await scheduler.schedule_tick(state)
    db_old.close.assert_called_once()
    assert jid_old not in state._scheduled_runtimes
