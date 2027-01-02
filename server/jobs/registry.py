"""Job / JobRegistry：任务生命周期、事件发射、ask/answer、取消"""
import asyncio
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import Context
from copy import deepcopy
import logging
import math
import os
import sqlite3
import threading
import time
import traceback
import uuid
from typing import Any, Awaitable, Callable

from logger import redact
from services.cancellation import JobCancelled

from ..appdb import AppDatabase, ScheduledStart
from ..errors import ApiError
from ..workspace_context import current_identity
from .activity import JobActivityState, MIN_PUSH_INTERVAL
from .concurrency import Occupation
from .events import EventBus
from .ownership import Owner, project_owner, resolve_owner
from .progress import stage_fields
from .task_log import Milestones, entry, outcome

_log = logging.getLogger('renpy_translator.jobs')

TERMINAL_STATUSES = ('succeeded', 'failed', 'cancelled', 'interrupted')


class JobRecoveryRequired(RuntimeError):
    """取消后未能确认回滚，不能按普通的在途异常归为已取消。"""


def without_candidate_previews(payload: dict) -> dict:
    """只剥离候选译本的样本，保留选择所需的标识与元数据，不修改调用方数据。"""
    candidates = payload.get('candidates') if isinstance(payload, dict) else None
    if not isinstance(candidates, (list, tuple)) or not any(
            isinstance(item, dict) and 'preview' in item for item in candidates):
        return payload
    return {**payload, 'candidates': [
        {k: v for k, v in item.items() if k != 'preview'} if isinstance(item, dict) else item
        for item in candidates]}


