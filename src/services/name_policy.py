"""项目内人名策略、角色统计、同名组管理与带校验的预览/应用/撤销（P2 / P3）。"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Any

from services.name_template import (
    NameTemplates,
    PROTECTED,
    RULESET_V3,
    TOKEN,
    VALID_POLICY_MODES,
    VALID_RULESETS,
    character_identity_snapshot,
    collect_shared_dynamic_groups,
    effective,
    evaluate_shared_dynamic_group,
    is_anonymous_label,
    speaker_kind,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _digest(payload: Any) -> str:
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode('utf-8')
    ).hexdigest()


def _parse_snapshot(raw: str) -> dict:
    if not raw:
        return {}
    try:
        v = json.loads(raw)
        return v if isinstance(v, dict) else {}
    except (TypeError, ValueError):
        return {}


def _member_signature(chars_by_id: dict[int, dict], member_ids: list[int]) -> str:
    snaps = [
        {'id': cid, **character_identity_snapshot(chars_by_id[cid])}
        for cid in sorted(set(member_ids))
        if cid in chars_by_id
    ]
    return _digest(snaps)


def _translation_signature(c: dict) -> tuple[bool, str]:
    """返回 (has_decision, effective_key)：用于校验同名组成员译名与保留原名策略一致性。"""
    keep = bool(c.get('keep_original'))
    cn = (c.get('cn_name') or '').strip()
    if keep:
        return True, f"KEEP:{(c.get('display_name') or '').strip()}"
    if cn:
        return True, f"CN:{cn}"
    return False, ''


def check_identity_group_eligibility(
    chars_by_id: dict[int, dict],
    member_ids: list[int],
    all_characters: list[dict],
) -> tuple[bool, list[str]]:
    """校验一组角色是否允许建立/维持同名组（Section 4.3 规则）。"""
    reasons: list[str] = []
    uniq_ids = sorted(set(member_ids))
    if len(uniq_ids) < 2:
        return False, ['同名组至少需要 2 个角色']

    members = []
    for cid in uniq_ids:
        c = chars_by_id.get(cid)
        if not c:
            reasons.append(f'角色 #{cid} 不存在')
        else:
            members.append(c)
    if reasons:
        return False, reasons

    display_names = set()
    for c in members:
        dn = (c.get('display_name') or '').strip()
        if not dn:
            reasons.append(f"角色 #{c['id']} 缺少显示名")
        else:
            display_names.add(dn)
        if c.get('is_placeholder'):
            reasons.append(f"角色 #{c['id']}（{c.get('variable') or dn}）是占位符，禁止建组")
        if c.get('is_dynamic'):
            reasons.append(f"角色 #{c['id']}（{c.get('variable') or dn}）是动态名，禁止自动归并")
    if len(display_names) > 1:
        reasons.append('组成员的显示名不完全相同')

    # 检查别名冲突（成员带别名且与组内外其他角色碰撞，或带玩家可选别名）
    group_aliases: set[str] = set()
    for c in members:
        for a in c.get('aliases') or ():
            if a and a.strip():
                group_aliases.add(a.strip().casefold())
    if group_aliases:
        other_spellings: set[str] = set()
        for c in all_characters:
            if c['id'] in uniq_ids or c.get('is_placeholder'):
                continue
            dn = (c.get('display_name') or '').strip()
            if dn:
                other_spellings.add(dn.casefold())
            for a in c.get('aliases') or ():
                if a and a.strip():
                    other_spellings.add(a.strip().casefold())
        # 组内成员若彼此别名不同或与组外碰撞均阻止建组
        member_alias_sets = [
            frozenset(a.strip().casefold() for a in (c.get('aliases') or ()) if a and a.strip())
            for c in members
        ]
        if len(set(member_alias_sets)) > 1 or (group_aliases & other_spellings):
            reasons.append('组成员存在别名差异或别名碰撞，请先人工核对')

    # 校验有效译名与保留原名策略一致性：全组一致，或全组均未定译名
    sigs = [_translation_signature(c) for c in members]
    decided = [s for has, s in sigs if has]
    if decided:
        if len(decided) != len(members) or len(set(decided)) > 1:
            reasons.append('组成员的译名或“保留原名”设置不一致，请先统一后再建组')

    return (len(reasons) == 0), reasons


def validate_policies(
    characters: list[dict],
    policy_rows: list[dict],
    identity_rows: list[dict],
    distinct_rows: list[dict] | None = None,
) -> dict[str, Any]:
    """校验项目策略与同名组的有效性：身份快照不匹配或约束破坏时暂停相关策略并提示复核。"""
    chars_by_id = {int(c['id']): c for c in characters if c.get('id')}

    active_policies: dict[int, str] = {}
    paused_policies: list[dict] = []

    for row in policy_rows or ():
        cid = int(row['character_id'])
        mode = str(row.get('mode') or 'auto')
        if mode not in VALID_POLICY_MODES:
            continue
        stored = _parse_snapshot(row.get('identity_snapshot') or '')
        c = chars_by_id.get(cid)
        if not c:
            paused_policies.append({
                'kind': 'policy',
                'character_id': cid,
                'mode': mode,
                'reason': 'character_missing',
                'message': f'角色 #{cid} 已不存在，策略已暂停',
                'stored_snapshot': stored,
            })
            continue
        current = character_identity_snapshot(c)
        if c.get('is_placeholder') or not current['display_name']:
            paused_policies.append({
                'kind': 'policy',
                'character_id': cid,
                'display_name': current['display_name'],
                'variable': current['variable'],
                'mode': mode,
                'reason': 'placeholder_or_empty',
                'message': f"角色 #{cid} 已成为占位符或无显示名，策略已暂停",
                'stored_snapshot': stored,
                'current_snapshot': current,
            })
            continue
        if stored and stored != current:
            paused_policies.append({
                'kind': 'policy',
                'character_id': cid,
                'display_name': current['display_name'],
                'variable': current['variable'],
                'mode': mode,
                'reason': 'identity_changed',
                'message': f"角色「{current['display_name']}」({current['variable']}) 身份快照已变化，策略已暂停待复核",
                'stored_snapshot': stored,
                'current_snapshot': current,
            })
            continue
        active_policies[cid] = mode

    # 校验同名组：禁止链/环、缺失自指主角色、快照变化、译名/动态/别名不一致
    raw_by_member: dict[int, dict] = {int(r['character_id']): r for r in (identity_rows or ())}
    grouped_rows: dict[int, list[dict]] = defaultdict(list)
    for r in (identity_rows or ()):
        grouped_rows[int(r['primary_id'])].append(r)

    active_identity_map: dict[int, int] = {}
    active_groups: dict[int, list[int]] = {}
    paused_groups: list[dict] = []

    for primary_id, rows in sorted(grouped_rows.items()):
        member_ids = sorted(int(r['character_id']) for r in rows)
        pause_reasons: list[str] = []

        # 主角色必须有自指记录且不可指向他人（防链/环）
        primary_row = raw_by_member.get(primary_id)
        if not primary_row or int(primary_row['primary_id']) != primary_id:
            pause_reasons.append('主角色缺少自指记录或存在链式/环形引用')

        # 任一成员若同时作为其他组的主角色（实际上 primary_id 分组已确保 member 唯一，但仍防链）
        for mid in member_ids:
            if mid != primary_id and mid in grouped_rows:
                pause_reasons.append(f'成员 #{mid} 同时作为另一组主角色，存在链式引用')

        # 快照校验
        for r in rows:
            mid = int(r['character_id'])
            c = chars_by_id.get(mid)
            stored = _parse_snapshot(r.get('identity_snapshot') or '')
            if not c:
                pause_reasons.append(f'成员 #{mid} 已不存在')
            elif stored and stored != character_identity_snapshot(c):
                pause_reasons.append(f"成员 #{mid}（{c.get('display_name') or c.get('variable')}）身份快照已变化")

        # P3-1：同名组内所有成员的正文策略必须一致（防止主角色 proper 静默覆盖成员 review 等矛盾状态）
        if not pause_reasons:
            ok, elig_reasons = check_identity_group_eligibility(chars_by_id, member_ids, characters)
            if not ok:
                pause_reasons.extend(elig_reasons)
            modes = {active_policies.get(mid, 'auto') for mid in member_ids}
            if len(modes) > 1:
                pause_reasons.append('组成员的正文策略不一致，请统一全组策略或先解组')

        if pause_reasons:
            dn = (chars_by_id.get(primary_id, {}).get('display_name') or '').strip()
            paused_groups.append({
                'kind': 'identity_group',
                'primary_id': primary_id,
                'display_name': dn,
                'member_ids': member_ids,
                'reason': 'group_inconsistent',
                'message': f"同名组「{dn or primary_id}」已暂停自动归并：{'；'.join(dict.fromkeys(pause_reasons))}",
                'reasons': list(dict.fromkeys(pause_reasons)),
            })
        else:
            active_groups[primary_id] = member_ids
            for mid in member_ids:
                active_identity_map[mid] = primary_id

    # 校验“不同人”决策：同时支持同名静态成员、同名动态成员与全量同名成员集合签名
    static_by_name: dict[str, list[int]] = defaultdict(list)
    dynamic_by_name: dict[str, list[int]] = defaultdict(list)
    all_by_name: dict[str, list[int]] = defaultdict(list)
    for c in characters:
        dn = (c.get('display_name') or '').strip()
        if not dn or c.get('is_placeholder'):
            continue
        cid_val = int(c['id'])
        all_by_name[dn].append(cid_val)
        if c.get('is_dynamic'):
            dynamic_by_name[dn].append(cid_val)
        else:
            static_by_name[dn].append(cid_val)

    active_distinct_names: set[str] = set()
    for r in (distinct_rows or ()):
        dn = str(r.get('display_name') or '').strip()
        stored_sig = str(r.get('member_signature') or '')
        if not dn or not stored_sig:
            continue
        for cand_ids in (static_by_name.get(dn, []), dynamic_by_name.get(dn, []), all_by_name.get(dn, [])):
            if len(cand_ids) >= 2 and stored_sig == _member_signature(chars_by_id, cand_ids):
                active_distinct_names.add(dn)
                break

    return {
        'active_policies': active_policies,
        'paused_policies': paused_policies,
        'active_identity_map': active_identity_map,
        'active_groups': active_groups,
        'paused_groups': paused_groups,
        'active_distinct_names': active_distinct_names,
    }


def _collect_mention_stats(
    characters: list[dict],
    text_rows: list[dict],
    *,
    language_config=None,
    progress=None,
) -> dict[str, dict]:
    """使用统一的 Unicode 位置分析器按 display_name（casefold）统计正文出现行数、大小写分布与示例句（零模型调用）。"""
    import unicodedata
    from services.name_matching.analyzer import SpellingTrie, _build_folded_with_map
    from services.name_matching.resources import LANGUAGE_PACKS
    from services.name_matching.unicode_text import (
        build_nfc_view, char_script, check_word_boundaries, scan_protected_spans,
    )

    spellings: set[str] = set()
    for c in characters:
        dn = (c.get('display_name') or '').strip()
        if dn and not c.get('is_placeholder') and not is_anonymous_label(dn):
            spellings.add(unicodedata.normalize('NFC', dn))
    if not spellings:
        return {}

    scan_lang = 'und'
    if language_config is not None:
        scan_lang = getattr(language_config, 'project_language', 'und') or 'und'

    trie = SpellingTrie(spellings, lang=scan_lang)
    if trie.empty:
        return {}

    from services.name_matching.resources import base_language
    from services.name_matching.unicode_text import safe_casefold
    stats: dict[str, dict] = {}
    for dn in spellings:
        cf = safe_casefold(dn, scan_lang)
        if cf not in stats:
            stats[cf] = {
                'row_count': 0,
                'occurrence_count': 0,
                'exact': 0,
                'lower': 0,
                'upper': 0,
                'other': 0,
                'samples': [],
                '_canonical': dn,
                '_source_langs': set(),
            }

    import time
    prefilter = trie.prefilter_re
    is_tr_az = base_language(scan_lang) in ('tr', 'az')
    for idx_r, r in enumerate(text_rows):
        if progress and idx_r % 512 == 0:
            progress(idx_r, len(text_rows))
        if idx_r and (idx_r & 4095) == 0:
            time.sleep(0.002)
        orig = r.get('original') or ''
        if not orig:
            continue
        # C 级预筛快路径：先检查折叠串是否包含任何角色拼写，跳过 85%+ 无关行
        fast_nfc = orig if unicodedata.is_normalized('NFC', orig) else unicodedata.normalize('NFC', orig)
        fast_folded = safe_casefold(fast_nfc, scan_lang) if is_tr_az else fast_nfc.casefold()
        if prefilter is not None and prefilter.search(fast_folded) is None:
            continue
        pspans = scan_protected_spans(orig)
        nfc_view = build_nfc_view(orig)
        folded, fold_to_nfc, valid_fold = _build_folded_with_map(nfc_view.nfc_text, scan_lang)
        seen_in_row: set[str] = set()
        row_matches: dict[str, list[tuple[int, int]]] = defaultdict(list)
        pos = 0
        n_fold = len(folded)
        while pos < n_fold:
            if prefilter is not None:
                m_pre = prefilter.search(folded, pos)
                if m_pre is None:
                    break
                pos = m_pre.start()
            if pos not in valid_fold:
                pos += 1
                continue
            nfc_start = fold_to_nfc[pos]
            if nfc_start not in nfc_view.valid_nfc_bounds:
                pos += 1
                continue
            orig_start = nfc_view.nfc_to_orig[nfc_start]
            if any(pa <= orig_start < pb for pa, pb in pspans):
                pos += 1
                continue
            hits = trie.matches_at(folded, pos)
            if not hits:
                pos += 1
                continue
            chosen = None
            for fold_end, _sp in hits:
                if fold_end not in valid_fold:
                    continue
                mapped = nfc_view.map_span(nfc_start, fold_to_nfc[fold_end])
                if mapped is None:
                    continue
                a, b = mapped
                allowed_sufs = ()
                if b < len(orig):
                    nxt_sc = char_script(orig[b])
                    if nxt_sc in ('Hira', 'Kana'):
                        allowed_sufs = LANGUAGE_PACKS['ja'].allowed_right_suffixes
                    elif nxt_sc == 'Hang':
                        allowed_sufs = LANGUAGE_PACKS['ko'].allowed_right_suffixes
                ok, _reason, _suf = check_word_boundaries(
                    orig, a, b,
                    protected_spans=pspans,
                    grapheme_bounds=nfc_view.orig_grapheme_bounds,
                    lang=scan_lang,
                    allow_elision_left=True,
                    allowed_right_suffixes=allowed_sufs,
                )
                if ok:
                    chosen = (fold_end, orig[a:b], a, b)
                    break
            if chosen is None:
                pos += 1
                continue
            fold_end, word, match_start, match_end = chosen
            word_nfc = unicodedata.normalize('NFC', word)
            cf = safe_casefold(word_nfc, scan_lang)
            st = stats.get(cf)
            if st is not None:
                st['occurrence_count'] += 1
                if word_nfc == st['_canonical']:
                    st['exact'] += 1
                elif word_nfc.islower():
                    st['lower'] += 1
                elif word_nfc.isupper():
                    st['upper'] += 1
                else:
                    st['other'] += 1
                if cf not in seen_in_row:
                    seen_in_row.add(cf)
                    st['row_count'] += 1
                    st['_source_langs'].add(r.get('source_lang') or scan_lang)
                row_matches[cf].append((match_start, match_end))
            pos = fold_end
        # 同一行的命中先收集完整，再为去重后的例句附带所有未跨截断边界的命中范围。
        for cf, spans in row_matches.items():
            st = stats[cf]
            if len(st['samples']) >= 3:
                continue
            excerpt, highlights = _role_example(orig, spans)
            sample_key = _sample_key(excerpt)
            if any(_sample_key(sample['original']) == sample_key for sample in st['samples']):
                continue
            st['samples'].append({
                'key': f"{r['kind']}-{r['id']}",
                'kind': r['kind'],
                'original': excerpt,
                'raw': (r.get('raw') or '')[:ROLE_EXAMPLE_TEXT_LIMIT],
                'speaker': r.get('speaker') or '',
                'file': r.get('file') or '',
                'line': r.get('line') or 0,
                'highlights': highlights,
            })
    if progress and text_rows:
        progress(len(text_rows), len(text_rows))
    return stats


def _sample_key(text: str) -> str:
    """只对展示的例句去重，不影响位置统计、角色身份或审查范围。"""
    import unicodedata
    return ' '.join(unicodedata.normalize('NFC', text).split())


ROLE_EXAMPLE_TEXT_LIMIT = 160
ROLE_EXAMPLE_HIGHLIGHT_LIMIT = 12


def _role_example(original: str, spans=()) -> tuple[str, list[dict[str, Any]]]:
    """截取有上限的真实例句，并返回仅覆盖完整命中的码点范围。

    start/end 是 Python/Unicode 码点偏移，相对于返回的 original。截断边界上的
    半个命中不返回高亮，避免前端把姓名的一部分误标成完整证据；原句内容保持不变。
    """
    text = str(original or '')[:ROLE_EXAMPLE_TEXT_LIMIT]
    highlights: list[dict[str, Any]] = []
    previous_end = -1
    parsed: list[tuple[int, int]] = []
    for span in spans or ():
        try:
            start, end = int(span[0]), int(span[1])
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        parsed.append((start, end))
    for start, end in sorted(parsed):
        if start < 0 or end <= start or end > len(text) or start < previous_end:
            continue
        fragment = text[start:end]
        if not fragment:
            continue
        highlights.append({'start': start, 'end': end, 'text': fragment})
        previous_end = end
        if len(highlights) >= ROLE_EXAMPLE_HIGHLIGHT_LIMIT:
            break
    return text, highlights


def build_role_report(db, *, progress=None) -> dict[str, Any]:
    """生成项目级角色使用统计、系统建议（speaker_only / 同名组）与暂停告警（带单飞与缓存）。"""
    import copy
    meta = db.get_name_policy_meta()
    stamp = (
        id(getattr(db, '_conn', None)),
        getattr(db, '_review_epoch', 0),
        int(meta['revision']),
        str(meta['ruleset']),
    )
    cached = getattr(db, '_role_report_cache', None)
    if cached and cached[0] == stamp:
        return copy.deepcopy(cached[1])

    build_lock = getattr(db, '_role_report_lock', None)
    db_lock = getattr(db, '_lock', None)
    holds_db_lock = bool(getattr(db_lock, 'owned_by_current_thread', lambda: False)())
    lock_acquired = False
    if build_lock is not None:
        if holds_db_lock:
            lock_acquired = build_lock.acquire(blocking=False)
        else:
            build_lock.acquire()
            lock_acquired = True
    try:
        # 二次检查缓存（单飞合并并发请求，避免重复扫描 12 万行）
        meta = db.get_name_policy_meta()
        stamp = (
            id(getattr(db, '_conn', None)),
            getattr(db, '_review_epoch', 0),
            int(meta['revision']),
            str(meta['ruleset']),
        )
        cached = getattr(db, '_role_report_cache', None)
        if cached and cached[0] == stamp:
            return copy.deepcopy(cached[1])
        report = _build_role_report_uncached(db, meta, progress=progress)
        if hasattr(db, '_role_report_cache'):
            db._role_report_cache = (stamp, report)
        return copy.deepcopy(report)
    finally:
        if lock_acquired and build_lock is not None:
            build_lock.release()


def _build_role_report_uncached(db, meta: dict, *, progress=None) -> dict[str, Any]:
    characters = db.get_characters()
    policy_rows = db.get_name_mention_policies()
    identity_rows = db.get_name_identity_members()
    distinct_rows = db.get_name_identity_distinct()
    history = db.get_name_policy_history(limit=20)
    validation = validate_policies(characters, policy_rows, identity_rows, distinct_rows)

    from services.name_review import group
    # 与逐句审查复用同一份全量索引。正文出现次数仅供参考，不能据此把已确认、
    # 已排除或由另一项策略负责的拼写再次列为待办。
    text_rows = list(db.review_index(True, True).values())
    pending_by_role = defaultdict(set)
    speaker_languages = defaultdict(set)
    pending_samples = defaultdict(list)
    reverse_rows = defaultdict(set)
    for row in text_rows:
        reverse_id = row.get('reverse_role')
        if not (row.get('role_unresolved_spans') or reverse_id) or group(row) != 'check':
            continue
        pending_spans_by_role: dict[int, list[tuple[Any, Any]]] = defaultdict(list)
        if reverse_id:
            reverse_rows[reverse_id].add(row['key'])
            speaker_languages[reverse_id].add(row.get('source_lang') or 'und')
            pending_spans_by_role[reverse_id] = []
        for span in row['role_unresolved_spans']:
            for cid in span.get('effective_candidates') or ():
                pending_by_role[(span['reason_code'], int(cid))].add(row['key'])
                if span['reason_code'] == 'speaker_label_candidate':
                    speaker_languages[int(cid)].add(row.get('source_lang') or 'und')
                    pending_spans_by_role[int(cid)].append((span.get('start'), span.get('end')))
        for cid, spans in pending_spans_by_role.items():
            examples = pending_samples[cid]
            excerpt, highlights = _role_example(row.get('original') or '', spans)
            sample_key = _sample_key(excerpt)
            if len(examples) >= 2 or any(
                _sample_key(sample['original']) == sample_key for sample in examples
            ):
                continue
            raw = row.get('raw') or ''
            target = row.get('reverse_spans') or []
            # 译文较长时让首个命中落在摘录内，偏移始终相对实际显示的文字。
            offset = 0
            if target and target[0]['end'] > ROLE_EXAMPLE_TEXT_LIMIT:
                offset = max(target[0]['end'] - ROLE_EXAMPLE_TEXT_LIMIT + 1, target[0]['start'] - 40)
            prefix = '…' if offset else ''
            shift = offset - len(prefix)
            translation, marked = _role_example(
                prefix + raw[offset:offset + ROLE_EXAMPLE_TEXT_LIMIT],
                ((s['start'] - shift, s['end'] - shift) for s in target),
            )
            examples.append({
                **{k: row.get(k) for k in ('key', 'kind', 'speaker', 'file', 'line')},
                'original': excerpt,
                'raw': translation,
                'highlights': highlights,
                **({'reverse_spans': marked} if marked else {}),
            })

    def pending_count(reason, members):
        return len(set().union(*(pending_by_role.get((reason, m['id']), ()) for m in members)))

    lang_cfg = db.build_language_config() if hasattr(db, 'build_language_config') else None
    surface_forms = db.get_name_surface_forms() if hasattr(db, 'get_name_surface_forms') else []
    mention_stats = _collect_mention_stats(characters, text_rows, language_config=lang_cfg, progress=progress)
    chars_by_id = {int(c['id']): c for c in characters if c.get('id')}

    from services.name_matching.unicode_text import safe_casefold
    proj_lang = lang_cfg.project_language if lang_cfg else 'und'

    # 收集每个角色变量最多 2 条代表台词
    spoken_samples: dict[str, list[str]] = defaultdict(list)
    for r in text_rows:
        sp = r.get('speaker') or ''
        if sp and len(spoken_samples[sp]) < 2:
            sample = (r.get('original') or '')[:120]
            if sample.strip() and not any(_sample_key(s) == _sample_key(sample) for s in spoken_samples[sp]):
                spoken_samples[sp].append(sample)

    paused_policy_by_id = {p['character_id']: p for p in validation['paused_policies']}
    paused_group_by_member = {}
    for pg in validation['paused_groups']:
        for mid in pg['member_ids']:
            paused_group_by_member[mid] = pg

    role_items = []
    speaker_suggestions = []

    for c in characters:
        if c.get('is_placeholder'):
            continue
        cid = int(c['id'])
        dn = (c.get('display_name') or '').strip()
        if not dn:
            continue
        st = mention_stats.get(safe_casefold(dn, proj_lang), {})
        mode = validation['active_policies'].get(cid, 'auto')
        paused_p = paused_policy_by_id.get(cid)
        primary_id = validation['active_identity_map'].get(cid)
        paused_g = paused_group_by_member.get(cid)

        # 文件或单行覆盖优先。不同语言对同一拼写有分歧时，不推断为职业。
        languages = speaker_languages.get(cid)
        # 已确认后不再有待办，仍按实际出现行的语种分组。
        sources = st.get('_source_langs') or languages or (proj_lang,)
        kinds = {speaker_kind(dn, lang) for lang in sources}
        mixed = len(kinds) > 1 and 'individual' in kinds
        kind = next(iter(kinds)) if len(kinds) == 1 else 'generic'
        if reverse_rows.get(cid):
            from services.name_matching.review_labels import review_label_kind
            kinds = {review_label_kind(dn, lang) for lang in languages}
            kind = 'occupation' if kinds == {'occupation'} else 'generic'
        if languages and kind == 'individual':
            kind = 'generic'  # 旧版本规则或混排文本仍须能处理，不能让待办失去入口
        suggested_mode = ''
        suggest_reason = ''
        if mode == 'auto' and cid not in validation['active_policies'] and not paused_p:
            if is_anonymous_label(dn):
                suggest_reason = '匿名符号标签，系统已自动排除正文匹配'
            elif reverse_rows.get(cid):
                suggested_mode = 'auto'
                suggest_reason = (f'有 {len(reverse_rows[cid])} 行仅译文命中「{dn}」的译名。'
                                  '确认自动判断后可逐句核对。仅作通称时可选择正文不关联。')
            elif languages and mixed:
                suggested_mode = 'auto'
                suggest_reason = f"「{dn}」在不同源语言中的用法不同，建议按每行语言判断"
            elif languages:
                suggested_mode = 'speaker_only'
                suggest_reason = (
                    f"「{dn}」可能是{'职业' if kind == 'occupation' else '称呼或通用标签'}，正文中共出现 {st.get('row_count', 0)} 行"
                    f"（小写 {st.get('lower', 0)} 次，精确 {st.get('exact', 0)} 次）"
                )

        item = {
            'id': cid,
            'variable': c.get('variable') or '',
            'display_name': dn,
            'cn_name': c.get('cn_name') or '',
            'keep_original': bool(c.get('keep_original')),
            'effective_name': effective(c).strip() or dn,
            'is_dynamic': bool(c.get('is_dynamic')),
            'dynamic_source_var': c.get('dynamic_source_var') or '',
            'has_hidden_state': bool(c.get('has_hidden_state')),
            'has_player_input': bool(c.get('has_player_input')),
            'aliases': c.get('aliases') or [],
            'lines_count': int(c.get('lines_count') or 0),
            'is_anonymous': is_anonymous_label(dn),
            'mention_rows': int(st.get('row_count', 0)),
            'case_counts': {
                'exact': int(st.get('exact', 0)),
                'lower': int(st.get('lower', 0)),
                'upper': int(st.get('upper', 0)),
                'other': int(st.get('other', 0)),
            },
            'samples': st.get('samples', []),
            'spoken_samples': spoken_samples.get(c.get('variable') or '', []) or spoken_samples.get(dn, []),
            'policy_mode': mode,
            'auto_confirmed': mode == 'auto' and cid in validation['active_policies'],
            'policy_paused': bool(paused_p),
            'policy_paused_reason': paused_p['message'] if paused_p else '',
            'identity_primary_id': primary_id,
            'identity_is_primary': primary_id == cid if primary_id else False,
            'identity_paused': bool(paused_g),
            'identity_paused_reason': paused_g['message'] if paused_g else '',
            'suggested_mode': suggested_mode,
            'speaker_kind': kind,
            'suggest_reason': suggest_reason,
        }
        role_items.append(item)
        item['pending_rows'] = len(pending_by_role[('speaker_label_candidate', cid)] | reverse_rows[cid])
        if suggested_mode and item['pending_rows']:
            speaker_suggestions.append(dict(item, samples=pending_samples[cid], reverse_rows=len(reverse_rows[cid])))

    # 同名静态角色分组建议（按影响行数降序）
    by_display: dict[str, list[dict]] = defaultdict(list)
    for c in characters:
        dn = (c.get('display_name') or '').strip()
        if not dn or c.get('is_placeholder'):
            continue
        by_display[dn].append(c)

    duplicate_groups = []
    for dn, members in by_display.items():
        if len(members) < 2:
            continue
        static_members = [m for m in members if not m.get('is_dynamic')]
        member_ids = [int(m['id']) for m in members]
        static_ids = [int(m['id']) for m in static_members]
        st = mention_stats.get(safe_casefold(dn, proj_lang), {})
        impact_rows = int(st.get('row_count', 0))

        # 检查是否已有激活组或暂停组
        active_primaries = {
            validation['active_identity_map'][cid]
            for cid in member_ids
            if cid in validation['active_identity_map']
        }
        paused_hits = [pg for pg in validation['paused_groups'] if set(pg['member_ids']) & set(member_ids)]

        can_group, block_reasons = check_identity_group_eligibility(chars_by_id, member_ids, characters)
        member_modes = {validation['active_policies'].get(mid, 'auto') for mid in member_ids}
        if len(member_modes) > 1:
            can_group = False
            block_reasons = list(block_reasons) + ['组成员的正文策略不一致，请先统一后再建组']
        if len(active_primaries) == 1 and set(validation['active_groups'].get(next(iter(active_primaries)), ())) == set(member_ids):
            status = 'grouped'
            primary_id = next(iter(active_primaries))
        elif paused_hits:
            status = 'paused'
            primary_id = paused_hits[0]['primary_id']
            block_reasons = paused_hits[0]['reasons']
        elif dn in validation['active_distinct_names']:
            status = 'distinct'
            primary_id = None
        else:
            status = 'suggested'
            # 推荐台词数最多的角色作为默认主角色
            primary_id = max(
                static_members or members,
                key=lambda m: (int(m.get('lines_count') or 0), -int(m['id'])),
            )['id']

        duplicate_groups.append({
            'display_name': dn,
            'status': status,
            'primary_id': primary_id,
            'can_group': can_group,
            'block_reasons': block_reasons,
            'impact_rows': impact_rows,
            'samples': st.get('samples', []),
            'members': [
                {
                    'id': int(m['id']),
                    'variable': m.get('variable') or '',
                    'display_name': dn,
                    'cn_name': m.get('cn_name') or '',
                    'keep_original': bool(m.get('keep_original')),
                    'effective_name': effective(m).strip() or dn,
                    'is_dynamic': bool(m.get('is_dynamic')),
                    'aliases': m.get('aliases') or [],
                    'lines_count': int(m.get('lines_count') or 0),
                    'policy_mode': validation['active_policies'].get(int(m['id']), 'auto'),
                    'spoken_samples': spoken_samples.get(m.get('variable') or '', []) or spoken_samples.get(dn, []),
                }
                for m in members
            ],
        })

    # P1-1：若某暂停组因角色改名导致成员显示名已不再相同，仍需保留在 duplicate_groups 中供用户查看与解组
    represented_primaries = {
        g['primary_id'] for g in duplicate_groups if g.get('primary_id') is not None
    }
    for pg in validation['paused_groups']:
        if pg['primary_id'] in represented_primaries:
            continue
        m_list = []
        for mid in pg['member_ids']:
            m = chars_by_id.get(mid)
            if m:
                dn_m = (m.get('display_name') or '').strip()
                m_list.append({
                    'id': int(m['id']),
                    'variable': m.get('variable') or '',
                    'display_name': dn_m,
                    'cn_name': m.get('cn_name') or '',
                    'keep_original': bool(m.get('keep_original')),
                    'effective_name': effective(m).strip() or dn_m,
                    'is_dynamic': bool(m.get('is_dynamic')),
                    'aliases': m.get('aliases') or [],
                    'lines_count': int(m.get('lines_count') or 0),
                    'policy_mode': validation['active_policies'].get(int(m['id']), 'auto'),
                    'spoken_samples': spoken_samples.get(m.get('variable') or '', []) or spoken_samples.get(dn_m, []),
                })
            else:
                m_list.append({
                    'id': int(mid),
                    'variable': '',
                    'display_name': f'（已删除 #{mid}）',
                    'cn_name': '',
                    'keep_original': False,
                    'effective_name': f'#{mid}',
                    'is_dynamic': False,
                    'aliases': [],
                    'lines_count': 0,
                    'policy_mode': 'auto',
                    'spoken_samples': [],
                })
        label = pg.get('display_name') or ' / '.join(dict.fromkeys(m['display_name'] for m in m_list if m['display_name'])) or f"#{pg['primary_id']}"
        duplicate_groups.append({
            'display_name': label,
            'status': 'paused',
            'primary_id': pg['primary_id'],
            'can_group': False,
            'block_reasons': list(pg.get('reasons') or []),
            'impact_rows': 0,
            'samples': [],
            'members': m_list,
        })

    speaker_suggestions.sort(key=lambda x: (-x['mention_rows'], -x['lines_count'], x['id']))
    duplicate_groups.sort(key=lambda x: (
        0 if x['status'] in ('suggested', 'paused') else 1,
        -x['impact_rows'],
        x['display_name'],
    ))
    role_items.sort(key=lambda x: (-x['mention_rows'], -x['lines_count'], x['id']))

    # 汇总共用同一动态显示名变量的动态角色组（与 NameTemplates / _simulate_operations 共用收集口径）
    dyn_by_var = collect_shared_dynamic_groups(characters)

    confirmed_dyn_map: dict[str, dict] = {}
    for sf in surface_forms:
        if sf.get('form_type') == 'shared_dynamic_spelling' and sf.get('auto_link'):
            cid_sf = int(sf.get('character_id') or 0)
            c_sf = chars_by_id.get(cid_sf)
            stored_sf_snap = _parse_snapshot(sf.get('identity_snapshot') or '')
            # 校验 surface_form 身份快照：若主角色已被删除或改名则不再视为有效确认
            if not c_sf or (stored_sf_snap and stored_sf_snap != character_identity_snapshot(c_sf)):
                continue
            confirmed_dyn_map[(sf.get('surface_form') or '').strip()] = sf

    shared_dynamic_groups = []
    for sv, d_members in sorted(dyn_by_var.items()):
        if len(d_members) < 2:
            continue
        ev = evaluate_shared_dynamic_group(
            sv,
            d_members,
            policy_modes=validation['active_policies'],
            distinct_display_names=validation['active_distinct_names'],
        )
        dn = ev['display_name']
        st = mention_stats.get(safe_casefold(dn, proj_lang), {}) if dn and ' / ' not in dn else {}
        block_reasons = list(ev['block_reasons'])
        confirmed_sf = confirmed_dyn_map.get(dn) if (dn and ' / ' not in dn and ev['eligible']) else None
        status = 'confirmed' if confirmed_sf else ('blocked' if block_reasons else 'suggested')
        default_primary = (
            int(confirmed_sf['character_id']) if confirmed_sf
            else max(d_members, key=lambda m: (int(m.get('lines_count') or 0), -int(m['id'])))['id']
        )
        shared_dynamic_groups.append({
            'source_var': sv,
            'display_name': dn,
            'status': status,
            'primary_id': default_primary,
            'can_confirm_spelling': ev['eligible'],
            'allowed_actions': ev['allowed_actions'],
            'block_reasons': block_reasons,
            'has_hidden_state': ev['has_hidden_state'],
            'has_player_input': ev['has_player_input'],
            'impact_rows': int(st.get('row_count', 0)),
            'samples': st.get('samples', []),
            'members': [
                {
                    'id': int(m['id']),
                    'variable': m.get('variable') or '',
                    'display_name': (m.get('display_name') or '').strip(),
                    'cn_name': m.get('cn_name') or '',
                    'keep_original': bool(m.get('keep_original')),
                    'lines_count': int(m.get('lines_count') or 0),
                    'def_file': m.get('def_file') or '',
                    'def_line': int(m.get('def_line') or 0),
                }
                for m in d_members
            ],
        })

    paused_alerts = validation['paused_policies'] + validation['paused_groups']
    for g in duplicate_groups:
        g['pending_rows'] = pending_count('duplicate_name', g['members'])
        g['pending'] = g['status'] == 'suggested' and g['pending_rows'] > 0
    for g in shared_dynamic_groups:
        g['pending_rows'] = pending_count('shared_dynamic_name_ref', g['members'])
        g['pending'] = g['status'] == 'suggested' and g['pending_rows'] > 0
    # 暂停策略仍保留在 paused_alerts 中，按策略或主角色计一次。
    actionable_role_issues = (
        len(speaker_suggestions) + sum(g['pending'] for g in duplicate_groups)
        + sum(g['pending'] for g in shared_dynamic_groups) + len(paused_alerts)
    )
    ruleset_events = db.get_name_ruleset_events(limit=20) if hasattr(db, 'get_name_ruleset_events') else []
    cur_rs_rev = int(meta.get('ruleset_revision') or 1)
    latest_revertible = next(
        (
            e for e in ruleset_events
            if int(e.get('ruleset_revision') or 0) == cur_rs_rev
            and e.get('reverted_event_id') is None
            and (e.get('before_ruleset') or '') in VALID_RULESETS
            and e.get('after_ruleset') == str(meta['ruleset'])
            and e.get('before_ruleset') != e.get('after_ruleset')
        ),
        None,
    )
    role_history = [h for h in history if not _is_pure_ruleset_history(h)]

    return {
        'revision': int(meta['revision']),
        'ruleset': str(meta['ruleset']),
        'ruleset_origin': str(meta.get('ruleset_origin') or 'default'),
        'ruleset_revision': cur_rs_rev,
        'ruleset_events': ruleset_events,
        'latest_revertible_ruleset_event': latest_revertible,
        'project_language': proj_lang,
        'role_issues_count': actionable_role_issues,
        'speaker_suggestions': speaker_suggestions,
        'duplicate_groups': duplicate_groups,
        'shared_dynamic_groups': shared_dynamic_groups,
        'paused_alerts': paused_alerts,
        'roles': role_items,
        'history': role_history,
    }


def _canonical_policy_body(state: dict[str, Any]) -> dict[str, Any]:
    """规范化策略主体（忽略 updated_at 与 ruleset 元数据），用于比对角色策略是否变化。"""
    return {
        'policies': sorted(
            (
                {
                    'character_id': int(r['character_id']),
                    'mode': str(r.get('mode') or 'auto'),
                    'identity_snapshot': str(r.get('identity_snapshot') or ''),
                }
                for r in (state.get('policies') or ())
            ),
            key=lambda x: x['character_id'],
        ),
        'identities': sorted(
            (
                {
                    'character_id': int(r['character_id']),
                    'primary_id': int(r['primary_id']),
                    'identity_snapshot': str(r.get('identity_snapshot') or ''),
                }
                for r in (state.get('identities') or ())
            ),
            key=lambda x: (x['primary_id'], x['character_id']),
        ),
        'distinct': sorted(
            (
                {
                    'display_name': str(r.get('display_name') or ''),
                    'member_signature': str(r.get('member_signature') or ''),
                }
                for r in (state.get('distinct') or ())
            ),
            key=lambda x: x['display_name'],
        ),
        'surface_forms': sorted(
            (
                {
                    'character_id': int(r.get('character_id') or 0),
                    'lang': str(r.get('lang') or 'und'),
                    'surface_form': str(r.get('surface_form') or ''),
                    'form_type': str(r.get('form_type') or 'alias'),
                    'auto_link': int(bool(r.get('auto_link', 1))),
                    'confirmed_source': str(r.get('confirmed_source') or 'manual'),
                    'custom_cn_name': str(r.get('custom_cn_name') or ''),
                    'identity_snapshot': str(r.get('identity_snapshot') or '{}'),
                }
                for r in (state.get('surface_forms') or ())
            ),
            key=lambda x: (x['character_id'], x['surface_form'], x['form_type'], x['lang']),
        ),
    }


def _policy_body_only(state: dict[str, Any]) -> dict[str, Any]:
    return _canonical_policy_body(state)


def _is_pure_ruleset_history(entry: dict[str, Any]) -> bool:
    try:
        before = json.loads(entry.get('before_snapshot') or '{}')
        after = json.loads(entry.get('after_snapshot') or '{}')
    except (TypeError, ValueError):
        return False
    if not isinstance(before, dict) or not isinstance(after, dict):
        return False
    return _policy_body_only(before) == _policy_body_only(after) and before.get('ruleset') != after.get('ruleset')


def _snapshot_policy_state(db) -> dict[str, Any]:
    meta = db.get_name_policy_meta()
    return {
        'ruleset': meta['ruleset'],
        'ruleset_origin': meta.get('ruleset_origin') or '',
        'ruleset_revision': int(meta.get('ruleset_revision') or 1),
        'policies': db.get_name_mention_policies(),
        'identities': db.get_name_identity_members(),
        'distinct': db.get_name_identity_distinct(),
        'surface_forms': db.get_name_surface_forms() if hasattr(db, 'get_name_surface_forms') else [],
    }


def _simulate_operations(
    characters: list[dict],
    state: dict[str, Any],
    operations: list[dict],
) -> tuple[dict[str, Any], list[str], list[str]]:
    """在内存副本上校验并模拟一组策略操作，返回 (next_state, summary_lines, conflicts)。"""
    chars_by_id = {int(c['id']): c for c in characters if c.get('id')}
    policies_map = {int(r['character_id']): dict(r) for r in state['policies']}
    identities_map = {int(r['character_id']): dict(r) for r in state['identities']}
    distinct_map = {str(r['display_name']): dict(r) for r in state['distinct']}
    surface_list = [dict(r) for r in (state.get('surface_forms') or ())]
    ruleset = str(state['ruleset'])
    ruleset_origin = str(state.get('ruleset_origin') or 'default')
    ruleset_revision = int(state.get('ruleset_revision') or 1)
    ruleset_touched = False

    summary: list[str] = []
    conflicts: list[str] = []
    now = _now_iso()

    if not operations:
        conflicts.append('未提供任何策略修改项')

    for op_item in operations:
        op = op_item.get('op')
        if op == 'set_policy':
            cid = int(op_item.get('character_id') or 0)
            mode = str(op_item.get('mode') or 'auto')
            if mode not in VALID_POLICY_MODES:
                conflicts.append(f'不支持的角色策略：{mode}')
                continue
            c = chars_by_id.get(cid)
            if not c:
                conflicts.append(f'角色 #{cid} 不存在')
                continue
            if c.get('is_placeholder') or not (c.get('display_name') or '').strip():
                conflicts.append(f'角色 #{cid} 无有效显示名，无法设置策略')
                continue
            dn = c['display_name'].strip()
            # P1-1 / P3-1：仅对当前有效（未暂停）的同名组自动同步策略；
            # 已暂停组绝不隐式传播策略，允许单独修改或先解除分组。
            target_ids = [cid]
            cur_val = validate_policies(
                characters,
                list(policies_map.values()),
                list(identities_map.values()),
                list(distinct_map.values()),
            )
            active_primary = cur_val['active_identity_map'].get(cid)
            if active_primary is not None:
                grp_members = sorted(
                    m for m in cur_val['active_groups'].get(active_primary, ())
                    if m in chars_by_id
                )
                if len(grp_members) >= 2:
                    target_ids = grp_members

            for tid in target_ids:
                tc = chars_by_id[tid]
                if mode == 'auto' and op_item.get('confirm_auto') is not True:
                    policies_map.pop(tid, None)
                else:
                    policies_map[tid] = {
                        'character_id': tid,
                        'mode': mode,
                        'identity_snapshot': json.dumps(character_identity_snapshot(tc), ensure_ascii=False, sort_keys=True),
                        'updated_at': now,
                    }

            if mode == 'auto' and op_item.get('confirm_auto') is True:
                summary.append(f'确认「{dn}」使用自动判断（{len(target_ids)} 个变量），不再重复提示称呼策略，歧义用法仍逐句核对')
            elif mode == 'auto':
                if len(target_ids) > 1:
                    summary.append(f'将同名组「{dn}」（共 {len(target_ids)} 个变量）统一恢复为自动策略')
                else:
                    summary.append(f'恢复「{dn}」为自动策略')
            else:
                mode_label = {'speaker_only': '正文不关联', 'proper': '优先按人名识别', 'review': '逐句确认'}[mode]
                if len(target_ids) > 1:
                    summary.append(f'将同名组「{dn}」（共 {len(target_ids)} 个变量）统一设为{mode_label}')
                else:
                    summary.append(f'将「{dn}」设为{mode_label}')
        elif op == 'set_identity_group':
            primary_id = int(op_item.get('primary_id') or 0)
            member_ids = sorted({int(x) for x in (op_item.get('member_ids') or []) if int(x) > 0})
            if primary_id not in member_ids:
                conflicts.append('主角色必须包含在成员列表中')
                continue
            ok, reasons = check_identity_group_eligibility(chars_by_id, member_ids, characters)
            if not ok:
                conflicts.extend(reasons)
                continue
            member_modes = {
                str((policies_map.get(mid) or {}).get('mode') or 'auto')
                for mid in member_ids
            }
            if len(member_modes) > 1:
                conflicts.append('组成员的正文策略不一致，请先统一后再建组')
                continue
            # 检查成员是否已在其他冲突组
            for mid in member_ids:
                existing = identities_map.get(mid)
                if existing and int(existing['primary_id']) != primary_id:
                    other_primary = int(existing['primary_id'])
                    other_members = [k for k, v in identities_map.items() if int(v['primary_id']) == other_primary]
                    if set(other_members) != set(member_ids):
                        conflicts.append(f'角色 #{mid} 已属于其他同名组，请先解组')
                        break
            else:
                dn = chars_by_id[primary_id]['display_name'].strip()
                distinct_map.pop(dn, None)
                # 清理该 primary 旧成员再写入完整成员集合
                for k in [k for k, v in identities_map.items() if int(v['primary_id']) == primary_id]:
                    identities_map.pop(k, None)
                for mid in member_ids:
                    identities_map[mid] = {
                        'character_id': mid,
                        'primary_id': primary_id,
                        'identity_snapshot': json.dumps(
                            character_identity_snapshot(chars_by_id[mid]), ensure_ascii=False, sort_keys=True
                        ),
                        'updated_at': now,
                    }
                summary.append(f'确认同名组「{dn}」（主角色 #{primary_id}，共 {len(member_ids)} 个变量）')
        elif op == 'ungroup_identity':
            primary_id = int(op_item.get('primary_id') or 0)
            member_id = int(op_item.get('character_id') or 0)
            if member_id and not primary_id:
                row = identities_map.get(member_id)
                if row:
                    primary_id = int(row['primary_id'])
            group_members = [k for k, v in identities_map.items() if int(v['primary_id']) == primary_id]
            if not group_members:
                conflicts.append(f'未找到同名组 #{primary_id or member_id}')
                continue
            if member_id and member_id != primary_id and len(group_members) > 2:
                identities_map.pop(member_id, None)
                summary.append(f'将角色 #{member_id} 移出同名组 #{primary_id}')
            else:
                for k in group_members:
                    identities_map.pop(k, None)
                dn = (chars_by_id.get(primary_id, {}).get('display_name') or str(primary_id)).strip()
                summary.append(f'解除同名组「{dn}」')
        elif op == 'mark_distinct':
            dn = str(op_item.get('display_name') or '').strip()
            member_ids = sorted({int(x) for x in (op_item.get('member_ids') or []) if int(x) > 0})
            if not dn or len(member_ids) < 2:
                conflicts.append('标记不同人需要至少 2 个同名角色')
                continue
            # 若存在对应同名组则先移除
            for mid in member_ids:
                identities_map.pop(mid, None)
            distinct_map[dn] = {
                'display_name': dn,
                'member_signature': _member_signature(chars_by_id, member_ids),
                'updated_at': now,
            }
            summary.append(f'将同名角色「{dn}」标为不同人（逐句判断）')
        elif op == 'clear_distinct':
            dn = str(op_item.get('display_name') or '').strip()
            distinct_map.pop(dn, None)
            summary.append(f'清除「{dn}」的不同人标记')
        elif op == 'set_shared_dynamic_spelling':
            primary_id = int(op_item.get('primary_id') or 0)
            spelling = str(op_item.get('surface_form') or op_item.get('display_name') or '').strip()
            c = chars_by_id.get(primary_id)
            if not c or not spelling:
                conflicts.append('请指定有效的主角色与正文拼写')
                continue
            src_var = (c.get('dynamic_source_var') or '').strip()
            if not c.get('is_dynamic') or not src_var:
                conflicts.append(f'角色 #{primary_id} 不是带共享变量的动态角色')
                continue
            # 与 build_role_report / NameTemplates 共用同一 collect_shared_dynamic_groups + evaluate_shared_dynamic_group，
            # 绝不过滤 speaker_only，防止通过直接 API 为策略不一致/多真实名/玩家输入/作用域冲突/已标不同人的组生效
            sim_val = validate_policies(
                characters,
                list(policies_map.values()),
                list(identities_map.values()),
                list(distinct_map.values()),
            )
            group_members = collect_shared_dynamic_groups(characters).get(src_var, [])
            ev = evaluate_shared_dynamic_group(
                src_var,
                group_members,
                policy_modes=sim_val['active_policies'],
                distinct_display_names=sim_val['active_distinct_names'],
            )
            if not ev['eligible']:
                conflicts.extend(ev['block_reasons'])
                continue
            if str(primary_id) not in ev['member_ids']:
                conflicts.append(f'角色 #{primary_id} 不属于有效的共用动态变量组 {src_var}')
                continue
            if spelling != ev['display_name']:
                conflicts.append(f"正文拼写「{spelling}」与动态组当前显示名「{ev['display_name']}」不一致")
                continue
            surface_list = [
                sf for sf in surface_list
                if not (sf.get('form_type') == 'shared_dynamic_spelling' and sf.get('surface_form') == spelling)
            ]
            surface_list.append({
                'character_id': primary_id,
                'lang': 'und',
                'surface_form': spelling,
                'form_type': 'shared_dynamic_spelling',
                'auto_link': 1,
                'confirmed_source': 'manual',
                'custom_cn_name': '',
                'identity_snapshot': json.dumps(character_identity_snapshot(c), ensure_ascii=False, sort_keys=True),
                'updated_at': now,
            })
            summary.append(f'确认动态角色共用正文拼写「{spelling}」（绑定到 #{primary_id}，独立变量与导出不变）')
        elif op == 'clear_shared_dynamic_spelling':
            spelling = str(op_item.get('surface_form') or op_item.get('display_name') or '').strip()
            surface_list = [
                sf for sf in surface_list
                if not (sf.get('form_type') == 'shared_dynamic_spelling' and sf.get('surface_form') == spelling)
            ]
            summary.append(f'撤销动态角色共用正文拼写「{spelling}」确认')
        elif op == 'set_ruleset':
            rs = str(op_item.get('ruleset') or '')
            if rs not in VALID_RULESETS:
                conflicts.append(f'不支持的规则版本：{rs}')
                continue
            ruleset = rs
            ruleset_origin = 'user'
            ruleset_touched = True
            summary.append(f'切换规则版本为 {rs}')
        elif op == 'reset_ruleset_auto':
            ruleset = RULESET_V3
            ruleset_origin = 'default'
            ruleset_touched = True
            summary.append(f'恢复自动跟随默认规则（{RULESET_V3}）')
        else:
            conflicts.append(f'未知策略操作：{op}')

    next_state = {
        'ruleset': ruleset,
        'ruleset_origin': ruleset_origin,
        'ruleset_revision': ruleset_revision + (1 if ruleset_touched else 0),
        '_ruleset_touched': ruleset_touched,
        'policies': sorted(policies_map.values(), key=lambda r: int(r['character_id'])),
        'identities': sorted(identities_map.values(), key=lambda r: int(r['character_id'])),
        'distinct': sorted(distinct_map.values(), key=lambda r: str(r['display_name'])),
        'surface_forms': sorted(
            surface_list,
            key=lambda r: (int(r.get('character_id', 0)), str(r.get('surface_form', '')), str(r.get('form_type', ''))),
        ),
    }
    return next_state, summary, conflicts


def _build_templates_from_state(
    characters: list[dict],
    state: dict[str, Any],
    *,
    language_config=None,
) -> NameTemplates:
    val = validate_policies(characters, state['policies'], state['identities'], state['distinct'])
    return NameTemplates(
        characters,
        policies=val['active_policies'],
        identity_map=val['active_identity_map'],
        distinct_display_names=val['active_distinct_names'],
        ruleset=state['ruleset'],
        language_config=language_config,
        surface_forms=state.get('surface_forms') or [],
    )


def _compute_impact(
    characters: list[dict],
    rows: list[dict],
    before_state: dict[str, Any],
    after_state: dict[str, Any],
    *,
    language_config=None,
    collect_diffs: bool = False,
) -> dict[str, Any]:
    before_names = _build_templates_from_state(characters, before_state, language_config=language_config)
    after_names = _build_templates_from_state(characters, after_state, language_config=language_config)

    from services.name_review import ReviewEvidence, _suggestions
    before_review = ReviewEvidence(before_names, _suggestions(before_names, rows)[0])
    after_review = ReviewEvidence(after_names, _suggestions(after_names, rows)[0])

    affected_rows = 0
    source_refreshed = 0
    historical_bound_count = 0
    historical_bound_warnings: list[dict] = []
    samples: list[dict] = []
    template_diffs: list[tuple[str, int, str, str, str]] = []
    impact_hasher = hashlib.sha256()

    for r in rows:
        orig = r['original']
        kind = r.get('kind', 'dialogue')
        fpath = r.get('file', '')
        lbl = r.get('label', '')
        rkey = f"{kind}-{r['id']}"
        b_an = before_names.analyze(orig, include_unknown=False, kind=kind, file_path=fpath, label=lbl, row_key=rkey)
        a_an = after_names.analyze(orig, include_unknown=False, kind=kind, file_path=fpath, label=lbl, row_key=rkey)
        b_src = b_an['source_template']
        a_src = a_an['source_template']
        b_unres = [(u['start'], u['end'], u['reason_code'], u['effective_candidates']) for u in b_an['unresolved_spans']]
        a_unres = [(u['start'], u['end'], u['reason_code'], u['effective_candidates']) for u in a_an['unresolved_spans']]

        editable = not r.get('dst') and not r.get('_decisions') and not int(r.get('reviewed') or 0)
        if collect_diffs and editable and b_src != a_src:
            old_src = r.get('src') or ''
            if a_src != old_src:
                table = 'dialogues' if kind == 'dialogue' else 'ui_texts'
                template_diffs.append((table, int(r['id']), orig, old_src, a_src))

        # P2-3：独立维护历史绑定真实总数，仅样例列表限制 20 条
        is_hist_warn = False
        if r['dst']:
            bound_ids = set(TOKEN.findall(r['dst']))
            if bound_ids & after_names.speaker_only_ids and not (bound_ids & before_names.speaker_only_ids):
                is_hist_warn = True
                historical_bound_count += 1
                if len(historical_bound_warnings) < 20:
                    historical_bound_warnings.append({
                        'key': f"{r['kind']}-{r['id']}",
                        'original': orig[:140],
                        'raw': (r.get('raw') or '')[:140],
                        'bound_ids': sorted(map(int, bound_ids & after_names.speaker_only_ids)),
                        'note': '已有译文与该角色的关联仍会保留，请核对是否需要解除',
                    })

        is_affected = (b_src != a_src or b_unres != a_unres)
        if not is_affected and editable:
            is_affected = before_review.resolve(r, b_an) != after_review.resolve(r, a_an)
        if is_affected:
            affected_rows += 1
            if editable and b_src != a_src and (r.get('src') or '') != a_src:
                source_refreshed += 1
            if len(samples) < 10:
                samples.append({
                    'key': f"{r['kind']}-{r['id']}",
                    'kind': r['kind'],
                    'original': orig[:160],
                    'raw': (r.get('raw') or '')[:160],
                    'before_source': b_src,
                    'after_source': a_src,
                    'before_unresolved': len(b_unres),
                    'after_unresolved': len(a_unres),
                })

        # P2-2：把受影响行与历史绑定行的稳定状态纳入摘要，避免预览后文本变化仍被旧摘要应用
        if is_affected or is_hist_warn:
            impact_hasher.update(json.dumps([
                r['kind'], r['id'], orig, r.get('raw') or '',
                r.get('src') or '', r.get('dst') or '', int(r.get('reviewed') or 0),
                b_src, a_src, b_unres, a_unres, is_hist_warn,
            ], ensure_ascii=False, sort_keys=True).encode('utf-8'))

    impact_hasher.update(
        f'|tot={len(rows)}|aff={affected_rows}|ref={source_refreshed}|hist={historical_bound_count}'.encode('utf-8')
    )

    out = {
        'affected_rows': affected_rows,
        'source_refreshed': source_refreshed,
        'historical_bound_warnings': historical_bound_warnings,
        'historical_bound_count': historical_bound_count,
        'samples': samples,
        'impact_digest': impact_hasher.hexdigest(),
    }
    if collect_diffs:
        out['_template_diffs'] = template_diffs
    return out


def _read_db_stamp(db):
    with db._lock:
        if db._conn is None:
            db.connect()
        return db._review_stamp(True, True)


def _preview_policy_changes_internal(db, operations: list[dict], *, collect_diffs: bool = False) -> tuple[dict[str, Any], dict[str, Any]]:
    characters = db.get_characters()
    meta = db.get_name_policy_meta()
    before_state = _snapshot_policy_state(db)
    after_state, summary, conflicts = _simulate_operations(characters, before_state, operations)

    lang_cfg = db.build_language_config() if hasattr(db, 'build_language_config') else None
    impact = (
        _compute_impact(
            characters, db._review_rows(True), before_state, after_state,
            language_config=lang_cfg, collect_diffs=collect_diffs,
        )
        if not conflicts
        else {
            'affected_rows': 0,
            'source_refreshed': 0,
            'historical_bound_warnings': [],
            'historical_bound_count': 0,
            'samples': [],
            'impact_digest': '',
        }
    )
    diffs = impact.pop('_template_diffs', [])
    char_snaps = {str(c['id']): character_identity_snapshot(c) for c in characters}
    digest = _digest({
        'revision': int(meta['revision']),
        'before_state': before_state,
        'operations': operations,
        'char_snaps': char_snaps,
        'impact_digest': impact.get('impact_digest', ''),
    })
    preview = {
        'revision': int(meta['revision']),
        'summary': '；'.join(summary),
        'summary_items': summary,
        'conflicts': conflicts,
        'can_apply': len(conflicts) == 0,
        'impact': impact,
        'digest': digest,
    }
    ctx = {
        'before_state': before_state,
        'after_state': after_state,
        'char_snaps': char_snaps,
        'template_diffs': diffs,
    }
    return preview, ctx


def _prepared_policy(db, kind, arg):
    """复用预览时的模板差异。连接、库版本或请求改变后重新计算；落库前仍校验摘要和版本。"""
    import copy
    with db._lock:
        stamp = _read_db_stamp(db)
        key = (stamp, db._conn.total_changes, kind, _digest(arg))
        cached = getattr(db, '_prepared_policy', None)
    if cached and cached[0] == key:
        return cached[1]
    compute = _preview_policy_changes_internal if kind == 'apply' else _preview_policy_undo_internal
    result = compute(db, copy.deepcopy(arg), collect_diffs=True)
    with db._lock:
        if db._conn and _read_db_stamp(db) == stamp and db._conn.total_changes == key[1]:
            if kind == 'undo' and arg is None and result[0].get('history_id'):
                key = (*key[:-1], _digest(result[0]['history_id']))
            db._prepared_policy = (key, result)
    return result


def preview_policy_changes(db, operations: list[dict]) -> dict[str, Any]:
    """预览项目策略/同名组变更的影响行数、样例、历史绑定预警与并发摘要。"""
    import copy
    preview, _ = _prepared_policy(db, 'apply', operations)
    return copy.deepcopy(preview)


def _write_policy_state(
    db,
    state: dict[str, Any],
    *,
    action: str,
    summary: str,
    before_state: dict[str, Any],
    char_snaps: dict,
    ruleset_trigger: str = 'user',
    reverted_event_id: int | None = None,
    template_diffs: list | None = None,
) -> int:
    """在当前事务内写入策略状态，独立记录规则事件与角色策略历史，并仅更新发生变化的来源模板。"""
    now = _now_iso()
    conn = db._conn
    row_meta = conn.execute(
        'SELECT revision, ruleset, ruleset_origin, ruleset_revision FROM name_policy_meta WHERE id=1'
    ).fetchone()
    cur_rev = int(row_meta[0])
    cur_ruleset = str(row_meta[1] or RULESET_V3)
    cur_origin = str(row_meta[2] or '')
    cur_rs_rev = int(row_meta[3] or 1)
    new_rev = cur_rev + 1

    clean_state = {k: v for k, v in state.items() if not k.startswith('_')}
    clean_before = {k: v for k, v in before_state.items() if not k.startswith('_')}
    ruleset_touched = bool(state.get('_ruleset_touched')) or (
        clean_state['ruleset'] != cur_ruleset
        or (clean_state.get('ruleset_origin') and clean_state.get('ruleset_origin') != cur_origin)
    )
    policy_body_changed = (_policy_body_only(clean_state) != _policy_body_only(clean_before))
    write_role_history = policy_body_changed or action in ('undo', 'ungroup_on_rename')

    if write_role_history:
        conn.execute(
            'INSERT INTO name_policy_history (revision, action, summary, before_snapshot, after_snapshot, char_snapshot, created_at) '
            'VALUES (?, ?, ?, ?, ?, ?, ?)',
            (
                new_rev,
                action,
                summary,
                json.dumps(clean_before, ensure_ascii=False, sort_keys=True),
                json.dumps(clean_state, ensure_ascii=False, sort_keys=True),
                json.dumps(char_snaps, ensure_ascii=False, sort_keys=True),
                now,
            ),
        )

    new_rs_rev = cur_rs_rev
    new_origin = clean_state.get('ruleset_origin') or cur_origin or 'default'
    if ruleset_touched:
        new_rs_rev = cur_rs_rev + 1
        conn.execute(
            'INSERT INTO name_ruleset_events '
            '(before_ruleset, after_ruleset, before_origin, after_origin, ruleset_revision, trigger, summary, reverted_event_id, created_at) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (
                cur_ruleset,
                clean_state['ruleset'],
                cur_origin or 'default',
                new_origin,
                new_rs_rev,
                ruleset_trigger,
                summary or f"切换规则版本为 {clean_state['ruleset']}",
                reverted_event_id,
                now,
            ),
        )

    if write_role_history or action == 'apply':
        conn.execute('DELETE FROM name_mention_policy')
        if clean_state['policies']:
            conn.executemany(
                'INSERT INTO name_mention_policy (character_id, mode, identity_snapshot, updated_at) VALUES (?, ?, ?, ?)',
                [(int(r['character_id']), r['mode'], r['identity_snapshot'], r.get('updated_at') or now)
                 for r in clean_state['policies']],
            )

        conn.execute('DELETE FROM name_identity_member')
        if clean_state['identities']:
            conn.executemany(
                'INSERT INTO name_identity_member (character_id, primary_id, identity_snapshot, updated_at) VALUES (?, ?, ?, ?)',
                [(int(r['character_id']), int(r['primary_id']), r['identity_snapshot'], r.get('updated_at') or now)
                 for r in clean_state['identities']],
            )

        conn.execute('DELETE FROM name_identity_distinct')
        if clean_state['distinct']:
            conn.executemany(
                'INSERT INTO name_identity_distinct (display_name, member_signature, updated_at) VALUES (?, ?, ?)',
                [(r['display_name'], r['member_signature'], r.get('updated_at') or now)
                 for r in clean_state['distinct']],
            )

        if 'surface_forms' in clean_state:
            conn.execute('DELETE FROM name_surface_forms')
            if clean_state['surface_forms']:
                conn.executemany(
                    """INSERT INTO name_surface_forms
                       (character_id, lang, surface_form, form_type, auto_link,
                        confirmed_source, custom_cn_name, identity_snapshot, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    [(
                        int(r['character_id']),
                        r.get('lang') or 'und',
                        r['surface_form'],
                        r.get('form_type') or 'alias',
                        int(bool(r.get('auto_link', 1))),
                        r.get('confirmed_source') or 'manual',
                        r.get('custom_cn_name') or '',
                        r.get('identity_snapshot') or '{}',
                        r.get('updated_at') or now,
                    ) for r in clean_state['surface_forms']],
                )

    conn.execute(
        'UPDATE name_policy_meta SET revision=?, ruleset=?, ruleset_origin=?, ruleset_revision=?, updated_at=? WHERE id=1',
        (new_rev, clean_state['ruleset'], new_origin, new_rs_rev, now),
    )
    # 失效内存模板，并仅更新实际发生变化的未人工锁定来源模板
    db._templates = None
    db._review_epoch += 1
    if template_diffs is not None and hasattr(db, '_apply_template_diffs_conn'):
        db._apply_template_diffs_conn(conn, template_diffs)
    elif hasattr(db, 'compute_template_diffs') and hasattr(db, '_apply_template_diffs_conn'):
        after_names = db.name_templates()
        raw_rows = db._review_rows(True)
        diffs = db.compute_template_diffs(after_names, raw_rows)
        db._apply_template_diffs_conn(conn, diffs)
    else:
        for table, kind in (('dialogues', 'dialogue'), ('ui_texts', 'ui')):
            conn.execute(
                f"UPDATE {table} SET original_template=name_source_ctx_row(original_text, ?, file_path, label, id) "
                "WHERE translated_template='' AND name_reviewed=0",
                (kind,),
            )
    return new_rev


