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
import sqlite3
from contextlib import nullcontext
from datetime import datetime, timedelta

from .appdb import RETIRED_RETRY
from .errors import ApiError
from .jobs.registry import JobRegistry


class ProjectRuntime:
    """指定项目的执行上下文（鸭子类型兼容 AppState 的任务工厂用法）。

    仅共享明确声明的应用服务。项目库、翻译器和人名服务均属于目标项目。
    """

    _shared = ('root', 'app_db', 'jobs', 'logger', 'run_sync', 'project_manager',
               'sdk_manager', 'resolve_sdk_path', 'name_prep', 'workspaces', 'temp_dir')
    __slots__ = ('_base', 'current_project', 'db', 'translator',
                 'translation_service', '_name_service', 'stop_at', '_closed', *_shared)

    def __init__(self, base, current_project, db, translator,
                 translation_service):
        self._base = base
        for key in self._shared:
            if hasattr(base, key):
                setattr(self, key, getattr(base, key))
        self.current_project = current_project
        self.db = db
        self.translator = translator
        self.translation_service = translation_service
        self._name_service = None
        self.stop_at = None
        self._closed = False

    async def db_call(self, fn, *args, **kwargs):
        """与交互任务共享指定项目的写锁。"""
        ws = getattr(self._base, 'workspaces', None)
        async with (ws.lock_for(self.current_project) if ws else self._base.db_lock):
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

    def close(self) -> None:
        """释放本次独占的服务、模型和项目连接。重复调用安全。"""
        if self._closed:
            return
        self._closed = True
        model = self.translator
        if model is getattr(self._base, 'translator', None):
            model = None
        for svc in (self._name_service, self.translation_service, getattr(model, '_llm', model), self.db):
            if svc is not None:
                try:
                    svc.close()
                except Exception:
                    pass


class _BatchRuntime(ProjectRuntime):
    """批译和人名服务借用本次调度的独占翻译器，连接仍由原运行时收尾。"""

    def __init__(self, rt):
        super().__init__(rt._base, rt.current_project, rt.db, rt.translator, rt.translation_service)
        self.stop_at = rt.stop_at

    def require_model_ready(self):
        from config_manager import validate_model_capacity
        cfg = self.translator.config
        try:
            validate_model_capacity(cfg.max_context, cfg.max_tokens, provider=cfg.provider, api_base=cfg.api_base)
        except ValueError as exc:
            raise ApiError(400, 'MODEL_CONFIG_INCOMPLETE',
                           f'模型配置「{cfg.config_name}」不完整或无效：{exc}，请前往「模型配置」补全') from exc
        return cfg

    def build_frozen_translator(self):
        # 重新读取全局配置会把等待人名准备的任务转到新端点，甚至刷新已撤销的额度版本。
        return self.translator, self.require_model_ready()


# ---- 调度判定（纯函数，可单测） ----

_FIRE_LOCKOUT = timedelta(minutes=20)   # 循环任务距上次触发的最小间隔（tick 30s 的防抖）


def _local_time(value: str) -> datetime:
    """浏览器发送 UTC ISO 时间，旧库及调度时钟使用本地墙上时间。"""
    dt = datetime.fromisoformat(value)
    return dt.astimezone().replace(tzinfo=None) if dt.tzinfo else dt


def _minutes(now: datetime) -> int:
    return now.hour * 60 + now.minute


def _parse_hhmm(s: str) -> int:
    if not isinstance(s, str):
        raise ValueError('需要 HH:MM')
    h, m = (int(x) for x in s.split(':'))
    if not (0 <= h < 24 and 0 <= m < 60):
        raise ValueError('需要 HH:MM')
    return h * 60 + m


def window_active(schedule: dict, now: datetime) -> bool:
    """窗口是否生效（支持跨午夜）"""
    start = _parse_hhmm(schedule['start'])
    end = _parse_hhmm(schedule['end'])
    m = _minutes(now)
    if start <= end:
        return start <= m < end
    return m >= start or m < end


