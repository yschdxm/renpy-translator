"""定时任务 API：CRUD + 立即执行（触发判定在 server/scheduler.py）"""
import re
from contextlib import asynccontextmanager, nullcontext
from datetime import datetime, timedelta
from time import monotonic
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import AliasChoices, BaseModel, Field

from ..deps import get_state
from ..errors import ApiError
from ..scheduler import (PAUSED_FOR_REVIEW, RECREATE_PLAN, next_run_at, target_issue,
                         schedule_path_issue, validate_params, verify_schedule_target)
from ..state import AppState

_DISPLAY_TTL = 60


def _display_issue(state, task, cache, *, duplicates, refresh):
    """只缓存成功校验的展示状态。复制项目产生身份冲突时，原库文件属性可能完全不变。"""
    name = task['project']
    key = name, task['project_id']
    if not key[1] or key[1] in duplicates:
        cache.pop(key, None)
        return RECREATE_PLAN
    if issue := schedule_path_issue(state, name):
        cache.pop(key, None)
        return issue
    path = state.project_manager.project_dir(name) / 'project.db'
    try:
        stat = path.stat()
    except OSError:
        cache.pop(key, None)
        return PAUSED_FOR_REVIEW
    stamp = stat.st_dev, stat.st_ino, stat.st_mtime_ns, stat.st_size
    now = monotonic()
    previous = cache.get(key)
    if not refresh and previous and previous[0] == stamp and previous[1] > now:
        return ''
    cache.pop(key, None)
    issue = target_issue(state, task)
    if not issue:
        cache[key] = stamp, now + _DISPLAY_TTL
    return issue


def _checked_tasks(state, *, startup=False, refresh=False):
    """启动恢复后核对磁盘标记。列表只读，维护临时移走目录时不能误停计划。"""
    tasks = state.app_db.list_scheduled_tasks(enabled_only=startup)
    issues = {}
    cache = vars(state).setdefault('_schedule_targets', {})
    duplicates = state.project_manager.catalog.duplicates
    for task in tasks:
        key = task['project'], task['project_id']
        issue = RECREATE_PLAN
        if task['kind'] in SUPPORTED_KINDS:
            if key not in issues:
                issues[key] = _display_issue(state, task, cache, duplicates=duplicates, refresh=startup or refresh)
            issue = issues[key]
        if startup and issue:
            state.app_db.update_scheduled_task(task['id'], expected=task, enabled=False, last_status=issue)
        task['target_available'] = not issue
    for key in cache.keys() - issues.keys():
        cache.pop(key, None)
    return tasks


@asynccontextmanager
async def _lifespan(app):
    state = app.state.app_state
    await state.run_sync(_checked_tasks, state, startup=True)
    yield


router = APIRouter(prefix='/scheduled', tags=['scheduled'], lifespan=_lifespan)

# 可定时的任务类型（与直接执行一致的细粒度；项目创建/更新需用户输入文件，不可定时）
SUPPORTED_KINDS = {
    'texts.translate-all.dialogue': '对话批量翻译',
    'texts.translate-all.ui': 'UI 字符串翻译',
    'names.translate-all.both': '人名翻译+分析',
    'names.translate-all.name': '人名翻译',
    'names.translate-all.analyze': '角色分析',
    'export.game': '导出游戏',
    'embedded.scan': '提取内嵌文本',
    'embedded.auto': '自动扫描内嵌文本',
    'backup.verify': '校验原游戏备份',
    'ui.hints-rebuild': '重建界面文本出处',
    'graph.story-build': '构建剧情图',
    'graph.relations-build': '构建关系图',
    'project.export-zip': '导出项目包',
}

_HHMM = re.compile(r'^([01]?\d|2[0-3]):[0-5]\d$')


def _validate_schedule(schedule_type: str, schedule: dict, repeat: str) -> None:
    if schedule_type not in ('delay', 'at', 'window'):
        raise ApiError(400, 'BAD_SCHEDULE',
                       '执行方式无效，仅支持：延迟执行、指定时间、时间段')
    if repeat not in ('once', 'daily'):
        raise ApiError(400, 'BAD_SCHEDULE',
                       '重复方式无效，仅支持：执行一次、每天执行')
    try:
        if schedule_type == 'delay':
            minutes = schedule.get('minutes', 0)
            if isinstance(minutes, bool) or float(minutes) <= 0:
                raise ValueError('minutes 必须为正数')
            # 同时拒绝非有限值及超出日期范围的倒计时。
            datetime.now() + timedelta(minutes=float(minutes))
        elif schedule_type == 'at':
            at = datetime.fromisoformat(schedule['at'])
            # 已过的时间不能设置（防呆：错过不补跑，过去时点永不执行）
            # 前端 ISO 带时区，与同 tz 的 now 比较（避免 aware/naive 混比）
            now = datetime.now(at.tzinfo) if at.tzinfo else datetime.now()
            if at <= now:
                raise ValueError('触发时间必须晚于当前时刻')
        elif schedule_type == 'window':
            if not (_HHMM.match(schedule.get('start', ''))
                    and _HHMM.match(schedule.get('end', ''))):
                raise ValueError('start/end 需为 HH:MM')
            start = tuple(map(int, schedule['start'].split(':')))
            end = tuple(map(int, schedule['end'].split(':')))
            if start == end:
                raise ValueError('时间段的开始和结束时间不能相同')
            if repeat == 'once' and start < end:
                # 「仅一次」的窗口限今天：结束时间必须还没过
                h, m = end
                now = datetime.now()
                end_today = now.replace(hour=h, minute=m, second=0, microsecond=0)
                if end_today <= now:
                    raise ValueError('仅一次的时间段限今天：结束时间需晚于当前时刻')
    except (KeyError, TypeError, ValueError, OverflowError) as e:
        raise ApiError(400, 'BAD_SCHEDULE', f'调度配置无效: {e}') from e