def apply_policy_changes(db, operations: list[dict], digest: str) -> dict[str, Any]:
    """锁外校验摘要并计算模板差异，再在极短独占写事务内校验快照并应用策略变更。"""
    if not digest:
        raise ValueError('缺少预览摘要，请先预览再确认应用')
    stamp_before = _read_db_stamp(db)
    preview, ctx = _prepared_policy(db, 'apply', operations)
    if preview['conflicts']:
        raise ValueError('；'.join(preview['conflicts']))
    if preview['digest'] != digest:
        raise ValueError('项目状态或策略已变化，请重新预览后再应用')

    with db.exclusive_transaction():
        if db._review_stamp(True, True) != stamp_before:
            raise ValueError('项目状态或策略已变化，请重新预览后再应用')
        meta = db.get_name_policy_meta()
        if int(meta['revision']) != int(preview['revision']):
            raise ValueError('项目状态或策略已变化，请重新预览后再应用')
        new_rev = _write_policy_state(
            db,
            ctx['after_state'],
            action='apply',
            summary=preview['summary'],
            before_state=ctx['before_state'],
            char_snaps=ctx['char_snaps'],
            template_diffs=ctx['template_diffs'],
        )
    return {
        'revision': new_rev,
        'summary': preview['summary'],
        'impact': preview['impact'],
    }