def _window_end(schedule: dict, now: datetime) -> datetime:
    end = _parse_hhmm(schedule['end'])
    deadline = now.replace(hour=end // 60, minute=end % 60, second=0, microsecond=0)
    return deadline if deadline > now else deadline + timedelta(days=1)


def _last_fire(task: dict) -> datetime | None:
    try:
        return _local_time(task['last_fired_at']) if task.get('last_fired_at') else None
    except (ValueError, TypeError, OverflowError):
        return None


def _window_run(task: dict, now: datetime) -> datetime | None:
    """同一窗口最多启动一次，跨午夜时按窗口起点归属日期。"""
    sch = task['schedule']
    start = _parse_hhmm(sch['start'])
    end = _parse_hhmm(sch['end'])
    if start == end:
        return None
    once = task.get('repeat_policy') == 'once'
    if once:
        armed = _local_time(task.get('armed_at') or now.isoformat())
        if now.date() != armed.date() and now > armed:
            return None
    opening = now.replace(hour=start // 60, minute=start % 60, second=0, microsecond=0)
    if window_active(sch, now):
        if opening > now:
            opening -= timedelta(days=1)
        last = _last_fire(task)
        if not last or last < opening:
            return now
    elif opening > now:
        return opening
    return None if once else opening + timedelta(days=1)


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
                cand = max(at, datetime.combine(now.date(), at.time()))
                return cand if cand > now else cand + timedelta(days=1)
            return at if at > now else None
        if st == 'window':
            return _window_run(task, now)
    except (KeyError, ValueError, TypeError, OverflowError):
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
    fired_dt = _last_fire(task)

    if last_active:
        # 窗口结束：取消进行中的任务（无论进行到何种情况）
        try:
            if st == 'window' and not window_active(sch, now):
                return 'stop'
        except (KeyError, ValueError, TypeError):
            # 旧配置已经无法确定安全的执行窗口。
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
                cand = datetime.combine(now.date(), at.time())
                if now < at or (fired_dt and fired_dt >= cand):
                    return None
                if cand <= now <= cand + _FIRE_LOCKOUT:
                    return 'fire'
            elif at <= now <= at + _FIRE_LOCKOUT:
                return 'fire'
        elif st == 'window':
            if _window_run(task, now) == now:
                return 'fire'
    except (KeyError, ValueError, TypeError, OverflowError):
        return None
    return None


# ---- 触发执行 ----

def validate_params(kind: str, params: dict) -> None:
    """保存与触发时均检查参数，尤其不能忽略旧计划中的范围限制。"""
    fields = {
        'export.game': {'shell': bool},
        'graph.story-build': {'incremental': bool},
        'embedded.scan': {'skip_ai_prescreen': bool},
    }.get(kind, {})
    if kind.startswith('texts.translate-all.'):
        fields = {'filter_mode': str, 'search': str, 'character': str}
    elif kind.startswith('names.translate-all.'):
        fields = {'mode': str}
    if kind.startswith('texts.failed-retry.'):
        raise ApiError(400, 'BAD_KIND', RETIRED_RETRY)
    if (kind.startswith('texts.translate-all.')
            and kind.rsplit('.', 1)[-1] not in ('dialogue', 'ui')):
        raise ApiError(400, 'BAD_PARAMS', '翻译范围无效，请重新选择')
    if not isinstance(params, dict) or any(type(v) is not fields.get(k) for k, v in params.items()):
        raise ApiError(400, 'BAD_PARAMS', '任务参数不匹配，请核对任务类型和执行范围')
    if params.get('filter_mode', 'all') not in ('all', 'untranslated', 'translated'):
        raise ApiError(400, 'BAD_PARAMS', '翻译范围无效，请重新选择')
    if kind == 'texts.translate-all.ui' and params.get('character'):
        raise ApiError(400, 'BAD_PARAMS', '界面翻译不支持按角色筛选，请重新设置范围')
    if 'mode' in params and params['mode'] != kind.rsplit('.', 1)[-1]:
        raise ApiError(400, 'BAD_PARAMS', '人名模式与任务类型不一致，请核对后重新保存')


PAUSED_FOR_REVIEW = '已暂停待复核'
RECREATE_PLAN = '无法确认定时计划的项目身份，请重新创建计划'


def schedule_path_issue(state, name: str) -> str:
    """包括旧计划在内，不能把非法名称清洗为另一项目再发起请求。"""
    if not name or name.strip() != name or name in ('.', '..'):
        return RECREATE_PLAN
    directory = getattr(getattr(state, 'project_manager', None), 'project_dir', None)
    if directory is None:
        return ''
    path = directory(name)
    if path.name != name or (path.drive and name.endswith('.')):
        return RECREATE_PLAN
    return PAUSED_FOR_REVIEW if path.is_symlink() or path.is_junction() else ''


def target_issue(state, task: dict, *, verify_binding: bool = False) -> str:
    """空串表示可用。显示层只核对目录，写入和执行还须核对持久计划绑定。"""
    name, identity = task['project'], task['project_id']
    if not identity:
        return RECREATE_PLAN
    if issue := schedule_path_issue(state, name):
        return issue
    catalog = state.project_manager.catalog
    try:
        if verify_binding:
            # 即使重新读盘暂时成功，也不能把第一次失败的绑定校验当作授权。
            if catalog.schedule_matches(task):
                return ''
        current, generation = catalog.check(name)
    except ApiError as exc:
        if (exc.code in ('PROJECT_NOT_FOUND', 'PROJECT_BUSY')
                or isinstance(exc.__cause__, (OSError, sqlite3.OperationalError))):
            return PAUSED_FOR_REVIEW
        return RECREATE_PLAN
    except (OSError, sqlite3.OperationalError):
        return PAUSED_FOR_REVIEW
    if current != identity or not generation:
        return RECREATE_PLAN
    return PAUSED_FOR_REVIEW if verify_binding else ''


def _pause_target(state, task, issue):
    vars(state).get('_schedule_targets', {}).pop((task['project'], task['project_id']), None)
    if task['enabled']:
        if not state.app_db.update_scheduled_task(task['id'], expected=task, enabled=False, last_status=issue):
            raise ApiError(409, 'SCHEDULE_CHANGED', '定时任务已变化，请刷新后重试')


def verify_schedule_target(state, task: dict, *, pause: bool) -> str:
    """不使用列表缓存。临时失联也先停用，由用户确认恢复，绝不自动补跑。"""
    vars(state).get('_schedule_targets', {}).pop((task['project'], task['project_id']), None)
    issue = target_issue(state, task, verify_binding=True)
    if issue and pause:
        _pause_target(state, task, issue)
    return issue


async def fire(state, task: dict, *, manual: bool = False) -> dict:
    """同一计划同一时刻只允许一个启动者。手动执行不占用自动触发时间。

    返回 {job_id?, error?}；错误写入 task.last_status（不抛——调度循环
    不应因单个任务失败而中断）。
    """
    # 计划 ID 属于当前应用实例，在同一事件循环内检查并占用，期间不让出执行权。
    tid = task.get('id')
    if tid and 'revision' not in task and isinstance(getattr(state, 'jobs', None), JobRegistry):
        # 兼容内部调用方刚创建的简表，登记之前仍须取得完整且一致的修订。
        saved = await state.run_sync(state.app_db.get_scheduled_task, tid)
        if not saved or any(saved.get(k) != v for k, v in task.items()):
            return {'error': 'schedule-changed'}
        task = saved
    # 占用项目之前拦截链接。即使随后目录恢复，也必须按本次看到的修订暂停。
    if issue := schedule_path_issue(state, task.get('project', '')):
        if issue == PAUSED_FOR_REVIEW:
            try:
                await state.run_sync(_pause_target, state, task, issue)
            except ApiError as exc:
                if exc.code == 'SCHEDULE_CHANGED':
                    return {'error': 'schedule-changed'}
                raise
            return {'error': issue, 'code': 'PROJECT_UNAVAILABLE'}
        return {'error': 'project-missing'}
    if task.get('kind', '').startswith('texts.failed-retry.'):
        if task.get('enabled'):
            state.app_db.update_scheduled_task(tid, expected=task, enabled=False, last_status=RETIRED_RETRY)
        return {'error': RETIRED_RETRY, 'code': 'BAD_KIND'}
    starting = vars(state).setdefault('_scheduled_starting', set())
    if tid in starting or (task.get('last_job_id') and task['last_job_id'] in state._scheduled_runtimes):
        return {'error': '该定时任务正在启动或执行，请等待完成后再试', 'code': 'SCHEDULE_ACTIVE'}
    starting.add(tid)
    try:
        return await _launch(state, task, manual)
    finally:
        starting.discard(tid)


async def _launch(state, task: dict, manual: bool) -> dict:
    # 打开项目库到任务登记之间有多次 await，此时不能让目录被删除或替换。
    jobs = getattr(state, 'jobs', None)
    deadline = None
    started = datetime.now()

    def trigger_fields():
        if manual:
            return {}
        fields = {'last_fired_at': started.isoformat(timespec='seconds')}
        if task.get('repeat_policy') != 'daily':
            fields['enabled'] = False
        return fields

    def verify_plan(job_id):
        # 由 AppDatabase 在登记锁内调用，禁止回调中再次访问数据库。
        if deadline is not None and datetime.now() >= deadline:
            raise ApiError(409, 'WINDOW_ENDED', '时间段已结束，未启动任务')
        return task, dict(trigger_fields(), last_job_id=job_id, last_status='已发起执行' if manual else '已触发')

    guard = (jobs.reserve('scheduler.start', '启动定时任务', task['project'], before_create=verify_plan)
             if isinstance(jobs, JobRegistry) else nullcontext())
    try:
        with guard:
            validate_params(task.get('kind', ''), task.get('params', {}))
            catalog = getattr(getattr(state, 'project_manager', None), 'catalog', None)
            if catalog:
                issue = await state.run_sync(verify_schedule_target, state, task, pause=True)
                if issue == PAUSED_FOR_REVIEW:
                    return {'error': issue, 'code': 'PROJECT_UNAVAILABLE'}
                if issue:
                    return {'error': 'project-missing'}
            if task.get('schedule_type') == 'window':
                if not manual and not window_active(task['schedule'], started):
                    raise ApiError(409, 'WINDOW_ENDED', '时间段已结束，未启动任务')
                deadline = _window_end(task['schedule'], started)
            # 登记时创建的后台协程继承截止时间。排队、拆批和重发在每次准入时独立复核。
            from llm_client import bind_request_context
            with bind_request_context(extra={'stop_at': deadline} if deadline else None):
                result = await _start(state, task, deadline)
    except ApiError as exc:
        if exc.code == 'SCHEDULE_CHANGED':
            return {'error': 'schedule-changed'}
        result = {'error': str(exc), 'code': exc.code, 'status': f'启动失败：{exc}'}
    except Exception:
        msg = '启动失败，请检查目标项目和任务配置'
        result = {'error': msg, 'status': msg}

    # last_job_id / last_status 供用户查看最近一次执行，last_fired_at 只供调度判重。
    if status := result.pop('status', None):
        if result.get('job_id') and isinstance(jobs, JobRegistry):
            return result  # 登记成功时已在事务内同步触发状态
        fields = dict(trigger_fields(), last_status=status)
        if 'job_id' in result:
            fields['last_job_id'] = result['job_id'] or ''
            if manual and result['job_id']:
                fields['last_status'] = '已发起执行'
        # 即便没有创建任务，读取待处理范围也可能跨越一次改期。原子保存状态和停用标志。
        saved = state.app_db.update_scheduled_task(task['id'], expected=task, **fields)
        if not saved and not result.get('job_id'):
            return {'error': 'schedule-changed'}
    return result


async def _start(state, task: dict, deadline: datetime | None) -> dict:
    if task.get('kind') in ('embedded.auto', 'backup.verify'):
        # 本地任务自行管理短期连接，运行时仅用于跟踪窗口截止时间。
        name = task['project']
        if not await state.run_sync(state.project_manager.project_exists, name):
            return {'error': 'project-missing', 'status': f'项目不存在: {name}'}
        rt = ProjectRuntime(state, name, None, None, None)
        rt.stop_at = deadline
        return await _dispatch(state, task, rt)
    # 模型配置与撤销代次需在同一配置锁内取得。run_sync 取消时会等待工作线程，
    # 通过外部变量接回已经打开的连接，避免取消后丢失返回值。
    rt = None

    def construct():
        nonlocal rt
        rt = state.project_runtime(task['project'])

    try:
        if hasattr(state, 'config_call'):
            await state.config_call(construct)
        else:
            construct()
    except BaseException:
        if rt is not None:
            rt.close()
        raise
    if rt is None:
        return {'error': 'project-missing', 'status': f'项目不存在: {task["project"]}'}
    rt.stop_at = deadline

    from llm_client import bind_request_context
    from prompt_store import request_snapshot
    try:
        context = await rt.db_call(request_snapshot, rt.db) if rt.translator is not None else {}
    except BaseException as exc:
        rt.close()
        if not isinstance(exc, Exception):
            raise
        return {'error': 'prompt-snapshot-failed', 'status': '无法读取目标项目提示词配置'}
    with bind_request_context(extra=context):
        return await _dispatch(state, task, rt)


async def _dispatch(state, task: dict, rt: ProjectRuntime) -> dict:
    kind = task['kind']
    params = task.get('params') or {}
    # 只等待用户已启动的扫描。没有在途扫描时沿用已提交的数据，禁止定时任务触发新扫描。
    needs_name_data = (
        kind.startswith('texts.translate-all.')
        or kind.startswith('names.translate-all.')
        or kind == 'export.game'
    )
    prep = getattr(state, 'name_prep', None)
    if needs_name_data and prep is not None and getattr(rt.db, 'db_path', None) and str(rt.db.db_path) != ':memory:':
        try:
            result = await prep.wait_project_async(rt.db.db_path)
            # 人名准备可能耗时很久。用户改期、暂停或收紧筛选后，旧计划不能继续发起批译。
            if state.app_db.get_scheduled_task(task['id']) != task:
                rt.close()
                return {'error': 'schedule-changed'}
            if rt.stop_at is not None and datetime.now() >= rt.stop_at:
                raise ApiError(409, 'WINDOW_ENDED', '时间段已结束，未启动任务')
            if result is not None:
                if result.get('state') not in ('ready', 'partial'):
                    raise RuntimeError('人名数据准备尚未完成')
                if any(i.get('code') == 'source_changed_during_commit' for i in result.get('issues', ())):
                    raise RuntimeError('准备期间源码已变化，请重新扫描')
                if hasattr(rt.db, 'invalidate_name_caches'):
                    rt.db.invalidate_name_caches()
        except (ApiError, asyncio.CancelledError):
            rt.close()
            raise
        except Exception:
            rt.close()
            msg = '人名数据准备失败，请检查目标项目的人名数据后再试'
            return {'error': msg, 'status': msg}
    result: dict
    try:
        batch_kind = kind.startswith(('texts.translate-all.', 'names.translate-all.'))
        batch = _BatchRuntime(rt) if batch_kind and rt.translator is not None else rt
        if kind.startswith('texts.translate-all.'):
            from .tasks.texts import TranslateAllIn, start_translate_all
            ct = kind.rsplit('.', 1)[-1]
            scope = TranslateAllIn(
                filter_mode=params.get('filter_mode', 'all'),
                search=params.get('search', ''),
                character=params.get('character', ''))
            result = await start_translate_all(batch, ct, scope)
        elif kind.startswith('names.translate-all.'):
            from .tasks.names import start_names_all
            result = await start_names_all(batch, kind.rsplit('.', 1)[-1])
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
            result = await start_embedded_scan(rt, **params)
        elif kind == 'embedded.auto':
            from .tasks.scheduled_local import start_local_scan
            result = start_local_scan(state, task['project'])
        elif kind == 'backup.verify':
            from .tasks.scheduled_local import start_linked_backup_verify
            result = await start_linked_backup_verify(state, task['project'])
        elif kind == 'project.export-zip':
            from .tasks.projects import start_export_zip
            result = await start_export_zip(rt, task['project'])
        else:
            result = {'job_id': None, 'message': f'未知任务类型: {kind}'}
    except BaseException:
        rt.close()
        raise
    # 注意：任务创建成功时不能在此关闭 rt——任务体在后台继续使用
    # db/翻译服务线程池（提前 close 会报 cannot schedule new futures
    # after shutdown）。任务退出时立即释放，避免下一次调度前目录仍被占用。
    job_id = (result or {}).get('job_id')
    if job_id:
        state._scheduled_runtimes[job_id] = rt
        jobs = getattr(state, 'jobs', None)
        if isinstance(jobs, JobRegistry) and (job := jobs.get(job_id)):
            timer = None
            if rt.stop_at is not None:
                # 其他计划可能正在等待人名准备，不能依赖下一轮串行扫描才请求停止。
                delay = max(0., (rt.stop_at - datetime.now()).total_seconds())
                timer = asyncio.get_running_loop().call_later(delay, jobs.cancel, job_id)

            previous = job.on_finished

            def release():
                if timer is not None:
                    timer.cancel()
                state._scheduled_runtimes.pop(job_id, None)
                try:
                    if previous:
                        previous()
                finally:
                    rt.close()
            job.on_finished = release
        status = '已触发'
    else:
        rt.close()
        # 无事可做（如已全部翻译）：把原因写进上次状态，不显示成「触发了但没反应」
        status = (result or {}).get('message') or '已触发（无事可做）'
    return {'job_id': job_id, 'status': status}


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
            # 所有窗口都使用启动时的截止时间，计划停用、改期或删除不影响在途任务。
            try:
                state.jobs.cancel(jid)
            except Exception:
                continue  # 保留截止时间，下轮重试
            rt.stop_at = None
    catalog = getattr(getattr(state, 'project_manager', None), 'catalog', None)
    if catalog:
        await state.run_sync(catalog.pause_unbound)
    tasks = state.app_db.list_scheduled_tasks(enabled_only=True)
    for t in tasks:
        # 启动上一项时可能等待人名准备，用户可在此期间停用、删除或缩小下一项的范围。
        now = datetime.now()
        last_active = False
        if t.get('last_job_id'):
            if t['last_job_id'] in state._scheduled_runtimes:
                # 已按原窗口处理。不要再用编辑后的时间段提前取消或重复取消。
                continue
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
            if state.app_db.get_scheduled_task(t['id']) != t:
                continue
            await fire(state, t)
