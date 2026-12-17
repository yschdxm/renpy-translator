"""Shared, explicitly scoped model review. A preview never contacts a model."""
import hashlib
from typing import Literal, Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..deps import require_project
from ..errors import ApiError
from ..state import AppState
from . import embedded, names

router = APIRouter(prefix='/current/review', tags=['review'])

CachePolicy = Literal['skip_high', 'skip_all', 'rerun']


class Request(BaseModel):
    domain: Literal['names', 'embedded']
    mode: Literal['smart', 'deep', 'one']
    scope: Literal['filtered', 'all', 'selected'] = 'filtered'
    filters: dict = Field(default_factory=dict)
    keys: list[str] = Field(default_factory=list)
    # 三档缓存策略：默认仅跳过已有高置信有效判定；保留旧 skip_cached 布尔字段兼容
    cache_policy: Optional[CachePolicy] = None
    skip_cached: Optional[bool] = None
    digest: str = ''


def _resolve_cache_policy(req: Request) -> str:
    if req.mode == 'one':
        return 'rerun'
    if req.cache_policy in ('skip_high', 'skip_all', 'rerun'):
        return req.cache_policy
    if req.skip_cached is False:
        return 'rerun'
    return 'skip_high'


def _embedded_cache_reusable(r: dict, *, policy: str, mode: str,
                             model_id: str, prompt_ver: str,
                             algo_ver: str, flips: set,
                             rule_prefix: str) -> bool:
    """判断内嵌候选的既有 AI 判定在当前策略、模型、提示词与模式下是否可复用。"""
    if mode == 'one' or policy == 'rerun':
        return False
    has_ai = r['ai_keep'] in (0, 1) and not (r.get('ai_reason') or '').startswith(rule_prefix)
    if not has_ai:
        return False

    # 校验版本/模型/提示词（仅对已带版本的新记录做版本比对；旧记录缺等级不可当高置信）
    rec_algo = r.get('ai_algo_version') or ''
    if rec_algo and rec_algo != algo_ver:
        return False
    rec_prompt = r.get('ai_prompt_version') or ''
    if prompt_ver and rec_prompt and rec_prompt != prompt_ver:
        return False
    rec_model = r.get('ai_model_id') or ''
    if model_id and rec_model and rec_model != model_id:
        return False

    # 避免用低信息量粗筛缓存替代深度精审
    rec_stage = r.get('ai_review_stage') or ''
    if mode == 'deep' and rec_stage in ('', 'coarse', 'rule'):
        return False

    if policy == 'skip_all':
        return True

    # 默认 skip_high：需要显式高置信等级、无危险标记、非历史翻转且带版本戳（旧记录不可跳过）
    tier = r.get('ai_cache_tier') or ''
    if tier != 'high' or not rec_algo:
        return False
    if r.get('ai_danger') or r['id'] in flips:
        return False
    return True


