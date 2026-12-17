"""人名审查。模型只提交原译文片段和出现序号，不能提交整句改写。"""
from collections import Counter, defaultdict
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
import hashlib
import json
import re
import threading
import time

import prompt_store
from llm_client import (
    OutputTruncatedError, RequestCancelledError, get_request_context,
    run_with_request_context,
)
from services.name_template import (
    NameTemplates, PROTECTED, RESERVED, TOKEN, _words, validate,
)
from token_budget import (
    RUNTIME_TRACKER, SingleItemOverflowError, count_tokens, plan_dynamic_batch,
)

# 算法与缓存版本；变更时自动使旧缓存失效（历史缓存保留不删）
ALGO_VERSION = '6'
NAME_REVIEW_PROMPTS = (
    'name_review.initial', 'name_review.refine', 'name_review.verify',
)
# 默认并发 2，与内嵌审查及其他审查任务共享全局并发限额
NAME_REVIEW_CONCURRENCY = 2
GLOBAL_REVIEW_SEMAPHORE = threading.Semaphore(NAME_REVIEW_CONCURRENCY)

# 仅靠项目角色策略即可一次性解决的原因码（智能审查默认先跳过，待用户设策略）
ROLE_LEVEL_REASON_CODES = frozenset(('duplicate_name', 'speaker_label_candidate'))

REASON_CODE_LABELS = {
    'invalid_binding': '关联失效或角色缺失',
    'manual_approved': '已人工确认',
    'manual_ignored': '已人工忽略',
    'exact_unique': '原文与已知人名精确匹配',
    'duplicate_name': '重名角色未分组（可角色级设置）',
    'duplicate_name_distinct': '已标为不同人的重名角色',
    'name_collision': '角色名或别名碰撞',
    'speaker_label_candidate': '疑似仅作说话人的通用标签（可角色级设置）',
    'ambiguous_word': '与普通词同形',
    'case_variant': '大小写变体',
    'alias_match': '命中角色别名',
    'short_name': '短人名',
    'policy_review': '角色策略设为逐处判断',
    'target_mismatch': '译名缺失、写法不同或次数不一致',
    'reverse_only': '仅译文命中已知人名',
    'linked_incomplete': '仍有未绑定的提及或人工改写',
    'ui_speaker_label': '独立 UI 文本与仅说话人角色同名',
    'ui_identity_conflict': '独立 UI 与仅说话人角色及其他角色存在身份冲突',
    'speaker_only_excluded': '已设为仅作说话人（已排除）',
    'ordinary_word_excluded': '英文普通词语法位置（已排除）',
    'unknown_proper_noun': '发现疑似未收录专名',
    'reserved_conflict': '原文含保留标记冲突',
}


def current_prompt_version() -> str:
    return prompt_store.prompt_signature(*NAME_REVIEW_PROMPTS)


def model_cache_id(translator) -> str:
    cfg = getattr(translator, 'config', None)
    if cfg is None:
        return ''
    return '|'.join([
        str(getattr(cfg, 'config_name', '') or ''),
        str(getattr(cfg, 'provider', '') or ''),
        str(getattr(cfg, 'model', '') or ''),
        str(getattr(cfg, 'thinking', 'default') or 'default'),
    ])


def canonical_links(links: list) -> list:
    """规范化关联列表顺序，避免仅因数组顺序不同而误判为分歧。"""
    if not links:
        return []
    return sorted(
        links,
        key=lambda l: (
            int(l.get('id', 0)),
            str(l.get('source', '')),
            int(l.get('source_n', 1)),
            str(l.get('target', '')),
            int(l.get('target_n', 1)),
        ),
    )


def _vote_key(item: dict) -> tuple:
    return (
        item['status'],
        fingerprint(canonical_links(item.get('links') or [])),
        item.get('name', ''),
    )


def has_substantive_conflict(first: dict, second: dict) -> bool:
    """仅在角色、身份、关联片段、出现序号、未收录姓名或语义结论出现实质冲突时返回 True。"""
    if not first or not second:
        return False
    if first['status'] == 'uncertain' and second['status'] == 'uncertain':
        return False
    return _vote_key(first) != _vote_key(second)


def _compute_cache_tier(item: dict) -> str:
    if (item.get('confidence') == 'high'
            and item.get('status') in ('bind', 'ordinary', 'omit', 'wrong', 'missing')):
        return 'high'
    return 'low'


def is_cache_reusable(row: dict, *, policy: str = 'skip_high',
                      mode: str = 'smart', model_id: str = '',
                      prompt_ver: str = '') -> bool:
    """按缓存策略、模型标识、提示词/算法版本与模式判断已有 AI 判定是否可复用。"""
    if mode == 'one' or policy == 'rerun':
        return False
    if row.get('confidence') == 'rule':
        return False
    tier = row.get('cache_tier') or 'legacy'
    cached_algo = row.get('cache_algo_version') or ''
    if cached_algo and cached_algo != ALGO_VERSION:
        return False
    cached_prompt = row.get('cache_prompt_version') or ''
    if prompt_ver and cached_prompt and cached_prompt != prompt_ver:
        return False
    cached_model = row.get('cache_model_id') or ''
    if model_id and cached_model and cached_model != model_id:
        return False
    cached_stage = row.get('cache_review_stage') or ''
    if mode == 'deep' and cached_stage == 'smart':
        return False
    if policy == 'skip_all':
        return True
    return tier == 'high' and bool(cached_algo)


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def _resolve_link_span(text: str, value: str, number: int) -> tuple[int, int]:
    """定位 (value, number) 在全文（含保护区）中的精确偏移 (start, end)。"""
    if not isinstance(value, str) or not value.strip() or type(number) is not int or number < 1:
        raise ValueError('请填写实际出现的人名和有效的出现序号')
    matches = list(re.finditer(re.escape(value), text))
    if number > len(matches):
        raise ValueError('找不到该人名或出现序号超出范围')
    return matches[number - 1].span()


def _replace(text, links, field):
    if RESERVED.search(text):
        raise ValueError('文本与内部标记冲突')
    spans = []
    protected = [m.span() for m in PROTECTED.finditer(text)]
    for link in links:
        value = link.get(field)
        number = link.get(field + '_n', 1)
        a, b = _resolve_link_span(text, value, number)
        if any(a < y and x < b for x, y in protected):
            raise ValueError('人名范围与插值、标签或另一处关联重叠')
        if field == 'source' and not _words([value]).match(text, a):
            raise ValueError('不能关联单词的一部分')
        protected.append((a, b))
        spans.append((a, b, link['id']))
    for a, b, key in sorted(spans, reverse=True):
        text = text[:a] + f'@@RTN{key}@@' + text[b:]
    return text


def _has_translation(row: dict) -> bool:
    """与数据库翻译状态一致：is_translated=0 或纯空白译文均视为未翻译。"""
    if row.get('is_translated') is not None and not row.get('is_translated'):
        return False
    return bool((row.get('raw') or '').strip())


def build_templates(row, links, names):
    if not isinstance(links, list) or not links:
        raise ValueError('至少需要一处关联')
    for link in links:
        if (not isinstance(link, dict) or type(link.get('id')) is not int
                or str(link['id']) not in names.names):
            raise ValueError('角色不存在')
    src = _replace(row['original'], links, 'source')
    dst = _replace(row['raw'], links, 'target') if _has_translation(row) else ''
    if dst:
        validate(src, dst)
        names.render(dst)
    return src, dst


def rule_links(original, raw, source, target, names):
    """Reconstruct exact occurrence numbers for deterministic suggestions."""
    def collect(text, template, values):
        result, offset, start = [], 0, 0
        for match in TOKEN.finditer(template):
            offset += match.start() - start
            key = match[1]
            value = next((v for v in sorted(values[key], key=len, reverse=True)
                          if text.startswith(v, offset)), None)
            if not value:
                return []
            # 使用与 _replace 一致的全文非重叠正则出现序号
            occ_n = 1
            for idx, m in enumerate(re.finditer(re.escape(value), text), 1):
                if m.start() == offset:
                    occ_n = idx
                    break
            else:
                occ_n = text[:offset].count(value) + 1
            result.append((key, value, occ_n))
            offset += len(value)
            start = match.end()
        return result
    left = collect(original, source, {k: [names.names[k]] for k in TOKEN.findall(source)})
    right = collect(raw, target, names.spellings)
    out = []
    for key, value, n in left:
        entry = dict(id=int(key), source=value, source_n=n, target='', target_n=1)
        if raw:
            pair = next((x for x in right if x[0] == key), None)
            if not pair:
                return []
            right.remove(pair)
            entry.update(target=pair[1], target_n=pair[2])
        out.append(entry)
    return out


