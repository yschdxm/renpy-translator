"""Shared, explicitly scoped model review. A preview never contacts a model."""
from contextlib import nullcontext
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from services.review_plan import (
    Request, ReviewScopeError, _embedded_cache_reusable, _resolve_cache_policy, plan as review_plan,
)
from ..deps import editing, require_project
from ..errors import ApiError
from ..state import AppState
from ..tasks.embedded import _review_counts, _review_rows
from ..tasks.model_job import start_model_job
from . import embedded, names

router = APIRouter(prefix='/current/review', tags=['review'])


def plan(db, req: Request, translator=None, *, advice_out=None):
    try:
        return review_plan(db, req, translator, advice_out=advice_out)
    except ReviewScopeError as exc:
        raise ApiError(*exc.args) from exc


@router.post('/ai')
async def ai_review(req: Request, state: AppState = Depends(editing('review.prepare', '核对审查范围'))):
    from services.name_review import review_targets
    db, translator = state.db, state.translator
    try:
        advice = []
        preview, targets = await state.run_sync(lambda: plan(db, req, translator, advice_out=advice))
    except ValueError as exc:
        raise ApiError(400, 'BAD_SCOPE', '审查范围无效') from exc
    if state.db is not db:
        raise ApiError(409, 'STALE_SCOPE', '当前项目已切换，请重新预览')
    is_names = req.domain == 'names'
    active_prep = None
    if is_names and hasattr(state, 'name_prep') and state.name_prep is not None:
        db_path = getattr(db, 'db_path', None)
        if db_path and str(db_path) != ':memory:':
            active_prep = state.name_prep.get_active(db_path)
    if not req.digest:
        if active_prep is not None:
            preview['readiness_preparing'] = True
            preview['readiness_job_id'] = active_prep['job_id']
            preview['stale'] = True
        return preview
    if active_prep is not None:
        raise ApiError(
            409,
            'NAME_DATA_PREPARING',
            '人名数据正在后台准备或重新扫描，请等待完成后重新预览再发送',
        )
    if req.digest != preview['digest'] or not (targets or advice):
        raise ApiError(409, 'STALE_SCOPE', '审查范围或配置已变化，请重新预览')
    if hasattr(state, 'require_model_ready'):
        await state.run_sync(state.require_model_ready)
    if not translator:
        raise ApiError(409, 'NO_TRANSLATOR', '请先配置模型')

    if state.db is not db:
        raise ApiError(409, 'STALE_SCOPE', '当前项目已切换，请重新预览')
    if is_names:
        guard = names._name_review_guard(state, db, preview['generation'],
                                         preview['policy_revision'], preview['target_language'])
    else:
        if embedded.auto_active(state, state.current_project):
            raise ApiError(409, 'JOB_ACTIVE', '正在自动扫描，请稍后再试')
        pipe = embedded._pipeline(state)

    async def recheck(model):
        nonlocal preview, targets, advice
        if is_names:
            await state.run_sync(guard)
        # 重新以实际要发送的模型核对候选和缓存范围，避免等待模型快照期间发生变化。
        advice = []
        preview, targets = await state.run_sync(lambda: plan(db, req, model, advice_out=advice))
        if state.db is not db or preview['digest'] != req.digest or not (targets or advice):
            raise ApiError(409, 'STALE_SCOPE', '审查范围或配置已变化，请重新预览')
        return nullcontext()

    async def body(job, frozen_translator):
        job.check_cancelled()
        base_stats = {
            'manual_skipped': preview['manual'],
            'cache_reused': preview['cached'],
            'sent': preview['count'],
            'cache_policy': preview['cache_policy'],
        }
        scope = {'all': '全部', 'selected': '选中', 'filtered': '筛选'}[req.scope]
        job.emit_log(f"{scope}范围预计送审 {preview['count']} 项，人工跳过 {preview['manual']} 项，"
                     f"缓存复用 {preview['cached']} 项")
        if is_names:
            from .name_dispatch import _Phase, _log_review_result, dispatch
            base_stats['affected_count'] = preview.get('affected_count', len(targets))
            base_stats['dedup_reused'] = preview.get('dedup_reused', 0)
            base_stats['pending_fragments'] = preview.get('pending_fragments', 0)
            base_stats['unique_fragments'] = preview.get('unique_fragments', 0)
            base_stats['locked_role_spans'] = preview.get('locked_role_spans', 0)
            job.emit_log(f"涉及 {base_stats['affected_count']} 条，去重复用 {base_stats['dedup_reused']} 条")
            if req.workspace or req.permission != 'suggest' or req.token_budget:
                summary = await state.run_sync(
                    dispatch, state, db, frozen_translator, req, targets, advice, job, guard)
            else:
                summary = await state.run_sync(
                    review_targets, db, frozen_translator, targets, _Phase(job),
                    req.mode != 'smart', mode=req.mode, single=(req.mode == 'one'), guard=guard,
                    return_failures=True)
                summary = {**summary, 'keys': [r['key'] for r in targets]}
            # 首次请求被预算拦下，预览数量不能作为实际送审量。
            if summary.get('budget_reached') and summary['requests'] == 0:
                base_stats['sent'] = 0
            _log_review_result(job, summary)
            return {**base_stats, **summary}
        pipe.translator = frozen_translator
        rows = [pipe.saved_row(r) for r in targets]
        if req.mode == 'smart':
            pending = [r for r in rows if r['ai_keep'] == -1]
            decided_rows = [r for r in rows if r['ai_keep'] != -1]
            screening_end = .99 * len(pending) / max(1, len(rows))
            if pending:
                await _review_rows(job, pipe, pending, 'screen', end=screening_end)
            if decided_rows:
                await _review_rows(job, pipe, decided_rows, 'recheck', start=screening_end)
        else:
            await _review_rows(job, pipe, rows, 'refine')
        decided_cnt, manual_cnt = _review_counts(job, rows, fail_on_error=True)
        return {
            **base_stats,
            'count': len(rows),
            'decided': decided_cnt,
            'manual_needed': manual_cnt,
            'failed': 0,
            'keys': [str(r['id']) for r in rows],
        }

    label = ('人名' if is_names else '内嵌文本') + {'smart': '智能审查', 'deep': '深度审查', 'one': '单条核对'}[req.mode]
    try:
        return await start_model_job(
            state, 'names.review' if is_names else 'embedded.scan', label,
            {'scope': req.scope, 'count': len(targets), 'cache_policy': preview['cache_policy']},
            body, prompt_check=recheck)
    except ApiError as exc:
        if exc.code == 'SCOPE_CHANGED':
            raise ApiError(409, 'STALE_SCOPE', '当前项目已切换，请重新预览') from exc
        raise


