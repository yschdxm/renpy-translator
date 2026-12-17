"""只读人名关联审查度量与离线回放工具（P0）。

严格以 SQLite mode=ro 只读打开项目库，不触发建表或迁移，不发起网络请求。
用于复算基线指标、对比旧/新规则与确认策略差异、输出离线预览分解及旧→新差异清单。
"""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import sqlite3
from typing import Any
from urllib.parse import quote

from db.character_repo import CharacterRepo
from services.name_review import classify, group, _suggestions
from services.name_template import NameTemplates

PROBE_LOWER_WORDS = frozenset(
    'man boy you all girls baby thing mother father ?'.split()
)


def open_readonly_sqlite(db_path: str | Path) -> sqlite3.Connection:
    """以严格只读 URI 打开 SQLite，避免触发 WAL 写入或 schema 迁移。"""
    p = Path(db_path).resolve()
    uri = f"file:{quote(p.as_posix(), safe='/:')}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone()
    return row is not None


def _table_columns(conn: sqlite3.Connection, name: str) -> set[str]:
    return {r[1] for r in conn.execute(f"PRAGMA table_info({name})").fetchall()}


def load_readonly_snapshot(db_path: str | Path) -> dict[str, Any]:
    """从只读库读取角色、文本行（含 is_translated）、AI 缓存与已有策略。"""
    conn = open_readonly_sqlite(db_path)
    try:
        chars = [
            CharacterRepo._row_to_character_dict(r)
            for r in conn.execute("SELECT * FROM characters ORDER BY id").fetchall()
        ]
        rows: list[dict[str, Any]] = []
        for table, kind in (('dialogues', 'dialogue'), ('ui_texts', 'ui')):
            if not _table_exists(conn, table):
                continue
            cols = _table_columns(conn, table)
            speaker_expr = 'character' if kind == 'dialogue' and 'character' in cols else "''"
            src_expr = 'original_template' if 'original_template' in cols else "''"
            dst_expr = 'translated_template' if 'translated_template' in cols else "''"
            rev_expr = 'name_reviewed' if 'name_reviewed' in cols else '0'
            trans_expr = 'is_translated' if 'is_translated' in cols else '0'
            sql = (
                f"SELECT '{kind}' kind, id, file_path file, line_number line, label, "
                f"{speaker_expr} speaker, original_text original, translated_text raw, "
                f"{src_expr} src, {dst_expr} dst, {rev_expr} reviewed, {trans_expr} is_translated "
                f"FROM {table} ORDER BY file_path, line_number, id"
            )
            rows.extend(dict(r) for r in conn.execute(sql).fetchall())

        cache: dict[str, str] = {}
        if _table_exists(conn, 'name_review_cache'):
            cache = dict(conn.execute("SELECT fingerprint, result FROM name_review_cache").fetchall())

        policy_rows: list[dict[str, Any]] = []
        if _table_exists(conn, 'name_mention_policy'):
            policy_rows = [dict(r) for r in conn.execute("SELECT * FROM name_mention_policy").fetchall()]

        identity_rows: list[dict[str, Any]] = []
        if _table_exists(conn, 'name_identity_member'):
            identity_rows = [dict(r) for r in conn.execute("SELECT * FROM name_identity_member").fetchall()]

        distinct_rows: list[dict[str, Any]] = []
        if _table_exists(conn, 'name_identity_distinct'):
            distinct_rows = [dict(r) for r in conn.execute("SELECT * FROM name_identity_distinct").fetchall()]

        dismissed: set[str] = set()
        if _table_exists(conn, 'name_discovery_dismissed'):
            dismissed = {
                r[0] for r in conn.execute("SELECT norm_word FROM name_discovery_dismissed").fetchall()
            }

        ruleset = 'v2'
        policy_revision = 1
        if _table_exists(conn, 'name_policy_meta'):
            meta = conn.execute("SELECT revision, ruleset FROM name_policy_meta WHERE id=1").fetchone()
            if meta:
                policy_revision = int(meta['revision'] or 1)
                ruleset = str(meta['ruleset'] or 'v2')

        return {
            'characters': chars,
            'rows': rows,
            'cache': cache,
            'policy_rows': policy_rows,
            'identity_rows': identity_rows,
            'distinct_rows': distinct_rows,
            'dismissed': dismissed,
            'ruleset': ruleset,
            'policy_revision': policy_revision,
        }
    finally:
        conn.close()


