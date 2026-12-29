"""定时任务：调度判定 + 指定项目独立执行

三种调度方式（schedule_type，与「循环」正交）：
- delay   倒计时：armed_at + {minutes} 后触发一次（恒 once）
- at      时间点：{at: ISO} 触发一次；repeat=daily 则每天该时刻
- window  时间段：{start,end} "HH:MM"（支持跨午夜）窗口内触发；
          repeat=once 仅 armed_at 当天；窗口结束时取消进行中的任务
          （协作式取消——当前批次会收尾，与手动取消一致）

repeat_policy: once | daily。错过时间点/窗口不补跑（电脑未开即跳过，
任务中心可见 last_status）。

执行：ProjectRuntime 为目标项目独立构建 db/翻译器/服务，不依赖当前
打开的项目；jobs/logger/项目管理器复用全局 AppState。
"""
import asyncio
from contextlib import nullcontext
from datetime import datetime, timedelta

from .errors import ApiError
from .jobs.registry import JobRegistry


class ProjectRuntime:
    """指定项目的执行上下文（鸭子类型兼容 AppState 的任务工厂用法）。

    db/translator/translation_service/name_service 指向目标项目；
    其余属性（jobs/logger/run_sync/db_lock/project_manager/sdk_manager…）
    经 __getattr__ 委托全局 AppState。
    """

    __slots__ = ('_base', 'current_project', 'db', 'translator',
                 'translation_service', '_name_service', 'stop_at')

    def __init__(self, base, current_project, db, translator,
                 translation_service):
        self._base = base
        self.current_project = current_project
        self.db = db
        self.translator = translator
        self.translation_service = translation_service
        self._name_service = None
        self.stop_at = None

    def __getattr__(self, name):
        return getattr(self._base, name)

    async def db_call(self, fn, *args, **kwargs):
        """与 AppState.db_call 同语义（共享 db 写锁，避免并发写）"""
        async with self._base.db_lock:
            return await self._base.run_sync(fn, *args, **kwargs)

    def get_name_service(self, max_context_k: int = None,
                         max_context_tokens: int = None):
        from .errors import ApiError
        if self._name_service is None:
            if self.translation_service is None or self.translator is None:
                raise ApiError(409, 'NO_TRANSLATOR', '请先配置模型')
            from services.name_translation import NameTranslationService
            tokens = (
                max_context_tokens if max_context_tokens is not None
                else (max_context_k * 1024 if max_context_k is not None
                      else getattr(getattr(self.translator, 'config', None), 'max_context', None) or 8192)
            )
            self._name_service = NameTranslationService(
                db=self.db, translator=self.translator,
                translation_service=self.translation_service,
                logger=self._base.logger, max_context_tokens=tokens)
        return self._name_service

    def close(self):
        for svc in (self._name_service, self.translation_service):
            if svc is not None:
                try:
                    svc.close()
                except Exception:
                    pass
        if self.db is not None:
            try:
                self.db.close()
            except Exception:
                pass


# ---- 调度判定（纯函数，可单测） ----

_FIRE_LOCKOUT = timedelta(minutes=20)   # 循环任务距上次触发的最小间隔（tick 30s 的防抖）


def _local_time(value: str) -> datetime:
    """浏览器发送 UTC ISO 时间，旧库及调度时钟使用本地墙上时间。"""
    dt = datetime.fromisoformat(value)
    return dt.astimezone().replace(tzinfo=None) if dt.tzinfo else dt


def _minutes(now: datetime) -> int:
    return now.hour * 60 + now.minute


def _parse_hhmm(s: str) -> int:
    h, m = (int(x) for x in s.split(':')[:2])
    return h * 60 + m


def window_active(schedule: dict, now: datetime) -> bool:
    """窗口是否生效（支持跨午夜）"""
    start = _parse_hhmm(schedule['start'])
    end = _parse_hhmm(schedule['end'])
    m = _minutes(now)
    if start <= end:
        return start <= m < end
    return m >= start or m < end