def plan(db, req: Request, translator=None):
    from ai_screener import (
        SCREENER_ALGO_VERSION, current_prompt_version as screener_prompt_ver,
        model_cache_id as screener_model_id,
    )
    from services.name_review import (
        ALGO_VERSION as NAME_ALGO_VERSION,
        current_prompt_version as name_prompt_ver,
        evaluate_name_review_row,
        model_cache_id as name_model_id,
        page,
    )
    from services.embedded_pipeline import _grayzone_rows
    from usage_rules import RULE_REASON_PREFIX
    from types import SimpleNamespace

    policy = _resolve_cache_policy(req)
    filtered = req.scope == 'filtered'
    selected = set(req.keys)

    if req.domain == 'names':
        m_id = name_model_id(translator) if translator else ''
        p_ver = name_prompt_ver()
        algo_ver = NAME_ALGO_VERSION
        q = names.ReviewPageIn.model_validate(req.filters)
        rows = (page(db, q, review_scope=True) if filtered else
                db.review_index(q.pending, q.deep).values() if req.scope == 'selected' else
                db.review_index(True, True).values())
        flips = set()
        policy_rev = int(db.get_name_policy_meta()['revision']) if hasattr(db, 'get_name_policy_meta') else 1
    else:
        m_id = screener_model_id(translator) if translator else ''
        p_ver = screener_prompt_ver()
        algo_ver = SCREENER_ALGO_VERSION
        f = embedded.ReviewFilter.model_validate(req.filters) if filtered else embedded.ReviewFilter()
        rows = db.embedded_review(f.tab, f.search, f.kind, all_rows=True, result_keys=f.result_keys)
        flips = set(db.get_embedded_flip_history())
        policy_rev = 0

    targets = []
    total = manual = cached = uncertain_reusable = 0
    discovery_only = role_pending = rule_resolved = 0
    digest = hashlib.sha256()
    digest.update(str(db.db_path).encode())
    digest.update(str((req.domain, req.mode, req.scope, policy, m_id, p_ver, algo_ver, policy_rev)).encode())

    for r in rows:
        key = r.get('key', str(r['id']))
        if req.scope == 'selected' and key not in selected:
            continue
        total += 1
        if req.domain == 'names':
            should_send, bucket, unc_reuse = evaluate_name_review_row(
                r, req.mode, policy=policy, model_id=m_id, prompt_ver=p_ver,
            )
            if unc_reuse:
                uncertain_reusable += 1
            if bucket == 'manual':
                manual += 1
                continue
            if bucket == 'discovery_only':
                discovery_only += 1
                continue
            if bucket == 'role_pending':
                role_pending += 1
                continue
            if bucket == 'rule_resolved':
                rule_resolved += 1
                continue
            if bucket == 'cached':
                cached += 1
                continue
            stamp = str((
                r['fingerprint'], r['status'], r['reason'], r['links'],
                r.get('fixed_links', []),
                [(u.get('start'), u.get('end'), u.get('reason_code')) for u in r.get('unresolved_spans', ())],
                r.get('cache_tier', ''), r.get('cache_model_id', ''),
            ))
            digest.update((key + '|' + stamp).encode())
            targets.append(r)
            continue

        if r['status'] in ('approved', 'ignored', 'selected', 'marked', 'skipped'):
            manual += 1
            continue
        reusable = _embedded_cache_reusable(
            r, policy=policy, mode=req.mode, model_id=m_id,
            prompt_ver=p_ver, algo_ver=algo_ver, flips=flips,
            rule_prefix=RULE_REASON_PREFIX)
        has_ai = r['ai_keep'] in (0, 1) and not (r.get('ai_reason') or '').startswith(RULE_REASON_PREFIX)
        smart = req.mode == 'smart' and (
            r['ai_keep'] == -1
            or (has_ai and not reusable)
            or bool(_grayzone_rows([dict(r, candidate=SimpleNamespace(text=r['text']))], flips))
        )
        stamp = str((r['updated_at'], r['context_hash'], r['raw'], r['rel_file'], r['line'],
                     r.get('ai_cache_tier', ''), r.get('ai_model_id', '')))

        if reusable:
            cached += 1
            continue
        if req.mode == 'smart' and not smart:
            continue
        digest.update((key + '|' + stamp).encode())
        targets.append(r)

    if req.mode == 'one' and (req.scope != 'selected' or len(targets) != 1):
        if req.domain == 'names' and req.scope == 'selected' and len(selected) == 1:
            sel_key = next(iter(selected))
            sel_row = next((r for r in rows if r.get('key') == sel_key), None)
            if sel_row and 'ui_identity_conflict' in (sel_row.get('reason_codes') or ()):
                raise ApiError(
                    409, 'MANUAL_CONFLICT_ONLY',
                    '该独立 UI 存在角色身份冲突，无法由 AI 自动裁定，请直接手动指定角色',
                )
        raise ApiError(409, 'BAD_SELECTION', '请重新选择待核对的一条文本')
    preview = dict(
        total=total, count=len(targets), manual=manual, cached=cached,
        uncertain_reusable=uncertain_reusable, cache_policy=policy,
        digest=digest.hexdigest(),
    )
    if req.domain == 'names':
        # P3-1：预览与实际送审去重口径一致——明确区分涉及文本、重复复用、实际送审
        affected_count = len(targets)
        unique_send_count = len({r.get('ai_key') or r['key'] for r in targets})
        dedup_reused = affected_count - unique_send_count
        preview.update(
            count=unique_send_count,
            affected_count=affected_count,
            dedup_reused=dedup_reused,
            discovery_only=discovery_only,
            role_pending=role_pending,
            rule_resolved=rule_resolved,
            policy_revision=policy_rev,
        )
    return preview, targets


@router.post('/ai')
async def ai_review(req: Request, state: AppState = Depends(require_project)):
    from services.name_review import review_targets
    db, translator = state.db, state.translator
    try:
        preview, targets = await state.run_sync(plan, db, req, translator)
    except ValueError as exc:
        raise ApiError(400, 'BAD_SCOPE', '审查范围无效') from exc
    if state.db is not db:
        raise ApiError(409, 'STALE_SCOPE', '当前项目已切换，请重新预览')
    if not req.digest:
        return preview
    if req.digest != preview['digest'] or not targets:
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

    is_names = req.domain == 'names'
    if not is_names:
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
            summary = await state.run_sync(
                review_targets, db, frozen_translator, targets, job,
                req.mode != 'smart', mode=req.mode, single=(req.mode == 'one'))
            return {**base_stats, **summary, 'keys': [r['key'] for r in targets]}
        rows = [pipe.saved_row(r) for r in targets]
        opts = dict(cancel_event=job.cancel_event, on_progress=lambda phase, n, t:
                    job.emit_progress(n / max(t, 1), f'{phase} {int(n)}/{t}'))
        if req.mode == 'smart':
            pending = [r for r in rows if r['ai_keep'] == -1]
            decided_rows = [r for r in rows if r['ai_keep'] != -1]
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