def binding_parts(text, template, names, rendered=False):
    """Highlight saved references without matching every copy of the same word."""
    matches = list(TOKEN.finditer(template or ''))
    if not matches:
        return []
    parts = []
    pos = prev = 0
    for i, match in enumerate(matches):
        literal = template[prev:match.start()]
        if not text.startswith(literal, pos):
            return []
        if literal:
            parts.append(dict(text=literal, marked=False))
        pos += len(literal)
        key = match[1]
        end = matches[i + 1].start() if i + 1 < len(matches) else len(template)
        tail = template[match.end():end]
        value = (names.values if rendered else names.names).get(key, '')
        if not rendered and (not value or not text.startswith(value + tail, pos)):
            if i == len(matches) - 1:
                value = text[pos:len(text) - len(tail)]
            elif tail:
                stop = text.find(tail, pos + 1)
                value = text[pos:stop] if stop >= 0 else ''
            else:
                return []
        if not value or not text.startswith(value, pos):
            return []
        parts.append(dict(text=value, marked=True))
        pos += len(value)
        prev = match.end()
    if text[pos:] != template[prev:]:
        return []
    if text[pos:]:
        parts.append(dict(text=text[pos:], marked=False))
    return parts


def _version(names):
    return fingerprint([
        names.names,
        names.values,
        {k: sorted(v) for k, v in names.owners.items()},
        {k: sorted(v) for k, v in names.spellings.items()},
        getattr(names, 'policy_modes', {}),
        getattr(names, 'identity_map', {}),
        sorted(getattr(names, 'distinct_display_names', ())),
        getattr(names, 'ruleset', 'v2'),
    ])


def _row_policy_signature(row: dict, names) -> str:
    """与当前行相关的角色、策略、同名映射签名（供提交前并发校验使用）。"""
    cands = sorted({str(c) for c in (row.get('candidates') or ())})
    rel = [
        (
            k,
            names.names.get(k),
            names.values.get(k),
            getattr(names, 'policy_modes', {}).get(k, 'auto'),
            getattr(names, 'identity_map', {}).get(k, k),
        )
        for k in cands
    ]
    return fingerprint([rel, getattr(names, 'ruleset', 'v2')])


def _suggestions(names, rows):
    """独立人名条目有唯一中文译法时，在同一审查列表中提供补全建议。"""
    history = defaultdict(set)
    for r in rows:
        n, t = r['original'], r['raw']
        if (n in names.keys and t and not r['reviewed'] and not r['dst'] and len(t) <= 32
                and all('\u3400' <= c <= '\u9fff' or c == '·' for c in t)):
            history[n].add(t)
    if not history:
        return names, {}
    proposed, spellings = {}, {}
    chars = []
    for c in names.characters:
        n = c['display_name']
        if n in history and len(history[n]) == 1 and names.keys[n] == str(c['id']):
            t = next(iter(history[n]))
            if not c['cn_name'] and not names.targets.get(t):
                proposed[c['id']] = t
                c = dict(c, cn_name=t)
            if c['cn_name'] and c['cn_name'] != n:
                spellings[n] = t
        chars.append(c)
    return NameTemplates(
        chars,
        spellings,
        policies=getattr(names, 'policy_modes', None),
        identity_map=getattr(names, 'identity_map', None),
        distinct_display_names=getattr(names, 'distinct_display_names', None),
        ruleset=getattr(names, 'ruleset', 'v2'),
    ), proposed


def scan(db, include_pending=False, deep=False):
    return list(db.review_index(include_pending, deep).values())


def _auto_and_ambiguous_flags(row: dict, names) -> tuple[bool, bool]:
    """返回 (has_auto_names, has_source_ambiguous)：用于普通词/省略保护与缓存统一校验。"""
    analysis = names.analyze(row['original'], include_unknown=False, kind=row.get('kind', 'dialogue'))
    has_auto = bool(analysis['auto_links'])
    has_source_ambiguous = bool(analysis['unresolved_spans'])
    return has_auto, has_source_ambiguous


def _is_cached_payload_compatible(item: dict, cached_payload: dict, names) -> bool:
    """在展示前复用与实时 AI 一致的位置与语义校验，避免不合规缓存进入可关联队列。"""
    if not isinstance(cached_payload, dict):
        return False
    # P2-1：独立 UI 身份冲突必须由人工核对，任何缓存结论一律不生效
    if 'ui_identity_conflict' in (item.get('reason_codes') or ()):
        return False
    st = cached_payload.get('status')
    if st not in ('bind', 'uncertain', 'ordinary', 'omit', 'wrong', 'missing', 'partial'):
        return False
    cached_algo = cached_payload.get('cache_algo_version') or ''
    if cached_algo and cached_algo != ALGO_VERSION:
        return False

    has_tr = _has_translation(item)
    fixed_links = item.get('fixed_links') or []
    has_auto, has_source_ambiguous = _auto_and_ambiguous_flags(item, names)

    # P1-1 & P2-2 & P3-2：含确定性人名时绝不允许整句 ordinary；
    # 未译文本（含纯空白）、含固定链接或混合句绝不允许整句 omit
    if st == 'ordinary' and (fixed_links or has_auto):
        return False
    if st == 'omit' and (not has_tr or fixed_links or (has_auto and has_source_ambiguous)):
        return False

    links = cached_payload.get('links') or []
    if st in ('bind', 'partial'):
        if not links:
            return False
        # P1-2：对混合句“待解位置为普通词、保留固定人名”的合法缓存做显式核验
        if st == 'bind' and cached_payload.get('unresolved_ordinary'):
            if not fixed_links:
                return False
            try:
                build_templates(item, links, names)
            except ValueError:
                return False
            norm_fixed = canonical_links([
                dict(
                    id=int(fl['id']),
                    source=fl['source'],
                    source_n=int(fl.get('source_n', 1)),
                    target=fl.get('target', '') if has_tr else '',
                    target_n=int(fl.get('target_n', 1)) if has_tr else 1,
                )
                for fl in fixed_links
            ])
            norm_cached = canonical_links([
                dict(
                    id=int(l['id']),
                    source=l.get('source', ''),
                    source_n=int(l.get('source_n', 1)),
                    target=l.get('target', '') if has_tr else '',
                    target_n=int(l.get('target_n', 1)) if has_tr else 1,
                )
                for l in links
            ])
            return norm_cached == norm_fixed

        # 与实时 AI 返回走完全相同的区间、排除位置、必选位置与固定目标校验
        try:
            v_status, v_links, _ = _merge_and_validate_ai_links(item, links, names)
        except ValueError:
            return False
        if v_status != st:
            return False
        norm_cached = canonical_links([
            dict(
                id=int(l['id']),
                source=l.get('source', ''),
                source_n=int(l.get('source_n', 1)),
                target=l.get('target', '') if has_tr else '',
                target_n=int(l.get('target_n', 1)) if has_tr else 1,
            )
            for l in links
        ])
        return v_links == norm_cached
    elif links:
        return False
    return True


def _reverse_candidates_outside_protected(raw: str, reverse_pat, names) -> set[str]:
    """在译文保护区之外执行反向人名译名查找。"""
    if not raw or not reverse_pat:
        return set()
    found: set[str] = set()
    pos = 0
    for pm in PROTECTED.finditer(raw):
        seg = raw[pos:pm.start()]
        for m in reverse_pat.finditer(seg):
            found.update(names.targets[m[0]])
        pos = pm.end()
    if pos < len(raw):
        for m in reverse_pat.finditer(raw[pos:]):
            found.update(names.targets[m[0]])
    return found


def _summarize_unresolved_reason(reason_codes: list[str]) -> str:
    if not reason_codes:
        return '有歧义词、同名、大小写变体、别名或短名'
    parts = [REASON_CODE_LABELS.get(rc, rc) for rc in dict.fromkeys(reason_codes)]
    return '；'.join(parts)