def _build_names(snapshot: dict[str, Any], *, ruleset: str,
                 policies: dict[int, str] | None = None,
                 identity_map: dict[int, int] | None = None,
                 distinct_display_names: set[str] | None = None) -> NameTemplates:
    kwargs: dict[str, Any] = {}
    import inspect
    sig = inspect.signature(NameTemplates.__init__)
    if 'policies' in sig.parameters:
        kwargs['policies'] = policies or {}
    if 'identity_map' in sig.parameters:
        kwargs['identity_map'] = identity_map or {}
    if 'distinct_display_names' in sig.parameters:
        kwargs['distinct_display_names'] = distinct_display_names or set()
    if 'ruleset' in sig.parameters:
        kwargs['ruleset'] = ruleset
    return NameTemplates(snapshot['characters'], **kwargs)


def audit_snapshot(snapshot: dict[str, Any], *,
                   ruleset: str | None = None,
                   use_cache: bool = True,
                   policies: dict[int, str] | None = None,
                   identity_map: dict[int, int] | None = None,
                   distinct_display_names: set[str] | None = None,
                   use_saved_policies: bool = True,
                   include_pending: bool = True,
                   deep: bool = True) -> dict[str, Any]:
    """在内存快照上执行离线审查统计（不写库、不联网）。默认应用库中已校验通过的策略与同名组。"""
    rows = snapshot['rows']
    if not include_pending:
        rows = [r for r in rows if r.get('is_translated')]
    cache = snapshot['cache'] if use_cache else {}

    eff_ruleset = ruleset or snapshot.get('ruleset') or 'v2'
    eff_policies = policies
    eff_identity = identity_map
    eff_distinct = distinct_display_names
    if use_saved_policies and (eff_policies is None or eff_identity is None or eff_distinct is None):
        from services.name_policy import validate_policies
        val = validate_policies(
            snapshot['characters'],
            snapshot.get('policy_rows') or [],
            snapshot.get('identity_rows') or [],
            snapshot.get('distinct_rows') or [],
        )
        if eff_policies is None:
            eff_policies = val['active_policies']
        if eff_identity is None:
            eff_identity = val['active_identity_map']
        if eff_distinct is None:
            eff_distinct = val['active_distinct_names']

    names = _build_names(
        snapshot,
        ruleset=eff_ruleset,
        policies=eff_policies,
        identity_map=eff_identity,
        distinct_display_names=eff_distinct,
    )
    suggestions = _suggestions(names, rows)

    import inspect
    classify_sig = inspect.signature(classify)
    ckw: dict[str, Any] = dict(suggestions=suggestions)
    if 'dismissed_discovery' in classify_sig.parameters:
        ckw['dismissed_discovery'] = snapshot.get('dismissed', set())
    if 'policy_revision' in classify_sig.parameters:
        ckw['policy_revision'] = snapshot.get('policy_revision', 1)

    items = classify(names, rows, cache, deep, **ckw)
    row_trans = {f"{r['kind']}-{r['id']}": bool(r.get('is_translated')) for r in rows}
    display_names = {
        (c.get('display_name') or '').strip()
        for c in snapshot['characters']
        if (c.get('display_name') or '').strip() and not c.get('is_placeholder')
    }

    groups = Counter()
    reason_counts = Counter()
    action_scopes = Counter()
    by_slice = Counter()
    check_a = 0
    probe_b = 0
    dup_c = 0
    smart_d = 0
    unknown_e = 0
    discovery_words: set[str] = set()
    discovery_rows = 0

    for item in items:
        g = group(item)
        groups[g] += 1
        is_tr = row_trans.get(item['key'], False)
        by_slice[(item['kind'], 'translated' if is_tr else 'untranslated', g)] += 1
        for rc in item.get('reason_codes') or ():
            reason_counts[rc] += 1
        if 'action_scope' in item:
            action_scopes[item['action_scope']] += 1
        if item.get('discovery_refs'):
            discovery_rows += 1
            for w in item['discovery_refs']:
                discovery_words.add(w.casefold())

        if g == 'check':
            check_a += 1
            hits = item.get('hits') or []
            if item.get('confidence') == 'rule' and hits:
                if all(h in PROBE_LOWER_WORDS for h in hits):
                    probe_b += 1
                elif all(h in display_names and len(names.owners.get(h.casefold(), ())) > 1 for h in hits):
                    dup_c += 1

        if item.get('smart_candidate'):
            smart_d += 1
            if (item.get('status') == 'unknown'
                    and not item.get('candidates')
                    and not item.get('linked')):
                unknown_e += 1

    return {
        'ruleset': eff_ruleset,
        'use_cache': use_cache,
        'total_rows': len(rows),
        'classified_rows': len(items),
        'groups': dict(groups),
        'check_A': check_a,
        'probe_lower_B': probe_b,
        'dup_display_C': dup_c,
        'smart_candidate_D': smart_d,
        'unknown_only_E': unknown_e,
        'discovery_words': len(discovery_words),
        'discovery_rows': discovery_rows,
        'action_scopes': dict(action_scopes),
        'reason_codes': dict(reason_counts.most_common(20)),
        'by_slice': {f"{k[0]}.{k[1]}.{k[2]}": v for k, v in sorted(by_slice.items())},
        'items': items,
    }