def _preview_policy_undo_internal(db, history_id: int | None = None, *, collect_diffs: bool = False) -> tuple[dict[str, Any], dict[str, Any]]:
    hist = db.get_name_policy_history(limit=50)
    role_hist = [h for h in hist if not _is_pure_ruleset_history(h)]
    if history_id is not None:
        raw_target = next((h for h in hist if h['id'] == history_id), None)
        if raw_target and _is_pure_ruleset_history(raw_target):
            return {
                'can_apply': False,
                'conflicts': ['该记录为纯规则版本变更，请使用独立的规则版本回退功能'],
                'summary': '',
                'digest': '',
                'impact': {'affected_rows': 0, 'source_refreshed': 0, 'historical_bound_warnings': [], 'historical_bound_count': 0, 'samples': []},
            }, {}
        target = raw_target
    else:
        target = role_hist[0] if role_hist else None

    if not target:
        return {
            'can_apply': False,
            'conflicts': ['没有可撤销的角色策略历史记录' if history_id is None else f'找不到策略历史记录 #{history_id}'],
            'summary': '',
            'digest': '',
            'impact': {'affected_rows': 0, 'source_refreshed': 0, 'historical_bound_warnings': [], 'historical_bound_count': 0, 'samples': []},
        }, {}

    meta = db.get_name_policy_meta()
    characters = db.get_characters()
    cur_snaps = {str(c['id']): character_identity_snapshot(c) for c in characters}
    saved_snaps = json.loads(target['char_snapshot'] or '{}')
    before_raw = json.loads(target['before_snapshot'] or '{}')
    after_raw = json.loads(target.get('after_snapshot') or '{}')
    current_state = _snapshot_policy_state(db)

    # 关键解耦：保留当前 ruleset / ruleset_origin / ruleset_revision，仅恢复角色策略部分
    target_state = {
        'ruleset': current_state['ruleset'],
        'ruleset_origin': current_state['ruleset_origin'],
        'ruleset_revision': current_state['ruleset_revision'],
        '_ruleset_touched': False,
        'policies': before_raw.get('policies') or [],
        'identities': before_raw.get('identities') or [],
        'distinct': before_raw.get('distinct') or [],
        'surface_forms': before_raw.get('surface_forms') or [],
    }

    conflicts: list[str] = []
    # 拒绝直接撤销较早历史（后续已有其他角色策略变更会静默被抹除），同时允许后续独立规则切换后仍可撤销最近一条角色策略
    if isinstance(after_raw, dict) and _canonical_policy_body(after_raw) != _canonical_policy_body(current_state):
        conflicts.append('后续已发生其他角色策略修改，无法直接撤销较早记录')

    # 检查恢复目标状态所涉及的角色是否发生过改名/删除/变更
    referenced_ids: set[int] = set()
    for r in target_state.get('policies', ()):
        referenced_ids.add(int(r['character_id']))
    for r in target_state.get('identities', ()):
        referenced_ids.add(int(r['character_id']))
        referenced_ids.add(int(r['primary_id']))
    for r in target_state.get('surface_forms', ()):
        if r.get('character_id'):
            referenced_ids.add(int(r['character_id']))
    for r in current_state.get('surface_forms', ()):
        if r.get('character_id'):
            referenced_ids.add(int(r['character_id']))
    for cid in sorted(referenced_ids):
        sc = str(cid)
        if sc not in cur_snaps:
            conflicts.append(f'角色 #{cid} 已不存在，无法安全恢复旧策略')
        elif sc in saved_snaps and cur_snaps[sc] != saved_snaps[sc]:
            conflicts.append(f'角色 #{cid} 信息已发生变化，无法安全自动恢复')

    lang_cfg = db.build_language_config() if hasattr(db, 'build_language_config') else None
    impact = (
        _compute_impact(
            characters, db._review_rows(True), current_state, target_state,
            language_config=lang_cfg, collect_diffs=collect_diffs,
        )
        if not conflicts
        else {'affected_rows': 0, 'source_refreshed': 0, 'historical_bound_warnings': [], 'historical_bound_count': 0, 'samples': [], 'impact_digest': ''}
    )
    diffs = impact.pop('_template_diffs', [])
    digest = _digest({
        'undo_id': target['id'],
        'revision': int(meta['revision']),
        'current_state': current_state,
        'cur_snaps': cur_snaps,
        'impact_digest': impact.get('impact_digest', ''),
    })
    preview = {
        'history_id': target['id'],
        'revision': int(meta['revision']),
        'summary': f"撤销：{target['summary']}",
        'conflicts': conflicts,
        'can_apply': len(conflicts) == 0,
        'impact': impact,
        'digest': digest,
    }
    ctx = {
        'current_state': current_state,
        'target_state': target_state,
        'char_snaps': cur_snaps,
        'template_diffs': diffs,
    }
    return preview, ctx