def next_run_at(task: dict, now: datetime):
    """下次触发时间（无计划/已过期 → None），前端展示倒计时用"""
    if not task.get('enabled'):
        return None
    st = task['schedule_type']
    sch = task['schedule']
    try:
        if st == 'delay':
            armed = _local_time(task.get('armed_at') or now.isoformat())
            return armed + timedelta(minutes=float(sch['minutes']))
        if st == 'at':
            at = _local_time(sch['at'])
            if task.get('repeat_policy') == 'daily':
                cand = now.replace(hour=at.hour, minute=at.minute,
                                   second=0, microsecond=0)
                return cand if cand > now else cand + timedelta(days=1)
            return at if at > now else None
        if st == 'window':
            if task.get('repeat_policy') == 'once':
                armed = _local_time(
                    task.get('armed_at') or now.isoformat())
                if now.date() != armed.date() and now > armed:
                    return None
            start = _parse_hhmm(sch['start'])
            if window_active(sch, now):
                return now
            cand = now.replace(hour=start // 60, minute=start % 60,
                               second=0, microsecond=0)
            return cand if cand > now else cand + timedelta(days=1)
    except (KeyError, ValueError, TypeError):
        return None
    return None


def due_action(task: dict, now: datetime, last_active: bool) -> str | None:
    """当前时刻该任务的动作：'fire' | 'stop' | None

    last_active：该任务最近一次触发的 job 仍在运行/等确认。
    """
    st = task['schedule_type']
    sch = task['schedule']
    if not task.get('enabled'):
        return None
    last_fired = task.get('last_fired_at')
    fired_dt = None
    if last_fired:
        try:
            fired_dt = _local_time(last_fired)
        except ValueError:
            fired_dt = None

    if last_active:
        # 窗口结束：取消进行中的任务（无论进行到何种情况）
        if st == 'window' and not window_active(sch, now):
            return 'stop'
        return None
    if fired_dt and now - fired_dt < _FIRE_LOCKOUT:
        return None

    try:
        if st == 'delay':
            armed = _local_time(task.get('armed_at') or now.isoformat())
            if now >= armed + timedelta(minutes=float(sch['minutes'])):
                return 'fire'
        elif st == 'at':
            at = _local_time(sch['at'])
            if task.get('repeat_policy') == 'daily':
                cand = now.replace(hour=at.hour, minute=at.minute,
                                   second=0, microsecond=0)
                if fired_dt and fired_dt.date() == now.date() \
                        and fired_dt.hour == at.hour:
                    return None  # 今天已触发过
                if cand <= now <= cand + _FIRE_LOCKOUT:
                    return 'fire'
            elif at <= now <= at + _FIRE_LOCKOUT:
                return 'fire'
        elif st == 'window':
            if task.get('repeat_policy') == 'once':
                armed = _local_time(
                    task.get('armed_at') or now.isoformat())
                if now.date() != armed.date() and now > armed:
                    return None
            if window_active(sch, now):
                return 'fire'
    except (KeyError, ValueError, TypeError):
        return None
    return None


# ---- 触发执行 ----

async def fire(state, task: dict) -> dict:
    """立即执行定时任务：为任务目标项目构建运行时并启动对应任务体。

    返回 {job_id?, error?}；错误写入 task.last_status（不抛——调度循环
    不应因单个任务失败而中断）。
    """
    # 打开项目库到任务登记之间有多次 await，此时不能让目录被删除或替换。
    jobs = getattr(state, 'jobs', None)
    guard = (jobs.reserve('scheduler.start', '启动定时任务', task['project'])
             if isinstance(jobs, JobRegistry) else nullcontext())
    try:
        with guard:
            return await _start(state, task)
    except ApiError as exc:
        state.app_db.update_scheduled_task(
            task['id'], last_status=f'启动失败：{exc}',
            last_fired_at=datetime.now().isoformat(timespec='seconds'))
        return {'error': str(exc), 'code': exc.code}


