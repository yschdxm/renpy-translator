"""离线审查、交互预览和执行共享范围与缓存判断。"""
import hashlib
import json
from collections.abc import Iterator
from typing import Literal, Optional

from pydantic import BaseModel, Field


class ReviewScopeError(Exception):
    pass


class ReviewIn(BaseModel):
    deep: bool = False
    pending: bool = False
    keys: list[str] | None = None
    smart: bool = False


class ReviewPageIn(ReviewIn):
    background_refresh: bool = False
    rescan: bool = False
    selection: bool = False
    result_keys: list[str] | None = None
    tab: Literal['', 'ready', 'check', 'conflict', 'ignore', 'more', 'done'] = ''
    kind: Literal['', 'dialogue', 'ui'] = ''
    confidence: str = ''
    status: str = ''
    reason_code: str = ''
    candidate_id: int | None = Field(None, gt=0)
    action_scope: str = ''
    source_lang: str = ''
    tl_language: str = ''
    search: str = ''
    page: int = Field(1, ge=1)
    size: int = Field(30, ge=1, le=100)


class ReviewFilter(BaseModel):
    result_keys: list[str] | None = None
    selection: bool = False
    tab: Literal['', 'keep', 'check', 'risk', 'drop', 'selected', 'done'] = ''
    search: str = ''
    kind: str = ''
    processed: Literal['', 'marked', 'skipped'] = ''
    page: int = Field(1, ge=1)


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
    # Older clients explicitly retain suggestion-only behaviour.
    permission: Literal['suggest', 'balanced', 'auto'] = 'suggest'
    workspace: Literal['occurrence', 'role', 'discovery', 'project'] | None = None
    token_budget: int = Field(default=0, ge=0)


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


def _filtered_discovery_rows(db, q: ReviewPageIn) -> Iterator[dict]:
    """先限定证据行，再按候选词搜索。同一行的其他词不参与聚合。"""
    if q.result_keys == []:
        return
    keys = set(q.result_keys) if q.result_keys is not None else None
    lang = q.source_lang.strip().lower()
    layer = q.tl_language.strip()
    term = q.search.strip().casefold()
    # 疑似新名视图默认包含待译行，旧客户端可能省略 pending。
    pending = q.pending if 'pending' in q.model_fields_set else True
    for row in db.review_index(pending, True).values():
        if keys is not None and row['key'] not in keys:
            continue
        if q.kind and row.get('kind') != q.kind:
            continue
        if lang and (row.get('source_lang') or 'und').lower() != lang:
            continue
        if layer and (row.get('tl_language') or '') != layer:
            continue
        refs = row.get('discovery_refs') or ()
        if term:
            refs = [word for word in refs if term in word.casefold()]
        if refs:
            yield dict(row, discovery_refs=refs) if term else row