def preview_policy_undo(db, history_id: int | None = None) -> dict[str, Any]:
    """预览撤销指定（或最近一条）角色策略变更。

    严格排除 ruleset 及其来源：普通角色撤销始终按当前生效规则计算影响，
    纯规则历史从角色撤销列表中跳过，旧混合历史仅撤销角色策略部分。
    """
    import copy
    preview, _ = _prepared_policy(db, 'undo', history_id)
    return copy.deepcopy(preview)


def apply_policy_undo(db, history_id: int | None, digest: str) -> dict[str, Any]:
    """锁外校验摘要并计算模板差异，再在极短独占写事务内撤销角色策略变更（绝不覆盖当前规则版本与来源）。"""
    if not digest:
        raise ValueError('缺少撤销预览摘要，请先预览再确认')
    stamp_before = _read_db_stamp(db)
    preview, ctx = _prepared_policy(db, 'undo', history_id)
    if preview['conflicts']:
        raise ValueError('；'.join(preview['conflicts']))
    if preview['digest'] != digest:
        raise ValueError('项目状态已变化，请重新预览撤销')

    with db.exclusive_transaction():
        if db._review_stamp(True, True) != stamp_before:
            raise ValueError('项目状态已变化，请重新预览撤销')
        meta = db.get_name_policy_meta()
        if int(meta['revision']) != int(preview['revision']):
            raise ValueError('项目状态已变化，请重新预览撤销')
        new_rev = _write_policy_state(
            db,
            ctx['target_state'],
            action='undo',
            summary=preview['summary'],
            before_state=ctx['current_state'],
            char_snaps=ctx['char_snaps'],
            template_diffs=ctx['template_diffs'],
        )
    return {
        'revision': new_rev,
        'summary': preview['summary'],
        'impact': preview['impact'],
    }