def classify(names, rows, cache, deep, contexts=None, suggestions=None, *,
             dismissed_discovery: set[str] | None = None,
             policy_revision: int = 1,
             include_pending: bool = True):
    version = _version(names)
    matcher, proposed = suggestions or (names, {})
    known = set(names.names.values())
    reverse = _words([v for v in names.targets if len(v) >= 2 and v not in known])
    dismissed = {w.casefold() for w in (dismissed_discovery or ())}
    speaker_only_ui = getattr(names, 'speaker_only_display_names', {})
    result = []

    for i, r in enumerate(rows):
        original, raw = r['original'], r['raw'] or ''
        has_tr = _has_translation(r)
        analysis = names.analyze(original, include_unknown=True, kind=r['kind'])
        active_occs = [o for o in analysis['occurrences'] if o['decision'] != 'excluded']
        excluded_spans = analysis['excluded_spans']
        unresolved_spans = list(analysis['unresolved_spans'])
        hits = [o['text'] for o in active_occs]

        candidates: set[str] = set()
        for o in active_occs:
            candidates.update(o['effective_candidates'])
        if reverse and has_tr:
            candidates.update(_reverse_candidates_outside_protected(raw, reverse, names))

        # 独立 UI 字符串若精确等于 speaker_only 角色显示名（且未触发身份冲突），需按 UI 单独复核
        has_ui_conflict = any(o.get('reason_code') == 'ui_identity_conflict' for o in unresolved_spans)
        ui_speaker_ids: list[str] = []
        if (r['kind'] == 'ui' and not r['dst'] and not r['reviewed']
                and not has_ui_conflict
                and original.strip() in speaker_only_ui):
            ui_speaker_ids = list(speaker_only_ui[original.strip()])
            candidates.update(ui_speaker_ids)

        discovery_refs = [
            u['text'] for u in analysis['unknown_spans']
            if u['text'].casefold() not in dismissed
        ]

        if not (deep or candidates or r['dst'] or r['reviewed'] or discovery_refs):
            continue

        key = f"{r['kind']}-{r['id']}"
        context = (
            contexts[key] if contexts is not None else [
                item['original'] for item in rows[max(i - 1, 0):i + 2]
                if item is not r and item['kind'] == r['kind']
                and item['file'] == r['file'] and item['label'] == r['label']
            ]
        )
        sig = fingerprint([version, r, context])
        source = analysis['source_template']
        target = matcher.bind(source, raw) if (source and has_tr) else ''

        # 确定性固定链接（混合句中已明确可绑定的位置，如 Alice）
        fixed_links: list[dict] = []
        if source:
            if not has_tr:
                fixed_links = [
                    dict(id=l['id'], source=l['source'], source_n=l['source_n'],
                         target='', target_n=1)
                    for l in analysis['auto_links']
                ]
            elif target:
                fixed_links = rule_links(original, raw, source, target, matcher)

        links: list[dict] = []
        reason_codes: list[str] = []
        status, reason = 'unknown', '规则未识别人名'

        if excluded_spans and not hits and not candidates:
            if all(e['reason_code'] == 'speaker_only' for e in excluded_spans):
                reason_codes.append('speaker_only_excluded')
                reason = '仅含已设为说话人专用的角色词，已排除'
            else:
                reason_codes.append('ordinary_word_excluded')
                reason = '仅含英文普通词语法用法，已按规则排除'

        if discovery_refs:
            reason_codes.append('unknown_proper_noun')
            if status == 'unknown' and not excluded_spans:
                reason = '可能含未收录的专名：' + '、'.join(dict.fromkeys(discovery_refs))

        if ui_speaker_ids:
            status = 'uncertain'
            reason_codes.append('ui_speaker_label')
            reason = '独立 UI 文本与仅说话人角色同名，请单独核对'
        elif candidates and not hits:
            status = 'uncertain'
            reason_codes.append('reverse_only')
            reason = '仅译文命中已知人名'
        elif hits:
            if unresolved_spans:
                status = 'partial' if source else 'uncertain'
                unres_codes = list(dict.fromkeys(u['reason_code'] for u in unresolved_spans))
                reason_codes.extend(unres_codes)
                if has_tr and source and not target:
                    reason_codes.append('target_mismatch')
                reason = _summarize_unresolved_reason(unres_codes)
            elif has_tr and not target:
                status = 'uncertain'
                reason_codes.append('target_mismatch')
                reason = '译名缺失、写法不同、重名或出现次数不一致'
            else:
                status = 'rule'
                reason_codes.append('exact_unique')
                reason = '原文与已知人名匹配'
                links = rule_links(original, raw if has_tr else '', source, target, matcher)

        # P1-2：若译文存在但自动命中的角色无法自动对齐译文，在 status 判定之后把这些自动位置也补入
        # unresolved_spans（标为 target_mismatch），保证 AI 提示和校验都不会漏掉它们。
        if has_tr and source and not target and analysis['auto_links']:
            existing_unres_spans = {(int(u['start']), int(u['end'])) for u in unresolved_spans}
            for o in active_occs:
                if o['decision'] == 'auto' and (o['start'], o['end']) not in existing_unres_spans:
                    unresolved_spans.append({
                        **o,
                        'reason_code': 'target_mismatch',
                        'rule_detail': '译名缺失、写法不同或出现次数不一致',
                    })
            unresolved_spans.sort(key=lambda u: (int(u['start']), int(u['end'])))

        before = raw
        if r['dst']:
            try:
                before = names.render(r['dst'])
            except ValueError:
                status = 'uncertain'
                reason = '关联已失效'
                reason_codes = ['invalid_binding']
                fixed_links = []
            else:
                status = 'linked'
                reason = '已有关联'
                if len(hits) != len(TOKEN.findall(r['dst'])):
                    status = 'partial'
                    reason = '仍有未绑定的提及或人工改写'
                    reason_codes.append('linked_incomplete')
            links = []

        # 注意：P1 不再因 discovery_refs（未知专名）将有效的 rule / linked 降级为 partial！

        invalid_binding = bool(
            set(TOKEN.findall((r['src'] or '') + (r['dst'] or ''))) - names.names.keys()
        )
        if invalid_binding:
            status = 'uncertain'
            reason = '角色已失效，请重新指定关联'
            reason_codes = ['invalid_binding']
            links = []
            fixed_links = []
        elif r['reviewed']:
            status = 'ignored' if r['reviewed'] < 0 else 'approved'
            reason = '已人工忽略' if r['reviewed'] < 0 else '已人工确认'
            reason_codes = ['manual_ignored'] if r['reviewed'] < 0 else ['manual_approved']
            links = []
            fixed_links = []

        reason_codes = list(dict.fromkeys(reason_codes))
        # 计算结构化 action_scope（role / occurrence / discovery / none）
        if status in ('approved', 'ignored', 'rule', 'linked'):
            action_scope = 'none'
        elif status == 'unknown':
            action_scope = 'discovery' if discovery_refs else 'none'
        elif invalid_binding:
            action_scope = 'occurrence'
        else:
            non_disc_codes = {rc for rc in reason_codes if rc != 'unknown_proper_noun'}
            if non_disc_codes and non_disc_codes <= ROLE_LEVEL_REASON_CODES:
                action_scope = 'role'
            else:
                action_scope = 'occurrence'

        item = dict(
            key=key,
            kind=r['kind'],
            id=r['id'],
            file=r['file'],
            line=r['line'],
            label=r.get('label', ''),
            original=original,
            raw=raw,
            is_translated=has_tr,
            before=before,
            speaker=r['speaker'],
            context=context,
            fingerprint=sig,
            bound=list(dict.fromkeys(map(
                int,
                TOKEN.findall(r['dst'] or (r['src'] if r['reviewed'] > 0 and not has_tr else '')),
            ))),
            candidates=sorted(map(int, candidates)),
            hits=hits,
            status=status,
            reason=reason,
            reason_codes=reason_codes,
            action_scope=action_scope,
            unresolved_spans=unresolved_spans,
            excluded_spans=excluded_spans,
            fixed_links=fixed_links,
            discovery_refs=discovery_refs,
            policy_revision=policy_revision,
            links=links,
            linked=bool(r['dst']),
            confidence='rule',
            weak=(status == 'unknown' and not discovery_refs),
            _src_template=r.get('src') or '',
            _dst_template=r.get('dst') or '',
            _include_pending=include_pending,
        )

        # AI 缓存键仅与本行有效角色、位置、原译文、上下文、说话人和规则集相关（不拼全局 revision）
        rel_roles = [
            (k, names.names.get(k), names.values.get(k), getattr(names, 'policy_modes', {}).get(k, 'auto'))
            for k in sorted(candidates)
        ]
        span_sig = [
            (o['start'], o['end'], o['text'], o['source_n'], o['decision'], o['effective_candidates'])
            for o in active_occs
        ]
        ai_key = fingerprint([
            r['kind'], r['file'], r['label'], r['speaker'], original, raw,
            context, hits, status, item['bound'], rel_roles,
            span_sig, getattr(names, 'ruleset', 'v2'),
        ])
        item['invalid_binding'] = invalid_binding or (status == 'uncertain' and bool(r['dst']))
        item['ai_key'] = ai_key
        item['_policy_sig'] = _row_policy_signature(item, names)
        item['smart_candidate'] = needs_ai(item, False)

        if (ai_key in cache or sig in cache) and (not r['reviewed'] or status == 'uncertain'):
            try:
                cached_payload = json.loads(cache.get(ai_key) or cache[sig])
            except (TypeError, ValueError):
                cached_payload = None
            if cached_payload and _is_cached_payload_compatible(item, cached_payload, names):
                cached_payload.setdefault('cache_tier', 'legacy')
                item.update(cached_payload)
            elif cached_payload:
                item['historical_ai'] = cached_payload

        item['proposed'] = {
            l['id']: proposed[l['id']] for l in item['links']
            if l['id'] in proposed and item['status'] == 'rule'
        }
        item['after'] = before
        if item['links']:
            try:
                src, dst = build_templates(item, item['links'], names)
                item['after'] = (matcher if item['proposed'] else names).render(dst or src)
            except ValueError as exc:
                item.update(status='uncertain', reason=str(exc), links=[], proposed={}, invalid_binding=True)
        if item['status'] == 'rule' and item['links']:
            item['batch_key'] = fingerprint([sig, item['links'], item['proposed']])
        if r['dst'] or r['reviewed'] > 0:
            item['source_parts'] = binding_parts(original, r['src'], names)
            item['target_parts'] = binding_parts(before, r['dst'], names, rendered=True)
        result.append(item)
    return result


