"""Shared, explicitly scoped model review. A preview never contacts a model."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from services.review_plan import (
    Request, ReviewScopeError, _embedded_cache_reusable, _resolve_cache_policy, plan as review_plan,
)
from ..deps import require_project
from ..errors import ApiError
from ..state import AppState
from . import embedded, names

router = APIRouter(prefix='/current/review', tags=['review'])


def plan(db, req: Request, translator=None, *, advice_out=None):
    try:
        return review_plan(db, req, translator, advice_out=advice_out)
    except ReviewScopeError as exc:
        raise ApiError(*exc.args) from exc


@router.post('/ai')
async def ai_review(req: Request, state: AppState = Depends(require_project)):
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

    # 启动时冻结模型快照，避免运行中切换模型影响在途审查
    frozen_translator = translator
    if hasattr(state, 'build_frozen_translator'):
        try:
            frozen_translator, _ = await state.run_sync(state.build_frozen_translator)
        except ApiError:
            raise
        except Exception:
            frozen_translator = translator

    if is_names:
        guard = names._name_review_guard(state, db, preview['generation'],
                                         preview['policy_revision'], preview['target_language'])
        await state.run_sync(guard)
    else:
        if embedded.auto_active(state, state.current_project):
            raise ApiError(409, 'JOB_ACTIVE', '正在自动扫描，请稍后再试')
        pipe = embedded._pipeline(state)
        pipe.translator = frozen_translator

    async def body(job):
        job.check_cancelled()
        base_stats = {
            'manual_skipped': preview['manual'],
            'cache_reused': preview['cached'],
            'sent': preview['count'],
            'cache_policy': preview['cache_policy'],
        }
        if is_names:
            base_stats['affected_count'] = preview.get('affected_count', len(targets))
            base_stats['dedup_reused'] = preview.get('dedup_reused', 0)
            base_stats['pending_fragments'] = preview.get('pending_fragments', 0)
            base_stats['unique_fragments'] = preview.get('unique_fragments', 0)
            base_stats['locked_role_spans'] = preview.get('locked_role_spans', 0)
            if req.workspace or req.permission != 'suggest' or req.token_budget:
                from .name_dispatch import dispatch
                return {**base_stats, **await state.run_sync(
                    dispatch, state, db, frozen_translator, req, targets, advice, job, guard)}
            summary = await state.run_sync(
                review_targets, db, frozen_translator, targets, job,
                req.mode != 'smart', mode=req.mode, single=(req.mode == 'one'), guard=guard,
                return_failures=True)
            return {**base_stats, **summary, 'keys': [r['key'] for r in targets]}
        rows = [pipe.saved_row(r) for r in targets]
        def progress(phase, n, t):
            fraction = min(1, n / max(t, 1))
            if req.mode == 'smart' and phase == '复核':
                start, end = screening_end, .99
            else:
                # The screener resets its counter for each vote and tie-break.
                start, end = {
                    '规则分流': (0, .05), '粗筛': (.05, .05),
                    '粗筛·第 1 票': (.05, .2), '粗筛·第 2 票': (.2, .35),
                    '粗筛·第 3 票': (.35, .5), '精审·双跑': (.5, .9),
                    '精审·决胜': (.9, 1),
                }.get(phase, (0, 1))
                start, end = start * screening_end, end * screening_end
            job.emit_progress(start + (end - start) * fraction, f'{phase} {int(n)}/{t}')

        screening_end = .99
        opts = dict(cancel_event=job.cancel_event, on_progress=progress)
        if req.mode == 'smart':
            pending = [r for r in rows if r['ai_keep'] == -1]
            decided_rows = [r for r in rows if r['ai_keep'] != -1]
            screening_end = .99 * len(pending) / max(1, len(rows))
            if pending:
                await pipe.screen_undecided(pending, **opts)
            if decided_rows:
                await pipe.recheck_grayzone(decided_rows, **opts)
        else:
            await pipe.refine_rows(rows, **opts)
        failed_rows = [
            r for r in rows
            if getattr(r.get('candidate'), 'ai_failed', False)
            or (r.get('ai_keep') == -1 and '精审失败' in (r.get('ai_reason') or ''))
        ]
        if failed_rows:
            sample_err = (failed_rows[0].get('ai_reason') or '精审调用失败')[:200]
            job.emit_log(f'内嵌审查有 {len(failed_rows)}/{len(rows)} 条精审失败：{sample_err}')
            raise RuntimeError(
                f'{len(failed_rows)}/{len(rows)} 条内嵌审查失败（其他已判定结果已保存）：{sample_err}'
            )
        decided_cnt = sum(1 for r in rows if r.get('ai_keep') in (0, 1) and not r.get('ai_danger'))
        manual_cnt = sum(1 for r in rows if r.get('ai_keep') not in (0, 1) or r.get('ai_danger'))
        return {
            **base_stats,
            'count': len(rows),
            'decided': decided_cnt,
            'manual_needed': manual_cnt,
            'failed': 0,
            'keys': [str(r['id']) for r in rows],
        }

    label = ('人名' if is_names else '内嵌文本') + {'smart': '智能审查', 'deep': '深度审查', 'one': '单条核对'}[req.mode]
    job = state.jobs.create('names.review' if is_names else 'embedded.scan',
                            label, {'scope': req.scope, 'count': len(targets),
                                    'cache_policy': preview['cache_policy']},
                            body, exclusive=True)
    return {'job_id': job.id}


class AdviceSelection(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=500)
    dismiss: bool = False


@router.get('/advice')
async def advice_list(state: AppState = Depends(require_project)):
    from .name_dispatch import advice_overview
    return await state.run_sync(advice_overview, state.db)


@router.post('/advice')
async def advice_apply(req: AdviceSelection, state: AppState = Depends(require_project)):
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

    def undo():
        with db._lock:
            guard()
            return undo_batch(db, req.batch_id)

    async def body(job):
        job.check_cancelled()
        return await state.run_sync(undo)

    job = state.jobs.create('names.review', '撤销人名审查变更',
                            {'batch_id': req.batch_id}, body, exclusive=True)
    return {'job_id': job.id}