def _preview_ruleset_revert_internal(db, event_id: int | None = None, *, collect_diffs: bool = False) -> tuple[dict[str, Any], dict[str, Any]]:
    events = db.get_name_ruleset_events(limit=50) if hasattr(db, 'get_name_ruleset_events') else []
    meta = db.get_name_policy_meta()
    cur_ruleset = str(meta['ruleset'])
    cur_rs_rev = int(meta.get('ruleset_revision') or 1)
    empty_impact = {
        'affected_rows': 0, 'source_refreshed': 0,
        'historical_bound_warnings': [], 'historical_bound_count': 0, 'samples': [], 'impact_digest': '',
    }

    if not events:
        return {
            'event_id': None, 'can_apply': False,
            'conflicts': ['没有可回退的规则版本记录'], 'summary': '', 'digest': '',
            'impact': empty_impact,
        }, {}
    target = next((e for e in events if e['id'] == event_id), None) if event_id is not None else events[0]
    if not target:
        return {
            'event_id': event_id, 'can_apply': False,
            'conflicts': [f'找不到规则事件 #{event_id}'], 'summary': '', 'digest': '',
            'impact': empty_impact,
        }, {}

    conflicts: list[str] = []
    if target.get('reverted_event_id') is not None:
        conflicts.append('该记录本身是回退事件，不可再次回退')
    if int(target.get('ruleset_revision') or 0) != cur_rs_rev:
        conflicts.append('后续已发生其他规则版本修改，拒绝回退旧规则事件')
    if target.get('after_ruleset') != cur_ruleset:
        conflicts.append('当前生效规则与事件后值不一致，请刷新后确认')
    restore_ruleset = str(target.get('before_ruleset') or '')
    if restore_ruleset not in VALID_RULESETS:
        conflicts.append(f'无法恢复无效的规则版本：{restore_ruleset}')

    current_state = _snapshot_policy_state(db)
    after_state = {
        **current_state,
        'ruleset': restore_ruleset or cur_ruleset,
        'ruleset_origin': 'user',
        'ruleset_revision': cur_rs_rev + 1,
        '_ruleset_touched': True,
    }
    characters = db.get_characters()
    lang_cfg = db.build_language_config() if hasattr(db, 'build_language_config') else None
    impact = (
        _compute_impact(
            characters, db._review_rows(True), current_state, after_state,
            language_config=lang_cfg, collect_diffs=collect_diffs,
        )
        if not conflicts else empty_impact
    )
    diffs = impact.pop('_template_diffs', [])
    summary = f"回退规则版本：{cur_ruleset} → {restore_ruleset}（并锁定为用户选择）"
    digest = _digest({
        'revert_event_id': target['id'],
        'ruleset_revision': cur_rs_rev,
        'cur_ruleset': cur_ruleset,
        'restore_ruleset': restore_ruleset,
        'impact_digest': impact.get('impact_digest', ''),
    })
    preview = {
        'event_id': target['id'],
        'before_ruleset': cur_ruleset,
        'after_ruleset': restore_ruleset,
        'ruleset_revision': cur_rs_rev,
        'summary': summary,
        'conflicts': conflicts,
        'can_apply': len(conflicts) == 0,
        'impact': impact,
        'digest': digest,
    }
    ctx = {
        'current_state': current_state,
        'after_state': after_state,
        'char_snaps': {str(c['id']): character_identity_snapshot(c) for c in characters},
        'template_diffs': diffs,
    }
    return preview, ctx


