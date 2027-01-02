"""人名审查。模型只提交原译文片段和出现序号，不能提交整句改写。"""
from collections import Counter, defaultdict
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
import hashlib
import json
import re
import threading
import time
import unicodedata

import prompt_store
from llm_client import (
    OutputTruncatedError, RequestCancelledError, get_request_context,
    run_with_request_context,
)
from prompts import get_analysis_system_prompt
from services.name_matching.analyzer import (
    ANALYZER_VERSION,
    check_target_span_boundary,
    get_allowed_suffixes_for_occurrence,
    is_valid_standalone_translation_hint,
    resolve_effective_language_for_analysis,
    validate_target_name_fragment,
)
from services.name_matching.plugins import (
    active_plugin_signature,
    check_spaceless_token_boundary,
    is_plugin_enabled,
)
from services.name_matching.resources import LANGUAGE_PACKS, RESOURCE_VERSION, base_language
from services.name_matching.review_labels import article_variant
from services.name_matching.unicode_text import (
    build_nfc_view,
    char_script,
    check_word_boundaries,
    dominant_script,
    safe_casefold,
    scan_protected_spans,
)
from services.name_template import (
    NameTemplates, PROTECTED, RESERVED, RULESET_V3, TOKEN, _words, validate,
)
from services.name_positions import project, present_suggestions
from services.name_review_positions import (
    PENDING, describe_positions, enrich_positions_for_display, group_review_targets,
    manual_lock, normalize_unknown_spans, overlaps, position_signature, position_span,
    serialize_discovery_spans,
)
from token_budget import (
    RUNTIME_TRACKER, SingleItemOverflowError, count_tokens, estimate_messages_tokens,
    plan_dynamic_batch,
)

# 算法与语义缓存版本；变更时自动使旧缓存失效（历史缓存保留不删）
ALGO_VERSION = '8'
CACHE_SCHEMA_VERSION = 2
NAME_REVIEW_PROMPTS = (
    'name_review.initial', 'name_review.refine', 'name_review.verify',
    'name_review.positions',
)
# 默认并发 2，与内嵌审查及其他审查任务共享全局并发限额
NAME_REVIEW_CONCURRENCY = 2
GLOBAL_REVIEW_SEMAPHORE = threading.Semaphore(NAME_REVIEW_CONCURRENCY)

# 仅靠项目角色策略即可一次性解决的原因码（智能审查默认先跳过，待用户设策略）
ROLE_LEVEL_REASON_CODES = frozenset((
    'duplicate_name',
    'speaker_label_candidate',
    'shared_dynamic_name_ref',
))

REASON_CODE_LABELS = {
    'invalid_binding': '关联失效或角色缺失',
    'manual_approved': '已人工确认',
    'manual_ignored': '已人工忽略',
    'exact_unique': '原文与已知人名精确匹配',
    'shared_dynamic_confirmed': '已确认共用动态角色正文拼写',
    'confirmed_surface_form': '已确认的词形或别名',
    'spaceless_boundary_uncertain': '无空格文字词界待确认',
    'inflected_form_candidate': '受控词形变格候选（需结合语境确认）',
    'duplicate_name': '重名角色未分组（可角色级设置）',
    'shared_dynamic_name_ref': '共用动态显示名引用待确认（可角色级设置）',
    'short_full_name_conflict': '短称与全名冲突（禁止用全名替换短称）',
    'compound_name_boundary': '复合词或地名边界需结合语境确认',
    'duplicate_name_distinct': '已标为不同人的重名角色',
    'name_collision': '角色名或别名碰撞',
    'speaker_label_candidate': '可能是通用称呼，可在角色策略中统一设置',
    'ambiguous_word': '与普通词同形',
    'case_variant': '大小写变体',
    'alias_match': '命中角色别名',
    'short_name': '短人名',
    'policy_review': '角色策略设为逐句确认',
    'target_mismatch': '译名缺失、写法不同或次数不一致',
    'reverse_only': '仅译文命中已知人名',
    'linked_incomplete': '仍有未绑定的提及或人工改写',
    'ui_speaker_label': '界面文字与已排除正文关联的角色同名',
    'ui_identity_conflict': '界面文字对应多个角色，无法确定使用谁的译名',
    'speaker_only_excluded': '已设为正文不关联（已排除）',
    'ordinary_word_excluded': '普通词语法位置（已排除）',
    'unknown_proper_noun': '发现疑似未收录专名',
    'reserved_conflict': '原文含保留标记冲突',
    'cross_layer_unit': '同一翻译单元跨语言层出现',
}


def current_prompt_version() -> str:
    return prompt_store.prompt_signature(*NAME_REVIEW_PROMPTS)


