"""Shared, explicitly scoped model review. A preview never contacts a model."""
import hashlib
from typing import Literal
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..deps import require_project
from ..errors import ApiError
from ..state import AppState
from . import embedded, names

router = APIRouter(prefix='/current/review', tags=['review'])


class Request(BaseModel):
    domain: Literal['names','embedded']
    mode: Literal['smart','deep','one']
    scope: Literal['filtered','all','selected'] = 'filtered'
    filters: dict = Field(default_factory=dict)
    keys: list[str] = Field(default_factory=list)
    skip_cached: bool = True
    digest: str = ''


def plan(db, req):
    from services.name_review import page
    from services.embedded_pipeline import _grayzone_rows
    from usage_rules import RULE_REASON_PREFIX
    from types import SimpleNamespace
    filtered = req.scope == 'filtered'
    selected = set(req.keys)
    if req.domain == 'names':
        q = names.ReviewPageIn.model_validate(req.filters)
        rows = (page(db,q,review_scope=True) if filtered else
                db.review_index(q.pending, q.deep).values() if req.scope == "selected" else
                db.review_index(True, True).values())
    else:
        f = embedded.ReviewFilter.model_validate(req.filters) if filtered else embedded.ReviewFilter()
        rows = db.embedded_review(f.tab, f.search, f.kind, all_rows=True, result_keys=f.result_keys)
        flips = set(db.get_embedded_flip_history())
    targets = []
    total = manual = cached = 0
    digest = hashlib.sha256()
    digest.update(str(db.db_path).encode())
    digest.update(str((req.domain, req.mode, req.scope, req.skip_cached)).encode())
    for r in rows:
        key = r.get('key',str(r['id']))
        if req.scope=='selected' and key not in selected:
            continue
        total += 1
        if r['status'] in ('approved','ignored','selected','marked','skipped'):
            manual += 1
            continue
        if req.domain=='names':
            has_ai = r['confidence'] != 'rule'
            smart = r['smart_candidate'] or (has_ai and r['confidence'] == 'low')
            stamp = str((r['fingerprint'], r['status'], r['reason'], r['links']))
        else:
            has_ai = r['ai_keep'] in (0,1) and not r['ai_reason'].startswith(RULE_REASON_PREFIX)
            smart = req.mode == 'smart' and (r['ai_keep']==-1 or bool(_grayzone_rows(
                [dict(r,candidate=SimpleNamespace(text=r['text']))], flips)))
            stamp = str((r['updated_at'], r['context_hash'], r['raw'], r['rel_file'], r['line']))
        if req.skip_cached and has_ai and req.mode != 'one':
            cached += 1
            continue
        if req.mode=='smart' and not smart:
            continue
        digest.update((key+'|'+stamp).encode())
        targets.append(r)
    if req.mode=='one' and (req.scope!='selected' or len(targets)!=1):
        raise ApiError(409,'BAD_SELECTION','请重新选择待核对的一条文本')
    return dict(total=total, count=len(targets), manual=manual, cached=cached,
                digest=digest.hexdigest()), targets


@router.post('/ai')
async def ai_review(req: Request, state: AppState = Depends(require_project)):
    from services.name_review import review_targets
    db, translator = state.db, state.translator
    try:
        preview, targets = await state.run_sync(plan, db, req)
    except ValueError as exc:
        raise ApiError(400,'BAD_SCOPE','审查范围无效') from exc
    if state.db is not db:
        raise ApiError(409, 'STALE_SCOPE', '当前项目已切换，请重新预览')
    if not req.digest:
        return preview
    if req.digest != preview['digest'] or not targets:
        raise ApiError(409,'STALE_SCOPE','审查范围已变化，请重新预览')
    if not translator:
        raise ApiError(409,'NO_TRANSLATOR','请先配置模型')
    is_names = req.domain == 'names'
    if not is_names:
        if embedded.auto_active(state,state.current_project):
            raise ApiError(409,'JOB_ACTIVE','正在自动扫描，请稍后再试')
        pipe = embedded._pipeline(state)

    async def body(job):
        job.check_cancelled()
        if is_names:
            summary = await state.run_sync(review_targets, db, translator, targets, job,
                                        req.mode != 'smart')
            return {**summary, 'keys': [r['key'] for r in targets]}
        rows = [pipe.saved_row(r) for r in targets]
        opts = dict(cancel_event=job.cancel_event, on_progress=lambda phase,n,t:
                    job.emit_progress(n/max(t,1), f'{phase} {int(n)}/{t}'))
        if req.mode=='smart':
            pending = [r for r in rows if r['ai_keep']==-1]
            decided = [r for r in rows if r['ai_keep']!=-1]
            if pending:
                await pipe.screen_undecided(pending, **opts)
            if decided:
                await pipe.recheck_grayzone(decided, **opts)
        else:
            await pipe.refine_rows(rows, **opts)
        return {'count':len(rows), 'keys':[str(r['id']) for r in rows]}

    label = ('人名' if is_names else '内嵌文本') + {'smart':'智能审查','deep':'深度审查','one':'单条核对'}[req.mode]
    job = state.jobs.create('names.review' if is_names else 'embedded.scan',
                            label, {'scope':req.scope,'count':len(targets)}, body, exclusive=True)
    return {'job_id':job.id}