class Job:
    """运行中的任务句柄（仅内存；状态/事件持久化在 app.db）"""

    def __init__(self, registry: 'JobRegistry', job_id: str, kind: str, label: str,
                 owner: Owner = Owner('unknown')):
        self.registry = registry
        self.owner = owner
        self.id = job_id
        self.kind = kind
        self.label = label
        self.cancel_event = threading.Event()
        self._cancel_lock = threading.Lock()
        self._try_cancel: Callable[[], bool] | None = None
        self.committed_result: dict | None = None
        # 翻译停止时先禁止新请求；强停才关闭已发出的流。其他任务沿用立即取消。
        self.can_drain = kind.startswith(('texts.translate-', 'texts.failed-retry.', 'names.translate-all.'))
        self.abort_event = threading.Event() if self.can_drain else self.cancel_event
        self.done = False  # 任务体已结束（成功/失败/取消）
        self.on_finished: Callable[[], None] | None = None
        self._last_progress = (0.0, '', 0.0)  # 进度节流状态
        self._stage = stage_fields(kind, '', '', '', None, None)
        self._stage_revision = 0
        self._progress_lock = threading.RLock()
        self._milestones = Milestones()
        self._loop = asyncio.get_running_loop()
        self._answer_future: asyncio.Future | None = None
        self._question_id: str = ''
        self._candidate_question: dict | None = None
        self._activity = JobActivityState(job_id)
        self._activity_changed = asyncio.Event()
        self._tail_timer: asyncio.TimerHandle | None = None

    # ---- 实时 AI 活动（仅内存，不写库、不进回放历史） ----

    @property
    def activity_version(self) -> int:
        return self._activity.version

    def get_activity_snapshot(self) -> dict | None:
        return self._activity.snapshot()

    async def wait_activity(self, version: int, timeout: float):
        # 信号只唤醒订阅者，不排队保存模型片段。先清信号再核对版本，避免错过更新。
        self._activity_changed.clear()
        if self.activity_version != version or self.done:
            return
        try:
            async with asyncio.timeout(timeout):
                await self._activity_changed.wait()
        except TimeoutError:
            pass

    def _wake_activity(self) -> None:
        self._activity_changed.set()
        if self.registry.bus is not None:
            self.registry.bus.activity(self.id)

    def _flush_tail(self) -> None:
        self._tail_timer = None
        if not self.done:
            self._activity.flush_pending()
            self._wake_activity()

    def _schedule_tail(self) -> None:
        if not self._tail_timer and not self.done:
            self._tail_timer = self._loop.call_later(MIN_PUSH_INTERVAL, self._flush_tail)

    def clear_activity(self):
        self._activity.clear()
        self._loop.call_soon_threadsafe(self._wake_activity)

    def make_activity_callback(self):
        def _on_activity(event: dict):
            with self._progress_lock:
                if self.done or self.abort_event.is_set():
                    return
                if self._activity.update(event):
                    self._loop.call_soon_threadsafe(self._wake_activity)
                elif self.registry.bus is not None and not self._tail_timer:
                    self._loop.call_soon_threadsafe(self._schedule_tail)
        return _on_activity

    # ---- 事件发射（线程安全；落库即唯一事实源，SSE 端轮询回放） ----

    def _emit(self, kind: str, data: dict):
        if kind == 'status':
            data = {**data, **self._stage, 'stage_revision': self._stage_revision,
                    'overall': data.get('progress', self._last_progress[0])}
        try:
            seq = self.registry.app_db.add_event(self.id, kind, data)
        except Exception:
            # 终态快照已经提交，事件落库失败仍须唤醒窗口核对，不能编造持久序号。
            if kind == 'status':
                self._summary(kind, data, None)
            raise
        self._summary(kind, data, seq)

    def _summary(self, kind: str, data: dict, seq: int | None) -> None:
        if self.registry.bus is None:
            return
        if kind == 'log' and data.get('category') != 'start':
            kind = 'delta'
        # 聚合流仅提示补查。绝不广播日志、问题内容、结果、路径或活动片段。
        summary = dict(job_id=self.id, kind=self.kind, event=kind, seq=seq,
                       project=self.owner.project, project_id=self.owner.project_id,
                       generation=self.owner.generation, owner_kind=self.owner.owner_kind)
        if kind == 'status':
            summary['status'] = data['status']
        elif kind in ('question', 'answered', 'log'):
            summary['status'] = 'waiting_input' if kind == 'question' else 'running'
        if 'overall' in data:
            summary['overall'] = data['overall']
        self._loop.call_soon_threadsafe(self.registry.bus.publish, '_app',
                                       {'kind': 'job', 'data': summary})

    def _notify(self, kind: str, data: dict) -> None:
        """窗口通知丢失不能改变业务结果。提问和终态仍由调用方直接使用 _emit。"""
        try:
            self._emit(kind, data)
        except Exception as exc:
            _log.warning('任务 %s 通知 %s 写入失败 %s', self.id, kind, type(exc).__name__)

    def _write_log(self, data: dict) -> None:
        self._notify('log', data)

    def _save_progress(self, stage: str, progress: float | None = None) -> None:
        """快照与回放事件独立写入，任一失败仍尝试另一项。"""
        self._stage_revision += 1
        fields = dict(self._stage, stage=stage, stage_revision=self._stage_revision)
        if progress is not None:
            fields['progress'] = progress
        try:
            self.registry.app_db.update_job(self.id, **fields)
        except Exception as exc:
            _log.warning('任务 %s 进度快照写入失败 %s', self.id, type(exc).__name__)

    def emit_log(self, text: str, *, category: str = 'detail') -> None:
        """写入任务窗口及回放，忽略终态后迟到的回调。"""
        with self._progress_lock:
            if not self.done and text:
                self._write_log(entry(category, text))

    def emit_progress(self, value: float, text: str = '', *, stage_id: str = '',
                      unit: str = '', completed: int | None = None,
                      total: int | None = None) -> None:
        """回报进度：value 为 0-1（前端 ProgressLine 统一消费）。

        阶段内计数独立于总进度，unit 可为 bytes/files/items/platforms，未知总量为 None。
        文本格式约定（全项目统一）：
        - 进行中：「正在{动作}...」，可量化时追加计数
          「 ({done}/{total})」「 ({x}/{y} MB)」「第 {i}/{n} 批」；
        - 累计型（翻译批处理等）：「已处理 {done}/{total}…」；
        - 终态：简述结果和已知计数。
        """
        with self._progress_lock:
            if self.done or not math.isfinite(value):
                return
            text = redact(text) if text else ''
            now = time.monotonic()
            last_v, last_t, last_time = self._last_progress
            value = round(max(last_v, min(1.0, value)), 4)
            text = text or last_t
            fields = stage_fields(self.kind, text, stage_id, unit, completed, total)
            if last_time and value == last_v and text == last_t and fields == self._stage:
                return
            category = self._milestones.update(value, text, now)
            changed = any(fields[k] != self._stage[k] for k in ('stage_id', 'unit', 'total'))
            finished = fields['total'] is not None and fields['completed'] == fields['total']
            if (not changed and not finished and not category and last_time and value < 1
                    and now - last_time < 0.3 and value - last_v < 0.005):
                return
            self._last_progress = (value, text, now)
            self._stage = fields
            self._save_progress(text, value)
            self._notify('progress', dict(fields, value=value, text=text, overall=value,
                                          stage_revision=self._stage_revision))
            if category:
                self.emit_log(text, category=category)

    def emit_stage(self, stage: str, *, stage_id: str = '', unit: str = '',
                   completed: int | None = None, total: int | None = None) -> None:
        """切换阶段但不改变总进度。计数单位同 emit_progress。"""
        stage = redact(stage) if stage else ''
        with self._progress_lock:
            if self.done:
                return
            value, previous, ts = self._last_progress
            fields = stage_fields(self.kind, stage, stage_id, unit, completed, total)
            if stage == previous and fields == self._stage:
                return
            self._last_progress = value, stage, ts
            self._stage = fields
            self._save_progress(stage)
            self._notify('stage', dict(fields, stage=stage, overall=value,
                                       stage_revision=self._stage_revision))
            if self._milestones.update(value, stage, time.monotonic()):
                self.emit_log(stage, category='stage')

    # ---- 取消 ----

    def check_cancelled(self):
        if self.cancel_event.is_set():
            raise JobCancelled()

    def guard_cancellation(self, try_cancel: Callable[[], bool]) -> None:
        """暂存前安装持久取消裁决。已收到取消时抛 JobCancelled，禁止开始暂存。"""
        with self._cancel_lock:
            self.check_cancelled()
            self._try_cancel = try_cancel

    def cancel(self, *, immediate: bool = False) -> bool:
        """提交抢先完成时拒绝取消，强停也不能设置事件或发出停止通知。"""
        with self._cancel_lock:
            already = self.cancel_event.is_set()
            aborted = self.abort_event.is_set()
            if self.done or (not already and self._try_cancel and not self._try_cancel()):
                return False
            self.cancel_event.set()
            self._candidate_question = None
            if immediate:
                self.abort_event.set()
        # 先唤醒等待输入的协程，停止通知不参与取消判定。
        fut = self._answer_future
        if not already and fut is not None and not fut.done():
            def wake_cancelled():
                if self._answer_future is fut and not fut.done():
                    fut.set_exception(JobCancelled())
            self._loop.call_soon_threadsafe(wake_cancelled)
        hard = self.abort_event.is_set()
        with self._progress_lock:
            # 其他线程发出取消后，任务可能已经被唤醒并收尾。
            if self.done:
                return True
            if hard:
                self.clear_activity()
            if already and (not immediate or aborted):
                return True
            self._notify('stopping', {'immediate': hard})
            if not self.can_drain:
                self.emit_stage('正在取消')
            elif hard:
                self.emit_stage('正在取消（中止当前请求）…')
                self.emit_log('收到取消请求：正在中止在途模型请求并停止后续批次'
                              '（客户端断开不能保证服务端立即停止计费）')
            else:
                self.emit_stage('正在停止，等待当前批次返回并保存…')
                self.emit_log('停止后续批次和重试，等待已发请求返回并保存有效结果。')
        return True

    # ---- ask/answer ----

    @property
    def preview_question_id(self) -> str:
        if (self._candidate_question is None or self.done or self.cancel_event.is_set()
                or self._answer_future is None or self._answer_future.done()):
            return ''
        return self._question_id

    def candidate_question(self, question_id: str) -> dict | None:
        if question_id and question_id == self.preview_question_id:
            return deepcopy(self._candidate_question)
        return None

    async def ask(self, qtype: str, payload: dict) -> Any:
        """挂起任务等待用户输入。取消 → JobCancelled"""
        self.check_cancelled()
        qid = uuid.uuid4().hex[:8]
        public = without_candidate_previews(payload) if qtype == 'confirm' else payload
        question = {'question_id': qid, 'type': qtype, 'payload': public}
        db = self.registry.app_db
        db.update_job(self.id, status='waiting_input', question=question)
        try:
            self.emit_log('等待确认', category='status')
            self._emit('question', question)
            self._question_id = qid
            self._answer_future = self._loop.create_future()
            if public is not payload:
                self._candidate_question = deepcopy({**question, 'payload': payload})
                del payload
            # 发布问题期间可能已收到停止请求，此时 cancel 尚无 future 可唤醒。
            self.check_cancelled()
            answer = await self._answer_future
        finally:
            published = self._answer_future is not None
            self._candidate_question = None
            self._answer_future = None
            self._question_id = ''
            db.update_job(self.id, status='running', question=None)
            if published:
                self._notify('answered', {'question_id': qid})
        self.check_cancelled()
        choice = answer if isinstance(answer, dict) else {}
        action = choice.get('action')
        if action == 'cancel' or choice.get('ok') is False:
            message = '用户选择取消'
        elif action == 'refine_all':
            message = '请求精审'
        elif action == 'recheck':
            message = '请求灰区复核'
        else:
            message = '已确认'
        self.emit_log(message, category='status')
        return answer

    def try_answer(self, question_id: str, answer: Any) -> bool:
        """False = question_id 过期或未在等待（调用方返回 409）"""
        fut = self._answer_future
        if self.cancel_event.is_set() or fut is None or question_id != self._question_id or fut.done():
            return False
        if self._candidate_question is not None:
            # 回传整份列表或直接回传选中项时，也不能让样本随任务返回值进入历史。
            if isinstance(answer, dict):
                answer = without_candidate_previews(answer).copy()
                answer.pop('preview', None)
            self._candidate_question = None
        fut.set_result(answer)
        return True


