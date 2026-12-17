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
    SPEAKER_LABEL_HINTS,
    TOKEN,
    VALID_POLICY_MODES,
    VALID_RULESETS,
    character_identity_snapshot,
    effective,
    is_anonymous_label,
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
        if mode == 'auto' or mode not in VALID_POLICY_MODES:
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

    # 校验“不同人”决策：只有当前同名静态成员集合签名一致时保持有效
    static_by_name: dict[str, list[int]] = defaultdict(list)
    for c in characters:
        dn = (c.get('display_name') or '').strip()
        if not dn or c.get('is_placeholder') or c.get('is_dynamic'):
            continue
        static_by_name[dn].append(int(c['id']))

    active_distinct_names: set[str] = set()
    for r in (distinct_rows or ()):
        dn = str(r.get('display_name') or '').strip()
        stored_sig = str(r.get('member_signature') or '')
        cur_ids = static_by_name.get(dn, [])
        if len(cur_ids) >= 2 and stored_sig and stored_sig == _member_signature(chars_by_id, cur_ids):
            active_distinct_names.add(dn)

    return {
        'active_policies': active_policies,
        'paused_policies': paused_policies,
        'active_identity_map': active_identity_map,
        'active_groups': active_groups,
        'paused_groups': paused_groups,
        'active_distinct_names': active_distinct_names,
    }


def _collect_mention_stats(characters: list[dict], text_rows: list[dict]) -> dict[str, dict]:
    """按 display_name（casefold）统计正文出现行数、大小写分布与示例句（零模型调用）。"""
    spellings = set()
    for c in characters:
        dn = (c.get('display_name') or '').strip()
        if dn and not c.get('is_placeholder') and not is_anonymous_label(dn):
            spellings.add(dn)
    if not spellings:
        return {}
    from services.name_template import _words
    pat = _words(spellings)
    loose = re.compile(pat.pattern, re.I) if pat else None
    if not loose:
        return {}

    stats: dict[str, dict] = {}
    for dn in spellings:
        cf = dn.casefold()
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
            }

    for r in text_rows:
        orig = r.get('original') or ''
        if not orig:
            continue
        protected = [m.span() for m in PROTECTED.finditer(orig)]
        pos = 0
        seen_in_row: set[str] = set()
        segments = []
        for a, b in protected:
            if pos < a:
                segments.append(orig[pos:a])
            pos = b
        if pos < len(orig):
            segments.append(orig[pos:])

        for seg in segments:
            for m in loose.finditer(seg):
                word = m[0]
                cf = word.casefold()
                st = stats.get(cf)
                if st is None:
                    continue
                st['occurrence_count'] += 1
                if word == st['_canonical']:
                    st['exact'] += 1
                elif word.islower():
                    st['lower'] += 1
                elif word.isupper():
                    st['upper'] += 1
                else:
                    st['other'] += 1
                if cf not in seen_in_row:
                    seen_in_row.add(cf)
                    st['row_count'] += 1
                    if len(st['samples']) < 3:
                        st['samples'].append({
                            'key': f"{r['kind']}-{r['id']}",
                            'kind': r['kind'],
                            'original': orig[:160],
                            'raw': (r.get('raw') or '')[:160],
                            'speaker': r.get('speaker') or '',
                            'file': r.get('file') or '',
                            'line': r.get('line') or 0,
                        })
    return stats