def plan(db, req: Request, translator=None, *, advice_out=None):
    from ai_screener import (
        SCREENER_ALGO_VERSION, current_prompt_version as screener_prompt_ver,
        model_cache_id as screener_model_id,
    )
    from services.name_review import (
        ALGO_VERSION as NAME_ALGO_VERSION,
        current_prompt_version as name_prompt_ver,
        estimate_name_review_tokens,
        evaluate_name_review_row,
        model_cache_id as name_model_id,
        page,
    )
    from services.name_review_positions import describe_positions, group_review_targets, position_signature
    from services.embedded_pipeline import _grayzone_rows
    from usage_rules import RULE_REASON_PREFIX
    from types import SimpleNamespace
    from token_budget import SingleItemOverflowError

    policy = _resolve_cache_policy(req)
    filtered = req.scope == 'filtered'
    selected = set(req.keys)

    if req.domain == 'names':
        if req.scope == 'selected' and not selected:
            raise ReviewScopeError(409, 'BAD_SELECTION', '请先选择要审查的文本')
        m_id = name_model_id(translator) if translator else ''
        p_ver = name_prompt_ver()
        algo_ver = NAME_ALGO_VERSION
        q = ReviewPageIn.model_validate(req.filters)
        if q.candidate_id is not None and not q.tab:
            q.tab = 'check'
        flips = set()
        policy_rev = int(db.get_name_policy_meta()['revision']) if hasattr(db, 'get_name_policy_meta') else 1
        data_gen = int(db.get_name_data_state()['generation']) if hasattr(db, 'get_name_data_state') else 0
        target_layer = (db.get_meta('tl_target_language') or 'chinese').strip() if hasattr(db, 'get_meta') else 'chinese'
        # 先记版本再扫描。并发提交时旧索引不能被贴上新版本号。
        if filtered and req.workspace == 'discovery':
            rows = _filtered_discovery_rows(db, q)
        elif filtered and req.workspace != 'role':
            rows = page(db, q, review_scope=True)
        elif req.scope == 'selected':
            # 旧接口允许跨搜索条件勾选。新工作区和角色筛选须复核当前分类及候选。
            if q.candidate_id is not None or (req.workspace == 'occurrence' and q.tab):
                rows = page(db, q, review_scope=True)
            else:
                rows = db.review_index(q.pending, q.deep).values()
        else:
            rows = db.review_index(True, True).values()
    else:
        m_id = screener_model_id(translator) if translator else ''
        p_ver = screener_prompt_ver()
        algo_ver = SCREENER_ALGO_VERSION
        f = ReviewFilter.model_validate(req.filters) if filtered else ReviewFilter()
        rows = db.embedded_review(f.tab, f.search, f.kind, all_rows=True, result_keys=f.result_keys)
        flips = set(db.get_embedded_flip_history())
        policy_rev = 0
        data_gen = 0
        target_layer = ''

    targets = []
    total = manual = cached = uncertain_reusable = 0
    discovery_only = role_pending = rule_resolved = 0
    digest = hashlib.sha256()
    digest.update(str(db.db_path).encode())
    digest.update(str((
        req.domain, req.mode, req.scope, policy, m_id, p_ver, algo_ver,
        policy_rev, data_gen, target_layer,
    )).encode())

    members = []
    if req.domain == 'names':
        digest.update(json.dumps([req.permission, req.workspace, req.token_budget, req.filters,
                                  sorted(selected)], sort_keys=True).encode())
    for r in rows:
        key = r.get('key', str(r['id']))
        if req.scope == 'selected' and key not in selected:
            continue
        total += 1
        if req.domain == 'names':
            members.append(r)
            digest.update(json.dumps([key, r.get('fingerprint'), r.get('status')]).encode())
            if req.workspace in ('role', 'discovery'):
                continue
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
                r['fingerprint'], r.get('ai_key', ''), r.get('task_type', ''),
                r['status'], r['reason'], r['links'],
                r.get('fixed_links', []),
                position_signature(r),
                [(u.get('start'), u.get('end'), u.get('reason_code'))
                 for u in (r.get('occurrence_unresolved_spans') or r.get('unresolved_spans') or ())],
                [(u.get('start'), u.get('end'), u.get('reason_code'))
                 for u in (r.get('role_unresolved_spans') or ())],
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

    if (req.domain == 'names' and req.scope == 'selected' and total != len(selected)
            and (req.workspace or req.permission != 'suggest' or not total)):
        raise ReviewScopeError(409, 'BAD_SELECTION', '部分选中项已失效，请重新选择')
    if req.mode == 'one' and (req.scope != 'selected' or len(targets) != 1):
        if req.domain == 'names' and req.scope == 'selected' and len(selected) == 1:
            sel_key = next(iter(selected))
            sel_row = next((r for r in rows if r.get('key') == sel_key), None)
            if sel_row and 'ui_identity_conflict' in (sel_row.get('reason_codes') or ()):
                raise ReviewScopeError(
                    409, 'MANUAL_CONFLICT_ONLY',
                    '该独立 UI 存在角色身份冲突，无法由 AI 自动裁定，请直接手动指定角色',
                )
        raise ReviewScopeError(409, 'BAD_SELECTION', '请重新选择待核对的一条文本')
    preview = dict(
        total=total, count=len(targets), manual=manual, cached=cached,
        uncertain_reusable=uncertain_reusable, cache_policy=policy,
        digest=digest.hexdigest(),
    )
    if req.domain == 'names':
        # P3-1 & R02/R03：预览与实际送审去重口径一致——明确区分物理行、逻辑单元、片段数、重复复用与实际送审
        affected_count = len(targets)
        logical_unit_keys = {
            (r.get('file', ''), r.get('tl_identifier') or r.get('key', ''), int(r.get('tl_seq', 0) or 0),
             r.get('speaker', ''), r.get('original', ''))
            for r in targets
        }
        logical_units = len(logical_unit_keys)
        unique_reps = [rows[0] for rows in group_review_targets(targets).values()]
        unique_send_count = len(unique_reps)
        dedup_reused = affected_count - unique_send_count
        def question_count(r):
            return len(describe_positions(r)[1]) or max(1, int(r.get('pending_fragment_count') or 0))

        pending_fragments = sum(question_count(r) for r in targets)
        unique_fragments = sum(question_count(r) for r in unique_reps)
        locked_role_spans = sum(
            len(r.get('role_unresolved_spans') or ())
            for r in targets if r.get('has_locked_role_spans')
        )
        preview.update(
            count=unique_send_count,
            affected_count=affected_count,
            logical_units=logical_units,
            dedup_reused=dedup_reused,
            pending_fragments=pending_fragments,
            unique_fragments=unique_fragments,
            locked_role_spans=locked_role_spans,
            discovery_only=discovery_only,
            role_pending=role_pending,
            rule_resolved=rule_resolved,
            policy_revision=policy_rev,
            generation=data_gen,
            target_language=target_layer,
        )
        if unique_reps and not req.digest:
            get_names = getattr(db, 'name_templates', None)
            if callable(get_names):
                try:
                    preview['token_estimate'] = estimate_name_review_tokens(
                        unique_reps, get_names(), translator, req.mode,
                    )
                except SingleItemOverflowError:
                    preview['token_estimate_overflow'] = True
        if req.workspace and req.mode != 'one':
            from services.name_advice import collect, estimate_advice_tokens
            workspace = req.workspace
            if req.scope == 'selected' or (workspace == 'project' and req.scope != 'all'):
                workspace = 'occurrence'
            if workspace == 'discovery' and not filtered and q.kind:
                members = [r for r in members if r.get('kind') == q.kind]
            items = collect(db, workspace, members)
            if workspace == 'role':
                visible = set(req.filters.get('role_keys') or ())
                def role_key(item):
                    if item['task_type'] == 'speaker_policy':
                        return f"addressing:{item['character_id']}"
                    if item['task_type'] == 'duplicate_names':
                        return f"duplicate:{item['display_name']}"
                    return f"shared:{item['source_var']}"
                items = [item for item in items if role_key(item) in visible]
            if workspace == 'discovery' and not filtered and q.search.strip():
                term = q.search.strip().casefold()
                items = [item for item in items if term in item.get('word', '').casefold()]
            encoded = json.dumps(items, ensure_ascii=False, sort_keys=True)
            digest.update(encoded.encode())
            preview.update(advice_count=len(items), count=preview['count'] + len(items),
                           digest=digest.hexdigest())
            if advice_out is not None:
                advice_out.extend(items)
            if items and not req.digest:
                estimate = preview.setdefault('token_estimate', dict(input=0, output=0, requests=0))
                for field, value in estimate_advice_tokens(items).items():
                    estimate[field] += value
    return preview, targets