class CreateIn(BaseModel, extra='forbid'):
    name: str = Field(min_length=1, max_length=100)
    kind: str
    project: str = ''
    project_id: str = ''
    generation: int | None = Field(default=None, strict=True, ge=1)
    params: dict = {}
    schedule_type: str
    schedule: dict
    repeat_policy: str = 'once'
    armed_at: Optional[str] = None  # 旧版表单可能附带此字段，起算时间由服务端生成


class UpdateIn(BaseModel, extra='forbid'):
    revision: int | None = Field(default=None, strict=True, ge=1,
                                 validation_alias=AliasChoices('revision', 'expected_revision'))
    project_id: str | None = None
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    kind: Optional[str] = None
    project: Optional[str] = None
    params: Optional[dict] = None
    schedule_type: Optional[str] = None
    schedule: Optional[dict] = None
    repeat_policy: Optional[str] = None
    enabled: Optional[bool] = None
    armed_at: Optional[str] = None   # 兼容旧版，实际起算时间由服务端生成


def _name(value: str) -> str:
    if not value.strip():
        raise ApiError(400, 'BAD_SCHEDULE', '请填写任务名称')
    return value.strip()


def _require_target(state, project: str) -> None:
    issue = schedule_path_issue(state, project)
    if issue == PAUSED_FOR_REVIEW:
        raise ApiError(409, 'PROJECT_UNAVAILABLE', '请检查项目目录后重试')
    if issue:
        raise ApiError(404, 'PROJECT_NOT_FOUND', '目标项目不存在，请重新创建定时任务')


def _changed():
    return ApiError(409, 'SCOPE_CHANGED', '计划已修改或删除，请刷新后重试')


async def _read_task(state, task_id: str, revision: int | None):
    task = await state.run_sync(state.app_db.get_scheduled_task, task_id)
    if not task:
        raise ApiError(404, 'NOT_FOUND', f'定时任务不存在: {task_id}')
    if revision is not None and revision != task['revision']:
        raise _changed()
    return task


@router.get('')
async def list_tasks(state: AppState = Depends(get_state), refresh: bool = False):
    tasks = await state.run_sync(_checked_tasks, state, refresh=refresh)
    now = datetime.now()
    out = []
    for t in tasks:
        row = dict(t)
        nxt = next_run_at(t, now) if t['target_available'] else None
        row['next_run_at'] = nxt.isoformat(timespec='seconds') if nxt else None
        out.append(row)
    return {'tasks': out, 'kinds': SUPPORTED_KINDS}


@router.post('')
async def create_task(req: CreateIn, state: AppState = Depends(get_state)):
    if req.kind not in SUPPORTED_KINDS:
        raise ApiError(400, 'BAD_KIND', f'不支持的任务类型：{req.kind}')
    catalog = state.project_manager.catalog
    project, expected = await state.run_sync(
        catalog.resolve, req.project or req.project_id, req.project_id, write=True)
    _require_target(state, project)
    validate_params(req.kind, req.params)
    repeat = req.repeat_policy
    if req.schedule_type == 'delay':
        repeat = 'once'  # 倒计时恒为一次
    _validate_schedule(req.schedule_type, req.schedule, repeat)
    reserve = getattr(getattr(state, 'jobs', None), 'reserve', None)
    with reserve('schedule.edit', '创建定时计划', project) if reserve else nullcontext():
        # 旧客户端只传名称。首次解析与取得目录占用之间可能已删除并同名重建。
        if not expected and await state.run_sync(catalog.resolve, project, '', write=True) != (project, ''):
            raise ApiError(409, 'SCOPE_CHANGED', '项目身份或版本已变化，请刷新项目列表')
        if not await state.run_sync(state.project_manager.project_exists, project):
            raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {project}')
        identity, generation = await state.run_sync(catalog.check, project)
        if (not identity or not generation or (expected and identity != expected)
                or (req.generation is not None and (not expected or req.generation != generation))):
            raise ApiError(409, 'SCOPE_CHANGED', '项目身份或版本已变化，请刷新项目列表')
        tid = await state.run_sync(state.app_db.add_scheduled_task, {
            'name': _name(req.name), 'kind': req.kind, 'project': project,
            'project_id': identity, 'generation': generation,
            'params': req.params, 'schedule_type': req.schedule_type,
            'schedule': req.schedule, 'repeat_policy': repeat, 'enabled': True,
        })
    return {'id': tid, 'project_id': identity, 'revision': 1}