class AdviceSelection(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=500)
    dismiss: bool = False


@router.get('/advice')
async def advice_list(state: AppState = Depends(require_project)):
    from .name_dispatch import advice_overview
    return await state.run_sync(advice_overview, state.db)


@router.post('/advice')
async def advice_apply(req: AdviceSelection, state: AppState = Depends(editing('names.structure', '处理人名审查建议'))):
    from .name_dispatch import resolve
    return await state.run_sync(resolve, state, state.db, set(req.ids), req.dismiss)


class UndoRequest(BaseModel):
    batch_id: str = Field(pattern='^[0-9a-f]{32}$')


@router.post('/undo')
async def undo_auto_review(req: UndoRequest, state: AppState = Depends(require_project)):
    from services.name_auto_apply import undo_batch
    from .name_dispatch import stamp
    db = state.db
    guard = names._name_review_guard(state, db, *await state.run_sync(stamp, db))

    def undo(progress):
        with db._lock:
            guard()
            return undo_batch(db, req.batch_id, progress)

    async def body(job):
        job.check_cancelled()
        job.emit_log('正在核对审查批次并撤销未冲突的变更')
        from services.transfer_progress import subprogress
        job.emit_progress(.01, '正在读取人名变更...')
        result = await state.run_sync(undo, subprogress(job.emit_progress, .02, .98))
        job.emit_progress(1., f"已恢复 {result['restored']} 项，冲突 {result['conflicts']} 项")
        return result

    job = state.jobs.create('names.review', '撤销人名审查变更',
                            {'batch_id': req.batch_id}, body, exclusive=True)
    return {'job_id': job.id}
