"""数据根级出站调度。并发占用、滚动一分钟用量和预算均从 app.db 的同一事务读取。"""
import asyncio
import json
import os
import sqlite3
import threading
import time
import uuid
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterator

from llm_client import FatalAPIError, RequestCancelledError
from usage_accounting import PRICE_FIELDS, cost_units, normalized

from . import quota_ledger as ledger
from .diagnostics import _has_write_field
from .errors import ApiError
from .usage import effective_price, price_for, reservation_units, server_fallback


@dataclass(eq=False)
class _Ticket:
    project: str
    config: str
    model: str
    background: bool
    inputs: int
    outputs: int
    kind: str
    cancellation: tuple
    revoked: bool = False


def _check_time(ctx, cancel):
    if any(event is not None and event.is_set() for event in (cancel, ctx.get('cancel_event'))):
        raise RequestCancelledError()
    remaining = None
    for deadline in (ctx.get('stop_at'), ctx.get('deadline')):
        if isinstance(deadline, datetime):
            delay = deadline.timestamp() - time.time()
        elif isinstance(deadline, (float, int)):
            delay = deadline - time.monotonic()
        else:
            continue
        if delay <= 0:
            raise RequestCancelledError('发送窗口已截止')
        remaining = delay if remaining is None else min(remaining, delay)
    return remaining


def _check(ctx, cancel):
    _check_time(ctx, cancel)
    if guard := ctx.get('quality_guard'):
        guard()
    if guard := ctx.get('batch_guard'):
        guard(ctx.get('batch_ids', ()))


def _check_owner(db, ctx, project):
    if ctx.get('project_id') and ctx['project_id'] != project:
        raise FatalAPIError(409, '请求的项目与模型快照不符')
    if ctx.get('generation') is not None and db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='projects'").fetchone():
        if not db.execute("""SELECT 1 FROM projects WHERE project_id=? AND generation=?
                             AND status='active'""", (project, ctx['generation'])).fetchone():
            raise FatalAPIError(409, '项目已关闭或内容代次已变化，请重新打开')
    if not (job_id := ctx.get('job_id')):
        return False
    try:
        job = ledger.job_scope(db, job_id)
    except LookupError as exc:
        raise FatalAPIError(409, '原任务不存在，请重新核对范围') from exc
    if job is None:  # 独立调度器没有任务模块
        return False
    # 旧计划从失败暂存列表重新选取，无法证明属于同一个原任务。
    # 按原任务 ID 恢复时，服务端核对范围后创建新的 translate-all 任务。
    if job['kind'].startswith('texts.failed-retry.'):
        raise FatalAPIError(409, '请从原任务恢复未完成条目')
    if (not job['project_id'] or job['project_id'] != project
            or job['generation'] != ctx.get('generation')):
        raise FatalAPIError(409, '请求的项目或内容代次与原任务不符')
    if job['status'] != 'running' and not (
            job['status'] == 'waiting_input' and job['kind'] == 'embedded.scan'):
        raise FatalAPIError(409, '任务已停止，请重新核对范围')
    return bool(job['schedule_id'])


def _owner_file(path):
    # 锁随进程退出释放。另一个仍在工作的服务打开同一数据根时，不能收回它的占用。
    f = path.open('a+b')
    try:
        f.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except BaseException:
        f.close()
        raise


def _recover(db, root):
    for owner, in db.execute("""SELECT DISTINCT owner FROM quota_ledger
                                WHERE status IN ('reserved','sending')""").fetchall():
        if len(owner) != 32 or not owner.isalnum():
            continue
        path = root / ('.rt-quota-' + owner)
        try:
            lock = _owner_file(path)
        except OSError:
            continue
        with lock:
            db.execute("""UPDATE quota_ledger SET
                status=CASE WHEN status='reserved' THEN 'released' ELSE 'pending' END,
                warning=(status='sending'), version=version+1
                WHERE owner=? AND status IN ('reserved','sending')""", (owner,))
        path.unlink(missing_ok=True)


