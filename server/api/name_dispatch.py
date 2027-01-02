"""Orchestrate project advice and scoped occurrence review without trusting model scope."""
import json
from threading import Lock
from uuid import uuid4

from services.transfer_progress import subprogress, tracked
from token_budget import count_tokens
from ..errors import ApiError
from .names import _name_review_guard


class BudgetReached(Exception):
    pass


class MeteredModel:
    """Reserve prompt tokens before concurrent sends; reconcile with reported usage."""
    def __init__(self, model, budget, check):
        self.model, self.budget, self.check = model, budget, check
        self.used = 0
        self.requests = 0
        self.sent = set()
        self.lock = Lock()
        self.stopped = False

    def __getattr__(self, key):
        return getattr(self.model, key)

    def analyze_review_batch(self, keys, prompt, *args, **kwargs):
        # 本地计数，批次重发及后续精审不重复计数。键不传给供应商。
        return self.analyze_text(prompt, *args, _keys=keys, **kwargs)

    def analyze_text(self, prompt, *args, _keys=(), **kwargs):
        self.check()
        cost = count_tokens(prompt)
        with self.lock:
            if self.budget and (self.stopped or self.used + cost >= self.budget):
                self.stopped = True
                raise BudgetReached()
            self.used += cost
            self.requests += 1
            self.sent.update((kwargs.get('task_type'), key) for key in _keys)
        response = self.model.analyze_text(prompt, *args, **kwargs)
        meta = getattr(self.model, 'last_response_meta', None)
        usage = meta.get('usage') if isinstance(meta, dict) else None
        total = usage.get('total_tokens') if isinstance(usage, dict) else None
        with self.lock:
            self.used += (total - cost if isinstance(total, int) and total > 0
                          else count_tokens(str(response)))
        return response


def stamp(db):
    return (int(db.get_name_data_state()['generation']),
            int(db.get_name_policy_meta()['revision']),
            (db.get_meta('tl_target_language') or 'chinese').strip())