def group(row):
    if row.get('invalid_binding') or row['status'] == 'wrong':
        return 'conflict'
    if ('ui_identity_conflict' in (row.get('reason_codes') or ())
            and row['status'] not in ('approved', 'ignored', 'linked')):
        return 'conflict'
    if row['status'] in ('ordinary', 'omit') and row['confidence'] == 'high' and not row['linked']:
        return 'ignore'
    if row['status'] == 'unknown':
        return 'more'
    if row['status'] in ('approved', 'ignored', 'linked'):
        return 'done'
    if (row['status'] in ('rule', 'bind') and row['confidence'] != 'low'
            and row['links'] and not row['linked']):
        return 'ready'
    return 'check'


def _is_ai_forbidden_conflict(row: dict) -> bool:
    """明确禁止采纳 AI 裁定、必须由人工指定角色的冲突项（全模式不送审）。"""
    return 'ui_identity_conflict' in (row.get('reason_codes') or ())


def needs_ai(r, deep):
    if r['status'] in ('ignored', 'approved'):
        return False
    if _is_ai_forbidden_conflict(r):
        return False
    if r['confidence'] != 'rule':
        return False
    if deep:
        return True
    if r.get('invalid_binding'):
        return False
    if r.get('action_scope') != 'occurrence':
        return False
    return not r.get('weak') and r['status'] in ('uncertain', 'partial')


def evaluate_name_review_row(
    row: dict,
    mode: str,
    *,
    policy: str = 'skip_high',
    model_id: str = '',
    prompt_ver: str = '',
) -> tuple[bool, str, bool]:
    """names 领域统一纯判定函数：供预览、plan、旧 /review/start 与实际执行共用。

    返回 (should_send, bucket, uncertain_reusable)。
    bucket 按固定顺序排他计数，所有桶之和严格等于 total：
    'manual' | 'rule_resolved' | 'discovery_only' | 'role_pending' | 'cached' | 'send'
    """
    if row['status'] in ('approved', 'ignored'):
        return False, 'manual', False
    # P2-2：明确禁止采纳 AI 结论的独立 UI 身份冲突在 smart/deep/one 全模式下均不送审，避免浪费 Token
    if _is_ai_forbidden_conflict(row):
        return False, 'manual', False

    if mode == 'smart':
        # 先判断是否允许智能送审，再评估缓存复用；旧低置信缓存绝不把已排除项拉回队列
        if not row.get('smart_candidate'):
            scope = row.get('action_scope')
            if scope == 'discovery':
                return False, 'discovery_only', False
            if scope == 'role':
                return False, 'role_pending', False
            return False, 'rule_resolved', False

    reusable = is_cache_reusable(
        row, policy=policy, mode=mode, model_id=model_id, prompt_ver=prompt_ver,
    )
    uncertain_reusable = False
    has_ai = row.get('confidence') != 'rule'
    if has_ai and row.get('status') == 'uncertain' and not reusable and policy == 'skip_high':
        if is_cache_reusable(
            row, policy='skip_all', mode=mode, model_id=model_id, prompt_ver=prompt_ver,
        ):
            uncertain_reusable = True

    if reusable:
        return False, 'cached', False
    return True, 'send', uncertain_reusable


def build_discovery_summary(rows, *, search: str = '', kind: str = '') -> dict:
    """将未知专名按规范化词形汇总，保留原拼写、频次、说话人分布、文件及最多三个不同场景样例。"""
    q = (search or '').strip().casefold()
    agg: dict[str, dict] = {}
    total_rows_with_disc = 0

    for r in rows:
        if kind and r.get('kind') != kind:
            continue
        refs = r.get('discovery_refs') or []
        if not refs:
            continue
        total_rows_with_disc += 1
        seen_in_row: set[str] = set()
        for word in refs:
            norm = word.casefold()
            entry = agg.get(norm)
            if entry is None:
                entry = {
                    'norm': norm,
                    'spellings': Counter(),
                    'count': 0,
                    'row_count': 0,
                    'speakers': Counter(),
                    'files': set(),
                    'samples': [],
                    '_sample_scenes': set(),
                    'row_keys': [],
                }
                agg[norm] = entry
            entry['spellings'][word] += 1
            entry['count'] += 1
            if norm not in seen_in_row:
                seen_in_row.add(norm)
                entry['row_count'] += 1
                entry['row_keys'].append(r['key'])
                if r.get('speaker'):
                    entry['speakers'][r['speaker']] += 1
                if r.get('file'):
                    entry['files'].add(r['file'])
                scene_key = (r.get('file', ''), r.get('label', ''))
                if len(entry['samples']) < 3 and (
                    scene_key not in entry['_sample_scenes'] or len(entry['samples']) == 0
                ):
                    entry['_sample_scenes'].add(scene_key)
                    entry['samples'].append({
                        'key': r['key'],
                        'kind': r['kind'],
                        'original': r['original'][:180],
                        'raw': (r.get('raw') or '')[:180],
                        'speaker': r.get('speaker') or '',
                        'file': r.get('file') or '',
                        'line': r.get('line') or 0,
                    })

    items = []
    for entry in agg.values():
        canonical_word = entry['spellings'].most_common(1)[0][0]
        variants = [w for w, _ in entry['spellings'].most_common()]
        if q and q not in entry['norm'] and not any(q in v.casefold() for v in variants):
            continue
        items.append({
            'word': canonical_word,
            'norm': entry['norm'],
            'variants': variants,
            'count': entry['count'],
            'row_count': entry['row_count'],
            'speakers': dict(entry['speakers'].most_common(8)),
            'files': sorted(entry['files'])[:10],
            'samples': entry['samples'],
            'row_keys': entry['row_keys'],
        })

    items.sort(key=lambda x: (-x['row_count'], -x['count'], x['word']))
    return {
        'word_count': len(items),
        'row_count': total_rows_with_disc,
        'items': items,
    }