async def _start(state, task: dict) -> dict:
    rt = state.project_runtime(task['project'])
    if rt is None:
        state.app_db.update_scheduled_task(
            task['id'], last_status=f'项目不存在: {task["project"]}',
            last_fired_at=datetime.now().isoformat(timespec='seconds'))
        return {'error': 'project-missing'}

    from llm_client import bind_request_context
    from prompt_store import request_snapshot
    try:
        context = await rt.db_call(request_snapshot, rt.db) if rt.translator is not None else {}
    except BaseException as exc:
        rt.close()
        if not isinstance(exc, Exception):
            raise
        state.app_db.update_scheduled_task(
            task['id'], last_status='无法读取目标项目提示词配置',
            last_fired_at=datetime.now().isoformat(timespec='seconds'))
        return {'error': 'prompt-snapshot-failed'}
    with bind_request_context(extra=context):
        return await _dispatch(state, task, rt)


async def _dispatch(state, task: dict, rt: ProjectRuntime) -> dict:
    kind = task['kind']
    params = task.get('params') or {}
    # 只等待用户已启动的扫描。没有在途扫描时沿用已提交的数据，禁止定时任务触发新扫描。
    needs_name_data = (
        kind.startswith('texts.translate-all.')
        or kind.startswith('names.translate-all.')
        or kind.startswith('texts.failed-retry.')
        or kind == 'export.game'
    )
    prep = getattr(state, 'name_prep', None)
    if needs_name_data and prep is not None and getattr(rt.db, 'db_path', None) and str(rt.db.db_path) != ':memory:':
        try:
            result = await prep.wait_project_async(rt.db.db_path)
            if result is not None:
                if result.get('state') not in ('ready', 'partial'):
                    raise RuntimeError('人名数据准备尚未完成')
                if any(i.get('code') == 'source_changed_during_commit' for i in result.get('issues', ())):
                    raise RuntimeError('准备期间源码已变化，请重新扫描')
                if hasattr(rt.db, 'invalidate_name_caches'):
                    rt.db.invalidate_name_caches()
        except asyncio.CancelledError:
            rt.close()
            raise
        except Exception as exc:
            rt.close()
            msg = f'人名数据准备失败：{exc}'
            state.app_db.update_scheduled_task(
                task['id'], last_status=msg, last_fired_at=datetime.now().isoformat(timespec='seconds'))
            return {'error': msg}
    result: dict
    try:
        if kind.startswith('texts.translate-all.'):
            from .tasks.texts import TranslateAllIn, start_translate_all
            ct = kind.rsplit('.', 1)[-1]
            scope = TranslateAllIn(
                filter_mode=params.get('filter_mode', 'all'),
                search=params.get('search', ''),
                character=params.get('character', ''))
            result = await start_translate_all(rt, ct, scope)
        elif kind.startswith('names.translate-all.'):
            from .tasks.names import start_names_all
            result = await start_names_all(rt, kind.rsplit('.', 1)[-1])
        elif kind.startswith('texts.failed-retry.'):
            from .tasks.texts import start_failed_retry
            ct = kind.rsplit('.', 1)[-1]
            result = await start_failed_retry(rt, ct, params.get('chunk_size', 10))
        elif kind == 'ui.hints-rebuild':
            from .tasks.texts import start_hints_rebuild
            result = await start_hints_rebuild(rt)
        elif kind == 'export.game':
            from .tasks.export import start_export_game
            result = await start_export_game(rt, params.get('shell', True))
        elif kind == 'graph.story-build':
            from .tasks.graph import start_story_build
            result = await start_story_build(
                rt, incremental=params.get('incremental', False),
                engine_render=False)
        elif kind == 'graph.relations-build':
            from .tasks.graph import start_relations_build
            result = await start_relations_build(rt, engine_render=False)
        elif kind == 'embedded.scan':
            from .tasks.embedded import start_embedded_scan
            result = await start_embedded_scan(rt)
        elif kind == 'project.export-zip':
            from .tasks.projects import start_export_zip
            result = await start_export_zip(rt, task['project'])
        else:
            result = {'job_id': None, 'message': f'未知任务类型: {kind}'}
    except (ApiError, asyncio.CancelledError):
        rt.close()
        raise
    except Exception as e:  # noqa: BLE001 — 调度循环不因单任务中断
        rt.close()
        state.app_db.update_scheduled_task(
            task['id'], last_status=f'启动失败: {e}',
            last_fired_at=datetime.now().isoformat(timespec='seconds'))
        return {'error': str(e)}
    # 注意：任务创建成功时不能在此关闭 rt——任务体在后台继续使用
    # db/翻译服务线程池（提前 close 会报 cannot schedule new futures
    # after shutdown）。任务退出时立即释放，避免下一次调度前目录仍被占用。
    job_id = (result or {}).get('job_id')
    if job_id:
        state._scheduled_runtimes[job_id] = rt
        jobs = getattr(state, 'jobs', None)
        if isinstance(jobs, JobRegistry) and (job := jobs.get(job_id)):
            def release():
                state._scheduled_runtimes.pop(job_id, None)
                rt.close()
            job.on_finished = release
        status = '已触发'
    else:
        rt.close()
        # 无事可做（如已全部翻译）：把原因写进上次状态，不显示成「触发了但没反应」
        status = (result or {}).get('message') or '已触发（无事可做）'
    state.app_db.update_scheduled_task(
        task['id'], last_job_id=job_id or '', last_status=status,
        last_fired_at=datetime.now().isoformat(timespec='seconds'))
    return {'job_id': job_id}