def _init(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS name_review_advice (
        id TEXT PRIMARY KEY, batch TEXT NOT NULL, stamp TEXT NOT NULL,
        payload TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP)""")


def save_pending(db, batch, pending, guard):
    if not pending:
        return
    with db.exclusive_transaction() as conn:
        guard()
        _init(conn)
        version = json.dumps(stamp(db))
        conn.executemany("DELETE FROM name_review_advice WHERE json_extract(payload,'$.id')=?",
                         [(item['id'],) for item in pending])
        conn.executemany('INSERT INTO name_review_advice(id,batch,stamp,payload) VALUES(?,?,?,?)',
                         [(uuid4().hex, batch, version, json.dumps(item, ensure_ascii=False))
                          for item in pending])


def pending_items(db):
    with db._lock:
        if db._conn is None:
            db.connect()
        conn = db._conn
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='name_review_advice'").fetchone():
            return []
        version = json.dumps(stamp(db))
        return [dict(id=row[0], batch_id=row[1], stale=row[2] != version,
                     item=json.loads(row[3])) for row in conn.execute(
            'SELECT id,batch,stamp,payload FROM name_review_advice ORDER BY rowid DESC')]


def advice_overview(db):
    """Keep large evidence snapshots server-side, including all model candidates."""
    with db._lock:
        rows = pending_items(db)
        history = [dict(row) for row in db._conn.execute("""
            SELECT batch_id,created_at,status,conflict_count FROM name_auto_apply_batches b
            WHERE status <> 'undone' AND EXISTS (
                SELECT 1 FROM name_auto_apply_deltas d WHERE d.batch_id=b.batch_id)
            ORDER BY b.rowid DESC LIMIT 30""")]
    for row in rows:
        item = row['item']
        evidence = item['evidence']
        samples = [{k: sample.get(k) for k in ('original','raw','file','line','speaker','positions',
                                               'unknown_spans','status','links','key')}
                   for sample in evidence.get('rows', [])[:3]]
        task = evidence.get('task', {})
        row['item'] = {k: item.get(k) for k in ('action','confidence','applicable','reason','title','payload')}
        row['item']['evidence'] = dict(rows=samples, row_count=evidence.get('row_count', 0),
                                      impact=task.get('impact_rows', task.get('mention_rows')))
    return dict(items=rows, batches=history)


def allow_project(req):
    return (req.scope == 'all' and req.workspace == 'project'
            and req.mode != 'one' and req.permission == 'auto' and not req.keys)


class _Phase:
    """Map local progress into the shared job without finishing it early."""
    def __init__(self, job, start=0, end=.99):
        self.check_cancelled = job.check_cancelled
        self.job, self.start, self.end = job, start, end
        self.batches = {}

    def emit_stage(self, text):
        if hasattr(self.job, 'emit_stage'):
            self.job.emit_stage(text)
        else:
            self.job.emit_progress(self.start, text)

    def emit_progress(self, fraction, text):
        # review_targets 每完成一批上报一次。并发下按各阶段的完成顺序编号。
        stage = text.partition(' ')[0].removesuffix('...')
        if stage in ('人名初审', '人名精审', '人名独立核实', '单条精审') and fraction > 0:
            self.batches[stage] = self.batches.get(stage, 0) + 1
            text += f'（第 {self.batches[stage]} 批完成）'
        if fraction == 0 and hasattr(self.job, 'emit_stage'):
            # Stage transitions often share a percentage with the previous
            # batch, so they must not go through the progress rate limiter.
            self.job.emit_stage(text)
        else:
            self.job.emit_progress(self.start + (self.end - self.start) * fraction, text)


def _log_review_result(job, stats):
    if stats.get('budget_reached'):
        sent = f"，实际送审 {stats['sent']} 项" if 'sent' in stats else ''
        job.emit_log(f"已达到审查预算，停止后续请求，本次发起 {stats['requests']} 次请求{sent}")
    else:
        job.emit_log(f"人名关联已保存 {stats['reviewed']} 条，已判定 {stats.get('decided', 0)} 条，"
                     f"待人工 {stats['manual_needed']} 项，失败 {stats['failed']} 项，"
                     f"过期跳过 {stats['skipped_stale']} 条，请求 {stats['requests']} 次")
    if 'applied' in stats:
        job.emit_log(f"已应用 {stats['applied']} 项，跳过应用 {stats['skipped_apply']} 项，"
                     f"待确认建议 {stats['advice_count']} 项")


def dispatch(state, db, translator, req, targets, advice, job, guard):
    from services.name_review import review_targets
    from services.name_auto_apply import apply_verified
    from services.name_advice import analyze
    batch = uuid4().hex
    stats = dict(batch_id=batch, applied=0, skipped_apply=0, advice_count=0,
                 reviewed=0, failed=0, manual_needed=0, skipped_stale=0)
    def check():
        job.check_cancelled()
        guard()

    model = MeteredModel(translator, req.token_budget, check)
    pending = []
    advice_errors = {}
    committed = set()
    try:
        check()
        # Planning, scope verification and model setup have completed.
        job.emit_progress(.05, f'已核对审查范围与模型配置，建议任务 {len(advice)} 项，关联 {len(targets)} 条')
        split = .05
        if advice:
            split += .80 * len(advice) / (len(advice) + len(targets))
            analyzed = .05 + (split - .05) * .9
            suggestions = analyze(model, advice, _Phase(job, .05, analyzed), errors=advice_errors)
            job.emit_progress(analyzed, '正在核对角色与疑似新名建议')
            check()
            pending = list(suggestions)
            if allow_project(req):
                with db._lock:
                    check()
                    pending, changed = apply_group(db, suggestions, batch, automatic=True,
                                                   progress=subprogress(job.emit_progress, analyzed, split))
                    guard = _name_review_guard(state, db, *stamp(db))
                stats['applied'] += changed
                if changed:
                    job.emit_log(f'已应用 {changed} 项建议，正在重新核对人名关联范围')
                    # Re-plan only the explicitly authorised project. Never extend local scopes.
                    from .review import plan
                    _, targets = plan(db, req.model_copy(update={'workspace': None}), translator)
                    check()
                    job.emit_log(f'重新核对后待审查 {len(targets)} 条')
            stats['advice_count'] = len(pending)
            if not targets:
                job.emit_progress(.95, '正在保存待确认建议')
            save_pending(db, batch, pending, guard)
            job.emit_log(f'已保存 {len(pending)} 项待确认建议，建议审查失败 {len(advice_errors)} 项')
        if targets:
            check()
            if req.scope != 'all':
                targets = [dict(row, _scope_cache=True) for row in targets]
            phase = _Phase(job, split, .94)
            summary = review_targets(db, model, targets, phase, req.mode != 'smart',
                                     mode=req.mode, single=req.mode == 'one', guard=check,
                                     return_failures=True, committed_out=committed)
            stats.update(summary)
            if req.permission != 'suggest' and committed:
                check()
                verified = [r for r in targets if r['key'] in committed]
                job.emit_progress(.95, f'正在验证并写入 {len(verified)} 条人名关联')
                applied = apply_verified(db, verified, guard, batch,
                                         progress=subprogress(job.emit_progress, .95, .99))
                stats['applied'] += applied['applied']
                stats['skipped_apply'] = applied['skipped_apply']
    except BudgetReached:
        stats.update(budget_reached=True, sent=len(model.sent), reviewed=len(committed))
    if advice_errors:
        stats['failed'] += len(advice_errors)
        stats['manual_needed'] += len(advice_errors)
        stats['advice_errors'] = [
            f"{item.get('word') or item.get('title') or item['key']} · {advice_errors[item['key']]}"
            for item in advice if item['key'] in advice_errors
        ][:20]
    if not stats['applied']:
        stats.pop('batch_id')
    return dict(stats, requests=model.requests, tokens_used=model.used, budget_reached=model.stopped,
                keys=[r['key'] for r in targets])


def apply_group(db, items, batch, *, automatic, progress=None):
    from services.name_advice import apply_advice
    from services.name_auto_apply import capture_action
    pending, applied = [], 0
    for item in tracked(items, progress, '正在核对人名建议'):
        if not item.get('applicable') or (automatic and item.get('confidence') != 'high'):
            pending.append(item)
            continue
        try:
            with capture_action(db, batch, 'advice'):
                result = apply_advice(db, item)
            if result.get('applied'):
                applied += 1
            else:
                pending.append(item)
        except ValueError as exc:
            pending.append(dict(item, reason=str(exc), applicable=False))
    return pending, applied


def resolve(state, db, ids, dismiss):
    batch = uuid4().hex
    with db._lock:
        rows = [r for r in pending_items(db) if r['id'] in ids]
        if len(rows) != len(ids) or state.db is not db:
            raise ApiError(409, 'STALE_SCOPE', '建议或项目已变化，请刷新')
        guard = _name_review_guard(state, db, *stamp(db))
        guard()
        applied = 0
        if not dismiss:
            if any(r['stale'] or not r['item'].get('applicable') for r in rows):
                raise ApiError(409, 'STALE_SCOPE', '包含已过期或需要人工判断的建议，请刷新')
            pending, applied = apply_group(db, [r['item'] for r in rows], batch, automatic=False)
            skipped = {r['id'] for r in pending}
            rows = [r for r in rows if r['item']['id'] not in skipped]
        with db._transaction() as conn:
            conn.executemany('DELETE FROM name_review_advice WHERE id=?', [(r['id'],) for r in rows])
        return dict(applied=applied, skipped=len(ids)-len(rows), batch_id=batch)