def preview_ruleset_revert(db, event_id: int | None = None) -> dict[str, Any]:
    """预览独立的规则版本回退（仅比较规则修订与事件后值，不动角色策略，回退后锁定旧规则）。"""
    preview, _ = _preview_ruleset_revert_internal(db, event_id, collect_diffs=False)
    return preview


def apply_ruleset_revert(db, event_id: int | None, digest: str) -> dict[str, Any]:
    """锁外校验摘要并计算模板差异，再在极短独占写事务内回退规则版本并锁定为 user。"""
    if not digest:
        raise ValueError('缺少规则回退预览摘要，请先预览再确认')
    stamp_before = _read_db_stamp(db)
    preview, ctx = _preview_ruleset_revert_internal(db, event_id, collect_diffs=True)
    if preview['conflicts']:
        raise ValueError('；'.join(preview['conflicts']))
    if preview['digest'] != digest:
        raise ValueError('规则或项目状态已变化，请重新预览回退')

    with db.exclusive_transaction():
        if db._review_stamp(True, True) != stamp_before:
            raise ValueError('规则或项目状态已变化，请重新预览回退')
        meta = db.get_name_policy_meta()
        if int(meta.get('ruleset_revision') or 1) != int(preview['ruleset_revision']):
            raise ValueError('规则或项目状态已变化，请重新预览回退')
        new_rev = _write_policy_state(
            db,
            ctx['after_state'],
            action='ruleset_revert',
            summary=preview['summary'],
            before_state=ctx['current_state'],
            char_snaps=ctx['char_snaps'],
            ruleset_trigger='revert',
            reverted_event_id=preview['event_id'],
            template_diffs=ctx['template_diffs'],
        )
    return {
        'revision': new_rev,
        'ruleset': preview['after_ruleset'],
        'ruleset_origin': 'user',
        'ruleset_revision': int(ctx['current_state']['ruleset_revision']) + 1,
        'summary': preview['summary'],
        'impact': preview['impact'],
    }