class JobRegistry:
    """任务注册表：内存中的活跃任务 + db 持久化"""

    def __init__(self, app_db: AppDatabase, bus: EventBus,
                 current_project: Callable[[], str] = lambda: '',
                 project_key: Callable[[str], str] = os.path.normcase):
        self.app_db = app_db
        self.bus = bus
        self._current_project = current_project
        self._project_key = project_key
        self._jobs: dict[str, Job] = {}
        # create 和任务 finally 都在同一事件循环，不跨 await 进行检查和登记。
        self._claimed: set[tuple[str, str, int]] = set()
        self._active: dict[Occupation, str] = {}
        self._singles: Counter[tuple[str, str]] = Counter()
        self._preflight: dict[asyncio.Task, tuple[str, ScheduledStart]] = {}

    def _check(self, request: Occupation, *, code: str = 'JOB_ACTIVE', parent: str = '') -> None:
        for active, job_id in self._active.items():
            # 更新成功后在关闭任务前派生独立连接的本地扫描，仅豁免该父任务。
            if (parent and parent == job_id and active.kind == 'project.update'
                    and request.kind == 'embedded.auto' and active.project == request.project):
                continue
            if request.conflicts(active):
                # 复核窗口允许逐条精判，此时主任务已挂起，不会同时写入判定。
                if request.kind == 'single.embedded' and active.kind == 'embedded.scan' and job_id:
                    waiting = self._jobs[job_id]._answer_future
                    if waiting is not None and not waiting.done():
                        continue
                raise ApiError(409, code, f'无法同时执行，请等待「{active.label}」结束后再试')
        # 跨页清除可能在一个请求内占用数千个 ID，只需按项目和内容类型比较。
        for project, kind in self._singles:
            # 校对草稿只读，已在每次发送、读库及返回前复查原会话，关闭后会自行失效。
            if kind == 'draft' and request.kind in ('session.open', 'session.close'):
                continue
            if request.conflicts(Occupation(kind, '', project)):
                raise ApiError(409, code, '有条目正在处理，请等待完成后再试')

    @contextmanager
    def reserve(self, kind: str, label: str, project: str = '', *,
                code: str = 'JOB_ACTIVE', before_create: ScheduledStart | None = None) -> Iterator[None]:
        """跨 await 保护短操作。仅在同一协程最终登记任务时执行额外范围核对。"""
        request = Occupation(kind, label, self._project_key(project) if project else '')
        self._check(request, code=code)
        owner = asyncio.current_task() if before_create else None
        if owner is not None:
            self._preflight[owner] = project, before_create
        self._active[request] = ''
        try:
            yield
        finally:
            del self._active[request]
            if owner is not None:
                del self._preflight[owner]

    @contextmanager
    def claim_one(self, project: str, content: str, item_id: int, *, draft: bool = False) -> Iterator[None]:
        """按项目、内容类型及 ID 占用条目，草稿允许原会话失效。"""
        key = (self._project_key(project), content, int(item_id))
        if key in self._claimed:
            raise ApiError(409, 'JOB_ACTIVE', '条目正在翻译，请等待当前任务完成')
        kind = 'draft' if draft else 'single.' + content
        self._check(Occupation(kind, '', key[0]))
        group = key[0], kind
        self._singles[group] += 1
        self._claimed.add(key)
        try:
            from llm_client import bind_request_context
            owner = project_owner(project, key[0])
            with bind_request_context(extra={'project_id': owner.project_id,
                                             'generation': owner.generation}):
                yield
        finally:
            self._claimed.discard(key)
            self._singles[group] -= 1
            if not self._singles[group]:
                del self._singles[group]

    def create(self, kind: str, label: str, payload: dict,
               body: Callable[[Job], Awaitable[Any]],
               exclusive: bool = False) -> Job:
        """创建并启动任务。body(job) 为协程，返回值写入 result。

        登记前检查项目、共享资源和条目。exclusive 额外限制同一项目的同类任务。
        """
        payload = dict(payload)
        claim = payload.pop('_claim', None)
        target, scheduled = self._preflight.get(asyncio.current_task(), ('', None))
        owner = resolve_owner(kind, payload, claim[0] if claim else None, target,
                              self._current_project, self._project_key)
        project = self._project_key(owner.project) if owner.project else ''
        keys = set()
        if claim:
            _, content, ids = claim
            keys = {(project, content, int(item)) for item in ids}
            if not self._claimed.isdisjoint(keys):
                raise ApiError(409, 'ITEMS_ACTIVE', '所选条目正在翻译，请等待任务完成后再试')
        request = Occupation(kind, label, project, exclusive)
        self._check(request, parent=payload.pop('_parent', ''))
        from prompt_store import request_snapshot
        prompt_context = request_snapshot()
        scope = payload.get('_scope') or {}
        if owner.generation is not None and (
                scope.get('generation', owner.generation) != owner.generation
                or scope.get('project_id', owner.project_id) != owner.project_id):
            raise ApiError(409, 'SCOPE_CHANGED', '项目代次已变化，请重新选择')
        if scope.get('content') in ('ui', 'dialogue') and hasattr(scope, 'check_batch'):
            prompt_context['batch_guard'] = scope.check_batch
        operation_id = payload.pop('_operation_id', '')
        try:
            job_id = self.app_db.create_job(kind, label, payload, scheduled_start=scheduled,
                                            operation_id=operation_id, **vars(owner))
        except sqlite3.IntegrityError as exc:
            if not scheduled or str(exc) != 'schedule project changed':
                raise
            raise ApiError(409, 'SCHEDULE_CHANGED', '定时任务项目已变化，请刷新后重试') from exc
        if job_id is None:
            raise ApiError(409, 'SCHEDULE_CHANGED', '定时任务已变化，请刷新后重试')
        self._claimed.update(keys)
        self._active[request] = job_id
        job = Job(self, job_id, kind, label, owner)
        self._jobs[job_id] = job
        job.emit_log(label, category='start')

        async def _run():
            from db.failed_repo import failure_origin
            from llm_client import RequestCancelledError, bind_request_context
            from logger import begin_trace, end_trace
            token = begin_trace(job.id)
            _log.info('任务开始 %s', kind)
            try:
                with bind_request_context(
                    cancel_event=job.cancel_event,
                    on_activity=job.make_activity_callback(),
                    job_id=job.id,
                    extra={**prompt_context, 'abort_event': job.abort_event,
                           'project_id': owner.project_id, 'generation': owner.generation,
                           'scheduled': bool(scheduled),
                           'cache_scope': (job.id, scope.get('context', ''))},
                ):
                    with failure_origin(job.id if kind.startswith('texts.translate-') else ''):
                        result = await body(job)
                if job.cancel_event.is_set():
                    self._finalize(job, {'status': 'cancelled'},
                                   {'status': 'cancelled'})
                else:
                    if isinstance(result, dict) and (result.get('stashed') or result.get('failed')):
                        _log.error('任务部分失败 %s，未完成 %s', kind, result.get('stashed') or result.get('failed'))
                    terminal = {'status': 'succeeded', 'result': result or {}}
                    # A successful terminal deletes both the original scope and completion ledger.
                    if (owner.project_id and scope and kind.startswith('texts.translate-')
                            and isinstance(result, dict) and result.get('stashed')):
                        terminal.update(status='failed', error='任务部分失败时，已保存的结果仍然有效。在任务中心重试原任务，只会补做原范围内未完成的内容。')
                    if kind == 'export.game' and isinstance(result, dict) and result.get('platform_errors'):
                        reasons = result['platform_errors']
                        terminal.update(status='failed', error=' / '.join(
                            f'{target} {message}' for target, message in reasons.items()))
                    self._finalize(job, dict(terminal, progress=1.0), terminal)
            except (JobCancelled, RequestCancelledError):
                self._finalize(job, {'status': 'cancelled'},
                               {'status': 'cancelled'})
            except Exception as e:
                if job.cancel_event.is_set() and not isinstance(e, JobRecoveryRequired):
                    # 取消归一化：cancel 后任务体在飞操作撞到的异常（连接中断、
                    # 文件占用等）一律按取消处理，任务体无需各自判断；
                    # 异常留痕——取消窗口内的真实错误（磁盘/代码缺陷）不应消失
                    _log.info('任务 %s 取消窗口内异常已归一化为 cancelled: %s',
                              job.id, e, exc_info=True)
                    self._finalize(job, {'status': 'cancelled'},
                                   {'status': 'cancelled'})
                else:
                    _log.exception('任务失败 %s，进度 %.1f%%', kind, job._last_progress[0] * 100,
                                   extra={'diagnostic_event': f'job.{kind}'})
                    message = f'{redact(e)}（错误编号 {job.id}）'
                    detail = redact(traceback.format_exc())
                    err = f'{message}\n\n{detail}'
                    self._finalize(
                        job, {'status': 'failed', 'error': err},
                        {'status': 'failed', 'error': message,
                         'detail': detail})
            finally:
                end_trace(token)
                if job.on_finished:
                    try:
                        job.on_finished()
                    except Exception:
                        _log.exception('任务资源释放失败 %s', job.id)
                    job.on_finished = None
                del self._active[request]
                self._claimed.difference_update(keys)
                job.done = True
                # 句柄保留在内存中直到终态事件送达（前端可能立刻 answer/cancel 已结束的任务）
                self._loop_gc(job_id)

        asyncio.create_task(_run())
        return job

    def _finalize(self, job: Job, fields: dict, event: dict):
        """终态收尾：先更新任务记录、后落终态事件（SSE 轮询端据此关流）。

        关停窗口内库可能已关闭：失败仅记日志，shutdown 兜底会把
        残留活跃任务标为 interrupted。
        """
        with job._progress_lock:
            job.done = True
            if job.committed_result is not None and fields['status'] != 'succeeded':
                # 以持久提交回执为准，清理或通知异常不能使已生效操作变得可重试。
                fields = event = {'status': 'succeeded', 'result': job.committed_result}
            value, text, _ = job._last_progress
            success = fields['status'] == 'succeeded'
            # 只有明确的完成说明可以保留，避免终态仍显示“正在…”。
            stage = text if success and value == 1 and not text.startswith('正在') else ''
            fields.update(stage=stage, progress=1.0 if success else value)
            event.update(stage=stage, progress=fields['progress'])
        job.clear_activity()
        try:
            published = None
            if success and job.owner.owner_kind == 'pending':
                result = fields.get('result') or {}
                name = result.get('project_name') or job.owner.project
                if name:
                    published = project_owner(name, self._project_key(name))
            self.app_db.update_job(job.id, **fields, **job._stage, stage_revision=job._stage_revision,
                                   published_owner=vars(published) if published else None)
            if published:
                job.owner = published
        except Exception as e:
            _log.warning('任务 %s 终态写库失败: %s', job.id, e, exc_info=True)
            # 非关停场景（如 result 含不可 JSON 序列化对象）不能把任务
            # 留成 running 僵尸（SSE 永不关流、exclusive 永久 409）：
            # 降级补落 failed（纯字符串 payload，不会再因序列化失败）；
            # 关停窗口内库已关闭时内层 try 兜住，由 shutdown 兜底标 interrupted
            if job.committed_result is not None or (job._try_cancel and fields['status'] == 'cancelled'):
                # 已持久裁决的任务只可补写同一结果。仍失败时由启动恢复读取回执。
                try:
                    self.app_db.update_job(job.id, **fields)
                    job._emit('status', event)
                except Exception as exc:
                    _log.warning('任务 %s 终态待恢复 %s', job.id, type(exc).__name__)
            elif fields.get('status') != 'failed':
                try:
                    self.app_db.update_job(
                        job.id, status='failed',
                        error=f'任务收尾失败: {redact(e)}', progress=value, stage='')
                    job._emit('status', {'status': 'failed',
                                         'error': f'任务收尾失败: {redact(e)}'})
                except Exception:
                    _log.warning('任务 %s 降级收尾也失败', job.id, exc_info=True)
        else:
            # 记录已提交。通知失败时 SSE 从记录恢复，不能将成功任务改为可重试。
            try:
                job._write_log(outcome(event, job.kind))
                job._emit('status', event)
            except Exception as exc:
                _log.warning('任务 %s 终态通知失败 %s', job.id, type(exc).__name__)

    def _loop_gc(self, job_id: str):
        """终态任务句柄延迟回收（10 分钟，够前端重连取终态）"""
        asyncio.get_running_loop().call_later(600, self._jobs.pop, job_id, None, context=Context())

    def get(self, job_id: str) -> Job | None:
        """项目会话只能取得本项目同代次句柄，主页及调度器可以跨项目管理。"""
        job = self._jobs.get(job_id)
        if job and (identity := current_identity()) and identity != (job.owner.project_id, job.owner.generation):
            return None
        return job

    def waiting_job(self, job_id: str, question_id: str, project: str) -> Job | None:
        """只有原项目中仍未回答的问题可以接受附属操作。"""
        job = self.get(job_id)
        if (not job or job.done or job.cancel_event.is_set() or job._question_id != question_id
                or job._answer_future is None or job._answer_future.done()):
            return None
        key = self._project_key(project)
        if any(jid == job_id and scope.project == key for scope, jid in self._active.items()):
            return job
        return None

    def answer(self, job_id: str, question_id: str, answer: Any) -> bool:
        job = self.get(job_id)
        if not job:
            return False
        if job.kind == 'embedded.scan' and question_id == job._question_id:
            for active, ident in self._active.items():
                if ident == job_id and self._singles[active.project, 'single.embedded']:
                    raise ApiError(409, 'JOB_ACTIVE', '无法同时执行，请等待「单条精判」结束后再试')
        return job.try_answer(question_id, answer)

    def cancel(self, job_id: str, *, immediate=False) -> bool:
        job = self.get(job_id)
        if not job or job.done:
            return False
        return job.cancel(immediate=immediate)