def build_role_report(db) -> dict[str, Any]:
    """生成项目级角色使用统计、系统建议（speaker_only / 同名组）与暂停告警。"""
    characters = db.get_characters()
    policy_rows = db.get_name_mention_policies()
    identity_rows = db.get_name_identity_members()
    distinct_rows = db.get_name_identity_distinct()
    meta = db.get_name_policy_meta()
    history = db.get_name_policy_history(limit=20)
    validation = validate_policies(characters, policy_rows, identity_rows, distinct_rows)

    text_rows = db._review_rows(True)
    mention_stats = _collect_mention_stats(characters, text_rows)
    chars_by_id = {int(c['id']): c for c in characters if c.get('id')}

    # 收集每个角色变量最多 2 条代表台词
    spoken_samples: dict[str, list[str]] = defaultdict(list)
    for r in text_rows:
        sp = r.get('speaker') or ''
        if sp and len(spoken_samples[sp]) < 2:
            spoken_samples[sp].append((r.get('original') or '')[:120])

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
        st = mention_stats.get(dn.casefold(), {})
        mode = validation['active_policies'].get(cid, 'auto')
        paused_p = paused_policy_by_id.get(cid)
        primary_id = validation['active_identity_map'].get(cid)
        paused_g = paused_group_by_member.get(cid)

        # 系统建议：常见代词/群体/通用说话人标签且当前为 auto、正文命中 > 0
        suggested_mode = ''
        suggest_reason = ''
        if mode == 'auto' and not paused_p:
            if is_anonymous_label(dn):
                suggest_reason = '匿名符号标签，系统已自动排除正文匹配'
            elif dn.lower() in SPEAKER_LABEL_HINTS and st.get('row_count', 0) > 0:
                suggested_mode = 'speaker_only'
                suggest_reason = (
                    f"「{dn}」属于常见泛指/代词说话人标签，正文命中 {st.get('row_count', 0)} 行"
                    f"（小写 {st.get('lower', 0)} 次，精确 {st.get('exact', 0)} 次）"
                )
            elif (st.get('row_count', 0) >= 10
                  and st.get('lower', 0) >= max(5, st.get('exact', 0) * 3)
                  and dn.isascii()):
                suggested_mode = 'speaker_only'
                suggest_reason = (
                    f"「{dn}」在正文中主要以小写普通词出现"
                    f"（小写 {st.get('lower', 0)} 次 vs 精确 {st.get('exact', 0)} 次）"
                )

        item = {
            'id': cid,
            'variable': c.get('variable') or '',
            'display_name': dn,
            'cn_name': c.get('cn_name') or '',
            'keep_original': bool(c.get('keep_original')),
            'effective_name': effective(c).strip() or dn,
            'is_dynamic': bool(c.get('is_dynamic')),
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
            'policy_paused': bool(paused_p),
            'policy_paused_reason': paused_p['message'] if paused_p else '',
            'identity_primary_id': primary_id,
            'identity_is_primary': primary_id == cid if primary_id else False,
            'identity_paused': bool(paused_g),
            'identity_paused_reason': paused_g['message'] if paused_g else '',
            'suggested_mode': suggested_mode,
            'suggest_reason': suggest_reason,
        }
        role_items.append(item)
        if suggested_mode == 'speaker_only':
            speaker_suggestions.append(item)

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
        st = mention_stats.get(dn.casefold(), {})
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

    paused_alerts = validation['paused_policies'] + validation['paused_groups']
    actionable_dup = [g for g in duplicate_groups if g['status'] == 'suggested' and g['impact_rows'] > 0]
    actionable_role_issues = len(speaker_suggestions) + len(actionable_dup) + len(paused_alerts)

    return {
        'revision': int(meta['revision']),
        'ruleset': str(meta['ruleset']),
        'role_issues_count': actionable_role_issues,
        'speaker_suggestions': speaker_suggestions,
        'duplicate_groups': duplicate_groups,
        'paused_alerts': paused_alerts,
        'roles': role_items,
        'history': history,
    }