def diff_audits(old_res: dict[str, Any], new_res: dict[str, Any], *,
                limit: int = 200) -> list[dict[str, Any]]:
    """生成旧→新差异清单（仅本地分析使用）。"""
    old_map = {r['key']: r for r in old_res['items']}
    new_map = {r['key']: r for r in new_res['items']}
    diffs = []
    for key in sorted(old_map.keys() | new_map.keys()):
        o = old_map.get(key)
        n = new_map.get(key)
        og = group(o) if o else None
        ng = group(n) if n else None
        os = o['status'] if o else None
        ns = n['status'] if n else None
        osc = bool(o.get('smart_candidate')) if o else False
        nsc = bool(n.get('smart_candidate')) if n else False
        if (og, os, osc) != (ng, ns, nsc):
            ref = n or o
            diffs.append({
                'key': key,
                'kind': ref['kind'],
                'old_group': og,
                'new_group': ng,
                'old_status': os,
                'new_status': ns,
                'old_smart': osc,
                'new_smart': nsc,
                'old_reason': o.get('reason', '') if o else '',
                'new_reason': n.get('reason', '') if n else '',
                'new_reason_codes': n.get('reason_codes', []) if n else [],
                'candidates': ref.get('candidates', []),
            })
            if len(diffs) >= limit:
                break
    return diffs


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser(description='只读人名关联审查离线评估')
    ap.add_argument('projects_dir', nargs='?', default='projects', help='项目目录或单个 project.db')
    ap.add_argument('--ruleset', default=None, choices=('legacy', 'v2'))
    ap.add_argument('--cold', action='store_true', help='忽略 name_review_cache')
    ap.add_argument('--ignore-policies', action='store_true', help='忽略库中已保存的角色策略与同名组')
    ap.add_argument('--json', action='store_true', help='输出 JSON')
    args = ap.parse_args()

    target = Path(args.projects_dir)
    dbs = [target] if target.is_file() else sorted(target.glob('*/project.db'))
    out = []
    for db_file in dbs:
        snap = load_readonly_snapshot(db_file)
        res = audit_snapshot(
            snap,
            ruleset=args.ruleset,
            use_cache=not args.cold,
            use_saved_policies=not args.ignore_policies,
        )
        res_summary = {k: v for k, v in res.items() if k != 'items'}
        res_summary['project'] = db_file.parent.name
        out.append(res_summary)
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"{'Project':32s} {'A(check)':>8s} {'B(lower)':>8s} {'C(dup)':>8s} {'D(smart)':>8s} {'E(unk)':>8s} {'DiscW':>6s}")
        for r in out:
            print(f"{r['project'][:32]:32s} {r['check_A']:8d} {r['probe_lower_B']:8d} "
                  f"{r['dup_display_C']:8d} {r['smart_candidate_D']:8d} {r['unknown_only_E']:8d} "
                  f"{r['discovery_words']:6d}")


if __name__ == '__main__':
    main()