def _strip_private(row: dict) -> dict:
    return {k: v for k, v in row.items() if not k.startswith('_')}


def page(db, request, *, batch=False, review_scope=False):
    """只把当前页传给界面。跨页批量确认在服务端按相同条件重取并校验。"""
    index = db.review_index(request.pending, request.deep, getattr(request, 'rescan', False))
    q = request.search.strip().casefold()
    reason_filter = (getattr(request, 'reason_code', '') or '').strip()
    scope_filter = (getattr(request, 'action_scope', '') or '').strip()
    roles = set()
    if q:
        for c in db.get_characters():
            if any(q in (c.get(k) or '').casefold() for k in ('display_name', 'variable', 'cn_name')):
                roles.add(c['id'])
    groups = {'ready': [], 'check': [], 'conflict': [], 'ignore': [], 'more': [], 'done': []}
    keys = getattr(request, 'result_keys', None)
    if keys is not None:
        keys = set(keys)
    ai_count = smart_count = 0
    reason_counts = Counter()
    policy_revision = 1
    for r in index.values():
        policy_revision = r.get('policy_revision', policy_revision)
        if keys is not None and r['key'] not in keys:
            continue
        if needs_ai(r, request.deep):
            ai_count += 1
        if needs_ai(r, False):
            smart_count += 1
        for rc in r.get('reason_codes') or ():
            reason_counts[rc] += 1
        if request.kind and r['kind'] != request.kind:
            continue
        if request.confidence and r['confidence'] != request.confidence:
            continue
        if request.status and r['status'] != request.status:
            continue
        if reason_filter and reason_filter not in (r.get('reason_codes') or ()):
            continue
        if scope_filter and r.get('action_scope') != scope_filter:
            continue
        if q and roles.isdisjoint(r['candidates']) and roles.isdisjoint(r['bound']) and not any(
                q in (r.get(k) or '').casefold() for k in ('original', 'before', 'file', 'raw', 'reason', 'speaker')):
            continue
        groups[group(r)].append(r)
    counts = {k: len(v) for k, v in groups.items()}
    tab = request.tab or next((k for k in groups if counts[k]), 'ready')
    matches = groups[tab]
    if review_scope:
        return matches
    if batch:
        if tab != 'ready':
            raise ValueError('仅可批量确认可关联项')
        return matches
    offset = min((request.page - 1) * request.size, max(0, (len(matches) - 1) // request.size * request.size))
    chosen = []
    if getattr(request, 'selection', False):
        chosen = [{k: r[k] for k in ('key', 'fingerprint', 'links', 'proposed', 'linked', 'status')} for r in matches]
    return dict(
        chosen=chosen,
        ai_count=ai_count,
        smart_count=smart_count,
        rows=[_strip_private(r) for r in matches[offset:offset + request.size]],
        counts=counts,
        reason_counts=dict(reason_counts),
        policy_revision=policy_revision,
        tab=tab,
        page=offset // request.size + 1,
        total=len(matches),
        digest=batch_digest(matches) if tab == 'ready' else '',
        proposed={i: v for r in matches for i, v in r['proposed'].items()} if tab == 'ready' else {},
    )


def batch_digest(rows):
    h = hashlib.sha256()
    for r in rows:
        h.update(r['fingerprint'].encode())
        h.update((r.get('batch_key') or fingerprint([r['links'], r['proposed']])).encode())
    return h.hexdigest()


# 兼容导出：正文已迁入 prompt_store（name_review.initial / refine / verify）
PROMPT = prompt_store.REGISTRY['name_review.initial'].default_text


def _tracker_model_info(translator) -> tuple[str, str]:
    cfg = getattr(translator, 'config', None)
    raw_thinking = getattr(cfg, 'thinking', 'default')
    thinking = raw_thinking if isinstance(raw_thinking, str) else 'default'
    return model_cache_id(translator) or 'default', thinking


def _merge_and_validate_ai_links(r: dict, model_links: list, names) -> tuple[str, list, str]:
    """按位置（区间、全文序号、允许角色与固定目标译文）合并固定链接并校验模型建议。

    返回 (status, canonical_links_or_empty, override_reason_or_empty)。
    """
    fixed_links = r.get('fixed_links') or []
    has_tr = _has_translation(r)
    analysis = names.analyze(r['original'], include_unknown=False, kind=r.get('kind', 'dialogue'))

    # P2-1：独立 UI 身份冲突必须由人工核对，禁止任何自动/AI 绑定
    if ('ui_identity_conflict' in (r.get('reason_codes') or ())
            or any(o.get('reason_code') == 'ui_identity_conflict' for o in analysis['occurrences'])):
        return 'uncertain', [], '独立 UI 与仅说话人角色及其他角色存在身份冲突，请人工核对'

    # P1-1 / P1-2：按原文区间建立允许关联的位置集合与被规则排除的位置集合
    allowed_span_ids: dict[tuple[int, int], set[int]] = {}
    excluded_spans_set: set[tuple[int, int]] = set()
    for o in analysis['occurrences']:
        sp = (int(o['start']), int(o['end']))
        if o['decision'] == 'excluded':
            excluded_spans_set.add(sp)
        else:
            if o['decision'] == 'auto' and o.get('auto_id'):
                allowed_span_ids[sp] = {int(o['auto_id'])}
            else:
                allowed_span_ids[sp] = {int(cid) for cid in o.get('effective_candidates', ())}

    # P1-2 & P2-1：独立 UI 字符串与 speaker_only 角色同名时：
    # 若该位置同时与其他角色的别名/名称冲突，强制转人工复核（绝不自动绑定其他角色别名）；
    # 否则直接替换为精确匹配的 speaker_only 角色集合（排除译文反查引入的无关角色）。
    if 'ui_speaker_label' in (r.get('reason_codes') or ()):
        stripped = r['original'].strip()
        ui_ids = {int(cid) for cid in getattr(names, 'speaker_only_display_names', {}).get(stripped, ())}
        if stripped and ui_ids:
            st_idx = r['original'].find(stripped)
            sp_ui = (st_idx, st_idx + len(stripped))
            other_span_ids = allowed_span_ids.get(sp_ui, set()) - ui_ids
            if other_span_ids:
                return 'uncertain', [], '独立 UI 与仅说话人角色及其他角色别名冲突，请人工核对'
            excluded_spans_set.discard(sp_ui)
            allowed_span_ids[sp_ui] = set(ui_ids)

    # 规范化模型提交的链接（允许模型仅提交待解位置，或兼容旧提示词提交整句链接）
    cleaned_model = []
    seen_model_spans: set[tuple[int, int]] = set()
    for l in model_links:
        if not isinstance(l, dict) or type(l.get('id')) is not int:
            raise ValueError('无效角色ID')
        src_val = l.get('source', '')
        src_n = l.get('source_n', 1)
        sp = _resolve_link_span(r['original'], src_val, src_n)
        if sp in seen_model_spans:
            raise ValueError('同一原文位置存在重复关联')
        seen_model_spans.add(sp)
        # P1-1：严禁 AI 关联已被规则排除的普通词或仅说话人位置
        if sp in excluded_spans_set:
            return 'uncertain', [], '模型尝试关联已被规则排除的普通词或仅说话人位置，请人工核对'
        # 每个位置独立校验允许区间与允许角色 ID
        if sp not in allowed_span_ids or int(l['id']) not in allowed_span_ids[sp]:
            raise ValueError('原文位置或角色不在允许范围内')
        cleaned_model.append(dict(
            id=l['id'],
            source=src_val,
            source_n=src_n,
            target=l.get('target', '') if has_tr else '',
            target_n=l.get('target_n', 1) if has_tr else 1,
        ))

    # 先校验模型原始链接本身的合法性（编造不存在的译文片段、越界序号或重叠直接抛 ValueError 拒收重试）
    build_templates(r, cleaned_model, names)

    if fixed_links:
        fixed_entries = []
        fixed_span_map: dict[tuple[int, int], dict] = {}
        for fl in fixed_links:
            fspan = _resolve_link_span(r['original'], fl['source'], int(fl.get('source_n', 1)))
            norm_fl = dict(
                id=int(fl['id']),
                source=fl['source'],
                source_n=int(fl.get('source_n', 1)),
                target=fl.get('target', '') if has_tr else '',
                target_n=int(fl.get('target_n', 1)) if has_tr else 1,
            )
            fixed_entries.append((fspan, norm_fl))
            fixed_span_map[fspan] = norm_fl

        model_by_span = {
            _resolve_link_span(r['original'], ml['source'], ml['source_n']): ml
            for ml in cleaned_model
        }

        merged = [ml for sp, ml in model_by_span.items() if sp not in fixed_span_map]
        for fspan, norm_fl in fixed_entries:
            if fspan in model_by_span:
                ml = model_by_span[fspan]
                # P1-3：兼容旧提示词返回整句时，必须完整校验 id/source/source_n/target/target_n 五项
                if (int(ml['id']) != norm_fl['id']
                        or ml['source'] != norm_fl['source']
                        or int(ml['source_n']) != norm_fl['source_n']
                        or ml['target'] != norm_fl['target']
                        or int(ml['target_n']) != norm_fl['target_n']):
                    return 'uncertain', [], '模型结果与已确定的人名位置或译文冲突，请人工核对'
            # 固定链接始终由服务端持有，不允许模型篡改
            merged.append(norm_fl)
        links = merged
    else:
        links = cleaned_model

    # 校验构建模板、保护区与重叠
    build_templates(r, links, names)

    # 再次核对每个位置的角色归属并收集覆盖区间
    allowed_candidates = set(r.get('candidates') or ())
    covered_spans: set[tuple[int, int]] = set()
    for l in links:
        cid = int(l['id'])
        if allowed_candidates and cid not in allowed_candidates:
            raise ValueError('角色不在候选集合中')
        sp = _resolve_link_span(r['original'], l['source'], l['source_n'])
        if sp in excluded_spans_set:
            return 'uncertain', [], '模型尝试关联已被规则排除的位置，请人工核对'
        if sp not in allowed_span_ids or cid not in allowed_span_ids[sp]:
            raise ValueError('原文位置与角色不匹配')
        covered_spans.add(sp)

    # 拦截整句译文或代词误绑
    if has_tr and any(
        (l['target'].strip() == r['raw'].strip()
         and l['source'].strip() != r['original'].strip())
        or len(l['target']) > max(10, len(l['source']) * 2)
        or not re.fullmatch(r"[\w ·.'’-]+", l['target'])
        or l['target'] in ('他', '她', '它', '你', '我', '他们', '她们')
        for l in links
    ):
        return 'uncertain', [], '建议片段过长、含标点或疑似代词，请人工指定人名范围'

    # P1-2：必要关联位置始终包含全部有效的自动命中与待判断位置（独立于译文是否成功自动对齐）
    required_spans: set[tuple[int, int]] = set(allowed_span_ids.keys())
    for fl in fixed_links:
        required_spans.add(_resolve_link_span(r['original'], fl['source'], int(fl.get('source_n', 1))))

    if required_spans and not (required_spans <= covered_spans):
        return 'partial', canonical_links(links), ''

    return 'bind', canonical_links(links), ''


def _ask(translator, batch, names, refine=False, *, prompt_id=None,
         stage_label='name_review_smart', include_context=False,
         tracker=None, trunc_flag: list = None):
    pid = prompt_id or ('name_review.refine' if refine else 'name_review.initial')
    with_ctx = bool(refine or include_context)
    data = []
    src_tokens = 0
    for r in batch:
        record = {k: r[k] for k in ('key', 'original', 'raw', 'speaker', 'hits')}
        record['characters'] = {
            str(k): [names.names[str(k)], names.values[str(k)]]
            for k in r['candidates'] if str(k) in names.names
        }
        if r.get('fixed_links'):
            record['fixed_links'] = [
                {k: fl[k] for k in ('id', 'source', 'source_n', 'target', 'target_n')}
                for fl in r['fixed_links']
            ]
        if r.get('unresolved_spans'):
            record['unresolved_spans'] = [
                {
                    'source': u['text'],
                    'source_n': u['source_n'],
                    'start': u['start'],
                    'end': u['end'],
                    'candidates': [int(x) for x in u.get('effective_candidates', ())],
                    'reason_code': u.get('reason_code', ''),
                }
                for u in r['unresolved_spans']
            ]
        if with_ctx:
            record.update(context=r['context'], file=r['file'], reason=r['reason'])
            if r.get('excluded_spans'):
                record['excluded_spans'] = [
                    {'source': e['text'], 'source_n': e['source_n'],
                     'reason_code': e.get('reason_code', ''), 'detail': e.get('rule_detail', '')}
                    for e in r['excluded_spans']
                ]
        data.append(record)
        src_tokens += count_tokens(r.get('original', '')) + count_tokens(r.get('raw', '')) + 24
    items_json = json.dumps(data, ensure_ascii=False)
    prompt = prompt_store.render(pid, items_json=items_json)

    req_ctx = dict(get_request_context())
    req_ctx['stage'] = stage_label
    req_ctx['batch_size'] = len(batch)
    rt = tracker or RUNTIME_TRACKER
    model_key, thinking = _tracker_model_info(translator)
    started_at = time.monotonic()

    try:
        with GLOBAL_REVIEW_SEMAPHORE:
            response = run_with_request_context(
                req_ctx,
                translator.analyze_text,
                prompt, temperature=0, task_type='name_review',
            )
    except OutputTruncatedError as exc:
        if trunc_flag is not None:
            trunc_flag.append(True)
        rt.record(
            model_key, stage_label, thinking,
            sent_items=len(batch),
            missing_items=len(batch),
            src_tokens=src_tokens,
            usage=exc.usage,
            truncated=True,
            latency_ms=int((time.monotonic() - started_at) * 1000),
        )
        return {}

    meta = getattr(translator, 'last_response_meta', None)
    meta = meta if isinstance(meta, dict) else {}
    usage = meta.get('usage') if isinstance(meta.get('usage'), dict) else None
    truncated = str(meta.get('finish_reason') or '').lower() in ('length', 'max_tokens')
    if truncated and trunc_flag is not None:
        trunc_flag.append(True)

    def _record_stats(valid_count: int):
        rt.record(
            model_key, stage_label, thinking,
            sent_items=len(batch),
            missing_items=max(0, len(batch) - valid_count),
            src_tokens=src_tokens,
            usage=usage,
            truncated=truncated,
            latency_ms=int((time.monotonic() - started_at) * 1000),
        )

    try:
        payload = re.sub(r'^\s*`{3}(?:json)?\s*|\s*`{3}\s*$', '', response.strip(), flags=re.I)
        entries = json.loads(payload)
    except (ValueError, AttributeError):
        _record_stats(0)
        return {}
    if not isinstance(entries, list):
        _record_stats(0)
        return {}
    entries = [e for e in entries if isinstance(e, dict) and isinstance(e.get('key'), str)]
    counts = Counter(e['key'] for e in entries)
    by_key = {r['key']: r for r in batch}
    valid = {}
    for e in entries:
        key = e['key']
        if key not in by_key or counts[key] != 1:
            continue
        r = by_key[key]
        status = e.get('status')
        if status not in ('bind', 'uncertain', 'ordinary', 'omit', 'wrong', 'missing'):
            continue
        links = e.get('links') or []
        reason = str(e.get('reason') or '请人工确认')[:240]
        unresolved_ordinary = False
        forced_low_conf = False
        has_tr = _has_translation(r)
        has_auto, has_source_ambiguous = _auto_and_ambiguous_flags(r, names)

        # P2-1：独立 UI 身份冲突在所有 AI 返回路径下统一强制转人工核对
        if 'ui_identity_conflict' in (r.get('reason_codes') or ()):
            status, links = 'uncertain', []
            forced_low_conf = True
            reason = '独立 UI 与仅说话人角色及其他角色存在身份冲突，请人工核对'
        # P1-1：含确定性人名时禁止整句 ordinary；含固定链接、未译或混合句禁止整句 omit
        elif status == 'ordinary' and r.get('fixed_links'):
            if not links:
                # 待解位置确认为普通词，其余已知固定链接仍有效（写入 unresolved_ordinary 语义标记供缓存复核）
                try:
                    build_templates(r, r['fixed_links'], names)
                    status = 'bind'
                    links = canonical_links(r['fixed_links'])
                    unresolved_ordinary = True
                    reason = f'待解位置判定为普通词，保留已确定人名（{reason}）'[:240]
                except ValueError:
                    status, links = 'uncertain', []
                    reason = '句中含已确定人名但无法安全对齐，请人工核对'
            else:
                continue
        elif status == 'ordinary' and has_auto:
            if links:
                continue
            status, links = 'uncertain', []
            reason = '句中含未对齐的确定性人名，不能整句判定为普通词，请人工核对'
        elif status == 'omit' and (
            not has_tr
            or r.get('fixed_links')
            or (has_auto and has_source_ambiguous)
        ):
            if links:
                continue
            status, links = 'uncertain', []
            reason = (
                '未翻译文本不能判定为译文省略，请人工核对'
                if not has_tr
                else '句中含已确定人名，不能整句忽略，请人工核对'
            )
        elif status == 'bind':
            try:
                status, links, override_reason = _merge_and_validate_ai_links(r, links, names)
                if override_reason:
                    reason = override_reason
            except ValueError:
                continue
        elif links:
            continue

        name = e.get('name')
        if not isinstance(name, str) or name not in r['original']:
            name = ''
        entry_out = dict(
            status=status,
            links=links,
            confidence='low' if forced_low_conf else ('high' if e.get('confidence') == 'high' else 'low'),
            reason=reason,
            name=name,
        )
        if unresolved_ordinary:
            entry_out['unresolved_ordinary'] = True
        valid[key] = entry_out
    _record_stats(len(valid))
    return valid


def _plan_next_name_batch(remaining: list, *, stage: str, translator,
                          include_ctx: bool, tracker=None) -> list:
    """从剩余队列头部按当前动态预算规划下一批；单条超限直接抛出 SingleItemOverflowError 不绕过。"""
    if not remaining:
        return []
    cfg = getattr(translator, 'config', None)
    raw_win = getattr(cfg, 'max_context', None)
    raw_out = getattr(cfg, 'max_tokens', None)
    window = raw_win if (type(raw_win) is int and raw_win > 0) else 65536
    max_out = raw_out if (type(raw_out) is int and raw_out > 0) else 8192
    model_key, thinking = _tracker_model_info(translator)

    def _item_tokens(r: dict) -> int:
        base = count_tokens(r.get('original', '')) + count_tokens(r.get('raw', '')) + 40
        if include_ctx:
            base += sum(count_tokens(c) for c in (r.get('context') or [])) + 24
        return base

    try:
        return plan_dynamic_batch(
            remaining,
            window_tokens=int(window),
            max_output_tokens=int(max_out),
            fixed_tokens=600,
            item_tokens_fn=_item_tokens,
            boundary_key_fn=lambda r: r.get('file', ''),
            stage=stage,
            model_key=model_key,
            thinking=thinking,
            tracker=tracker or RUNTIME_TRACKER,
        )
    except SingleItemOverflowError as exc:
        head = remaining[0]
        key = head.get('key', head.get('id', '?'))
        raise SingleItemOverflowError(
            key, exc.needed_tokens, exc.available_tokens,
            detail=f'人名审查候选 {key} 超出模型配置容量，请调大上下文窗口/最大输出长度。',
        ) from exc


def _plan_name_batches(rows: list, *, stage: str, translator, include_ctx: bool,
                       tracker=None) -> list[list]:
    if not rows:
        return []
    batches = []
    rem = list(rows)
    while rem:
        b = _plan_next_name_batch(
            rem, stage=stage, translator=translator,
            include_ctx=include_ctx, tracker=tracker,
        )
        if not b:
            break
        batches.append(b)
        rem = rem[len(b):]
    return batches


def _verify_unchanged_before_commit(db, pending_rows: list[tuple[dict, dict]]) -> tuple[dict, int, set[str]]:
    """提交前在单锁内从底表批量核对原文、原始译文、人工状态、绑定、角色策略与邻近上下文。

    返回 (safe_map, skipped, safe_row_keys)：
    - safe_map: 按 ai_key 写缓存的字典
    - skipped: 被跳过的过期行数
    - safe_row_keys: 实际通过校验的精确行键集合（防止重复 ai_key 导致统计虚增）
    """
    if not pending_rows:
        return {}, 0, set()
    verifier = getattr(db, 'verify_review_rows_unchanged', None)
    if callable(verifier):
        try:
            return verifier(pending_rows, return_row_keys=True)
        except TypeError:
            safe_map, skipped = verifier(pending_rows)
            return safe_map, skipped, {r['key'] for r, _ in pending_rows if r['ai_key'] in safe_map}
    # 兜底兼容测试替身
    safe_map = {}
    safe_row_keys: set[str] = set()
    skipped = 0
    for r, item in pending_rows:
        getter = getattr(db, 'get_dialogue' if r['kind'] == 'dialogue' else 'get_ui_text', None)
        if callable(getter):
            cur = getter(r['id'])
            if (not cur or cur.get('original_text', '') != r.get('original', '')
                    or (cur.get('translated_text') or '') != (r.get('raw') or '')
                    or cur.get('name_reviewed', 0) != 0):
                skipped += 1
                continue
        safe_map[r['ai_key']] = item
        safe_row_keys.add(r['key'])
    return safe_map, skipped, safe_row_keys


def review(db, translator, mode, pending, keys, job, full_scope=False):
    """兼容旧入口 /review/start，与共享 plan 共用同一套 names 送审判定策略。"""
    rows = scan(db, pending, full_scope or mode == 'deep')
    m_id = model_cache_id(translator) if translator else ''
    p_ver = current_prompt_version()
    eff_mode = mode if mode in ('smart', 'deep', 'one') else 'smart'
    # 显式指定 keys 时，与 selected 范围保持一致；仍遵守人工保护和模式策略
    targets = []
    for r in rows:
        if keys is not None and r['key'] not in keys:
            continue
        should_send, _bucket, _ = evaluate_name_review_row(
            r,
            eff_mode,
            policy='rerun' if (keys is not None and eff_mode == 'one') else 'skip_high',
            model_id=m_id,
            prompt_ver=p_ver,
        )
        if should_send:
            targets.append(r)
    return review_targets(
        db, translator, targets, job,
        force=(eff_mode == 'deep'),
        mode=eff_mode,
        single=(eff_mode == 'one'),
    )


def review_targets(db, translator, targets, job, force=False, *,
                   mode: str = '', single: bool = False):
    """分阶段批量人名关联审查（并发默认 2，阶段结束/取消/异常前批量校验写库）。"""
    # P2-2 兜底：即使直接调用 review_targets，也绝不向模型发送强制人工判断的独立 UI 冲突项
    targets = [r for r in (targets or ()) if not _is_ai_forbidden_conflict(r)]
    names = db.name_templates()
    eff_mode = mode or ('one' if single else ('deep' if force else 'smart'))
    m_id = model_cache_id(translator)
    p_ver = current_prompt_version()
    total = len(targets)
    if not total:
        return dict(reviewed=0, decided=0, manual_needed=0, failed=0, requests=0, skipped_stale=0)

    def _stamp_item(item: dict) -> dict:
        out = dict(item)
        out['links'] = canonical_links(out.get('links') or [])
        out['cache_tier'] = _compute_cache_tier(out)
        out['cache_model_id'] = m_id
        out['cache_prompt_version'] = p_ver
        out['cache_algo_version'] = ALGO_VERSION
        out['cache_review_stage'] = eff_mode
        out['reviewed_at'] = datetime.now(timezone.utc).isoformat(timespec='seconds')
        return out

    # P2-1：按 ai_key 精确去重后再送审；相同依据仅询问模型一次，结论分发给全部对应行并逐行提交校验
    groups_by_ai_key: dict[str, list[dict]] = {}
    reps: list[dict] = []
    for r in targets:
        ak = r['ai_key']
        if ak not in groups_by_ai_key:
            groups_by_ai_key[ak] = [r]
            reps.append(r)
        else:
            groups_by_ai_key[ak].append(r)

    pending_commit: list[tuple[dict, dict]] = []
    committed_keys: set[str] = set()
    decided_count = 0
    manual_count = 0
    skipped_stale = 0
    failed = 0
    request_count = 0

    def _flush_commits():
        nonlocal pending_commit, skipped_stale, decided_count, manual_count
        if not pending_commit:
            return
        safe_map, skipped, safe_row_keys = _verify_unchanged_before_commit(db, pending_commit)
        skipped_stale += skipped
        if safe_map:
            db.cache_reviews(safe_map)
        # P2-3：按精确行键 safe_row_keys 统计真正落库的条目，防止重复 ai_key 虚增完成数
        for r, stamped in pending_commit:
            if r['key'] in safe_row_keys:
                committed_keys.add(r['key'])
                if stamped['cache_tier'] == 'high' and stamped['status'] != 'uncertain':
                    decided_count += 1
                else:
                    manual_count += 1
        pending_commit = []

    def _record_final(r: dict, item: dict):
        stamped = _stamp_item(item)
        for member in groups_by_ai_key.get(r['ai_key'], (r,)):
            pending_commit.append((member, stamped))

    def _run_stage_batches(stage_rows: list, *, stage_name: str, prompt_id: str,
                           include_ctx: bool, stage_label_cn: str,
                           base_progress: float, span_progress: float,
                           on_batch_done=None) -> dict:
        nonlocal request_count
        if not stage_rows:
            return {}
        answers: dict = {}
        parent_ctx = get_request_context()
        remaining = list(stage_rows)
        total_rows = len(stage_rows)
        done_rows = 0

        def _exec(batch):
            trunc_flag: list = []
            got = run_with_request_context(
                parent_ctx,
                _ask, translator, batch, names, include_ctx,
                prompt_id=prompt_id, stage_label=stage_name,
                include_context=include_ctx,
                trunc_flag=trunc_flag,
            )
            return got, bool(trunc_flag)

        def _retry_empty(batch, was_truncated: bool):
            nonlocal request_count
            if was_truncated and len(batch) > 1:
                mid = len(batch) // 2
                combined = {}
                for sub in (batch[:mid], batch[mid:]):
                    job.check_cancelled()
                    request_count += 1
                    sub_got, _ = _exec(sub)
                    combined.update(sub_got)
                return combined
            job.check_cancelled()
            request_count += 1
            retry_got, _ = _exec(batch)
            return retry_got

        def _finish_batch(batch, got, was_truncated: bool):
            nonlocal done_rows
            if not got:
                got = _retry_empty(batch, was_truncated)
            answers.update(got)
            if on_batch_done is not None:
                on_batch_done(batch, got)
            done_rows += len(batch)
            frac = done_rows / max(1, total_rows)
            job.emit_progress(
                min(0.99, base_progress + span_progress * frac),
                f'{stage_label_cn} {done_rows}/{total_rows}')

        max_workers = max(1, NAME_REVIEW_CONCURRENCY)
        if max_workers <= 1:
            while remaining:
                job.check_cancelled()
                b = _plan_next_name_batch(
                    remaining, stage=stage_name, translator=translator,
                    include_ctx=include_ctx,
                )
                remaining = remaining[len(b):]
                request_count += 1
                got, was_trunc = _exec(b)
                _finish_batch(b, got, was_trunc)
            return answers

        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            in_flight: dict = {}

            def _fill_slots():
                nonlocal remaining, request_count
                while remaining and len(in_flight) < max_workers:
                    job.check_cancelled()
                    b = _plan_next_name_batch(
                        remaining, stage=stage_name, translator=translator,
                        include_ctx=include_ctx,
                    )
                    remaining = remaining[len(b):]
                    request_count += 1
                    in_flight[pool.submit(_exec, b)] = b

            try:
                _fill_slots()
                while in_flight:
                    done_set, _ = wait(in_flight, return_when=FIRST_COMPLETED)
                    for fut in done_set:
                        b = in_flight.pop(fut)
                        got, was_trunc = fut.result()
                        _finish_batch(b, got, was_trunc)
                        job.check_cancelled()
                    _fill_slots()
            except Exception:
                for fut in in_flight:
                    fut.cancel()
                raise
        return answers

    try:
        if single or (eff_mode == 'one' and len(targets) == 1):
            for idx, r in enumerate(reps, 1):
                job.check_cancelled()
                request_count += 1
                ans = _ask(
                    translator, [r], names, True,
                    prompt_id='name_review.refine',
                    stage_label='name_review_r2',
                    include_context=True,
                ).get(r['key'])
                if not ans:
                    job.check_cancelled()
                    request_count += 1
                    ans = _ask(
                        translator, [r], names, True,
                        prompt_id='name_review.refine',
                        stage_label='name_review_r2',
                        include_context=True,
                    ).get(r['key'])
                if not ans:
                    failed += len(groups_by_ai_key.get(r['ai_key'], (r,)))
                else:
                    _record_final(r, ans)
                    _flush_commits()
                job.emit_progress(idx / max(1, len(reps)), f'单条精审 {idx}/{len(reps)}')
            _flush_commits()
        else:
            is_deep = (eff_mode == 'deep' or force)
            r1_stage = 'name_review_deep' if is_deep else 'name_review_smart'
            r1_prompt = 'name_review.refine' if is_deep else 'name_review.initial'
            r2_queue = []

            def _on_r1_batch(batch, got):
                for r in batch:
                    first = got.get(r['key'])
                    if (first and first['confidence'] == 'high'
                            and first['status'] not in ('uncertain', 'partial')):
                        _record_final(r, first)
                    else:
                        r2_queue.append(r)
                _flush_commits()

            r1_answers = _run_stage_batches(
                reps,
                stage_name=r1_stage,
                prompt_id=r1_prompt,
                include_ctx=is_deep,
                stage_label_cn='人名初审',
                base_progress=0.0,
                span_progress=0.5,
                on_batch_done=_on_r1_batch,
            )

            r3_queue = []
            if r2_queue:
                job.check_cancelled()

                def _on_r2_batch(batch, got):
                    nonlocal failed
                    for r in batch:
                        first = r1_answers.get(r['key'])
                        second = got.get(r['key'])
                        if not second:
                            if first:
                                _record_final(r, first)
                            else:
                                failed += len(groups_by_ai_key.get(r['ai_key'], (r,)))
                            continue
                        if first and has_substantive_conflict(first, second):
                            r3_queue.append((r, first, second))
                        else:
                            _record_final(r, second)
                    _flush_commits()

                _run_stage_batches(
                    r2_queue,
                    stage_name='name_review_r2',
                    prompt_id='name_review.refine',
                    include_ctx=True,
                    stage_label_cn='人名精审',
                    base_progress=0.5,
                    span_progress=0.3,
                    on_batch_done=_on_r2_batch,
                )

            if r3_queue:
                job.check_cancelled()
                r3_meta = {r['key']: (r, first, second) for r, first, second in r3_queue}
                r3_rows = [
                    dict(r, reason='独立核实语义、角色身份与出现位置')
                    for r, _, _ in r3_queue
                ]

                def _on_r3_batch(batch, got):
                    for row in batch:
                        orig_r, first, second = r3_meta[row['key']]
                        third = got.get(row['key'])
                        if third and _vote_key(third) in (_vote_key(first), _vote_key(second)):
                            _record_final(orig_r, third)
                        else:
                            _record_final(orig_r, dict(
                                status='uncertain', confidence='low', links=[],
                                reason='多轮判定不一致，请人工核对', name='',
                            ))
                    _flush_commits()

                _run_stage_batches(
                    r3_rows,
                    stage_name='name_review_r3',
                    prompt_id='name_review.verify',
                    include_ctx=True,
                    stage_label_cn='人名独立核实',
                    base_progress=0.8,
                    span_progress=0.19,
                    on_batch_done=_on_r3_batch,
                )

            job.emit_progress(1.0, f'人名审查完成 {len(committed_keys)}/{total}')
    except (RequestCancelledError, Exception):
        try:
            _flush_commits()
        except Exception:
            pass
        raise

    if failed:
        raise ValueError(f'{failed} 条未获得有效的人名判定，其他结果已保存，可重新审查')
    return dict(
        reviewed=len(committed_keys),
        decided=decided_count,
        manual_needed=manual_count,
        failed=failed,
        requests=request_count,
        skipped_stale=skipped_stale,
    )