def _snapshot_policy_state(db) -> dict[str, Any]:
    meta = db.get_name_policy_meta()
    return {
        'ruleset': meta['ruleset'],
        'policies': db.get_name_mention_policies(),
        'identities': db.get_name_identity_members(),
        'distinct': db.get_name_identity_distinct(),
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
    ruleset = str(state['ruleset'])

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
                if mode == 'auto':
                    policies_map.pop(tid, None)
                else:
                    policies_map[tid] = {
                        'character_id': tid,
                        'mode': mode,
                        'identity_snapshot': json.dumps(character_identity_snapshot(tc), ensure_ascii=False, sort_keys=True),
                        'updated_at': now,
                    }

            if mode == 'auto':
                if len(target_ids) > 1:
                    summary.append(f'将同名组「{dn}」（共 {len(target_ids)} 个变量）统一恢复为自动策略')
                else:
                    summary.append(f'恢复「{dn}」为自动策略')
            else:
                mode_label = {'speaker_only': '仅作说话人', 'proper': '明确人名', 'review': '逐处判断'}[mode]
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
        elif op == 'set_ruleset':
            rs = str(op_item.get('ruleset') or '')
            if rs not in VALID_RULESETS:
                conflicts.append(f'不支持的规则版本：{rs}')
                continue
            ruleset = rs
            summary.append(f'切换规则版本为 {rs}')
        else:
            conflicts.append(f'未知策略操作：{op}')

    next_state = {
        'ruleset': ruleset,
        'policies': sorted(policies_map.values(), key=lambda r: int(r['character_id'])),
        'identities': sorted(identities_map.values(), key=lambda r: int(r['character_id'])),
        'distinct': sorted(distinct_map.values(), key=lambda r: str(r['display_name'])),
    }
    return next_state, summary, conflicts


def _build_templates_from_state(characters: list[dict], state: dict[str, Any]) -> NameTemplates:
    val = validate_policies(characters, state['policies'], state['identities'], state['distinct'])
    return NameTemplates(
        characters,
        policies=val['active_policies'],
        identity_map=val['active_identity_map'],
        distinct_display_names=val['active_distinct_names'],
        ruleset=state['ruleset'],
    )


def _compute_impact(
    characters: list[dict],
    rows: list[dict],
    before_state: dict[str, Any],
    after_state: dict[str, Any],
) -> dict[str, Any]:
    before_names = _build_templates_from_state(characters, before_state)
    after_names = _build_templates_from_state(characters, after_state)

    affected_rows = 0
    source_refreshed = 0
    historical_bound_count = 0
    historical_bound_warnings: list[dict] = []
    samples: list[dict] = []
    impact_hasher = hashlib.sha256()

    for r in rows:
        orig = r['original']
        kind = r.get('kind', 'dialogue')
        b_an = before_names.analyze(orig, include_unknown=False, kind=kind)
        a_an = after_names.analyze(orig, include_unknown=False, kind=kind)
        b_src = b_an['source_template']
        a_src = a_an['source_template']
        b_unres = [(u['start'], u['end'], u['reason_code'], u['effective_candidates']) for u in b_an['unresolved_spans']]
        a_unres = [(u['start'], u['end'], u['reason_code'], u['effective_candidates']) for u in a_an['unresolved_spans']]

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
                        'note': '已有译文绑定指向新设为仅说话人的角色，不会自动解绑，请按需人工核对',
                    })

        is_affected = (b_src != a_src or b_unres != a_unres)
        if is_affected:
            affected_rows += 1
            if not r['dst'] and not r['reviewed'] and b_src != a_src:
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

    return {
        'affected_rows': affected_rows,
        'source_refreshed': source_refreshed,
        'historical_bound_warnings': historical_bound_warnings,
        'historical_bound_count': historical_bound_count,
        'samples': samples,
        'impact_digest': impact_hasher.hexdigest(),
    }