def check_group_rename_impact(db, character_id: int) -> dict[str, Any]:
    """检查修改角色译名或原名开关时是否涉及已确认同名组及受影响的历史模板行，并返回并发保护摘要。"""
    characters = db.get_characters()
    validation = validate_policies(
        characters,
        db.get_name_mention_policies(),
        db.get_name_identity_members(),
        db.get_name_identity_distinct(),
    )
    policy_rev = int(db.get_name_policy_meta()['revision'])
    cid = int(character_id)
    primary_id = validation['active_identity_map'].get(cid)
    if not primary_id:
        return {
            'in_group': False,
            'primary_id': None,
            'members': [],
            'affected_rows': 0,
            'token_counts': {},
            'policy_revision': policy_rev,
            'digest': '',
        }

    member_ids = validation['active_groups'].get(primary_id, [])
    chars_by_id = {int(c['id']): c for c in characters}
    token_counts: Counter = Counter()
    affected_rows = 0
    member_id_strs = {str(m) for m in member_ids}
    for table in ('dialogues', 'ui_texts'):
        for row in db._conn.execute(
            f"SELECT original_template, translated_template FROM {table} "
            "WHERE original_template!='' OR translated_template!=''"
        ):
            ids_in_row = set(TOKEN.findall((row['original_template'] or '') + (row['translated_template'] or '')))
            hit = ids_in_row & member_id_strs
            if hit:
                affected_rows += 1
                for h in hit:
                    token_counts[int(h)] += 1

    ordered_member_ids = sorted(int(m) for m in member_ids if m in chars_by_id)
    digest = _digest({
        'primary_id': int(primary_id),
        'member_ids': ordered_member_ids,
        'member_states': [
            {
                'id': m,
                'identity': character_identity_snapshot(chars_by_id[m]),
                'cn_name': chars_by_id[m].get('cn_name') or '',
                'keep_original': bool(chars_by_id[m].get('keep_original')),
            }
            for m in ordered_member_ids
        ],
        'policy_revision': policy_rev,
    })

    return {
        'in_group': True,
        'primary_id': primary_id,
        'members': [
            {
                'id': m,
                'variable': chars_by_id[m].get('variable') or '',
                'display_name': chars_by_id[m].get('display_name') or '',
                'cn_name': chars_by_id[m].get('cn_name') or '',
                'keep_original': bool(chars_by_id[m].get('keep_original')),
                'is_primary': m == primary_id,
                'token_rows': int(token_counts.get(m, 0)),
            }
            for m in member_ids if m in chars_by_id
        ],
        'affected_rows': affected_rows,
        'token_counts': dict(token_counts),
        'policy_revision': policy_rev,
        'digest': digest,
    }