def model_cache_id(translator) -> str:
    cfg = getattr(translator, 'config', None)
    if cfg is None:
        return ''
    parts = [getattr(cfg, a, None) for a in ('config_name', 'provider', 'model', 'thinking')]
    if not any(isinstance(v, str) and v for v in parts):
        return ''
    return '|'.join([
        str(parts[0] or '') if isinstance(parts[0], str) else '',
        str(parts[1] or '') if isinstance(parts[1], str) else '',
        str(parts[2] or '') if isinstance(parts[2], str) else '',
        str(parts[3] or 'default') if isinstance(parts[3], str) else 'default',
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


def _safe_pos_int(value, default: int = 1) -> int:
    if type(value) is int and value >= 1:
        return value
    try:
        iv = int(value)
        return iv if iv >= 1 else default
    except (TypeError, ValueError):
        return default


def _canonical_ordinary_spans(spans: list | None) -> list:
    if not isinstance(spans, list) or not spans:
        return []
    return sorted(
        (
            {'source': str(s.get('source', '')), 'source_n': _safe_pos_int(s.get('source_n'), 1)}
            for s in spans if isinstance(s, dict)
        ),
        key=lambda s: (s['source'], s['source_n']),
    )


def _vote_key(item: dict) -> tuple:
    return (
        item['status'],
        fingerprint(canonical_links(item.get('links') or [])),
        fingerprint(_canonical_ordinary_spans(item.get('ordinary_spans'))),
        fingerprint([
            (p['start'], p['end'], p['decision'], p['id'], p['target'], p['target_n'])
            for p in item.get('ai_position_answers') or []
        ]),
        bool(item.get('occurrence_resolved')),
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
    if item.get('confidence') == 'high' and (
        item.get('status') in ('bind', 'ordinary', 'omit', 'wrong', 'missing')
        or (item.get('status') == 'partial' and bool(item.get('occurrence_resolved')))
    ):
        return 'high'
    return 'low'


def is_cache_reusable(row: dict, *, policy: str = 'skip_high',
                      mode: str = 'smart', model_id: str = '',
                      prompt_ver: str = '',
                      expected_task_type: str = '') -> bool:
    """按语义缓存必需字段、策略、模型标识、提示词/分析器/资源/算法版本与任务类型判断是否可复用。

    严格遵守 Section 6.2.3：旧缓存缺少必要字段时一律视为不可复用（历史记录保留不删）。
    """
    if mode == 'one' or policy == 'rerun':
        return False
    if row.get('confidence') == 'rule':
        return False
    # 必需字段完整性校验（缺任一字段视为旧缓存，不可复用）
    if row.get('cache_schema_version') != CACHE_SCHEMA_VERSION:
        return False
    cached_algo = row.get('cache_algo_version') or ''
    if cached_algo != ALGO_VERSION:
        return False
    cached_analyzer = row.get('cache_analyzer_version') or ''
    if cached_analyzer != ANALYZER_VERSION:
        return False
    cached_resource = row.get('cache_resource_version') or ''
    if cached_resource != RESOURCE_VERSION:
        return False
    cached_prompt = row.get('cache_prompt_version') or ''
    if not cached_prompt or (prompt_ver and cached_prompt != prompt_ver):
        return False
    cached_model = row.get('cache_model_id') or ''
    if not cached_model or (model_id and cached_model != model_id):
        return False
    cached_stage = row.get('cache_review_stage') or ''
    if cached_stage not in ('smart', 'deep', 'one'):
        return False
    if mode == 'deep' and cached_stage == 'smart':
        return False
    cached_task_type = row.get('cache_task_type') or ''
    if not cached_task_type:
        return False
    if expected_task_type and cached_task_type != expected_task_type:
        return False
    if policy == 'skip_all':
        return True
    tier = row.get('cache_tier') or ''
    return tier == 'high'


_FP_ENCODER = json.JSONEncoder(ensure_ascii=False, sort_keys=True)


def fingerprint(value):
    return hashlib.sha256(_FP_ENCODER.encode(value).encode()).hexdigest()


def _resolve_link_span(text: str, value: str, number: int) -> tuple[int, int]:
    """定位 (value, number) 在全文（含保护区）中的精确偏移 (start, end)。"""
    if not isinstance(value, str) or not value.strip() or type(number) is not int or number < 1:
        raise ValueError('请填写实际出现的人名和有效的出现序号')
    matches = list(re.finditer(re.escape(value), text))
    if number > len(matches):
        raise ValueError('找不到该人名或出现序号超出范围')
    return matches[number - 1].span()


def _replace(
    text,
    links,
    field,
    *,
    lang: str = 'und',
    lexicon=None,
    confirmed_uncertain_spans: set[tuple[int, int]] | None = None,
):
    """按原文/译文区间统一替换人名标记，与 analyze() 共用同一套保护区、字素簇和脚本词界校验。

    修复 UI #473（\\nPedro 保护区边界不一致）与全语种词内截断（Anaïs/Иванов/علياء/आराम/张三丰/สมชาย）。
    """
    if RESERVED.search(text):
        raise ValueError('文本与内部标记冲突')
    spans = []
    protected = scan_protected_spans(text)
    gbounds = build_nfc_view(text).orig_grapheme_bounds
    occupied = list(protected)
    for link in links:
        value = link.get(field)
        number = link.get(field + '_n', 1)
        a, b = _resolve_link_span(text, value, number)
        if any(a < y and x < b for x, y in occupied):
            raise ValueError('人名范围与插值、标签或另一处关联重叠')
        if a not in gbounds or b not in gbounds:
            raise ValueError('不能在组合字符或字素簇内部截断')
        if field == 'source':
            matched = text[a:b]
            allowed_sufs = get_allowed_suffixes_for_occurrence(matched, lang)
            if not allowed_sufs and b < len(text):
                nxt_sc = char_script(text[b])
                if nxt_sc in ('Hira', 'Kana'):
                    allowed_sufs = LANGUAGE_PACKS['ja'].allowed_right_suffixes
                elif nxt_sc == 'Hang' and is_plugin_enabled('ko'):
                    allowed_sufs = LANGUAGE_PACKS['ko'].allowed_right_suffixes
            ok, breason, _suf = check_word_boundaries(
                text, a, b,
                protected_spans=protected,
                grapheme_bounds=gbounds,
                lang=lang,
                allow_elision_left=True,
                allow_arabic_proclitic_left=(base_language(lang) == 'ar'),
                allowed_right_suffixes=allowed_sufs,
            )
            if not ok and breason == 'intraword':
                m_dom = dominant_script(matched)
                b_lang = base_language(lang)
                if b_lang in ('zh', 'ja', 'th') or m_dom in ('Hani', 'Thai', 'Khmr', 'Mymr'):
                    tok_lang = b_lang if b_lang in ('zh', 'ja', 'th') else (
                        'th' if m_dom == 'Thai' else ('zh' if m_dom == 'Hani' else b_lang)
                    )
                    verdict, _tdet, _tsuf = check_spaceless_token_boundary(
                        text, a, b, matched, tok_lang,
                        lexicon=lexicon,
                        protected_spans=protected,
                        grapheme_bounds=gbounds,
                    )
                    if verdict == 'reliable':
                        ok = True
                    elif (verdict == 'uncertain'
                          and confirmed_uncertain_spans is not None
                          and (a, b) in confirmed_uncertain_spans):
                        # H2：允许 AI 或人工显式确认 analyze() 已标出的 spaceless_boundary_uncertain 位置
                        # （blocked_longer_name 仍严格禁止；未经过审查确认的词内截断仍严格拒绝）
                        ok = True
            if not ok:
                raise ValueError('不能关联单词的一部分')
        else:
            if not check_target_span_boundary(
                text, a, b, protected_spans=protected, grapheme_bounds=gbounds, allow_single_han=True,
            ):
                raise ValueError('译文人名范围与词界或字素边界冲突')
        occupied.append((a, b))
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
    lexicon = getattr(names, '_known_name_set', None)
    eff_lang = row.get('source_lang') or ''
    if not eff_lang:
        eff_lang, _ = resolve_effective_language_for_analysis(
            row['original'],
            kind=row.get('kind', 'dialogue'),
            language_config=getattr(names, 'language_config', None),
            explicit_lang=None,
            file_path=row.get('file', ''),
            label=row.get('label', ''),
            row_key=row.get('key', ''),
            known_names=lexicon or (),
        )
    confirmed_uncertain_spans: set[tuple[int, int]] | None = None
    unres = row.get('unresolved_spans')
    if unres:
        unc = {
            (int(u['start']), int(u['end']))
            for u in unres
            if isinstance(u, dict) and u.get('reason_code') == 'spaceless_boundary_uncertain'
        }
        if unc:
            confirmed_uncertain_spans = unc
    src = _replace(
        row['original'], links, 'source',
        lang=eff_lang,
        lexicon=lexicon,
        confirmed_uncertain_spans=confirmed_uncertain_spans,
    )
    dst = _replace(row['raw'], links, 'target', lang=eff_lang) if _has_translation(row) else ''
    if dst:
        validate(src, dst)
        names.render(dst)
    return src, dst


def rule_links(original, raw, auto_links, target_spans):
    """Pair analyzed source spans with actual target matches in per-role order."""
    if raw and len(auto_links) != len(target_spans):
        return []

    source_numbers: dict[str, dict[int, int]] = {}
    target_numbers: dict[str, dict[int, int]] = {}

    def number(text, numbers, value, start):
        if value not in numbers:
            numbers[value] = {
                match.start(): n
                for n, match in enumerate(re.finditer(re.escape(value), text), 1)
            }
        return numbers[value].get(start)

    by_role = defaultdict(list)
    for start, end, role_id in reversed(target_spans):
        by_role[int(role_id)].append((start, end))
    links = []
    for link in auto_links:
        if number(original, source_numbers, link['source'], link['start']) != link['source_n']:
            return []
        entry = dict(link)
        if raw:
            matches = by_role[entry['id']]
            if not matches:
                return []
            start, end = matches.pop()
            value = raw[start:end]
            target_n = number(raw, target_numbers, value, start)
            if target_n is None:
                # A match overlapping an earlier literal occurrence cannot be saved by ordinal.
                return []
            entry.update(target=value, target_n=target_n, target_start=start, target_end=end)
        links.append(entry)
    return links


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
    lc = getattr(names, 'language_config', None)
    lc_sig = (
        lc.mode, lc.project_language, lc.ui_language, lc.engine_ui_language,
        sorted(lc.file_overrides.items()), sorted(lc.scene_overrides.items()),
        sorted(lc.row_overrides.items()),
    ) if lc is not None else None
    sf_sig = [
        (sf.get('character_id'), sf.get('lang'), sf.get('surface_form'),
         sf.get('form_type'), sf.get('auto_link'), sf.get('custom_cn_name'))
        for sf in (getattr(names, 'surface_forms', None) or ())
    ]
    return fingerprint([
        names.names,
        names.values,
        {k: sorted(v) for k, v in names.owners.items()},
        {k: sorted(v) for k, v in names.spellings.items()},
        getattr(names, 'policy_modes', {}),
        getattr(names, 'identity_map', {}),
        sorted(getattr(names, 'distinct_display_names', ())),
        getattr(names, 'ruleset', 'v3'),
        lc_sig,
        sf_sig,
        ANALYZER_VERSION,
    ])


def _row_policy_signature(row: dict, names, *, resolved_lang: str | None = None,
                          empty_sig_cache: dict | None = None) -> str:
    """与当前行相关的角色、策略、同名映射与源语言签名（供提交前并发校验使用）。"""
    cands = sorted({str(c) for c in (row.get('candidates') or ())})
    if resolved_lang is not None:
        row_lang = resolved_lang
    else:
        lc = getattr(names, 'language_config', None)
        row_lang = row.get('source_lang', 'und')
        if lc is not None:
            row_lang, _ = lc.resolve(
                row.get('original', ''),
                kind=row.get('kind', 'dialogue'),
                file_path=row.get('file', ''),
                label=row.get('label', ''),
                row_key=row.get('key', ''),
            )
    ruleset = getattr(names, 'ruleset', 'v3')
    if not cands:
        if empty_sig_cache is not None:
            ck = (ruleset, row_lang)
            cached = empty_sig_cache.get(ck)
            if cached is None:
                cached = fingerprint([[], ruleset, row_lang, [], []])
                empty_sig_cache[ck] = cached
            return cached
        return fingerprint([[], ruleset, row_lang, [], []])
    distinct_dns = getattr(names, 'distinct_display_names', ())
    rel = [
        (
            k,
            names.names.get(k),
            names.values.get(k),
            getattr(names, 'policy_modes', {}).get(k, 'auto'),
            getattr(names, 'identity_map', {}).get(k, k),
            names.names.get(k) in distinct_dns,
        )
        for k in cands
    ]
    sf_rel = sorted(
        (k, v) for k, v in getattr(names, 'shared_dynamic_spelling_primary', {}).items()
        if str(v) in cands or any(str(v) == getattr(names, 'identity_map', {}).get(c, c) for c in cands)
    )
    alias_rel = sorted(
        (k[0], k[1], sorted(v)) for k, v in getattr(names, 'confirmed_alias_forms', {}).items()
        if set(v) & set(cands)
    )
    return fingerprint([rel, ruleset, row_lang, sf_rel, alias_rel])


def _suggestions(names, rows):
    """独立人名条目有唯一有效译法时，在同一审查列表中提供补全建议。"""
    history = defaultdict(set)
    for r in rows:
        n, t = r['original'], r['raw']
        if (n in getattr(names, '_v3_unique_exact', names.keys) and t and not r['reviewed'] and not r['dst']
                and not r.get('_decisions')
                and is_valid_standalone_translation_hint(t)):
            history[n].add(t)
    if not history:
        return names, {}
    proposed, spellings = {}, {}
    chars = []
    exact_map = getattr(names, '_v3_unique_exact', names.keys)
    for c in names.characters:
        n = c['display_name']
        if n in history and len(history[n]) == 1 and exact_map.get(n) == str(c['id']):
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
        ruleset=getattr(names, 'ruleset', 'v3'),
        language_config=getattr(names, 'language_config', None),
        surface_forms=getattr(names, 'surface_forms', None),
    ), proposed


def scan(db, include_pending=False, deep=False):
    return list(db.review_index(include_pending, deep).values())


def _auto_and_ambiguous_flags(row: dict, names) -> tuple[bool, bool]:
    """返回 (has_auto_names, has_source_ambiguous)：用于普通词/省略保护与缓存统一校验。"""
    analysis = names.analyze(
        row['original'], include_unknown=False, kind=row.get('kind', 'dialogue'),
        file_path=row.get('file', ''), label=row.get('label', ''), row_key=row.get('key', ''),
    )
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
    # Section 6.2.3：严格校验必需语义缓存字段；缺失或版本不匹配的旧记录绝不覆盖当前行状态（仅留 historical_ai）
    if cached_payload.get('cache_schema_version') != CACHE_SCHEMA_VERSION:
        return False
    if (cached_payload.get('cache_algo_version') or '') != ALGO_VERSION:
        return False
    if (cached_payload.get('cache_analyzer_version') or '') != ANALYZER_VERSION:
        return False
    if (cached_payload.get('cache_resource_version') or '') != RESOURCE_VERSION:
        return False
    cached_prompt = cached_payload.get('cache_prompt_version') or ''
    if not cached_prompt or cached_prompt != current_prompt_version():
        return False
    cached_model = cached_payload.get('cache_model_id')
    if not isinstance(cached_model, str) or not cached_model:
        return False
    if (cached_payload.get('cache_review_stage') or '') not in ('smart', 'deep', 'one'):
        return False
    cached_task_type = cached_payload.get('cache_task_type') or ''
    expected_task_type = item.get('task_type') or ''
    if not cached_task_type or (expected_task_type and cached_task_type != expected_task_type):
        return False

    if cached_payload.get('ai_position_signature'):
        try:
            if position_signature(item) != cached_payload.get('ai_position_signature'):
                return False
            answers = cached_payload.get('ai_position_answers')
            if answers is None:
                return st in ('uncertain', 'wrong', 'missing') and not cached_payload.get('links')
            verified, links, _, complete, _ = _validate_position_answers(
                item, names, answers=answers, from_cache=True,
            )
            return (
                st == verified and bool(cached_payload.get('occurrence_resolved')) == complete
                and canonical_links(cached_payload.get('links') or []) == links
            )
        except ValueError:
            return False
    try:
        positions, _ = describe_positions(item)
    except ValueError:
        return False
    if positions and any(manual_lock(p) for p in positions.values()):
        return False

    has_tr = _has_translation(item)
    fixed_links = item.get('fixed_links') or []
    has_auto, has_source_ambiguous = _auto_and_ambiguous_flags(item, names)

    # P1-1 & P2-2 & P3-2 & R02：含确定性人名或角色级锁定位置时绝不允许整句 ordinary；
    # 未译文本（含纯空白）、含固定链接、含角色级锁定位置或混合句绝不允许整句 omit
    if st == 'ordinary' and (fixed_links or has_auto or item.get('has_locked_role_spans')):
        return False
    if st == 'omit' and (
        not has_tr or fixed_links or item.get('has_locked_role_spans')
        or (has_auto and has_source_ambiguous)
    ):
        return False

    links = cached_payload.get('links') or []
    if st in ('bind', 'partial'):
        # P1-2 & R02：对混合句“待解逐句位置为普通词、保留固定人名或等待角色策略”的合法缓存做显式核验
        if cached_payload.get('unresolved_ordinary'):
            expected_st = 'partial' if item.get('has_locked_role_spans') else 'bind'
            if st != expected_st:
                return False
            if not fixed_links:
                return bool(item.get('has_locked_role_spans')) and not links
            if not links:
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

        if not links and not (st == 'partial' and item.get('has_locked_role_spans') and cached_payload.get('ordinary_spans')):
            return False

        # 与实时 AI 返回走完全相同的区间、排除位置、锁定角色位置、必选位置与固定目标校验
        try:
            v_status, v_links, override_reason, _occ_res = _merge_and_validate_ai_links(
                item, links, names, ordinary_spans=cached_payload.get('ordinary_spans'), legacy=True,
            )
        except ValueError:
            return False
        if override_reason or v_status != st:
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


def _reverse_candidates_outside_protected(raw: str, reverse_targets, names=None, *,
                                          spans: list[dict] | None = None) -> set[str]:
    """在译文保护区之外执行 NFC + Unicode 词界安全的反向人名译名查找。"""
    if not raw or not reverse_targets:
        return set()
    if isinstance(reverse_targets, dict):
        from services.name_matching.target_spellings import TargetSpellingTrie

        reverse_targets = TargetSpellingTrie(reverse_targets)
    candidates = set()
    for start, end, ids in reverse_targets.find(raw):
        candidates.update(ids)
        if spans is not None:
            # 按命中位置保留原始码点，多个角色共用同一译名也只标一次。
            spans.append(dict(start=start, end=end, text=raw[start:end]))
    return candidates


def _summarize_unresolved_reason(reason_codes: list[str]) -> str:
    if not reason_codes:
        return '有歧义词、同名、大小写变体、别名或短名'
    parts = [REASON_CODE_LABELS.get(rc, rc) for rc in dict.fromkeys(reason_codes)]
    return '；'.join(parts)


def _emphatic_duplicate(names, row, span, lang):
    """强调代词仍待确认，仅在确有同名组时复用角色审查。"""
    word = span['text']
    if span['reason_code'] != 'name_collision' or not word.isupper() or len(word) < 2:
        return False
    ids = span['effective_candidates']
    displays = {names.names_nfc[cid] for cid in ids}
    if len(displays) != 1 or not displays <= names.unclustered_duplicate_names:
        return False
    from services.name_matching.rules import subject_pronoun_keys
    code = base_language(lang)
    if code not in LANGUAGE_PACKS or safe_casefold(word, code) not in subject_pronoun_keys(code):
        return False
    if any(cid in names.policy_modes or names.char_by_id[cid].get('is_dynamic')
           or names.char_by_id[cid].get('aliases') or cid in names.identity_map for cid in ids):
        return False
    if any(str(sf.get('character_id')) in ids for sf in names.surface_forms):
        return False
    if any(len(v) >= 2 and v in (row['raw'] or '') for cid in ids for v in names.spellings[cid]):
        return False
    surrounding = row['original'][:span['start']] + ' ' + row['original'][span['end']:]
    return bool(re.search(r'\b[^\W\d_]{2,}\b', surrounding) and surrounding.isupper())


def _corroborated(names, matcher, row, analysis, span):
    """原文单一歧义、译文唯一且独立时只生成可确认建议，不改变翻译用的来源模板。"""
    ids = span['effective_candidates']
    if len(ids) != 1 or analysis['has_reserved']:
        return None
    cid = ids[0]
    if not names.review_identity_is_simple(cid):
        return None
    label = names.names_nfc[cid]
    word = unicodedata.normalize('NFC', span['text'])
    lang = analysis['lang']
    if span['reason_code'] == 'case_variant':
        if not article_variant(label, word, lang):
            return None
    elif not (span['reason_code'] == 'ambiguous_word' and word == label and word.istitle()
              and safe_casefold(word, lang) in names._effective_ambiguous_and_hints(lang, dominant_script(word))[0]):
        return None
    target = names.values[cid]
    if (not target or len(target) < 2 or safe_casefold(target) == safe_casefold(label)
            or target not in names.spellings[cid] or names.reverse_label(cid, lang)):
        return None
    raw = row['raw']
    if raw.count(target) != 1:
        return None
    start = raw.index(target)
    end = start + len(target)
    if ((start and raw[start - 1].isalnum()) or (end < len(raw) and raw[end].isalnum())
            or not check_target_span_boundary(raw, start, end)):
        return None
    original = row['original']
    source = original[:span['start']] + f'@@RTN{cid}@@' + original[span['end']:]
    _, spans = matcher.bind_with_spans(source, raw)
    # 历史译名或其他写法可能覆盖更长的片段，不能让确认操作吞掉称谓。
    if spans != [(start, end, cid)]:
        return None
    link = dict(id=int(cid), source=span['text'], source_n=span['source_n'],
                start=span['start'], end=span['end'], suffix=span.get('suffix', ''))
    return rule_links(original, raw, [link], spans) or None


class ReviewEvidence:
    """逐句审查与策略预览共用译文反查、角色待办及双向确认条件。"""

    def __init__(self, names, matcher=None):
        self.names = names
        self.matcher = matcher or names
        self.known = set(names.names.values())
        self.tries = {}
        self.label_kinds = {}
        self.all_spellings = None

    def _unique_binding(self, raw, link):
        # 反查已过滤的通称仍可能和待绑定译名重叠，此时保留逐句审查。
        if self.all_spellings is None:
            from services.name_matching.target_spellings import TargetSpellingTrie
            targets = defaultdict(set)
            for value, ids in self.matcher.all_targets.items():
                targets[unicodedata.normalize('NFC', value)].update(ids)
            self.all_spellings = TargetSpellingTrie(targets)
        expected = (link['target_start'], link['target_end'], {str(link['id'])})
        return expected in self.all_spellings.find(raw)

    def _reverse_trie(self, lang):
        from services.name_matching.target_spellings import TargetSpellingTrie

        if lang not in self.tries:
            # 在最长匹配前过滤通称，以免长译名遮住仍须核对的独立人名。
            allowed = {cid for cid in self.names.names if self.names.allows_reverse_lookup(cid, lang)}
            targets = defaultdict(set)
            for value, ids in self.names.targets.items():
                if len(value) >= 2 and value not in self.known and not allowed.isdisjoint(ids):
                    targets[unicodedata.normalize('NFC', value)].update(allowed.intersection(ids))
            self.tries[lang] = TargetSpellingTrie(targets)
        return self.tries[lang]

    def resolve(self, row, analysis, *, reverse_spans=None):
        names = self.names
        lang = analysis['lang']
        active = [o for o in analysis['occurrences'] if o['decision'] != 'excluded']
        candidates = {cid for o in active for cid in o['effective_candidates']}
        translated = _has_translation(row)
        if translated:
            candidates.update(_reverse_candidates_outside_protected(
                row['raw'], self._reverse_trie(lang), spans=None if active else reverse_spans,
            ))
        ui_ids = []
        unresolved = analysis['unresolved_spans']
        if (row['kind'] == 'ui' and not row.get('dst') and not row.get('reviewed')
                and not any(o.get('reason_code') == 'ui_identity_conflict' for o in unresolved)):
            ui_ids = list(names.speaker_only_display_names.get(row['original'].strip(), ()))
            candidates.update(ui_ids)
        role = links = None
        emphatic = False
        if (names.ruleset == RULESET_V3 and not row.get('dst') and not row.get('reviewed')
                and not row.get('_decisions') and not ui_ids):
            if not active and len(candidates) == 1:
                cid = next(iter(candidates))
                if (cid, lang) not in self.label_kinds:
                    self.label_kinds[cid, lang] = names.reverse_label(cid, lang)
                if self.label_kinds[cid, lang]:
                    role = int(cid)
            elif len(active) == len(unresolved) == 1:
                span = unresolved[0]
                if candidates == set(span['effective_candidates']):
                    emphatic = _emphatic_duplicate(names, row, span, lang)
                    if translated and not emphatic:
                        links = _corroborated(names, self.matcher, row, analysis, span)
                        if links and not self._unique_binding(row['raw'], links[0]):
                            links = None
        return candidates, ui_ids, role, emphatic, links


def classify(names, rows, cache, deep, contexts=None, suggestions=None, *,
             dismissed_discovery: set[str] | None = None,
             policy_revision: int = 1,
             include_pending: bool = True, progress=None):
    version = _version(names)
    matcher, proposed = suggestions or (names, {})
    evidence = ReviewEvidence(names, matcher)
    dismissed = {w.casefold() for w in (dismissed_discovery or ())}
    empty_pol_sig_cache: dict = {}
    result = []

    for i, r in enumerate(rows):
        if progress and i % 512 == 0:
            progress(i, len(rows))
        if i and (i & 2047) == 0:
            # 周期性让出 GIL 与线程时间片，防止 12 万行冷扫描饿死 FastAPI 事件循环与其他接口
            time.sleep(0.002)
        original, raw = r['original'], r['raw'] or ''
        has_tr = _has_translation(r)
        key = f"{r['kind']}-{r['id']}"
        analysis = names.analyze(
            original, include_unknown=True, kind=r['kind'],
            file_path=r.get('file', ''), label=r.get('label', ''), row_key=key,
        )
        eff_lang = analysis.get('lang', 'und')
        lang_source = analysis.get('lang_source', 'und')
        active_occs = [o for o in analysis['occurrences'] if o['decision'] != 'excluded']
        excluded_spans = analysis['excluded_spans']
        unresolved_spans = list(analysis['unresolved_spans'])
        hits = [o['text'] for o in active_occs]

        reverse_spans = []
        candidates, ui_speaker_ids, reverse_role, emphatic, corroborated = evidence.resolve(
            r, analysis, reverse_spans=reverse_spans,
        )

        unknown_spans = normalize_unknown_spans(
            original, analysis.get('unknown_spans'), dismissed=dismissed,
        )
        # 汇总、AI 和处理历史共用 NFC 拼写，高亮仍保留原文码点及位置。
        discovery_refs = [unicodedata.normalize('NFC', u['text']) for u in unknown_spans]

        if not (deep or candidates or r['dst'] or r['reviewed'] or discovery_refs or r.get('_decisions')):
            continue

        context = (
            contexts[key] if contexts is not None else [
                item['original'] for item in rows[max(i - 1, 0):i + 2]
                if item is not r and item['kind'] == r['kind']
                and item['file'] == r['file'] and item['label'] == r['label']
                and (item.get('tl_language', '') == r.get('tl_language', ''))
            ]
        )
        sig = fingerprint([version, r, context])
        source = analysis['source_template']
        if emphatic:
            unresolved_spans[0] = dict(unresolved_spans[0], reason_code='duplicate_name',
                                       rule_detail='强调写法与未分组的同名角色重合')
        if corroborated:
            unresolved_spans = []
            fixed_links = corroborated
        else:
            _, target_spans = matcher.bind_with_spans(source, raw) if source and has_tr else ('', [])
            fixed_links = rule_links(original, raw if has_tr else '', analysis['auto_links'], target_spans) if source else []
        target = bool(has_tr and fixed_links)

        links: list[dict] = []
        reason_codes: list[str] = []
        status, reason = 'unknown', '规则未识别人名'

        if excluded_spans and not hits and not candidates:
            if all(e['reason_code'] == 'speaker_only' for e in excluded_spans):
                reason_codes.append('speaker_only_excluded')
                reason = '该名称已设置为正文不关联'
            else:
                reason_codes.append('ordinary_word_excluded')
                reason = '仅含普通词语法用法，已按规则排除'

        if discovery_refs:
            reason_codes.append('unknown_proper_noun')
            if status == 'unknown' and not excluded_spans:
                reason = '可能含未收录的专名：' + '、'.join(dict.fromkeys(discovery_refs))

        if ui_speaker_ids:
            status = 'uncertain'
            reason_codes.append('ui_speaker_label')
            reason = '界面文字与已排除正文关联的角色同名，请单独核对'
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
            elif not fixed_links:
                status = 'uncertain'
                reason_codes.append('invalid_binding')
                reason = '原文位置无法自动关联，请手动核对'
            else:
                status = 'rule'
                reason_codes.append('exact_unique')
                reason = '原文与已知人名匹配'
                links = [dict(link) for link in fixed_links]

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

        if corroborated and status == 'rule':
            reason = '原文候选与唯一译名对应，请确认关联'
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

        src_dst_combined = (r['src'] or '') + (r['dst'] or '')
        invalid_binding = bool(
            src_dst_combined and (set(TOKEN.findall(src_dst_combined)) - names.names.keys())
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
        # 片段级拆分：区分角色级锁定片段（留给角色策略组）与逐句待回答片段（仅这部分允许 AI 回答）
        role_unresolved_spans = [
            u for u in unresolved_spans if u.get('reason_code') in ROLE_LEVEL_REASON_CODES
        ]
        occurrence_unresolved_spans = [
            u for u in unresolved_spans if u.get('reason_code') not in ROLE_LEVEL_REASON_CODES
        ]
        # 依赖检测（Section 6.1）：若角色级未决片段的候选集合（或其译名）与逐句未决片段重叠，
        # 说明角色级决定会直接改变逐句片段的候选或译名对齐，须先完成角色级决策，不提前发送不稳定逐句问题。
        role_blocks_occurrence = False
        if role_unresolved_spans and occurrence_unresolved_spans:
            role_cand_ids = {
                int(cid)
                for u in role_unresolved_spans
                for cid in (u.get('effective_candidates') or ())
            }
            occ_cand_ids = {
                int(cid)
                for u in occurrence_unresolved_spans
                for cid in (u.get('effective_candidates') or ())
            }
            if role_cand_ids & occ_cand_ids:
                role_blocks_occurrence = True
            elif has_tr:
                role_vals = {
                    (names.values.get(str(cid)) or '').strip()
                    for cid in role_cand_ids
                    if (names.values.get(str(cid)) or '').strip()
                }
                occ_vals = {
                    (names.values.get(str(cid)) or '').strip()
                    for cid in occ_cand_ids
                    if (names.values.get(str(cid)) or '').strip()
                }
                if role_vals & occ_vals:
                    role_blocks_occurrence = True
        # 计算结构化 action_scope（role / occurrence / discovery / none）
        if status in ('approved', 'ignored', 'rule', 'linked'):
            action_scope = 'none'
        elif status == 'unknown':
            action_scope = 'discovery' if discovery_refs else 'none'
        elif invalid_binding:
            action_scope = 'occurrence'
        elif role_blocks_occurrence or reverse_role:
            action_scope = 'role'
        else:
            non_disc_codes = {rc for rc in reason_codes if rc != 'unknown_proper_noun'}
            if non_disc_codes and non_disc_codes <= ROLE_LEVEL_REASON_CODES:
                action_scope = 'role'
            else:
                action_scope = 'occurrence'

        if role_blocks_occurrence or reverse_role:
            task_type = 'role'
        elif occurrence_unresolved_spans and (fixed_links or role_unresolved_spans or excluded_spans):
            task_type = 'fragment'
        elif occurrence_unresolved_spans:
            task_type = 'occurrence'
        elif role_unresolved_spans:
            task_type = 'role'
        else:
            task_type = 'row'

        item = dict(
            key=key,
            kind=r['kind'],
            id=r['id'],
            file=r['file'],
            line=r['line'],
            label=r.get('label', ''),
            tl_language=r.get('tl_language', ''),
            tl_identifier=r.get('tl_identifier', ''),
            tl_seq=int(r.get('tl_seq', 0) or 0),
            source_lang=eff_lang,
            lang_source=lang_source,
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
            ))) if (r['dst'] or (r['reviewed'] > 0 and not has_tr and r['src'])) else [],
            candidates=sorted(map(int, candidates)),
            hits=hits,
            status=status,
            reason=reason,
            reason_codes=reason_codes,
            action_scope=action_scope,
            task_type=task_type,
            unresolved_spans=unresolved_spans,
            occurrence_unresolved_spans=occurrence_unresolved_spans,
            role_unresolved_spans=role_unresolved_spans,
            role_blocks_occurrence=role_blocks_occurrence,
            pending_fragment_count=0 if role_blocks_occurrence else len(occurrence_unresolved_spans),
            has_locked_role_spans=bool(role_unresolved_spans and occurrence_unresolved_spans),
            excluded_spans=excluded_spans,
            fixed_links=fixed_links,
            discovery_refs=discovery_refs,
            unknown_spans=unknown_spans,
            policy_revision=policy_revision,
            links=links,
            linked=bool(r['dst']),
            confidence='rule',
            weak=(status == 'unknown' and not discovery_refs),
            _src_template=r.get('src') or '',
            _dst_template=r.get('dst') or '',
            _include_pending=include_pending,
            _decision_sig=fingerprint(r['_decisions']) if r.get('_decisions') else '',
        )

        if reverse_role:
            item['reverse_role'] = reverse_role
        # 语义缓存键（Section 6.2）：仅绑定本行有效语言、候选身份/策略/表面形式、上下文、说话人、
        # 目标层、保护区、任务片段与分析器/资源版本，绝不纳入全局 generation 或无关角色变化！
        id_map = getattr(names, 'identity_map', {})
        distinct_dns = getattr(names, 'distinct_display_names', ())
        pol_modes = getattr(names, 'policy_modes', {})
        cand_strs = sorted(candidates)
        cand_eff_set = set(cand_strs) | {id_map.get(k, k) for k in cand_strs}
        rel_roles = [
            (
                k,
                names.names.get(k),
                names.values.get(k),
                pol_modes.get(k, 'auto'),
                id_map.get(k, k),
                names.names.get(k) in distinct_dns,
            )
            for k in cand_strs
        ]
        rel_surface_forms = sorted(
            (
                str(sf.get('character_id', '')),
                str(sf.get('lang') or 'und'),
                str(sf.get('surface_form') or ''),
                str(sf.get('form_type') or ''),
                int(bool(sf.get('auto_link', 0))),
                str(sf.get('custom_cn_name') or ''),
            )
            for sf in (getattr(names, 'surface_forms', None) or ())
            if str(sf.get('character_id', '')) in cand_eff_set
        )
        span_sig = [
            (o['start'], o['end'], o['text'], o['source_n'], o['decision'],
             o.get('reason_code', ''), o['effective_candidates'], o.get('suffix', ''), o.get('script', ''))
            for o in active_occs
        ]
        excl_sig = [
            (e['start'], e['end'], e['text'], e['source_n'], e.get('reason_code', ''))
            for e in excluded_spans
        ]
        item['invalid_binding'] = invalid_binding or (status == 'uncertain' and bool(r['dst']))
        project(item, analysis, r, names)
        task_sig = [
            item['task_type'],
            [(fl['id'], fl['source'], fl['source_n'], fl.get('target', ''), fl.get('target_n', 1)) for fl in fixed_links],
            [(u['start'], u['end'], u['text'], u['source_n'], u.get('reason_code', ''), u.get('effective_candidates', []))
             for u in occurrence_unresolved_spans],
            [(u['start'], u['end'], u['text'], u['source_n'], u.get('reason_code', ''))
             for u in role_unresolved_spans],
        ]
        ai_key = fingerprint([
            CACHE_SCHEMA_VERSION,
            r['kind'], r['file'], r['label'], r['speaker'], original, raw, has_tr,
            context, hits, status, item['bound'], rel_roles, rel_surface_forms,
            span_sig, excl_sig, task_sig, item['action_scope'], r.get('_decisions'),
            getattr(names, 'ruleset', 'v3'),
            eff_lang, r.get('tl_language', ''), analysis.get('protected_spans', []),
            ANALYZER_VERSION, RESOURCE_VERSION, active_plugin_signature(),
        ])
        item['ai_key'] = ai_key
        item['_policy_sig'] = _row_policy_signature(
            item, names, resolved_lang=eff_lang, empty_sig_cache=empty_pol_sig_cache,
        )
        item['smart_candidate'] = needs_ai(item, False)

        # A selection may contain only one of several semantically identical rows.
        local_key = f"{ai_key}:{item['key']}"
        if (local_key in cache or ai_key in cache or sig in cache) and (not r['reviewed'] or status == 'uncertain'):
            raw_cached = cache.get(local_key, cache.get(ai_key))
            from_legacy_sig = False
            if raw_cached is None and sig in cache:
                raw_cached = cache[sig]
                from_legacy_sig = True
            try:
                cached_payload = json.loads(raw_cached)
            except (TypeError, ValueError):
                cached_payload = None
            if cached_payload and not from_legacy_sig and _is_cached_payload_compatible(item, cached_payload, names):
                cached_payload.setdefault('cache_tier', 'legacy')
                item.update(cached_payload)
            elif cached_payload:
                item['historical_ai'] = cached_payload

        # 仅用于显示，不创建原文位置、绑定或模型判定。
        if (reverse_spans and 'reverse_only' in item['reason_codes'] and item['status'] == 'uncertain'
                and not item['linked'] and not r['reviewed']):
            item['reverse_spans'] = reverse_spans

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
        # 深度审查缓存可能把原本无需操作的行改为低置信、待人工判断。
        if item['action_scope'] in ('none', 'discovery') and group(item) == 'check':
            item['action_scope'] = 'occurrence'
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

    try:
        positions, questions = describe_positions(row)
    except ValueError:
        return False, 'manual', False
    if not questions and positions and any(manual_lock(p) for p in positions.values()):
        return False, 'manual', False

    if mode == 'smart':
        # 先判断是否允许智能送审，再评估缓存复用；旧低置信缓存绝不把已排除项拉回队列
        if not row.get('smart_candidate') and not (
            questions and row.get('action_scope') not in ('role', 'discovery')
        ):
            scope = row.get('action_scope')
            if scope == 'discovery':
                return False, 'discovery_only', False
            if scope == 'role':
                return False, 'role_pending', False
            return False, 'rule_resolved', False

    reusable = is_cache_reusable(
        row, policy=policy, mode=mode, model_id=model_id, prompt_ver=prompt_ver,
        expected_task_type=row.get('task_type', ''),
    )
    signature = row.get('ai_position_signature')
    if signature:
        reusable = reusable and signature == position_signature(row)
    uncertain_reusable = False
    has_ai = row.get('confidence') != 'rule'
    if has_ai and row.get('status') == 'uncertain' and not reusable and policy == 'skip_high':
        if (not signature or signature == position_signature(row)) and is_cache_reusable(
            row, policy='skip_all', mode=mode, model_id=model_id, prompt_ver=prompt_ver,
            expected_task_type=row.get('task_type', ''),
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
                        'original': r['original'],
                        'raw': (r.get('raw') or '')[:180],
                        'speaker': r.get('speaker') or '',
                        'file': r.get('file') or '',
                        'line': r.get('line') or 0,
                        'spans': serialize_discovery_spans(
                            r['original'], r.get('unknown_spans'), norm=norm,
                        ),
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


def _is_proper_short_form(spelling: str, full_name: str) -> bool:
    """判断 spelling 是否为 full_name 的真短称/词元子序列（如 Archival ⊂ Archival Prestor、
    Jean-Luc ⊂ Jean-Luc Picard、Mary Ann ⊂ Mary Ann Smith）。"""
    sp = unicodedata.normalize('NFC', (spelling or '').strip()).casefold()
    fn = unicodedata.normalize('NFC', (full_name or '').strip()).casefold()
    if not sp or not fn or sp == fn or len(sp) >= len(fn):
        return False
    if fn.startswith(sp + ' ') or fn.endswith(' ' + sp) or (' ' + sp + ' ') in fn:
        return True
    fn_tokens = [t for t in re.split(r"[\s\-_'’·]+", fn) if t]
    sp_tokens = [t for t in re.split(r"[\s\-_'’·]+", sp) if t]
    if not sp_tokens or len(sp_tokens) >= len(fn_tokens):
        return False
    k = len(sp_tokens)
    return any(fn_tokens[i:i + k] == sp_tokens for i in range(len(fn_tokens) - k + 1))


def build_short_name_diagnostics(
    rows,
    names,
    *,
    search: str = '',
    source_lang: str = '',
) -> dict:
    """G1 只读短称/全名冲突诊断（Section 5.5 & 7.1）。

    严格只读：仅展示拼写、候选身份冲突、动态来源、风险标记与多场景样例，
    绝不生成新标记（@@RTNF），绝不执行短称批量绑定。
    """
    q = (search or '').strip().casefold()
    lang_filter = (source_lang or '').strip().lower()
    char_by_id = getattr(names, 'char_by_id', {}) if names is not None else {}

    groups: dict[tuple, dict] = {}

    for r in (rows or ()):
        if r.get('status') in ('approved', 'ignored'):
            continue
        r_lang = (r.get('source_lang') or 'und').lower()
        if lang_filter and r_lang != lang_filter:
            continue
        unres = r.get('unresolved_spans') or ()
        if not unres:
            continue
        for u in unres:
            rc = u.get('reason_code') or ''
            spelling = (u.get('text') or '').strip()
            if not spelling:
                continue
            eff_ids = sorted({int(x) for x in (u.get('effective_candidates') or ())})
            if not eff_ids:
                continue

            # 判定是否属于短称诊断范围：
            # 1) 显式 short_full_name_conflict
            # 2) alias_match / short_name / name_collision 且该拼写为某候选全名的真短称
            short_of_ids = [
                cid for cid in eff_ids
                if _is_proper_short_form(spelling, (char_by_id.get(str(cid), {}).get('display_name') or ''))
            ]
            exact_full_ids = [
                cid for cid in eff_ids
                if unicodedata.normalize('NFC', (char_by_id.get(str(cid), {}).get('display_name') or '').strip()).casefold()
                == unicodedata.normalize('NFC', spelling).casefold()
            ]
            if rc == 'short_full_name_conflict':
                if exact_full_ids and short_of_ids:
                    conflict_kind = 'cross_character_short_conflict'
                else:
                    conflict_kind = 'short_full_name_conflict'
            elif rc in ('alias_match', 'short_name', 'name_collision') and short_of_ids:
                if exact_full_ids or (rc == 'name_collision' and len(eff_ids) > 1):
                    conflict_kind = 'cross_character_short_conflict'
                else:
                    conflict_kind = 'short_alias_conflict'
            else:
                continue

            dyn_vars = tuple(sorted({
                (char_by_id.get(str(cid), {}).get('dynamic_source_var') or '').strip()
                for cid in eff_ids
                if (char_by_id.get(str(cid), {}).get('dynamic_source_var') or '').strip()
            }))
            norm_spelling = unicodedata.normalize('NFC', spelling).casefold()
            g_tuple = (conflict_kind, r_lang, norm_spelling, tuple(eff_ids), dyn_vars)
            entry = groups.get(g_tuple)
            if entry is None:
                cands_info = []
                for cid in eff_ids:
                    ch = char_by_id.get(str(cid), {})
                    cands_info.append({
                        'id': cid,
                        'variable': ch.get('variable') or '',
                        'display_name': (ch.get('display_name') or '').strip(),
                        'cn_name': ch.get('cn_name') or '',
                        'is_dynamic': bool(ch.get('is_dynamic')),
                        'dynamic_source_var': (ch.get('dynamic_source_var') or '').strip(),
                        'is_short_of_display_name': cid in short_of_ids,
                    })
                risk_flags = []
                if short_of_ids:
                    risk_flags.append('would_expand_short_to_full')
                if len(eff_ids) > 1:
                    risk_flags.append('multi_character_identity_conflict')
                if dyn_vars:
                    risk_flags.append('dynamic_shared_var')
                if any(
                    bool(char_by_id.get(str(cid), {}).get('has_player_input'))
                    or str(char_by_id.get(str(cid), {}).get('player_input_state') or '').lower() == 'true'
                    for cid in eff_ids
                ):
                    risk_flags.append('player_input_dynamic')
                entry = {
                    'group_key': fingerprint(list(g_tuple))[:16],
                    'conflict_kind': conflict_kind,
                    'source_lang': r_lang,
                    'spellings': Counter(),
                    'candidates': cands_info,
                    'dynamic_source_vars': list(dyn_vars),
                    'risk_flags': risk_flags,
                    'occurrence_count': 0,
                    'row_keys_set': set(),
                    'row_keys': [],
                    'scenes': set(),
                    'files': set(),
                    'speakers': Counter(),
                    'samples': [],
                    '_sample_scenes': set(),
                }
                groups[g_tuple] = entry

            entry['spellings'][spelling] += 1
            entry['occurrence_count'] += 1
            rk = r['key']
            if rk not in entry['row_keys_set']:
                entry['row_keys_set'].add(rk)
                entry['row_keys'].append(rk)
                scene_key = (r.get('file') or '', r.get('label') or '')
                entry['scenes'].add(scene_key)
                if r.get('file'):
                    entry['files'].add(r['file'])
                if r.get('speaker'):
                    entry['speakers'][r['speaker']] += 1
                if len(entry['samples']) < 3 and (
                    scene_key not in entry['_sample_scenes'] or not entry['samples']
                ):
                    entry['_sample_scenes'].add(scene_key)
                    entry['samples'].append({
                        'key': rk,
                        'kind': r.get('kind', 'dialogue'),
                        'file': r.get('file') or '',
                        'line': int(r.get('line') or 0),
                        'speaker': r.get('speaker') or '',
                        'original': (r.get('original') or '')[:180],
                        'raw': (r.get('raw') or '')[:180],
                        'source_n': _safe_pos_int(u.get('source_n'), 1),
                    })

    items = []
    filtered_row_keys: set[str] = set()
    filtered_occurrences = 0
    by_conflict_kind: Counter = Counter()
    for entry in groups.values():
        variants = [w for w, _ in entry['spellings'].most_common()]
        canonical_spelling = variants[0]
        if q:
            hit_spelling = any(q in v.casefold() for v in variants)
            hit_cand = any(
                q in (c['display_name'] or '').casefold() or q in (c['variable'] or '').casefold()
                for c in entry['candidates']
            )
            if not (hit_spelling or hit_cand):
                continue
        filtered_row_keys.update(entry['row_keys_set'])
        filtered_occurrences += entry['occurrence_count']
        by_conflict_kind[entry['conflict_kind']] += entry['occurrence_count']
        items.append({
            'group_key': entry['group_key'],
            'spelling': canonical_spelling,
            'variants': variants,
            'source_lang': entry['source_lang'],
            'conflict_kind': entry['conflict_kind'],
            'candidates': entry['candidates'],
            'dynamic_source_vars': entry['dynamic_source_vars'],
            'risk_flags': entry['risk_flags'],
            'row_count': len(entry['row_keys']),
            'occurrence_count': entry['occurrence_count'],
            'distinct_scenes': len(entry['scenes']),
            'distinct_files': len(entry['files']),
            'speakers': dict(entry['speakers'].most_common(8)),
            'allowed_actions': ['inspect_rows', 'manual_per_row'],
            'mode': 'diagnostic_only',
            'samples': entry['samples'],
            'row_keys': entry['row_keys'],
        })

    items.sort(key=lambda x: (-x['row_count'], -x['occurrence_count'], x['spelling']))
    return {
        'mode': 'diagnostic_only',
        'group_count': len(items),
        'row_count': len(filtered_row_keys),
        'occurrence_count': filtered_occurrences,
        'by_conflict_kind': dict(by_conflict_kind),
        'items': items,
    }


def compute_mutually_exclusive_buckets(rows) -> dict[str, int]:
    """按固定互斥优先级统计行分布（所有桶之和严格等于当前过滤范围行数）。

    顺序：人工已定 → 阻断冲突 → 存在逐句歧义 → 仅角色级 → 仅发现 → 规则完成 → 无命中。
    """
    buckets = {
        'manual': 0,
        'conflict': 0,
        'occurrence': 0,
        'role_only': 0,
        'discovery_only': 0,
        'rule_done': 0,
        'no_hit': 0,
    }
    for r in rows:
        st = r.get('status')
        g = group(r)
        if st in ('approved', 'ignored'):
            buckets['manual'] += 1
        elif g == 'conflict':
            buckets['conflict'] += 1
        elif g == 'check' and r.get('action_scope') == 'occurrence':
            buckets['occurrence'] += 1
        elif g == 'check' and r.get('action_scope') == 'role':
            buckets['role_only'] += 1
        elif r.get('action_scope') == 'discovery' or (st == 'unknown' and bool(r.get('discovery_refs'))):
            buckets['discovery_only'] += 1
        elif (st in ('rule', 'linked') or g in ('ready', 'ignore')
              or bool(r.get('excluded_spans'))):
            buckets['rule_done'] += 1
        else:
            buckets['no_hit'] += 1
    return buckets


def _strip_private(row: dict, *, names=None) -> dict:
    visible = {k: v for k, v in row.items() if not k.startswith('_')}
    if row.get('positions') is not None:
        visible['positions'] = [
            dict(p, candidates=list(p.get('candidates') or ()))
            for p in row['positions']
        ]
        if visible['positions'] and row.get('confidence') != 'rule':
            present_suggestions(visible)
        visible['positions'] = enrich_positions_for_display(
            row, visible['positions'], names=names,
        )
    if row.get('unknown_spans') is not None:
        visible['unknown_spans'] = serialize_discovery_spans(
            row.get('original') or '', row.get('unknown_spans'),
        )
    return visible


def page(db, request, *, batch=False, review_scope=False, processed_names=None):
    """只把当前页传给界面。跨页批量确认在服务端按相同条件重取并校验。"""
    index = db.review_index(request.pending, request.deep, getattr(request, 'rescan', False))
    q = request.search.strip().casefold()
    reason_filter = (getattr(request, 'reason_code', '') or '').strip()
    candidate_id = getattr(request, 'candidate_id', None)
    scope_filter = (getattr(request, 'action_scope', '') or '').strip()
    lang_filter = (getattr(request, 'source_lang', '') or '').strip().lower()
    layer_filter = (getattr(request, 'tl_language', '') or '').strip()
    roles = set()
    if q:
        for c in db.get_characters():
            if any(q in (c.get(k) or '').casefold() for k in ('display_name', 'variable', 'cn_name')):
                roles.add(c['id'])
    keys = getattr(request, 'result_keys', None)
    cache_key = (q, request.kind, request.confidence, request.status, reason_filter, candidate_id,
                 scope_filter, lang_filter, layer_filter, frozenset(roles))
    cache = getattr(db, '_review_page_cache', None)
    if keys is None and cache and cache[0] is index and cache[1] == cache_key:
        groups, ai_count, smart_count, reason_counts, policy_revision, buckets, summaries, candidate_counts = cache[2]
    else:
        groups = {'ready': [], 'check': [], 'conflict': [], 'ignore': [], 'more': [], 'done': []}
        summaries = {}
        if keys is not None:
            keys = set(keys)
        ai_count = smart_count = 0
        reason_counts = Counter()
        candidate_counts = Counter()
        policy_revision = 1
        for r in index.values():
            policy_revision = r.get('policy_revision', policy_revision)
            if keys is not None and r['key'] not in keys:
                continue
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
            if lang_filter and (r.get('source_lang') or 'und').lower() != lang_filter:
                continue
            if layer_filter and (r.get('tl_language') or '') != layer_filter:
                continue
            if q and roles.isdisjoint(r['candidates']) and roles.isdisjoint(r['bound']) and not any(
                    q in (r.get(k) or '').casefold() for k in ('original', 'before', 'file', 'raw', 'reason', 'speaker')):
                continue
            category = group(r)
            if category == 'check' and r.get('action_scope') == 'occurrence':
                candidate_counts.update(r['candidates'])
            if candidate_id is not None and candidate_id not in r['candidates']:
                continue
            groups[category].append(r)
            if needs_ai(r, request.deep):
                ai_count += 1
            if needs_ai(r, False):
                smart_count += 1
            for rc in r.get('reason_codes') or ():
                reason_counts[rc] += 1
        filtered_rows = [r for grp in groups.values() for r in grp]
        buckets = compute_mutually_exclusive_buckets(filtered_rows)
        # 统计保留整份筛选范围，逐句列表、全选和筛选送审共用同一子集。
        # 显式查看角色策略影响行时仍可单独分页。
        if scope_filter != 'role':
            groups['check'] = [r for r in groups['check'] if r.get('action_scope') == 'occurrence']
        if keys is None and hasattr(db, '_review_index'):
            db._review_page_cache = (index, cache_key, (groups, ai_count, smart_count,
                                                        reason_counts, policy_revision, buckets, summaries, candidate_counts))
    occurrence_check = buckets['occurrence']
    role_check = buckets['role_only']
    counts = {k: len(v) for k, v in groups.items()}
    # 名称与逐句处理共用分页，但名称不参与文本批量操作、AI 范围或关联摘要。
    if candidate_id is not None:
        processed_names = None
    if processed_names and not (batch or review_scope):
        counts['done'] += len(processed_names)
    tab = request.tab or next((k for k in groups if counts[k]), 'ready')
    matches = groups[tab]
    if review_scope:
        return matches
    if batch:
        if tab != 'ready':
            raise ValueError('仅可批量确认可关联项')
        return matches
    records = processed_names if tab == 'done' and processed_names else []
    total = counts[tab]
    offset = min((request.page - 1) * request.size, max(0, (total - 1) // request.size * request.size))
    visible = [dict(key='discovery:' + action['norm_word'], discovery=action,
                    original=action['word'], status='discovery', kind='discovery')
               for action in records[offset:offset + request.size]]
    start = max(0, offset - len(records))
    names = db.name_templates() if hasattr(db, 'name_templates') else None
    visible.extend(
        _strip_private(r, names=names)
        for r in matches[start:start + request.size - len(visible)]
    )
    chosen = []
    if getattr(request, 'selection', False):
        chosen = [{k: r[k] for k in ('key', 'fingerprint', 'links', 'proposed', 'linked', 'status')} for r in matches]
    digest, proposed = '', {}
    if tab == 'ready':
        summary = summaries.get('ready')
        if summary is None:
            # 摘要只依赖筛选后的有序行，与页码和选择状态无关。
            digest = batch_digest(matches, proposed=proposed)
            summaries['ready'] = summary = (digest, proposed)
        digest, proposed = summary
    return dict(
        chosen=chosen,
        ai_count=ai_count,
        smart_count=smart_count,
        rows=visible,
        selectable_total=len(matches),
        counts=counts,
        buckets=dict(buckets),
        occurrence_check=occurrence_check,
        role_check=role_check,
        reason_counts=dict(reason_counts),
        candidate_counts=dict(candidate_counts),
        policy_revision=policy_revision,
        tab=tab,
        page=offset // request.size + 1,
        total=total,
        digest=digest,
        proposed=proposed.copy(),
    )


def batch_digest(rows, *, proposed=None):
    h = hashlib.sha256()
    for r in rows:
        h.update(r['fingerprint'].encode())
        h.update((r.get('batch_key') or fingerprint([r['links'], r['proposed']])).encode())
        if proposed is not None and r['proposed']:
            proposed.update(r['proposed'])
    return h.hexdigest()


# 兼容导出：正文已迁入 prompt_store（name_review.initial / refine / verify）
PROMPT = prompt_store.REGISTRY['name_review.initial'].default_text


def _tracker_model_info(translator) -> tuple[str, str]:
    cfg = getattr(translator, 'config', None)
    raw_thinking = getattr(cfg, 'thinking', 'default')
    thinking = raw_thinking if isinstance(raw_thinking, str) else 'default'
    mid = model_cache_id(translator)
    return mid or f'anon:{id(translator)}', thinking


class _PositionReviewConflict(ValueError):
    pass


def _validate_position_answers(
    row, names, *, answers=None, model_links=(), ordinary_spans=None, from_cache=False,
):
    """Validate new and legacy responses against the same set of open positions."""
    positions, questions = describe_positions(row)
    original, raw = row['original'], row.get('raw', '')
    has_tr = _has_translation(row)

    def source_key(p):
        return p.get('source', ''), p.get('source_n', 1)

    def link(p):
        return dict(id=p['id'], source=p['source'], source_n=p['source_n'],
                    target=p.get('target', '') if has_tr else '',
                    target_n=p.get('target_n', 1) if has_tr else 1)

    def span_for(p):
        return _resolve_link_span(original, *source_key(p))

    locked = {position_span(p): p for p in positions.values() if p['decision'] not in PENDING}
    fixed = {}
    for p in row.get('fixed_links') or ():
        sp = span_for(p)
        if not any(overlaps(sp, other) and manual_lock(q) for other, q in locked.items()):
            fixed[sp] = link(p)
    reserved_targets = []
    for sp, p in locked.items():
        if span_for(p) != sp:
            raise ValueError('已确定位置与原文不一致')
        if p['decision'] == 'bind' and (not p['excluded'] or manual_lock(p)):
            fixed[sp] = link(p)
        elif has_tr and p['target']:
            reserved_targets.append(_resolve_link_span(raw, p['target'], p['target_n']))

    by_span = {position_span(p): p for p in questions.values()}
    if answers is not None:
        if not isinstance(answers, list) or model_links or ordinary_spans:
            raise ValueError('逐位置结果格式无效')
    else:
        if not isinstance(model_links, (list, tuple)) or (
            ordinary_spans is not None and not isinstance(ordinary_spans, list)
        ):
            raise ValueError('返回的人名关联格式无效')
        answers = []
        seen = set()
        for entries, decision in ((model_links, 'bind'), (ordinary_spans or (), 'ordinary')):
            for entry in entries:
                if not isinstance(entry, dict):
                    raise ValueError('返回的人名关联格式无效')
                sp = span_for(entry)
                if sp in seen:
                    raise ValueError('同一原文位置存在重复决定')
                seen.add(sp)
                if decision == 'bind' and type(entry.get('id')) is not int:
                    raise ValueError('无效角色ID')
                if decision == 'bind' and sp in fixed and has_tr:
                    _resolve_link_span(raw, entry.get('target', ''), entry.get('target_n', 1))
                if decision == 'bind' and sp in fixed and link(entry) == fixed[sp]:
                    continue
                if sp not in by_span:
                    raise _PositionReviewConflict('模型尝试修改未送审的位置')
                answers.append(dict(entry, occurrence_id=by_span[sp]['occurrence_id'],
                                    decision=decision))

    normalized = []
    suggested_links = []
    answered = set()
    for a in answers:
        if not isinstance(a, dict):
            raise ValueError('无效的人名位置答案')
        if from_cache:
            p = by_span.get(span_for(a))
        else:
            oid = a.get('occurrence_id')
            p = questions.get(oid) if isinstance(oid, str) else None
        if p is None:
            raise _PositionReviewConflict('人名位置未送审或已锁定')
        if p['occurrence_id'] in answered or span_for(p) != position_span(p):
            raise ValueError('人名位置不一致或重复')
        if (any(k in a and a[k] != p[k] for k in ('source', 'source_n', 'start', 'end'))
                or any(overlaps(position_span(p), position_span(q)) for q in questions.values()
                       if q['occurrence_id'] in answered)):
            raise ValueError('人名位置不一致或重叠')
        decision = a.get('decision')
        cid = a.get('id', 0)
        target = a.get('target', '')
        target_n = a.get('target_n', 1)
        if decision not in ('bind', 'ordinary', 'omitted', 'pronoun'):
            raise ValueError('无效的人名位置决定')
        if decision != 'ordinary' and (
            type(cid) is not int or cid not in p['candidates'] or str(cid) not in names.names
        ):
            raise ValueError('角色不在该位置的候选集合中')
        if (not isinstance(target, str) or type(target_n) is not int or target_n < 1
                or (target and (not has_tr or decision in ('ordinary', 'omitted')))
                or (not has_tr and decision in ('omitted', 'pronoun'))):
            raise ValueError('译文片段与位置决定不一致')
        if decision == 'ordinary':
            cid = 0
        if decision == 'bind' and has_tr:
            _resolve_link_span(raw, target, target_n)
            ok, error = validate_target_name_fragment(p['source'], target, raw)
            if not ok:
                raise _PositionReviewConflict(error)
        if decision == 'pronoun' and target:
            a_dst, b_dst = _resolve_link_span(raw, target, target_n)
            if not check_target_span_boundary(raw, a_dst, b_dst, allow_single_han=True):
                raise ValueError('代词片段超出译文词界或位于保护区内')
            reserved_targets.append((a_dst, b_dst))
        answer = {k: p[k] for k in ('occurrence_id', 'source', 'source_n', 'start', 'end')}
        answer.update(decision=decision, id=cid, target=target, target_n=target_n if target else 1,
                      reason=str(a.get('reason') or '')[:240])
        normalized.append(answer)
        if decision == 'bind':
            suggested_links.append(link(answer))
        answered.add(p['occurrence_id'])

    links = list(fixed.values()) + suggested_links
    if links:
        build_templates(row, links, names)
        if has_tr and any(
            overlaps(_resolve_link_span(raw, l['target'], l['target_n']), span)
            for l in links for span in reserved_targets
        ):
            raise _PositionReviewConflict('模型试图将保留的译文片段用作人名')
    normalized.sort(key=position_span)
    complete = answered == questions.keys()
    decisions = {p['decision'] for p in normalized}
    if not complete or row.get('has_locked_role_spans'):
        status = 'partial'
    elif links:
        status = 'bind'
    elif any(manual_lock(p) for p in locked.values()):
        status = 'partial'
    elif decisions == {'ordinary'}:
        status = 'ordinary'
    elif decisions and decisions <= {'omitted', 'pronoun'}:
        status = 'omit'
    else:
        status = 'partial'
    return status, canonical_links(links), '', complete, normalized


def _merge_and_validate_ai_links(
    r: dict,
    model_links: list,
    names,
    *,
    ordinary_spans: list | None = None,
    legacy: bool = False,
) -> tuple[str, list, str, bool]:
    """按位置（区间、全文序号、允许角色、角色级锁定与固定目标译文）合并固定链接并校验模型建议。

    返回 (status, canonical_links_or_empty, override_reason_or_empty, occurrence_resolved)。
    - 混合行中仅 occurrence_unresolved_spans 允许由 AI 回答，fixed_links / excluded_spans /
      locked_role_spans 均锁定不可篡改。
    - 若全部逐句未决位置已合法解决（含部分标记 ordinary_spans），但仍存在角色级锁定位置，
      返回 status='partial' 且 occurrence_resolved=True，保留固定链接与已答片段，等待角色策略生效。
    """
    positions, questions = describe_positions(r) if not legacy else (None, {})
    if questions or (positions and any(manual_lock(p) for p in positions.values())):
        try:
            return _validate_position_answers(
                r, names, model_links=model_links, ordinary_spans=ordinary_spans,
            )[:4]
        except _PositionReviewConflict as exc:
            return 'uncertain', [], str(exc), False
    fixed_links = r.get('fixed_links') or []
    has_tr = _has_translation(r)
    analysis = names.analyze(
        r['original'], include_unknown=False, kind=r.get('kind', 'dialogue'),
        file_path=r.get('file', ''), label=r.get('label', ''), row_key=r.get('key', ''),
    )

    # P2-1：独立 UI 身份冲突必须由人工核对，禁止任何自动/AI 绑定
    if ('ui_identity_conflict' in (r.get('reason_codes') or ())
            or any(o.get('reason_code') == 'ui_identity_conflict' for o in analysis['occurrences'])):
        return 'uncertain', [], '界面文字对应多个角色，无法确定使用谁的译名，请人工核对', False

    # P1-1 / P1-2 / R02：按原文区间建立允许关联位置、被规则排除位置与混合行角色级锁定位置
    allowed_span_ids: dict[tuple[int, int], set[int]] = {}
    excluded_spans_set: set[tuple[int, int]] = set()
    occ_unresolved_set: set[tuple[int, int]] = {
        (int(u['start']), int(u['end'])) for u in (r.get('occurrence_unresolved_spans') or ())
    }
    role_unresolved_set: set[tuple[int, int]] = {
        (int(u['start']), int(u['end'])) for u in (r.get('role_unresolved_spans') or ())
    }
    # 混合行中存在逐句未决片段时，角色级未决片段严格锁定，禁止 AI 回答或篡改
    locked_role_spans_set: set[tuple[int, int]] = role_unresolved_set if occ_unresolved_set else set()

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
                return 'uncertain', [], '界面文字与其他角色的别名相同，请人工核对', False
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
        # P1-1：严禁 AI 关联已被规则排除的普通词或正文不关联位置
        if sp in excluded_spans_set:
            return 'uncertain', [], '模型尝试关联已被规则排除的普通词或正文不关联位置，请人工核对', False
        # R02：严禁 AI 在混合行中修改角色级锁定位置
        if sp in locked_role_spans_set:
            return 'uncertain', [], '模型尝试修改角色级锁定位置，请先在角色策略中处理或人工核对', False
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

    # 校验并解析可选的片段级普通词声明 ordinary_spans（仅允许指向逐句未决位置，禁止指向固定/锁定/已绑定位置）
    declared_ordinary_spans: set[tuple[int, int]] = set()
    if ordinary_spans is not None:
        if not isinstance(ordinary_spans, list):
            raise ValueError('ordinary_spans 必须为数组')
        for os_item in ordinary_spans:
            if not isinstance(os_item, dict):
                raise ValueError('ordinary_spans 元素无效')
            sp_ord = _resolve_link_span(r['original'], os_item.get('source', ''), os_item.get('source_n', 1))
            if sp_ord in seen_model_spans:
                raise ValueError('同一位置不能既关联又声明为普通词')
            if sp_ord in locked_role_spans_set:
                return 'uncertain', [], '模型尝试将角色级锁定位置判为普通词，请人工核对', False
            allowed_ord_spans = occ_unresolved_set or set(allowed_span_ids.keys())
            if sp_ord not in allowed_ord_spans:
                raise ValueError('ordinary_spans 只能指向逐句待解或允许候选位置')
            declared_ordinary_spans.add(sp_ord)

    # 先校验模型原始链接本身的合法性（编造不存在的译文片段、越界序号或重叠直接抛 ValueError 拒收重试）
    if cleaned_model:
        build_templates(r, cleaned_model, names)
    elif not declared_ordinary_spans:
        build_templates(r, cleaned_model, names)

    fixed_span_set: set[tuple[int, int]] = set()
    if fixed_links:
        fixed_entries = []
        fixed_span_map: dict[tuple[int, int], dict] = {}
        for fl in fixed_links:
            fspan = _resolve_link_span(r['original'], fl['source'], int(fl.get('source_n', 1)))
            if fspan in declared_ordinary_spans:
                return 'uncertain', [], '模型尝试将已确定人名位置判为普通词，请人工核对', False
            norm_fl = dict(
                id=int(fl['id']),
                source=fl['source'],
                source_n=int(fl.get('source_n', 1)),
                target=fl.get('target', '') if has_tr else '',
                target_n=int(fl.get('target_n', 1)) if has_tr else 1,
            )
            fixed_entries.append((fspan, norm_fl))
            fixed_span_map[fspan] = norm_fl
            fixed_span_set.add(fspan)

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
                    return 'uncertain', [], '模型结果与已确定的人名位置或译文冲突，请人工核对', False
            # 固定链接始终由服务端持有，不允许模型篡改
            merged.append(norm_fl)
        links = merged
    else:
        links = cleaned_model

    # 校验构建模板、保护区与重叠
    if links:
        build_templates(r, links, names)
    elif not declared_ordinary_spans:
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
            return 'uncertain', [], '模型尝试关联已被规则排除的位置，请人工核对', False
        if sp in locked_role_spans_set:
            return 'uncertain', [], '模型尝试关联角色级锁定位置，请人工核对', False
        if sp not in allowed_span_ids or cid not in allowed_span_ids[sp]:
            raise ValueError('原文位置与角色不匹配')
        covered_spans.add(sp)

    # 拦截整句译文、代词误绑与非法标点（支持全 Unicode 组合记号 Mn/Mc）
    if has_tr:
        for l in links:
            ok_frag, frag_err = validate_target_name_fragment(l['source'], l['target'], r['raw'])
            if not ok_frag:
                return 'uncertain', [], frag_err, False

    # P1-2 & R02：逐句必要位置 = 全部允许非锁定位置（减去已合法声明的 ordinary_spans）∪ fixed_links
    required_occ_spans: set[tuple[int, int]] = (
        (set(allowed_span_ids.keys()) - locked_role_spans_set - declared_ordinary_spans)
        | fixed_span_set
    )
    occ_complete = (not required_occ_spans) or (required_occ_spans <= covered_spans)
    if not occ_complete:
        return 'partial', canonical_links(links), '', False
    if locked_role_spans_set:
        # 逐句未决片段全部解决，但仍有角色级锁定位置待角色策略生效
        return 'partial', canonical_links(links), '', True
    if not links and declared_ordinary_spans:
        return 'ordinary', [], '', True

    return 'bind', canonical_links(links), '', True


def _name_review_prompt(batch, names, pid, with_ctx):
    data = []
    for r in batch:
        record = {k: r[k] for k in ('key', 'original', 'raw', 'speaker', 'hits')}
        if r.get('source_lang') and r.get('source_lang') != 'und':
            record['source_lang'] = r['source_lang']
        positions, questions = describe_positions(r)
        character_ids = set(r['candidates'])
        if questions:
            record['positions'] = [dict(p, ask=oid in questions) for oid, p in positions.items()]
            character_ids.update(cid for p in positions.values() for cid in (*p['candidates'], p['id']))
        record['characters'] = {
            str(k): [names.names[str(k)], names.values[str(k)]]
            for k in sorted(character_ids) if str(k) in names.names
        }
        if r.get('fixed_links'):
            record['fixed_links'] = [
                {k: fl[k] for k in ('id', 'source', 'source_n', 'target', 'target_n')}
                for fl in r['fixed_links']
            ]
        # R02 片段级混合行：存在逐句未决片段时，仅把逐句未决位置交给 AI 回答，
        # 角色级未决位置作为只读上下文 locked_role_spans 明确锁定！
        occ_spans = r.get('occurrence_unresolved_spans')
        role_spans = r.get('role_unresolved_spans')
        send_spans = occ_spans if occ_spans else (r.get('unresolved_spans') or [])
        if send_spans:
            record['unresolved_spans'] = [
                {
                    'source': u['text'],
                    'source_n': u['source_n'],
                    'start': u['start'],
                    'end': u['end'],
                    'candidates': [int(x) for x in u.get('effective_candidates', ())],
                    'reason_code': u.get('reason_code', ''),
                }
                for u in send_spans
            ]
        if occ_spans and role_spans:
            record['locked_role_spans'] = [
                {
                    'source': u['text'],
                    'source_n': u['source_n'],
                    'start': u['start'],
                    'end': u['end'],
                    'reason_code': u.get('reason_code', ''),
                }
                for u in role_spans
            ]
        if questions:
            legacy_spans = {position_span(p): p for p in record.get('unresolved_spans', [])}
            record['unresolved_spans'] = [
                legacy_spans.get(position_span(p)) or {
                    k: p[k] for k in ('source', 'source_n', 'start', 'end', 'candidates')
                }
                for p in questions.values()
            ]
            record['is_translated'] = _has_translation(r)
        if with_ctx:
            record.update(context=r['context'], file=r['file'], reason=r['reason'])
            if r.get('excluded_spans'):
                record['excluded_spans'] = [
                    {'source': e['text'], 'source_n': e['source_n'],
                     'reason_code': e.get('reason_code', ''), 'detail': e.get('rule_detail', '')}
                    for e in r['excluded_spans']
                ]
        data.append(record)
    items_json = json.dumps(data, ensure_ascii=False)
    prompt = prompt_store.render(pid, items_json=items_json)
    if any('positions' in r for r in data):
        pos_prompt = prompt_store.render('name_review.positions')
        if pos_prompt and not pos_prompt.endswith('\n'):
            pos_prompt += '\n'
        return pos_prompt + prompt
    return prompt


def _ask(translator, batch, names, refine=False, *, prompt_id=None,
         stage_label='name_review_smart', include_context=False,
         tracker=None, trunc_flag: list = None, guard=None):
    pid = prompt_id or ('name_review.refine' if refine else 'name_review.initial')
    prompt = _name_review_prompt(batch, names, pid, bool(refine or include_context))
    src_tokens = sum(count_tokens(r.get('original', '')) + count_tokens(r.get('raw', '')) + 24
                     for r in batch)

    req_ctx = dict(get_request_context())
    req_ctx['stage'] = stage_label
    req_ctx['batch_size'] = len(batch)
    rt = tracker or RUNTIME_TRACKER
    model_key, thinking = _tracker_model_info(translator)
    started_at = time.monotonic()

    try:
        with GLOBAL_REVIEW_SEMAPHORE:
            if guard:
                guard()
            send = translator.analyze_text
            if hasattr(type(translator), 'analyze_review_batch'):
                from functools import partial
                send = partial(translator.analyze_review_batch, [r['key'] for r in batch])
            response = run_with_request_context(
                req_ctx,
                send,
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
        status = e.get('status', 'bind' if 'answers' in e else None)
        if status not in ('bind', 'uncertain', 'ordinary', 'omit', 'wrong', 'missing'):
            continue
        links = e.get('links') or []
        ordinary_spans_raw = e.get('ordinary_spans')
        reason = str(e.get('reason') or '请人工确认')[:240]
        unresolved_ordinary = False
        occurrence_resolved = False
        forced_low_conf = False
        has_tr = _has_translation(r)
        has_auto, has_source_ambiguous = _auto_and_ambiguous_flags(r, names)
        positions, questions = describe_positions(r)
        has_manual_lock = positions and any(manual_lock(p) for p in positions.values())
        position_answers = None
        positional = bool(questions and (
            'answers' in e or status in ('bind', 'ordinary') or has_manual_lock
        ))

        # P2-1：独立 UI 身份冲突在所有 AI 返回路径下统一强制转人工核对
        if 'ui_identity_conflict' in (r.get('reason_codes') or ()):
            status, links = 'uncertain', []
            forced_low_conf = True
            reason = '界面文字对应多个角色，无法确定使用谁的译名，请人工核对'
        elif positional:
            answers = e.get('answers')
            try:
                if 'answers' in e and not isinstance(answers, list):
                    raise ValueError('answers 必须为数组')
                if answers is None and status == 'ordinary':
                    if links or (has_auto and not r.get('fixed_links')):
                        raise _PositionReviewConflict('含确定性人名，不能整句判为普通词')
                    if has_manual_lock and len(questions) > 1:
                        if not ordinary_spans_raw:
                            raise _PositionReviewConflict('请逐处说明哪些待审位置是普通词')
                        status = 'bind'
                    else:
                        answers = [dict(occurrence_id=oid, decision='ordinary', reason=reason)
                                   for oid in questions]
                        ordinary_spans_raw = None
                elif answers is None and status == 'omit':
                    if links or not has_tr or len(questions) != 1:
                        raise _PositionReviewConflict('请逐处说明哪个人名在译文中省略')
                    oid, p = next(iter(questions.items()))
                    if len(p['candidates']) != 1:
                        raise _PositionReviewConflict('译文省略的位置仍须确定原文角色')
                    answers = [dict(occurrence_id=oid, decision='omitted',
                                    id=p['candidates'][0], reason=reason)]
                if answers is not None or status == 'bind':
                    status, links, _, occurrence_resolved, position_answers = _validate_position_answers(
                        r, names, answers=answers, model_links=links, ordinary_spans=ordinary_spans_raw,
                    )
                    ordinary_spans_raw = [p for p in position_answers if p['decision'] == 'ordinary']
                elif links or ordinary_spans_raw:
                    continue
            except _PositionReviewConflict as exc:
                status, links, reason = 'uncertain', [], str(exc)
                forced_low_conf = True
            except ValueError:
                continue
        elif 'answers' in e:
            continue
        # P1-1 & R02：含确定性人名时禁止整句 ordinary；含固定链接、未译或混合句禁止整句 omit
        elif status == 'ordinary' and r.get('fixed_links'):
            if not links:
                # 待解逐句位置确认为普通词，其余已知固定链接仍有效（混合行若含锁定角色级位置则保持 partial）
                try:
                    build_templates(r, r['fixed_links'], names)
                    status = 'partial' if r.get('has_locked_role_spans') else 'bind'
                    links = canonical_links(r['fixed_links'])
                    unresolved_ordinary = True
                    occurrence_resolved = True
                    # 统一由服务端填充合法 ordinary_spans，防止模型传入脏值并保证 _vote_key 与显式 ordinary_spans 等价
                    ordinary_spans_raw = [
                        {'source': u['text'], 'source_n': _safe_pos_int(u.get('source_n'), 1)}
                        for u in (r.get('occurrence_unresolved_spans') or ())
                    ]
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
        elif status == 'ordinary' and r.get('has_locked_role_spans'):
            if links:
                continue
            status = 'partial'
            links = []
            unresolved_ordinary = True
            occurrence_resolved = True
            ordinary_spans_raw = [
                {'source': u['text'], 'source_n': int(u.get('source_n', 1))}
                for u in (r.get('occurrence_unresolved_spans') or ())
            ]
            reason = f'待解逐句位置判定为普通词，仍含角色级锁定位置（{reason}）'[:240]
        elif status == 'omit' and (
            not has_tr
            or r.get('fixed_links')
            or r.get('has_locked_role_spans')
            or (has_auto and has_source_ambiguous)
        ):
            if links:
                continue
            status, links = 'uncertain', []
            reason = (
                '未翻译文本不能判定为译文省略，请人工核对'
                if not has_tr
                else '句中含已确定或角色级锁定人名，不能整句忽略，请人工核对'
            )
        elif status == 'bind':
            try:
                status, links, override_reason, occurrence_resolved = _merge_and_validate_ai_links(
                    r, links, names, ordinary_spans=ordinary_spans_raw,
                )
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
        if occurrence_resolved:
            entry_out['occurrence_resolved'] = True
        if positional:
            entry_out['ai_position_signature'] = position_signature(r)
        if position_answers is not None:
            entry_out['ai_position_answers'] = position_answers
        if isinstance(ordinary_spans_raw, list) and ordinary_spans_raw and status in ('bind', 'partial'):
            entry_out['ordinary_spans'] = _canonical_ordinary_spans(ordinary_spans_raw)
        valid[key] = entry_out
    _record_stats(len(valid))
    return valid


def _position_payload(row) -> str:
    """送审时实际下发的位置载荷，与 _name_review_prompt 的 positions 字段一致。"""
    positions, questions = describe_positions(row)
    if not questions:
        return ''
    return json.dumps([dict(p, ask=oid in questions) for oid, p in positions.items()],
                      ensure_ascii=False)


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
        # 输出额度按原文与译文估算，与 _ask 记录给运行时的 src_tokens 口径保持一致
        base = count_tokens(r.get('original', '')) + count_tokens(r.get('raw', '')) + 40
        if include_ctx:
            base += sum(count_tokens(c) for c in (r.get('context') or [])) + 24
        return base

    def _position_tokens(r: dict, seen: set) -> int:
        # 第一条需要逐处判断的记录才引入协议，每批只计一次，不挤占输出估算。
        payload = _position_payload(r)
        if not payload:
            return 0
        cost = count_tokens(payload)
        if 'name_review.positions' not in seen:
            seen.add('name_review.positions')
            cost += count_tokens(prompt_store.render('name_review.positions'))
        return cost

    try:
        return plan_dynamic_batch(
            remaining,
            window_tokens=int(window),
            max_output_tokens=int(max_out),
            fixed_tokens=600,
            item_tokens_fn=_item_tokens,
            profile_tokens_fn=_position_tokens,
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


def estimate_name_review_tokens(rows, names, translator, mode):
    """Approximate first-pass usage with the actual prompt and deduplicated rows."""
    if not rows:
        return dict(input=0, output=0, requests=0)
    with_ctx = mode in ('one', 'deep')
    stage = {'one': 'name_review_r2', 'deep': 'name_review_deep'}.get(mode, 'name_review_smart')
    pid = 'name_review.refine' if with_ctx else 'name_review.initial'
    batches = [[r] for r in rows] if mode == 'one' else _plan_name_batches(
        rows, stage=stage, translator=translator, include_ctx=with_ctx,
    )
    model_key, thinking = _tracker_model_info(translator)
    limits = RUNTIME_TRACKER.current_limits(model_key, stage, thinking)
    output_cap = getattr(getattr(translator, 'config', None), 'max_tokens', None)
    system = get_analysis_system_prompt()
    input_tokens = output_tokens = 0
    for batch in batches:
        prompt = _name_review_prompt(batch, names, pid, with_ctx)
        input_tokens += estimate_messages_tokens([
            {'role': 'system', 'content': system}, {'role': 'user', 'content': prompt},
        ])
        text_basis = sum(count_tokens(r['original']) + count_tokens(r['raw']) + 24 for r in batch)
        # Prefer observed response size where available. The ratio includes model reasoning.
        response = max(int(text_basis * limits['output_ratio']),
                       int(len(batch) * limits['output_per_item_p85']))
        output_tokens += min(response, output_cap) if type(output_cap) is int and output_cap > 0 else response
    return dict(input=input_tokens, output=output_tokens, requests=len(batches))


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


def review(db, translator, mode, pending, keys, job, full_scope=False, *, guard=None):
    """兼容旧入口 /review/start，与共享 plan 共用同一套 names 送审判定策略。"""
    if guard:
        guard()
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
        guard=guard,
    )


def review_targets(db, translator, targets, job, force=False, *,
                   mode: str = '', single: bool = False, guard=None, return_failures=False,
                   committed_out=None):
    """分阶段批量人名关联审查（并发默认 2，阶段结束/取消/异常前批量校验写库）。"""
    # P2-2 兜底：即使直接调用 review_targets，也绝不向模型发送强制人工判断的独立 UI 冲突项
    if guard:
        guard()
    targets = [
        r for r in (targets or ())
        if not _is_ai_forbidden_conflict(r)
        and evaluate_name_review_row(r, 'one', policy='rerun')[0]
    ]
    names = db.name_templates()
    eff_mode = mode or ('one' if single else ('deep' if force else 'smart'))
    m_id = model_cache_id(translator)
    p_ver = current_prompt_version()
    total = len(targets)
    if not total:
        return dict(reviewed=0, decided=0, manual_needed=0, failed=0, requests=0, skipped_stale=0)

    def _stamp_item(item: dict, *, task_type: str = 'row') -> dict:
        out = dict(item)
        out['links'] = canonical_links(out.get('links') or [])
        out['cache_schema_version'] = CACHE_SCHEMA_VERSION
        out['cache_tier'] = _compute_cache_tier(out)
        out['cache_model_id'] = m_id or 'unconfigured'
        out['cache_prompt_version'] = p_ver
        out['cache_algo_version'] = ALGO_VERSION
        out['cache_analyzer_version'] = ANALYZER_VERSION
        out['cache_resource_version'] = RESOURCE_VERSION
        out['cache_review_stage'] = eff_mode
        out['cache_task_type'] = task_type or 'row'
        out['reviewed_at'] = datetime.now(timezone.utc).isoformat(timespec='seconds')
        return out

    # P2-1：按 ai_key 精确去重后再送审；相同依据仅询问模型一次，结论分发给全部对应行并逐行提交校验
    groups = list(group_review_targets(targets).values())
    reps = [g[0] for g in groups]
    members_by_key = {g[0]['key']: g for g in groups}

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
        if guard:
            guard()
        if callable(getattr(type(db), 'cache_verified_reviews', None)):
            skipped, safe_row_keys = db.cache_verified_reviews(pending_commit, guard)
        else:
            safe_map, skipped, safe_row_keys = _verify_unchanged_before_commit(db, pending_commit)
            if safe_map:
                if guard:
                    guard()
                db.cache_reviews(safe_map)
        skipped_stale += skipped
        # P2-3：按精确行键 safe_row_keys 统计真正落库的条目，防止重复 ai_key 虚增完成数
        for r, stamped in pending_commit:
            if r['key'] in safe_row_keys:
                committed_keys.add(r['key'])
                if committed_out is not None:
                    committed_out.add(r['key'])
                if stamped['cache_tier'] == 'high' and stamped['status'] != 'uncertain':
                    decided_count += 1
                else:
                    manual_count += 1
        pending_commit = []

    def _record_final(r: dict, item: dict):
        stamped = _stamp_item(item, task_type=r.get('task_type', 'row'))
        positions, _ = describe_positions(r)
        if positions and any(manual_lock(p) for p in positions.values()):
            stamped['ai_position_signature'] = position_signature(r)
        for member in members_by_key[r['key']]:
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
        if hasattr(job, 'emit_stage'):
            job.emit_stage(f'{stage_label_cn}... (0/{total_rows})')
        else:
            job.emit_progress(base_progress, f'{stage_label_cn}... (0/{total_rows})')
        done_rows = 0

        def _exec(batch):
            trunc_flag: list = []
            got = run_with_request_context(
                parent_ctx,
                _ask, translator, batch, names, include_ctx,
                prompt_id=prompt_id, stage_label=stage_name,
                include_context=include_ctx,
                trunc_flag=trunc_flag,
                **({'guard': guard} if guard else {}),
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
                f'{stage_label_cn}... ({done_rows}/{total_rows})')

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
                    **({'guard': guard} if guard else {}),
                ).get(r['key'])
                if not ans:
                    job.check_cancelled()
                    request_count += 1
                    ans = _ask(
                        translator, [r], names, True,
                        prompt_id='name_review.refine',
                        stage_label='name_review_r2',
                        include_context=True,
                        **({'guard': guard} if guard else {}),
                    ).get(r['key'])
                if not ans:
                    failed += len(members_by_key[r['key']])
                else:
                    _record_final(r, ans)
                    _flush_commits()
                job.emit_progress(idx / max(1, len(reps)), f'单条精审... ({idx}/{len(reps)})')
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
                            and (first['status'] not in ('uncertain', 'partial')
                                 or (first['status'] == 'partial' and bool(first.get('occurrence_resolved'))))):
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
                                failed += len(members_by_key[r['key']])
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

            job.emit_progress(.99, f'已核验人名关联... ({len(committed_keys)}/{total})')
    except (RequestCancelledError, Exception):
        try:
            _flush_commits()
        except Exception:
            pass
        raise

    if failed and not return_failures:
        raise ValueError(f'{failed} 条未获得有效的人名判定，其他结果已保存，可重新审查')
    return dict(
        reviewed=len(committed_keys),
        decided=decided_count,
        manual_needed=manual_count,
        failed=failed,
        requests=request_count,
        skipped_stale=skipped_stale,
    )