def preview_policy_changes(db, operations: list[dict]) -> dict[str, Any]:
    """预览项目策略/同名组变更的影响行数、样例、历史绑定预警与并发摘要。"""
    characters = db.get_characters()
    meta = db.get_name_policy_meta()
    before_state = _snapshot_policy_state(db)
    after_state, summary, conflicts = _simulate_operations(characters, before_state, operations)

    impact = (
        _compute_impact(characters, db._review_rows(True), before_state, after_state)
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
    char_snaps = {str(c['id']): character_identity_snapshot(c) for c in characters}
    digest = _digest({
        'revision': int(meta['revision']),
        'before_state': before_state,
        'operations': operations,
        'char_snaps': char_snaps,
        'impact_digest': impact.get('impact_digest', ''),
    })
    return {
        'revision': int(meta['revision']),
        'summary': '；'.join(summary),
        'summary_items': summary,
        'conflicts': conflicts,
        'can_apply': len(conflicts) == 0,
        'impact': impact,
        'digest': digest,
    }


def _write_policy_state(db, state: dict[str, Any], *, action: str, summary: str,
                        before_state: dict[str, Any], char_snaps: dict) -> int:
    """在当前事务内写入完整策略状态并递增 revision，只刷新未人工处理且无目标绑定的来源模板。"""
    now = _now_iso()
    conn = db._conn
    cur_rev = int(conn.execute('SELECT revision FROM name_policy_meta WHERE id=1').fetchone()[0])
    new_rev = cur_rev + 1

    conn.execute(
        'INSERT INTO name_policy_history (revision, action, summary, before_snapshot, after_snapshot, char_snapshot, created_at) '
        'VALUES (?, ?, ?, ?, ?, ?, ?)',
        (
            new_rev,
            action,
            summary,
            json.dumps(before_state, ensure_ascii=False, sort_keys=True),
            json.dumps(state, ensure_ascii=False, sort_keys=True),
            json.dumps(char_snaps, ensure_ascii=False, sort_keys=True),
            now,
        ),
    )

    conn.execute('DELETE FROM name_mention_policy')
    if state['policies']:
        conn.executemany(
            'INSERT INTO name_mention_policy (character_id, mode, identity_snapshot, updated_at) VALUES (?, ?, ?, ?)',
            [(int(r['character_id']), r['mode'], r['identity_snapshot'], r.get('updated_at') or now)
             for r in state['policies']],
        )

    conn.execute('DELETE FROM name_identity_member')
    if state['identities']:
        conn.executemany(
            'INSERT INTO name_identity_member (character_id, primary_id, identity_snapshot, updated_at) VALUES (?, ?, ?, ?)',
            [(int(r['character_id']), int(r['primary_id']), r['identity_snapshot'], r.get('updated_at') or now)
             for r in state['identities']],
        )

    conn.execute('DELETE FROM name_identity_distinct')
    if state['distinct']:
        conn.executemany(
            'INSERT INTO name_identity_distinct (display_name, member_signature, updated_at) VALUES (?, ?, ?)',
            [(r['display_name'], r['member_signature'], r.get('updated_at') or now)
             for r in state['distinct']],
        )

    conn.execute(
        'UPDATE name_policy_meta SET revision=?, ruleset=?, updated_at=? WHERE id=1',
        (new_rev, state['ruleset'], now),
    )
    # 失效内存模板并仅刷新未人工处理、无目标绑定的来源模板
    db._templates = None
    db._review_epoch += 1
    for table, kind in (('dialogues', 'dialogue'), ('ui_texts', 'ui')):
        conn.execute(
            f"UPDATE {table} SET original_template=name_source_kind(original_text, ?) "
            "WHERE translated_template='' AND name_reviewed=0",
            (kind,),
        )
    return new_rev


def apply_policy_changes(db, operations: list[dict], digest: str) -> dict[str, Any]:
    """校验摘要后单事务应用策略变更。摘要过期或存在冲突则拒绝。"""
    if not digest:
        raise ValueError('缺少预览摘要，请先预览再确认应用')
    with db._transaction():
        db._conn.execute('BEGIN IMMEDIATE')
        preview = preview_policy_changes(db, operations)
        if preview['conflicts']:
            raise ValueError('；'.join(preview['conflicts']))
        if preview['digest'] != digest:
            raise ValueError('项目状态或策略已变化，请重新预览后再应用')
        characters = db.get_characters()
        before_state = _snapshot_policy_state(db)
        after_state, summary, _ = _simulate_operations(characters, before_state, operations)
        char_snaps = {str(c['id']): character_identity_snapshot(c) for c in characters}
        new_rev = _write_policy_state(
            db,
            after_state,
            action='apply',
            summary='；'.join(summary),
            before_state=before_state,
            char_snaps=char_snaps,
        )
    return {
        'revision': new_rev,
        'summary': preview['summary'],
        'impact': preview['impact'],
    }


def preview_policy_undo(db, history_id: int | None = None) -> dict[str, Any]:
    """预览撤销指定（或最近一条）策略变更，校验此后是否发生角色改动。"""
    hist = db.get_name_policy_history(limit=50)
    if not hist:
        return {
            'can_apply': False,
            'conflicts': ['没有可撤销的策略历史记录'],
            'summary': '',
            'digest': '',
            'impact': {'affected_rows': 0, 'source_refreshed': 0, 'historical_bound_warnings': [], 'historical_bound_count': 0, 'samples': []},
        }
    target = next((h for h in hist if h['id'] == history_id), None) if history_id else hist[0]
    if not target:
        return {
            'can_apply': False,
            'conflicts': [f'找不到策略历史记录 #{history_id}'],
            'summary': '',
            'digest': '',
            'impact': {'affected_rows': 0, 'source_refreshed': 0, 'historical_bound_warnings': [], 'historical_bound_count': 0, 'samples': []},
        }

    meta = db.get_name_policy_meta()
    characters = db.get_characters()
    cur_snaps = {str(c['id']): character_identity_snapshot(c) for c in characters}
    saved_snaps = json.loads(target['char_snapshot'] or '{}')
    before_state = json.loads(target['before_snapshot'] or '{}')
    current_state = _snapshot_policy_state(db)

    conflicts: list[str] = []
    # 检查恢复目标状态所涉及的角色是否发生过改名/删除/变更
    referenced_ids: set[int] = set()
    for r in before_state.get('policies', ()):
        referenced_ids.add(int(r['character_id']))
    for r in before_state.get('identities', ()):
        referenced_ids.add(int(r['character_id']))
        referenced_ids.add(int(r['primary_id']))
    for cid in sorted(referenced_ids):
        sc = str(cid)
        if sc not in cur_snaps:
            conflicts.append(f'角色 #{cid} 已不存在，无法安全恢复旧策略')
        elif sc in saved_snaps and cur_snaps[sc] != saved_snaps[sc]:
            conflicts.append(f'角色 #{cid} 信息已发生变化，无法安全自动恢复')

    impact = (
        _compute_impact(characters, db._review_rows(True), current_state, before_state)
        if not conflicts
        else {'affected_rows': 0, 'source_refreshed': 0, 'historical_bound_warnings': [], 'historical_bound_count': 0, 'samples': [], 'impact_digest': ''}
    )
    digest = _digest({
        'undo_id': target['id'],
        'revision': int(meta['revision']),
        'current_state': current_state,
        'cur_snaps': cur_snaps,
        'impact_digest': impact.get('impact_digest', ''),
    })
    return {
        'history_id': target['id'],
        'revision': int(meta['revision']),
        'summary': f"撤销：{target['summary']}",
        'conflicts': conflicts,
        'can_apply': len(conflicts) == 0,
        'impact': impact,
        'digest': digest,
    }


def apply_policy_undo(db, history_id: int | None, digest: str) -> dict[str, Any]:
    """校验摘要后撤销策略变更。"""
    if not digest:
        raise ValueError('缺少撤销预览摘要，请先预览再确认')
    with db._transaction():
        db._conn.execute('BEGIN IMMEDIATE')
        preview = preview_policy_undo(db, history_id)
        if preview['conflicts']:
            raise ValueError('；'.join(preview['conflicts']))
        if preview['digest'] != digest:
            raise ValueError('项目状态已变化，请重新预览撤销')
        hist = db.get_name_policy_history(limit=50)
        target = next(h for h in hist if h['id'] == preview['history_id'])
        before_state = json.loads(target['before_snapshot'])
        current_state = _snapshot_policy_state(db)
        characters = db.get_characters()
        char_snaps = {str(c['id']): character_identity_snapshot(c) for c in characters}
        new_rev = _write_policy_state(
            db,
            before_state,
            action='undo',
            summary=preview['summary'],
            before_state=current_state,
            char_snaps=char_snaps,
        )
    return {
        'revision': new_rev,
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