def apply_group_rename(
    db,
    character_id: int,
    *,
    cn_name: str | None = None,
    keep_original: bool | None = None,
    group_action: str = 'sync',
    expected_digest: str = '',
    require_digest: bool = False,
) -> dict[str, Any]:
    """在单事务内校验同名组摘要并执行组内改名/原名开关同步，或先解组再仅改单人。"""
    if group_action not in ('sync', 'ungroup'):
        raise ValueError(f'不支持的同名组改名操作：{group_action}')
    if require_digest and not expected_digest:
        raise ValueError('缺少同名组预览摘要，请先确认成员后再提交')
    cid = int(character_id)
    with db._transaction():
        db._conn.execute('BEGIN IMMEDIATE')
        info = check_group_rename_impact(db, cid)
        # P2-1：组已暂停或失效时禁止退化为单人修改；传入预览摘要或要求强制校验时必须严格匹配当前组成员与状态
        if not info['in_group']:
            raise ValueError('该角色当前不属于有效的已确认同名组（可能已暂停或解组），请刷新后重试')
        if (require_digest or expected_digest) and info.get('digest', '') != expected_digest:
            raise ValueError('同名组成员、身份或策略状态已变化，请刷新并重新确认')
        if group_action == 'sync':
            target_ids = [m['id'] for m in info['members']]
        else:
            # 解组（超过 2 人且非主角色则移出单人，否则整组解组）
            primary_id = info['primary_id']
            before_state = _snapshot_policy_state(db)
            characters = db.get_characters()
            after_state, summary, conflicts = _simulate_operations(
                characters,
                before_state,
                [{'op': 'ungroup_identity', 'primary_id': primary_id, 'character_id': cid}],
            )
            if conflicts:
                raise ValueError('；'.join(conflicts))
            char_snaps = {str(c['id']): character_identity_snapshot(c) for c in characters}
            _write_policy_state(
                db, after_state, action='ungroup_on_rename',
                summary='；'.join(summary), before_state=before_state, char_snaps=char_snaps,
            )
            target_ids = [cid]

        for tid in target_ids:
            if cn_name is not None:
                db._conn.execute('UPDATE characters SET cn_name=? WHERE id=?', (cn_name, tid))
            if keep_original is not None:
                db._conn.execute('UPDATE characters SET keep_original=? WHERE id=?', (int(bool(keep_original)), tid))

        db._templates = None
        db._review_epoch += 1
        return {'updated_ids': target_ids, 'group_action': group_action}