class QuotaService:
    """每个 AppState 持有一个实例。构建时恢复失效占用，close 停止准入，允许在途结算。"""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.path = self.root / 'data' / 'app.db'
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._cv = threading.Condition()
        self._queue = deque()
        self._turn: _Ticket | None = None
        self._timer: _Ticket | None = None
        self._recheck_at = 0.
        self._recent = deque(maxlen=256)
        self._priority = 0
        self._closed = False
        self._owner = uuid.uuid4().hex
        self._lock_file = None
        self._active = 0
        self._management = threading.BoundedSemaphore(2)
        self._management_times = deque()
        # 连接测试也可能长时间等待配额，不能占用 db_call 共用的默认线程池。
        self._probes = ThreadPoolExecutor(max_workers=5, thread_name_prefix='model-test')
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript(ledger.SCHEMA)
            with db:
                db.execute('BEGIN IMMEDIATE')
                _recover(db, self.root)

    @contextmanager
    def _db(self, write=False):
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield db

    def revision(self, config: str) -> int:
        """读取持久撤销代次，不能复用因其他服务实例变更而过期的快照。"""
        with self._db() as db:
            return ledger.revision(db, config)

    def _wake_waiters(self):
        self._timer = None
        self._cv.notify_all()

    def _wait(self, ticket, remaining, delay):
        """一个等待者负责计时与查看取消位。其他线程只在排队状态改变或各自截止时醒来。"""
        if self._timer is not None:
            self._cv.wait(remaining)
            return
        self._timer = ticket
        wait = None if self._turn else delay
        if remaining is not None:
            wait = remaining if wait is None else min(wait, remaining)
        # threading.Event 无法通知条件锁。只有队列含可取消请求时才需要检查取消位。
        if any(t.cancellation for t in self._queue):
            wait = .1 if wait is None else min(wait, .1)
        self._cv.wait(wait)
        if self._timer is ticket:
            self._timer = None
            if any(event.is_set() for t in self._queue for event in t.cancellation):
                self._wake_waiters()

    def _reschedule(self):
        """持有条件锁时失效共享选择，下一名醒来的等待者负责重新计算。"""
        self._turn = None
        self._recheck_at = 0.
        self._wake_waiters()

    def invalidate(self, config: str) -> None:
        """凭据或端点更换、删除后，阻止旧快照开始新尝试。"""
        with self._cv:
            try:
                with self._db(True) as db:
                    db.execute("""INSERT INTO quota_revisions VALUES (?, 1)
                                  ON CONFLICT(config) DO UPDATE SET revision=revision+1""", (config,))
                for ticket in self._queue:
                    if ticket.config == config:
                        ticket.revoked = True
            except sqlite3.Error:
                self._closed = True
                raise
            finally:
                self._reschedule()

    def _check_revision(self, db, config):
        if self._closed:
            raise RequestCancelledError('配额服务已关闭')
        if config.quota_revision != ledger.revision(db, config.config_name):
            raise FatalAPIError(409, '模型配置已失效，请重新启动任务')

    def _unlock(self):
        if self._lock_file:
            path = Path(self._lock_file.name)
            self._lock_file.close()
            self._lock_file = None
            path.unlink(missing_ok=True)

    def close(self) -> None:
        """唤醒排队任务，不提前释放网络线程仍在使用的名额。"""
        with self._cv:
            self._closed = True
            self._probes.shutdown(wait=False, cancel_futures=True)
            self._reschedule()
            if not self._active:
                self._unlock()

    async def run_probe(self, probe):
        """排队也计入连接测试时限。取消协程时让工作线程停止准入、退避和网络等待。"""
        from llm_client import TEST_CONNECTION_TIMEOUT, run_in_executor_with_context

        stop = threading.Event()
        deadline = time.monotonic() + TEST_CONNECTION_TIMEOUT
        try:
            async with asyncio.timeout(TEST_CONNECTION_TIMEOUT):
                # 不能在事件循环上等账本锁。执行器与 shutdown 串行化提交，工作线程再核对关闭状态。
                try:
                    work = run_in_executor_with_context(
                        asyncio.get_running_loop(), self._probes, probe,
                        extra_ctx={'cancel_event': stop, 'abort_event': stop, 'deadline': deadline})
                except RuntimeError:
                    if not self._closed:
                        raise
                    return {'success': False, 'error': '配额服务已关闭'}
                return await work
        except TimeoutError:
            return {'success': False, 'error': '发送窗口已截止'}
        finally:
            stop.set()

    def policies(self) -> dict:
        """读取限制与当前周期用量，不改写账本。"""
        with self._cv, self._db() as db:
            policy = ledger.settings(db)
            now = time.time()
            policy['budgets'] = [ledger.balance(db, b, now) for b in policy['budgets']]
            active = db.execute("""SELECT count(*) FROM quota_ledger
                                   WHERE status IN ('reserved','sending')""").fetchone()[0]
            return dict(policy, active=active, waiting=len(self._queue), blocked=ledger.blocked(db))

    def save_policies(self, settings: dict) -> dict:
        """按版本原子替换校验后的策略。旧金额和发送时分组保持原样。"""
        with self._cv, self._db(True) as db:
            current = ledger.settings(db)
            if current['version'] != settings['version']:
                raise ApiError(409, 'QUOTA_CONFLICT', '配额策略已更新，请刷新')
            db.execute('INSERT OR REPLACE INTO quota_policies VALUES(1,?,?)',
                       (settings['version'] + 1, json.dumps(settings)))
            self._reschedule()
        return self.policies()

    def ledger(self, page: int = 1, size: int = 20, status: str = '', project_id: str = '') -> dict:
        """读取脱敏明细，页码从 1 开始。"""
        filters = {k: v for k, v in (('status', status), ('project_id', project_id)) if v}
        clause = ' WHERE ' + ' AND '.join(f'{k}=?' for k in filters) if filters else ''
        with self._db() as db:
            total = db.execute('SELECT count(*) FROM quota_ledger' + clause,
                               tuple(filters.values())).fetchone()[0]
            rows = db.execute('SELECT * FROM quota_ledger' + clause +
                              ' ORDER BY rowid DESC LIMIT ? OFFSET ?',
                              (*filters.values(), size, (page - 1) * size))
            return dict(items=[ledger.public(r) for r in rows], total=total, page=page, size=size)

    def reconcile(self, send_id: str, **values) -> dict:
        """人工核对，不触发模型调用。"""
        with self._cv, self._db(True) as db:
            return ledger.reconcile(db, send_id, **values)

    @contextmanager
    def management(self) -> Iterator[None]:
        """模型目录与远端缓存清理共用独立的两路、每分钟 60 次管理通道。"""
        if not self._management.acquire(False):
            raise FatalAPIError(429, '管理请求过多，请稍后重试')
        try:
            with self._cv:
                now = time.monotonic()
                while self._management_times and self._management_times[0] <= now - 60:
                    self._management_times.popleft()
                if self._closed or len(self._management_times) >= 60:
                    raise FatalAPIError(429, '管理请求过多，请稍后重试')
                self._management_times.append(now)
            yield
        finally:
            self._management.release()

    def _select(self, db, policy, now):
        active, calls, volume = Counter(), Counter(), Counter()
        cooling = set()
        # 同进程的释放和改策略会直接通知。另一进程无法通知本条件锁，整队共用一次兜底复核。
        wake = now + 1.
        rows = db.execute("""SELECT account,model,stamp,tokens,status,cooldown FROM quota_ledger
            WHERE stamp>? OR status IN ('reserved','sending') OR cooldown>?""", (now-60, now))
        for account, model, stamp, tokens, status, cooldown in rows:
            if cooldown > now:
                cooling.add(account)
                wake = min(wake, cooldown)
            if status != 'released' and stamp > now - 60:
                wake = min(wake, stamp + 60)
            for scope in (None, ('group', account), ('model', model)):
                if status in ('reserved', 'sending'):
                    active[scope] += 1
                if status != 'released' and (stamp > now - 60 or status == 'reserved'):
                    calls[scope] += 1
                    volume[scope] += tokens
        ranks = {p: i for i, p in enumerate(self._recent)}
        limits = {(p['scope'], p['key']): p for p in policy['limits']}
        limits[None] = policy
        candidates = sorted(self._queue, key=lambda t: (
            t.background if self._priority < 3 else not t.background, ranks.get(t.project, -1)))
        for t in candidates:
            if t.revoked:
                continue
            group = policy['groups'].get(t.config, t.config)
            model = limits.get(('model', t.model), {})
            cap = model.get('input_cap')
            if cap:
                # 用户核实的上限与本次配置冲突时，不得按更小值预留。
                cap = max(cap, t.inputs)
            tokens = (cap or t.inputs) + t.outputs
            if group in cooling:
                continue
            for scope in (None, ('model', t.model), ('group', group)):
                if not (limit := limits.get(scope)):
                    continue
                if limit['concurrency'] and active[scope] >= limit['concurrency']:
                    break
                if limit['rpm'] and calls[scope] >= limit['rpm']:
                    break
                if limit['tpm']:
                    if tokens > limit['tpm'] or not (cap or t.inputs) or (
                            not t.outputs and t.kind != 'cache_create'):
                        return t, group, cap, None
                    if tokens + volume[scope] > limit['tpm']:
                        break
            else:
                return t, group, cap, tokens
        self._recheck_at = time.monotonic() + (wake - now)
        return None, '', None, None

    def _reserve(self, db, policy, ticket, group, cap, tokens, send_id, snapshot, ctx):
        if tokens is None:
            raise FatalAPIError(429, '单次请求超出每分钟 Token 限额或缺少用量上界')
        if ledger.blocked(db):
            raise FatalAPIError(409, '实际费用超出预留，请先核对预算')
        price = {k: v for k, v in (snapshot.get('price') or {}).items()
                 if k in (*PRICE_FIELDS, 'currency', 'version', 'scope')}
        currency = price.get('currency', '')
        stamp = datetime.fromisoformat(snapshot['started_at']).timestamp()
        # 缓存存储以及服务端可切换模型的请求没有当前价表可证明的费用上界。
        cache = ticket.kind == 'cache_create'
        fallback = server_fallback(snapshot['provider'], ticket.model)
        reserve = None if cache or fallback else reservation_units(
            price, cap or ticket.inputs, ticket.outputs, snapshot['read_only_cache'])
        scope = {'group': group, 'project': ticket.project, 'job': ctx.get('job_id', ''), 'global': ''}
        budgets = [b for b in policy['budgets'] if scope[b['scope']] == b['key']]
        warning = reserve is None
        price['verified'] = bool(cap and reserve is not None)
        for b in budgets:
            if b['currency'] != currency:
                if b['mode'] == 'strict' and not any(
                        other['scope'] == b['scope'] and other['currency'] == currency
                        and other['mode'] == 'strict' for other in budgets):
                    raise FatalAPIError(402, '严格预算未覆盖本次币种或缺少单价')
                continue
            remaining = ledger.balance(db, b, stamp)['remaining']
            exceeds = remaining is None or reserve is None or reserve > ledger.units(remaining)
            if b['mode'] == 'strict' and (exceeds or not cap):
                raise FatalAPIError(402, '严格预算余额不足或缺少已核实的计费上界及单价')
            warning |= exceeds or not cap
        if not self._lock_file:
            self._lock_file = _owner_file(self.root / ('.rt-quota-' + self._owner))
        db.execute("""INSERT INTO quota_ledger(send_id,ts,stamp,project_id,job_id,config,account,
            model,kind,tokens,currency,price,reserved,status,warning,owner)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,'reserved',?,?)""",
            (send_id, snapshot['started_at'], stamp, ticket.project, scope['job'], ticket.config,
             group, ticket.model, ticket.kind, tokens, currency, json.dumps(price),
             None if reserve is None else str(reserve), warning, self._owner))

    def acquire(self, config, ctx: dict, cancel, send_id: str, kind: str, outputs: int,
                snapshot_reader) -> 'Permit':
        """在调用线程排队。仅获准时查价，最后一次取消检查后由调用者标记发送。"""
        ticket = _Ticket(config.usage_project_id, config.config_name, config.model.strip(),
                         bool(ctx.get('scheduled') or ctx.get('background') or ctx.get('stop_at')),
                         config.max_context or 0, outputs or 0, kind,
                         tuple(ev for ev in (cancel, ctx.get('cancel_event')) if ev is not None))
        with self._cv:
            if len(self._queue) >= 512:
                raise FatalAPIError(429, '模型请求排队已满')
            self._queue.append(ticket)
            self._wake_waiters()
        try:
            first = True
            while True:
                with self._cv:
                    remaining = _check_time(ctx, cancel)
                    if self._closed:
                        raise RequestCancelledError('配额服务已关闭')
                    if ticket.revoked:
                        raise FatalAPIError(409, '模型配置已失效，请重新启动任务')
                    delay = self._recheck_at - time.monotonic()
                    if first or (self._turn is None and delay <= 0):
                        first = False
                        with self._db() as db:
                            self._check_revision(db, config)
                            ticket.background |= _check_owner(db, ctx, ticket.project)
                            self._turn = self._select(db, ledger.settings(db), time.time())[0]
                        self._wake_waiters()
                    elif self._turn is not ticket:
                        self._wait(ticket, remaining, delay)
                        continue
                    selected = self._turn is ticket
                _check(ctx, cancel)
                if not selected:
                    continue
                # 查价可能等配置写锁，不能占调度器或 SQLite 写锁。
                snapshot = snapshot_reader()
                _check(ctx, cancel)  # 等待价格快照时，原项目、译文或模型可能已失效。
                if kind != 'test' and config.usage_snapshot and config.config_name and 'price' not in snapshot:
                    raise FatalAPIError(409, '模型配置无法核实，请重新启动任务')
                with self._cv:
                    with self._db(True) as db:
                        self._check_revision(db, config)
                        _check_owner(db, ctx, ticket.project)
                        policy = ledger.settings(db)
                        selected, group, cap, tokens = self._select(db, policy, time.time())
                        if selected is not ticket:
                            self._turn = selected
                            self._wake_waiters()
                            continue
                        self._reserve(db, policy, ticket, group, cap, tokens, send_id, snapshot, ctx)
                    self._active += 1
                    self._recent.append(ticket.project)
                    self._priority = 0 if ticket.background else min(3, self._priority + 1)
                    return Permit(self, send_id, snapshot, policy['version'], config, ctx, cancel)
        except (sqlite3.Error, OSError) as exc:
            raise FatalAPIError(503, '配额账本不可用，已停止发送') from exc
        finally:
            with self._cv:
                self._queue.remove(ticket)
                if self._turn is ticket:
                    self._reschedule()
                else:
                    self._wake_waiters()