@router.put('/{task_id}')
async def update_task(task_id: str, req: UpdateIn,
                      state: AppState = Depends(get_state)):
    task = await _read_task(state, task_id, req.revision)
    if req.project_id is not None and req.project_id != task['project_id']:
        raise _changed()
    fields = {}
    if ((req.kind is not None and req.kind != task['kind'])
            or (req.project is not None and req.project != task['project'])):
        raise ApiError(400, 'BAD_SCHEDULE', '修改目标项目或任务类型请新建定时任务')
    if req.name is not None:
        fields['name'] = _name(req.name)
    if req.params is not None or req.enabled:
        validate_params(task['kind'], req.params if req.params is not None else task['params'])
    if req.params is not None:
        fields['params'] = req.params
    changed = req.schedule_type is not None or req.schedule is not None or req.repeat_policy is not None
    if changed or (req.enabled and task['repeat_policy'] == 'once'):
        st = req.schedule_type if req.schedule_type is not None else task['schedule_type']
        sch = req.schedule if req.schedule is not None else task['schedule']
        repeat = req.repeat_policy if req.repeat_policy is not None else task['repeat_policy']
        if st == 'delay':
            repeat = 'once'
        _validate_schedule(st, sch, repeat)
        fields.update(schedule_type=st, schedule=sch, repeat_policy=repeat)
        if st == 'delay' or (st == 'window' and repeat == 'once'):
            fields['armed_at'] = datetime.now().isoformat(timespec='seconds')
    if req.enabled is not None:
        fields['enabled'] = req.enabled
    verify = bool(fields) and fields != {'enabled': False}
    if verify:
        _require_target(state, task['project'])
    with state.jobs.reserve('schedule.edit', '编辑', task['project']) if verify else nullcontext():
        if verify:
            issue = await state.run_sync(verify_schedule_target, state, task, pause=bool(req.enabled))
            if issue == PAUSED_FOR_REVIEW:
                raise ApiError(409, 'PROJECT_UNAVAILABLE', '请检查项目目录后重试')
            if issue:
                raise ApiError(404, 'PROJECT_NOT_FOUND', '目标项目不存在，请重新创建定时任务')
            if req.enabled and task['last_status'] == PAUSED_FOR_REVIEW:
                fields['last_status'] = ''
        if fields and not await state.run_sync(state.app_db.update_scheduled_task, task_id,
                                               expected=task, **fields):
            raise _changed()
    return {'ok': True, 'revision': task['revision'] + bool(fields)}


@router.delete('/{task_id}')
async def delete_task(task_id: str, state: AppState = Depends(get_state), revision: int | None = None):
    task = await _read_task(state, task_id, revision)
    ok = await state.run_sync(state.app_db.delete_scheduled_task, task_id, task['revision'])
    if not ok:
        raise _changed()
    return {'ok': True}


@router.post('/{task_id}/run-now')
async def run_now(task_id: str, state: AppState = Depends(get_state), revision: int | None = None):
    """立即执行一次（不消耗/不改变计划本身）"""
    from ..scheduler import fire
    task = await _read_task(state, task_id, revision)
    result = await fire(state, task, manual=True)
    if result.get('code') == 'SCHEDULE_ACTIVE':
        raise ApiError(409, 'JOB_ACTIVE', result['error'])
    if result.get('error') == 'schedule-changed':
        raise _changed()
    if result.get('error') == 'project-missing':
        raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {task["project"]}')
    if result.get('code') in ('BAD_PARAMS', 'BAD_KIND'):
        raise ApiError(400, result['code'], result['error'])
    if result.get('code') in ('JOB_ACTIVE', 'ITEMS_ACTIVE', 'NO_BACKUP', 'WINDOW_ENDED', 'PROJECT_UNAVAILABLE'):
        raise ApiError(409, result['code'], result['error'])
    if result.get('job_id'):
        return {'job_id': result['job_id'], 'message': '已发起执行'}
    saved = await state.run_sync(state.app_db.get_scheduled_task, task_id)
    return {'job_id': None, 'message': (saved or {}).get('last_status') or '未能发起（详见任务中心/上次状态）'}