async def schedule_tick(state) -> None:
    """调度主循环单次扫描（默认 30s 一次；不并发、不补跑）"""
    # 释放已终结任务的项目运行时（db/翻译服务线程池随任务生命周期）
    now = datetime.now()
    terminal = ('succeeded', 'failed', 'cancelled', 'interrupted')
    for jid, rt in list(state._scheduled_runtimes.items()):
        rec = state.app_db.get_job(jid)
        if rec is None or rec['status'] in terminal:
            try:
                rt.close()
            finally:
                state._scheduled_runtimes.pop(jid, None)
        elif rt.stop_at is not None and now >= rt.stop_at:
            # 一次性计划在触发时已停用，运行中的任务仍需遵守原来的截止时间。
            try:
                state.jobs.cancel(jid)
            except Exception:
                continue  # 保留截止时间，下轮重试
            rt.stop_at = None
    tasks = state.app_db.list_scheduled_tasks(enabled_only=True)
    for t in tasks:
        last_active = False
        if t.get('last_job_id'):
            rec = state.app_db.get_job(t['last_job_id'])
            last_active = bool(rec and rec['status'] in
                               ('running', 'waiting_input'))
        action = due_action(t, now, last_active)
        if action == 'stop' and t.get('last_job_id'):
            try:
                state.jobs.cancel(t['last_job_id'])
            except Exception:
                pass
        elif action == 'fire':
            result = await fire(state, t)
            if (t['schedule_type'] == 'window' and t.get('repeat_policy') == 'once'
                    and result.get('job_id')):
                end = _parse_hhmm(t['schedule']['end'])
                deadline = now.replace(hour=end // 60, minute=end % 60, second=0, microsecond=0)
                if deadline <= now:
                    deadline += timedelta(days=1)
                state._scheduled_runtimes[result['job_id']].stop_at = deadline
            # 一次性任务（delay/at once/window once）触发后停用
            if t.get('repeat_policy') != 'daily':
                state.app_db.update_scheduled_task(t['id'], enabled=0)