class Permit:
    """一次 SDK 尝试的预留。mark_sent 前可撤销，之后缺乏完整证据则保持待核对。"""

    def __init__(self, service, send_id, snapshot, version, config, ctx, cancel):
        self.service = service
        self.send_id = send_id
        self.snapshot = snapshot
        self.version = version
        self.config = config
        self.ctx = ctx
        self.cancel = cancel
        self.done = False

    def mark_sent(self) -> None:
        """最后复核后先持久化可能已发送，再交给传输。"""
        _check(self.ctx, self.cancel)
        q = self.service
        try:
            with q._cv, q._db(True) as db:
                q._check_revision(db, self.config)
                _check_owner(db, self.ctx, self.config.usage_project_id)
                policy = ledger.settings(db)
                if policy['version'] != self.version or ledger.blocked(db):
                    raise FatalAPIError(409, '配额策略已变更或需核对预算')
                # 持锁复查应用价表，防止最后一次草稿复核期间跨价或跨预算周期。
                price = self.snapshot.get('price') or {}
                started = datetime.fromisoformat(self.snapshot['started_at'])
                now = datetime.now().astimezone()
                if any(ledger.period_range(b, started.timestamp()) != ledger.period_range(b, now.timestamp())
                       for b in policy['budgets']):
                    raise FatalAPIError(409, '发送时段或计价已变更，请重新核对预算')
                if 'config' in price or (not price and 'price' in self.snapshot and db.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='usage_prices'").fetchone()):
                    latest = price_for(db, self.config.config_name, self.config.model.strip())
                    if (effective_price(latest, now.isoformat()) if latest['version'] else {}) != price:
                        raise FatalAPIError(409, '发送时段或计价已变更，请重新核对预算')
                if db.execute("""SELECT 1 FROM quota_ledger WHERE cooldown>? AND account=(
                        SELECT account FROM quota_ledger WHERE send_id=?) LIMIT 1""",
                              (time.time(), self.send_id)).fetchone():
                    raise FatalAPIError(429, '账户正在限流，请稍后重试')
                _check_time(self.ctx, self.cancel)
                if not db.execute("""UPDATE quota_ledger SET status='sending',stamp=?
                    WHERE send_id=? AND status='reserved'""", (time.time(), self.send_id)).rowcount:
                    raise FatalAPIError(409, '发送许可已失效')
        except sqlite3.Error as exc:
            raise FatalAPIError(503, '无法登记出站，请检查配额账本') from exc
        # 等待写锁期间仍允许人工编辑。项目复查不能占用应用库写锁。
        try:
            _check(self.ctx, self.cancel)
            _check_time(self.ctx, self.cancel)
        except BaseException:
            self.finish(unsent=True)
            raise

    def finish(self, usage: dict | None = None, *, unsent: bool = False,
               cooldown: float = 0) -> None:
        """用量完整时幂等结算。异常不影响已收到的模型结果，也不触发重发。"""
        q = self.service
        with q._cv:
            if self.done:
                return
            self.done = True
            try:
                with q._db(True) as db:
                    row = db.execute('SELECT * FROM quota_ledger WHERE send_id=?',
                                     (self.send_id,)).fetchone()
                    if not row or row['status'] not in ('reserved', 'sending'):
                        return
                    counts = normalized(usage)
                    read_only = self.snapshot['read_only_cache'] and not (
                        isinstance(usage, dict) and _has_write_field(usage))
                    actual = cost_units(counts, json.loads(row['price']), read_only_cache=read_only)
                    overrun = False
                    tokens = row['tokens']
                    if unsent or row['status'] == 'reserved':
                        status, actual = 'released', None
                    elif (actual is None or row['kind'] == 'cache_create'
                          or server_fallback(self.snapshot['provider'], row['model'])):
                        status, actual = 'pending', None
                    else:
                        status = 'settled'
                        overrun = row['reserved'] is not None and actual > int(row['reserved'])
                    if counts['input'] is not None and counts['output'] is not None:
                        tokens = counts['input'] + counts['output']
                    db.execute("""UPDATE quota_ledger SET status=?,actual=?,version=version+1,
                        warning=warning OR ?,overrun=?,cooldown=?,tokens=? WHERE send_id=?""",
                        (status, None if actual is None else str(actual), status == 'pending' or overrun,
                         overrun, time.time() + cooldown if cooldown else 0, tokens, self.send_id))
            except (sqlite3.Error, ValueError, TypeError, OverflowError):
                # 原 sending 占用仍然持久化。能写则转待核对；持续故障时拒绝进一步出站。
                try:
                    with q._db(True) as db:
                        db.execute("""UPDATE quota_ledger SET status='pending',warning=1,
                            version=version+1 WHERE send_id=? AND status IN ('reserved','sending')""",
                            (self.send_id,))
                except sqlite3.Error:
                    q._closed = True
            finally:
                q._active -= 1
                if q._closed and not q._active:
                    q._unlock()
                q._reschedule()
