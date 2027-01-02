"""翻译层隔离、旧行严格映射与可逆归档/恢复服务（Batch D，Section 4.2）。

核心约束：
1. 严格区分 Ren'Py translate 块语言标识大小写（Chinese 与 chinese 独立存在）。
2. 所有索引均使用 key -> list[item]，严禁 setdefault 取首条、严禁弱键自动回填、严禁按消元猜层。
3. 普通重扫绝不删除主表行；旧库混层整理走独立预览 + 确认的单库事务归档，保留原 ID、模板、
   人工绑定、忽略、关联引用，并校验守恒与可逆恢复（恢复时拒绝覆盖已占用的新数据）。
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any


DIALOGUE_FULL_COLS = (
    'id', 'file_path', 'line_number', 'label', 'character',
    'original_text', 'translated_text', 'is_translated',
    'original_template', 'translated_template', 'name_reviewed', 'ignored_binding',
    'tl_language', 'tl_identifier', 'tl_seq', 'tl_file',
    'tl_block_occ', 'tl_block_type', 'tl_unit_key',
)

UI_FULL_COLS = (
    'id', 'file_path', 'line_number', 'label',
    'original_text', 'translated_text', 'is_translated',
    'context_hint',
    'original_template', 'translated_template', 'name_reviewed', 'ignored_binding',
    'tl_language', 'tl_identifier', 'tl_seq', 'tl_file',
    'tl_block_occ', 'tl_block_type', 'tl_unit_key',
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _digest(payload: Any) -> str:
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode('utf-8')
    ).hexdigest()


def _norm_rel_source(path_str: str) -> str:
    """将绝对或相对源码路径归一为 game/ 之后的 POSIX 相对路径（仅用于候选定位，不改变存储值）。"""
    s = (path_str or '').replace('\\', '/').strip()
    if not s:
        return ''
    parts = [p for p in s.split('/') if p]
    for idx in range(len(parts) - 1, -1, -1):
        if parts[idx].lower() == 'game' and idx + 1 < len(parts):
            return '/'.join(parts[idx + 1:])
    return s.lstrip('/')


def determine_target_language(layers: dict[str, Any], configured_target: str = '') -> dict[str, Any]:
    """根据已解析层与项目配置确定目标层；多层且目标未指定或不存在时列出候选，绝不静默取第一层。"""
    layer_names = sorted(k for k in (layers or {}).keys() if k)
    cfg = (configured_target or '').strip()
    if cfg and cfg in layer_names:
        return {
            'target_language': cfg,
            'ambiguous': False,
            'reason': 'configured_match',
            'candidates': layer_names,
        }
    if len(layer_names) == 1:
        return {
            'target_language': layer_names[0],
            'ambiguous': False,
            'reason': 'single_layer',
            'candidates': layer_names,
        }
    if not layer_names:
        return {
            'target_language': cfg or 'chinese',
            'ambiguous': False,
            'reason': 'empty_layers',
            'candidates': [],
        }
    return {
        'target_language': '',
        'ambiguous': True,
        'reason': 'configured_missing' if cfg else 'multi_layer_unspecified',
        'candidates': layer_names,
    }


@dataclass(frozen=True)
class ReviewLayerScope:
    target_language: str
    allow_unlocated: bool
    languages: frozenset[str]

    def allows(self, language: str | None) -> bool:
        if not language:
            return self.allow_unlocated
        return language == self.target_language

    def predicate(self) -> tuple[str, tuple]:
        """用于 dialogues / ui_texts 的可写层过滤条件。"""
        if not self.target_language:
            return ("COALESCE(tl_language, '')=''" if self.allow_unlocated else '0'), ()
        if self.allow_unlocated:
            return "COALESCE(tl_language, '') IN ('', ?)", (self.target_language,)
        return 'tl_language=?', (self.target_language,)


def _configured_review_layer(conn) -> str:
    row = conn.execute("SELECT value FROM project_meta WHERE key='tl_target_language'").fetchone()
    return ((row[0] if row else '') or '').strip()


def review_layer_scope(conn) -> ReviewLayerScope:
    """在当前连接上解析活动层，空层只在没有相反的分层证据时兼容。"""
    configured = _configured_review_layer(conn)
    languages = frozenset(row[0] for row in conn.execute("""
        SELECT tl_language FROM dialogues WHERE tl_language<>''
        UNION SELECT tl_language FROM ui_texts WHERE tl_language<>''
        UNION SELECT tl_language FROM tl_units WHERE tl_language<>''
        UNION SELECT tl_language FROM tl_layer_archive WHERE tl_language<>''
        UNION SELECT tl_language FROM obsolete_translations WHERE tl_language<>''
    """))
    if configured:
        return ReviewLayerScope(configured, not (languages - {configured}), languages)
    if not languages:
        return ReviewLayerScope('', True, languages)
    if len(languages) == 1:
        language = next(iter(languages))
        has_units, has_active_unit = conn.execute("""
            SELECT EXISTS(SELECT 1 FROM tl_units WHERE tl_language=?),
                   EXISTS(SELECT 1 FROM tl_units WHERE tl_language=? AND is_active_layer=1)
        """, (language, language)).fetchone()
        has_business_row = not has_units and conn.execute("""
            SELECT EXISTS(SELECT 1 FROM dialogues WHERE tl_language=?)
                OR EXISTS(SELECT 1 FROM ui_texts WHERE tl_language=?)
        """, (language, language)).fetchone()[0]
        if has_active_unit or has_business_row:
            return ReviewLayerScope(language, True, languages)
    return ReviewLayerScope('', False, languages)


def assert_review_writable(db, row, *, scope: ReviewLayerScope | None = None) -> None:
    """在审查写事务内复核底表行。批量调用可传入同一事务中解析的 scope。"""
    kind = row['kind']
    table = {'dialogue': 'dialogues', 'ui': 'ui_texts'}.get(kind)
    if table is None:
        raise ValueError('未知的审查条目类型')
    with db._lock:
        if db._conn is None:
            db.connect()
        conn = db._conn
        stored = conn.execute(f'SELECT tl_language FROM {table} WHERE id=?', (row['id'],)).fetchone()
        if stored is None:
            raise ValueError('审查条目已不存在，请重新扫描')
        language = stored[0] or ''
        if language != (row.get('tl_language') or ''):
            raise ValueError('审查条目的翻译层已变化，请重新扫描')
        if scope is None and language and language == _configured_review_layer(conn):
            return
        if not (scope or review_layer_scope(conn)).allows(language):
            raise ValueError('该条目不属于可写的活动翻译层，请先确认翻译层归属')


def _row_snapshot_dict(row, cols: tuple[str, ...]) -> dict[str, Any]:
    keys = set(row.keys())
    out: dict[str, Any] = {}
    for col in cols:
        if col in keys:
            out[col] = row[col]
        else:
            out[col] = 0 if col in ('id', 'line_number', 'is_translated', 'name_reviewed', 'tl_seq', 'tl_block_occ') else ''
    return out


def analyze_legacy_row_mapping(
    db,
    units: list[dict[str, Any]],
    *,
    target_language: str | None = None,
) -> dict[str, Any]:
    """只读分析库内行与模板物理单元的严格映射、一对多冲突及对称差异（零数据库写入）。

    规则（Section 4.2）：
    1. 已有精确键的行先精确匹配并复核原文/说话人/类型；原文变化单独归入 text_changed。
    2. 无键旧行按全量模板索引生成候选（绝不先消去已匹配单元再猜剩余层），仅双方唯一且证据一致时自动映射。
    3. 行号漂移、同文多处、跨层多解、UI 缺锚点均进入 pending_review 并保留全部候选 unit_key。
    """
    tgt = (target_language or db.get_meta('tl_target_language') or 'chinese').strip() or 'chinese'

    # 1) 构建物理单元多候选索引（绝不用 setdefault）
    unit_by_key: dict[str, list[dict[str, Any]]] = defaultdict(list)
    unit_by_phys: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    unit_by_legacy_key: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    dlg_cand_by_src_spk_txt_lbl: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    dlg_cand_by_src_spk_txt: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    ui_cand_by_src_line_txt: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    ui_cand_by_src_txt: dict[tuple, list[dict[str, Any]]] = defaultdict(list)

    collisions: list[str] = []
    for u in units:
        uk = u.get('unit_key') or ''
        if not uk:
            continue
        unit_by_key[uk].append(u)
        if len(unit_by_key[uk]) == 2:
            collisions.append(uk)
        lang = u.get('tl_language') or ''
        tl_file = u.get('tl_file') or ''
        btype = u.get('tl_block_type') or 'dialogue'
        tl_id = u.get('tl_identifier') or ''
        occ = int(u.get('tl_block_occ', 0) or 0)
        seq = int(u.get('tl_seq', 0) or 0)
        kind = u.get('row_kind') or 'dialogue'
        spk = u.get('speaker') or ''
        orig = u.get('original_text') or ''
        lbl = u.get('label') or ''
        src_rel = _norm_rel_source(u.get('source_file') or '')
        src_line = int(u.get('source_line', 0) or 0)

        unit_by_phys[(kind, lang, tl_file, btype, tl_id, occ, seq)].append(u)
        if tl_id:
            unit_by_legacy_key[(kind, lang, tl_file, tl_id, seq)].append(u)
        if kind == 'dialogue':
            dlg_cand_by_src_spk_txt_lbl[(src_rel, spk, orig, lbl)].append(u)
            dlg_cand_by_src_spk_txt[(src_rel, spk, orig)].append(u)
        else:
            if src_rel and src_line > 0:
                ui_cand_by_src_line_txt[(src_rel, src_line, orig)].append(u)
            if src_rel:
                ui_cand_by_src_txt[(src_rel, orig)].append(u)

    matched_unit_keys: set[str] = set()
    exact_matches: list[dict[str, Any]] = []
    auto_backfill: list[dict[str, Any]] = []
    pending_review: list[dict[str, Any]] = []
    text_changed: list[dict[str, Any]] = []
    db_only_rows: list[dict[str, Any]] = []
    inactive_layer_rows: list[dict[str, Any]] = []
    unlocated_rows: list[dict[str, Any]] = []
    row_unit_links: list[dict[str, Any]] = []

    with db._lock:
        if db._conn is None:
            db.connect()
        dlg_rows = [
            _row_snapshot_dict(r, DIALOGUE_FULL_COLS)
            for r in db._conn.execute("SELECT * FROM dialogues ORDER BY id").fetchall()
        ]
        ui_rows = [
            _row_snapshot_dict(r, UI_FULL_COLS)
            for r in db._conn.execute("SELECT * FROM ui_texts ORDER BY id").fetchall()
        ]

    # 2) 统计全量主表行（含已键行与无键旧行）在各候选键上的行频次，防止“已键行+无键副本”同时 1-to-1 指向同一单元
    all_dlg_counts_lbl: dict[tuple, int] = defaultdict(int)
    all_dlg_counts: dict[tuple, int] = defaultdict(int)
    all_ui_counts_line: dict[tuple, int] = defaultdict(int)
    all_ui_counts: dict[tuple, int] = defaultdict(int)

    for r in dlg_rows:
        src_rel = _norm_rel_source(r['file_path'])
        all_dlg_counts_lbl[(src_rel, r['character'], r['original_text'], r['label'])] += 1
        all_dlg_counts[(src_rel, r['character'], r['original_text'])] += 1

    for r in ui_rows:
        src_rel = _norm_rel_source(r['file_path'])
        if src_rel and int(r['line_number'] or 0) > 0:
            all_ui_counts_line[(src_rel, int(r['line_number'] or 0), r['original_text'])] += 1
        if src_rel:
            all_ui_counts[(src_rel, r['original_text'])] += 1

    exact_claimed_units: set[str] = set()

    def _classify_rows(rows: list[dict[str, Any]], kind: str):
        keyed_rows: list[dict[str, Any]] = []
        legacy_rows: list[dict[str, Any]] = []
        for r in rows:
            if (r['tl_unit_key'] or '') or ((r['tl_language'] or '') and (r['tl_identifier'] or '')):
                keyed_rows.append(r)
            else:
                legacy_rows.append(r)

        # Pass 1: 已有物理键或块定位字段的行先精确校验并记录已占用单元（绝不从模板候选池中消元）
        for r in keyed_rows:
            rid = int(r['id'])
            lang = r['tl_language'] or ''
            tl_id = r['tl_identifier'] or ''
            tl_file = r['tl_file'] or ''
            occ = int(r['tl_block_occ'] or 0)
            seq = int(r['tl_seq'] or 0)
            btype = r['tl_block_type'] or ('strings' if tl_id == 'strings' else 'dialogue')
            uk = r['tl_unit_key'] or ''
            spk = r.get('character', '') if kind == 'dialogue' else ''
            orig = r['original_text'] or ''

            if lang and lang != tgt:
                inactive_layer_rows.append({'kind': kind, 'id': rid, 'tl_language': lang})

            cands: list[dict[str, Any]] = []
            if uk:
                cands = list(unit_by_key.get(uk, []))
            if not cands and lang and tl_id:
                cands = list(unit_by_phys.get((kind, lang, tl_file, btype, tl_id, occ, seq), []))
            if not cands and lang and tl_id and not uk:
                cands = list(unit_by_legacy_key.get((kind, lang, tl_file, tl_id, seq), []))

            if len(cands) == 1:
                u = cands[0]
                u_spk = u.get('speaker') or ''
                u_orig = u.get('original_text') or ''
                matched_unit_keys.add(u['unit_key'])
                exact_claimed_units.add(u['unit_key'])
                if u_orig == orig and (kind == 'ui' or u_spk == spk):
                    exact_matches.append({'kind': kind, 'row_id': rid, 'unit_key': u['unit_key'], 'tl_language': u['tl_language']})
                    row_unit_links.append({
                        'row_kind': kind, 'row_id': rid, 'unit_key': u['unit_key'],
                        'match_type': 'exact', 'conflict_status': '',
                    })
                else:
                    text_changed.append({
                        'kind': kind, 'row_id': rid, 'unit_key': u['unit_key'],
                        'reason': 'text_or_speaker_changed',
                    })
                    row_unit_links.append({
                        'row_kind': kind, 'row_id': rid, 'unit_key': u['unit_key'],
                        'match_type': 'exact_key', 'conflict_status': 'text_or_speaker_changed',
                    })
            elif len(cands) > 1:
                pending_review.append({
                    'kind': kind, 'row_id': rid, 'reason': 'key_collision',
                    'candidate_unit_keys': [u['unit_key'] for u in cands],
                })
                for u in cands:
                    row_unit_links.append({
                        'row_kind': kind, 'row_id': rid, 'unit_key': u['unit_key'],
                        'match_type': 'collision', 'conflict_status': 'key_collision',
                    })
            else:
                db_only_rows.append({'kind': kind, 'row_id': rid, 'tl_language': lang})

        # Pass 2: 无键旧行按全量模板索引生成候选，仅严格双方唯一且未被已键行占用时允许自动回填
        for r in legacy_rows:
            rid = int(r['id'])
            lang = r['tl_language'] or ''
            spk = r.get('character', '') if kind == 'dialogue' else ''
            orig = r['original_text'] or ''
            if lang and lang != tgt:
                inactive_layer_rows.append({'kind': kind, 'id': rid, 'tl_language': lang})
            unlocated_rows.append({'kind': kind, 'id': rid})
            src_rel = _norm_rel_source(r['file_path'])
            if kind == 'dialogue':
                c_lbl = dlg_cand_by_src_spk_txt_lbl.get((src_rel, spk, orig, r['label']), [])
                c_all = dlg_cand_by_src_spk_txt.get((src_rel, spk, orig), [])
                if (len(c_lbl) == 1 and len(c_all) == 1
                        and c_lbl[0]['unit_key'] not in exact_claimed_units
                        and all_dlg_counts_lbl[(src_rel, spk, orig, r['label'])] == 1
                        and all_dlg_counts[(src_rel, spk, orig)] == 1):
                    u = c_lbl[0]
                    matched_unit_keys.add(u['unit_key'])
                    auto_backfill.append({
                        'kind': kind, 'row_id': rid, 'unit_key': u['unit_key'],
                        'tl_language': u['tl_language'], 'tl_file': u['tl_file'],
                        'tl_identifier': u['tl_identifier'], 'tl_block_occ': u['tl_block_occ'],
                        'tl_block_type': u['tl_block_type'], 'tl_seq': u['tl_seq'],
                    })
                    row_unit_links.append({
                        'row_kind': kind, 'row_id': rid, 'unit_key': u['unit_key'],
                        'match_type': 'unique_legacy', 'conflict_status': '',
                    })
                elif c_all:
                    langs = sorted({u['tl_language'] for u in c_all})
                    if len(langs) > 1:
                        reason = 'cross_layer_ambiguous'
                    elif any(u['unit_key'] in exact_claimed_units for u in c_all):
                        reason = 'duplicate_with_keyed_row'
                    else:
                        reason = 'multi_position_ambiguous'
                    pending_review.append({
                        'kind': kind, 'row_id': rid, 'reason': reason,
                        'candidate_languages': langs,
                        'candidate_unit_keys': [u['unit_key'] for u in c_all],
                    })
                    for u in c_all:
                        row_unit_links.append({
                            'row_kind': kind, 'row_id': rid, 'unit_key': u['unit_key'],
                            'match_type': 'legacy_candidate', 'conflict_status': reason,
                        })
                else:
                    db_only_rows.append({'kind': kind, 'row_id': rid, 'tl_language': ''})
            else:
                # UI 缺来源锚点（空 file_path 或行号为 0）绝不自动猜层
                line_no = int(r['line_number'] or 0)
                if not src_rel:
                    pending_review.append({
                        'kind': kind, 'row_id': rid, 'reason': 'ui_missing_anchor',
                        'candidate_unit_keys': [],
                    })
                    continue
                c_line = ui_cand_by_src_line_txt.get((src_rel, line_no, orig), []) if line_no > 0 else []
                c_file = ui_cand_by_src_txt.get((src_rel, orig), [])
                if (len(c_line) == 1 and len(c_file) == 1
                        and c_line[0]['unit_key'] not in exact_claimed_units
                        and all_ui_counts_line[(src_rel, line_no, orig)] == 1
                        and all_ui_counts[(src_rel, orig)] == 1):
                    u = c_line[0]
                    matched_unit_keys.add(u['unit_key'])
                    auto_backfill.append({
                        'kind': kind, 'row_id': rid, 'unit_key': u['unit_key'],
                        'tl_language': u['tl_language'], 'tl_file': u['tl_file'],
                        'tl_identifier': u['tl_identifier'], 'tl_block_occ': u['tl_block_occ'],
                        'tl_block_type': u['tl_block_type'], 'tl_seq': u['tl_seq'],
                    })
                    row_unit_links.append({
                        'row_kind': kind, 'row_id': rid, 'unit_key': u['unit_key'],
                        'match_type': 'unique_legacy', 'conflict_status': '',
                    })
                elif c_file:
                    langs = sorted({u['tl_language'] for u in c_file})
                    if len(langs) > 1:
                        reason = 'cross_layer_ambiguous'
                    elif any(u['unit_key'] in exact_claimed_units for u in c_file):
                        reason = 'duplicate_with_keyed_row'
                    else:
                        reason = 'ui_anchor_ambiguous'
                    pending_review.append({
                        'kind': kind, 'row_id': rid, 'reason': reason,
                        'candidate_languages': langs,
                        'candidate_unit_keys': [u['unit_key'] for u in c_file],
                    })
                    for u in c_file:
                        row_unit_links.append({
                            'row_kind': kind, 'row_id': rid, 'unit_key': u['unit_key'],
                            'match_type': 'legacy_candidate', 'conflict_status': reason,
                        })
                else:
                    db_only_rows.append({'kind': kind, 'row_id': rid, 'tl_language': ''})

    _classify_rows(dlg_rows, 'dialogue')
    _classify_rows(ui_rows, 'ui')

    template_only_units = [
        u['unit_key'] for u in units
        if u.get('unit_key') and u['unit_key'] not in matched_unit_keys
    ]

    return {
        'target_language': tgt,
        'total_db_rows': len(dlg_rows) + len(ui_rows),
        'total_template_units': len(units),
        'exact_matched': len(exact_matches),
        'auto_backfill_candidates': len(auto_backfill),
        'pending_review_count': len(pending_review),
        'text_changed_count': len(text_changed),
        'db_only_count': len(db_only_rows),
        'template_only_count': len(template_only_units),
        'inactive_layer_rows_count': len(inactive_layer_rows),
        'unlocated_rows_count': len(unlocated_rows),
        'collisions': collisions,
        'exact_matches': exact_matches,
        'auto_backfill': auto_backfill,
        'pending_review': pending_review,
        'text_changed': text_changed,
        'db_only_rows': db_only_rows,
        'template_only_units': template_only_units,
        'row_unit_links': row_unit_links,
    }


def _collect_row_refs(conn, kind: str, row_id: int) -> dict[str, Any]:
    """收集指向指定业务行 (kind, row_id) 的全部关联表记录，供归档保存与恢复重建。"""
    ur_rows = [
        dict(r) for r in conn.execute(
            "SELECT id, target_kind, target_id, new_original, old_original, old_translation, "
            "ratio, status, expected_translation, expected_binding "
            "FROM update_review WHERE target_kind=? AND target_id=? ORDER BY id",
            (kind, row_id),
        ).fetchall()
    ]
    row_key = f'{kind}-{row_id}'
    lp_rows = [
        dict(r) for r in conn.execute(
            "SELECT scope_type, scope_key, mode, detected_lang, override_lang, "
            "candidates_json, evidence_json, detector_version, revision, updated_at "
            "FROM source_language_profiles WHERE scope_type='row' AND scope_key=?",
            (row_key,),
        ).fetchall()
    ]
    link_rows = [
        dict(r) for r in conn.execute(
            "SELECT row_kind, row_id, unit_key, match_type, conflict_status, created_at "
            "FROM tl_row_unit_links WHERE row_kind=? AND row_id=? ORDER BY unit_key",
            (kind, row_id),
        ).fetchall()
    ]
    tl_unit_keys = [
        r['unit_key'] for r in conn.execute(
            "SELECT unit_key FROM tl_units WHERE row_kind=? AND row_id=? ORDER BY unit_key",
            (kind, row_id),
        ).fetchall()
    ]
    stream = conn.execute(
        'SELECT stream_id, current_snapshot FROM name_decision_rows WHERE kind=? AND row_id=?',
        (kind, row_id)).fetchone()
    return {
        **({'name_decisions': dict(stream)} if stream else {}),
        'update_review': ur_rows,
        'row_language_profiles': lp_rows,
        'row_unit_links': link_rows,
        'tl_unit_keys': tl_unit_keys,
    }


def _find_blocking_failed_batches(conn, archived_ids_by_kind: dict[str, set[int]]) -> list[dict[str, Any]]:
    """检查 failed_batches 中是否有无法安全迁移的待核验批次引用了即将归档的行 ID。"""
    blocking: list[dict[str, Any]] = []
    rows = conn.execute(
        "SELECT id, content_type, items_json FROM failed_batches ORDER BY id"
    ).fetchall()
    for r in rows:
        ctype = r['content_type'] or ''
        target_ids = archived_ids_by_kind.get(ctype)
        if not target_ids:
            continue
        try:
            items = json.loads(r['items_json'] or '[]')
        except (TypeError, ValueError):
            blocking.append({
                'table': 'failed_batches',
                'batch_id': int(r['id']),
                'content_type': ctype,
                'row_ids': [],
                'reason': '暂存失败批次内容损坏无法校验引用关系，已阻止归档',
            })
            continue
        hit_ids = sorted({
            int(it['id']) for it in items
            if isinstance(it, dict) and str(it.get('id', '')).isdigit() and int(it['id']) in target_ids
        })
        if hit_ids:
            blocking.append({
                'table': 'failed_batches',
                'batch_id': int(r['id']),
                'content_type': ctype,
                'row_ids': hit_ids,
                'reason': '暂存失败批次引用了待归档行 ID，请先处理或清空失败批次后再整理层',
            })
    return blocking


def _active_language(conn) -> str:
    row = conn.execute("SELECT value FROM project_meta WHERE key='tl_target_language'").fetchone()
    return ((row[0] if row else '') or '').strip() or 'chinese'


def _project_scope(conn) -> dict:
    return dict(conn.execute("SELECT key,value FROM project_meta WHERE key IN "
                             "('translation_project_id','workspace_generation')"))


def _advance_layer(conn, change: tuple[str, int, str] | None) -> None:
    """与主表变更一起提交目录服务签发的代次及回执。独立工具没有目录登记。"""
    scope = _project_scope(conn)
    if change is None:
        if scope:
            raise ValueError('翻译层变更需要先在项目目录中登记，请重新打开项目')
        return
    identity, generation, receipt = change
    if scope != {'translation_project_id': identity, 'workspace_generation': str(generation)}:
        raise ValueError('项目身份或版本已变化，请重新预览')
    conn.executemany("INSERT OR REPLACE INTO project_meta(key,value) VALUES(?,?)",
                     [('workspace_generation', str(generation + 1)), ('layer_change_receipt', receipt)])


def _build_archive_plan_conn(conn, target_language: str) -> dict[str, Any]:
    """在当前连接/快照上计算混层归档计划（只读，不修改任何数据）。"""
    archived_items: list[dict[str, Any]] = []
    by_layer: dict[str, dict[str, int]] = {}
    archived_ids_by_kind: dict[str, set[int]] = {'dialogue': set(), 'ui': set()}
    unlocated_count = 0
    active_count = 0

    for table, kind, cols in (
        ('dialogues', 'dialogue', DIALOGUE_FULL_COLS),
        ('ui_texts', 'ui', UI_FULL_COLS),
    ):
        for r in conn.execute(f"SELECT * FROM {table} ORDER BY id").fetchall():
            snap = _row_snapshot_dict(r, cols)
            lang = (snap.get('tl_language') or '').strip()
            if not lang:
                unlocated_count += 1
                continue
            if lang == target_language:
                active_count += 1
                continue
            # 严格确认为非目标层
            rid = int(snap['id'])
            archived_ids_by_kind[kind].add(rid)
            refs = _collect_row_refs(conn, kind, rid)
            archived_items.append({
                'row_kind': kind,
                'original_row_id': rid,
                'tl_language': lang,
                'tl_unit_key': snap.get('tl_unit_key') or '',
                'row': snap,
                'refs': refs,
            })
            st = by_layer.setdefault(lang, {'dialogue': 0, 'ui': 0, 'translated': 0, 'manual_reviewed': 0})
            st[kind] += 1
            if snap.get('is_translated'):
                st['translated'] += 1
            if (int(snap.get('name_reviewed') or 0) != 0 or snap.get('translated_template')
                    or refs.get('name_decisions', {}).get('current_snapshot')):
                st['manual_reviewed'] += 1

    blocking_refs = _find_blocking_failed_batches(conn, archived_ids_by_kind)
    conflicts: list[str] = []
    if target_language != _active_language(conn):
        conflicts.append('归档目标与当前活动层不一致，请先核对项目设置')
    if not archived_items:
        conflicts.append('主表中没有已确认的非活动层记录需要归档')
    elif active_count == 0:
        conflicts.append(
            f"主表中不存在任何属于目标层「{target_language}」的活动记录，已阻止全量归档"
        )
    for b in blocking_refs:
        if b['row_ids']:
            conflicts.append(f"failed_batches #{b['batch_id']} 引用了 {len(b['row_ids'])} 条待归档行")
        else:
            conflicts.append(f"failed_batches #{b['batch_id']} {b['reason']}")

    digest = _digest({
        'op': 'layer_archive',
        'project': _project_scope(conn),
        'target_language': target_language,
        'active_count': active_count,
        'unlocated_count': unlocated_count,
        'items': archived_items,
    })

    return {
        'target_language': target_language,
        'active_rows': active_count,
        'unlocated_rows': unlocated_count,
        'archive_count': len(archived_items),
        'archive_translated': sum(1 for it in archived_items if it['row'].get('is_translated')),
        'archive_manual_or_bound': sum(
            1 for it in archived_items
            if int(it['row'].get('name_reviewed') or 0) != 0 or it['row'].get('translated_template')
            or it['refs'].get('name_decisions', {}).get('current_snapshot')
        ),
        'by_layer': by_layer,
        'blocking_refs': blocking_refs,
        'conflicts': conflicts,
        'can_apply': len(conflicts) == 0,
        'digest': digest,
        'samples': [
            {
                'kind': it['row_kind'],
                'id': it['original_row_id'],
                'tl_language': it['tl_language'],
                'original': (it['row'].get('original_text') or '')[:120],
                'is_translated': bool(it['row'].get('is_translated')),
            }
            for it in archived_items[:15]
        ],
        '_items': archived_items,
    }


def preview_layer_archive(db, target_language: str | None = None) -> dict[str, Any]:
    """预览将主表中已确认的非活动层记录归档移出主表的影响（零修改）。"""
    tgt = (target_language or db.get_meta('tl_target_language') or 'chinese').strip() or 'chinese'
    with db._lock:
        if db._conn is None:
            db.connect()
        plan = _build_archive_plan_conn(db._conn, tgt)
    plan.pop('_items', None)
    return plan


def apply_layer_archive(db, digest: str, target_language: str | None = None, *,
                        change: tuple[str, int, str] | None = None) -> dict[str, Any]:
    """校验预览摘要、引用完整性与行数/译文守恒后，单库事务将非活动层记录归档移出主表。"""
    if not (digest or '').strip():
        raise ValueError('缺少层整理预览摘要，请先预览再确认归档')
    tgt = (target_language or db.get_meta('tl_target_language') or 'chinese').strip() or 'chinese'
    now = _now_iso()

    with db.exclusive_transaction() as conn:
        plan = _build_archive_plan_conn(conn, tgt)
        if plan['conflicts']:
            raise ValueError('；'.join(plan['conflicts']))
        if plan['digest'] != digest:
            raise ValueError('主表或翻译层状态已变化，请重新预览后再归档')

        items = plan['_items']
        before_total = (
            int(conn.execute("SELECT COUNT(*) FROM dialogues").fetchone()[0])
            + int(conn.execute("SELECT COUNT(*) FROM ui_texts").fetchone()[0])
        )
        before_tr = (
            int(conn.execute("SELECT COALESCE(SUM(is_translated), 0) FROM dialogues").fetchone()[0])
            + int(conn.execute("SELECT COALESCE(SUM(is_translated), 0) FROM ui_texts").fetchone()[0])
        )

        summary = {
            'items_digest': _digest(items),
            'archive_count': plan['archive_count'],
            'archive_translated': plan['archive_translated'],
            'archive_manual_or_bound': plan['archive_manual_or_bound'],
            'by_layer': plan['by_layer'],
            'unlocated_rows': plan['unlocated_rows'],
        }
        cur = conn.execute(
            "INSERT INTO tl_layer_archive_batches "
            "(target_language, status, digest, summary_json, created_at, restored_at) "
            "VALUES (?, 'archived', ?, ?, ?, '')",
            (tgt, digest, json.dumps(summary, ensure_ascii=False, sort_keys=True), now),
        )
        batch_id = int(cur.lastrowid)

        conn.executemany(
            "INSERT INTO tl_layer_archive "
            "(batch_id, row_kind, original_row_id, tl_language, tl_unit_key, row_json, refs_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    batch_id,
                    it['row_kind'],
                    it['original_row_id'],
                    it['tl_language'],
                    it['tl_unit_key'],
                    json.dumps(it['row'], ensure_ascii=False, sort_keys=True),
                    json.dumps(it['refs'], ensure_ascii=False, sort_keys=True),
                    now,
                )
                for it in items
            ],
        )

        for it in items:
            kind = it['row_kind']
            rid = it['original_row_id']
            table = 'dialogues' if kind == 'dialogue' else 'ui_texts'
            del_cur = conn.execute(f"DELETE FROM {table} WHERE id=?", (rid,))
            if del_cur.rowcount != 1:
                raise RuntimeError(f'归档删除行数异常：{table} #{rid}')
            stream = it['refs'].get('name_decisions')
            if stream:
                conn.execute('UPDATE name_decision_rows SET row_id=NULL WHERE stream_id=?',
                             (stream['stream_id'],))
            if it['refs']['update_review']:
                conn.execute(
                    "DELETE FROM update_review WHERE target_kind=? AND target_id=?",
                    (kind, rid),
                )
            if it['refs']['row_language_profiles']:
                conn.execute(
                    "DELETE FROM source_language_profiles WHERE scope_type='row' AND scope_key=?",
                    (f'{kind}-{rid}',),
                )
            if it['refs']['row_unit_links']:
                conn.execute(
                    "DELETE FROM tl_row_unit_links WHERE row_kind=? AND row_id=?",
                    (kind, rid),
                )
            if it['refs']['tl_unit_keys']:
                conn.execute(
                    "UPDATE tl_units SET row_id=0 WHERE row_kind=? AND row_id=?",
                    (kind, rid),
                )

        # 守恒核验：归档前后总行数与总已译数必须严格守恒
        after_total = (
            int(conn.execute("SELECT COUNT(*) FROM dialogues").fetchone()[0])
            + int(conn.execute("SELECT COUNT(*) FROM ui_texts").fetchone()[0])
        )
        after_tr = (
            int(conn.execute("SELECT COALESCE(SUM(is_translated), 0) FROM dialogues").fetchone()[0])
            + int(conn.execute("SELECT COALESCE(SUM(is_translated), 0) FROM ui_texts").fetchone()[0])
        )
        archived_in_batch = int(
            conn.execute("SELECT COUNT(*) FROM tl_layer_archive WHERE batch_id=?", (batch_id,)).fetchone()[0]
        )
        if archived_in_batch != len(items) or (after_total + archived_in_batch) != before_total:
            raise RuntimeError('归档行数守恒校验失败，已整批回滚')
        if (after_tr + plan['archive_translated']) != before_tr:
            raise RuntimeError('归档已译条数守恒校验失败，已整批回滚')
        _advance_layer(conn, change)

    if hasattr(db, 'invalidate_name_caches'):
        db.invalidate_name_caches()
    return {
        'batch_id': batch_id,
        'target_language': tgt,
        'archived_count': plan['archive_count'],
        'archived_translated': plan['archive_translated'],
        'remaining_rows': after_total,
        'unlocated_rows': plan['unlocated_rows'],
        'by_layer': plan['by_layer'],
    }


def _build_restore_plan_conn(conn, batch_id: int | None = None) -> dict[str, Any]:
    if batch_id is not None:
        batch = conn.execute(
            "SELECT id, target_language, status, digest, summary_json, created_at, restored_at "
            "FROM tl_layer_archive_batches WHERE id=?",
            (int(batch_id),),
        ).fetchone()
    else:
        batch = conn.execute(
            "SELECT id, target_language, status, digest, summary_json, created_at, restored_at "
            "FROM tl_layer_archive_batches WHERE status='archived' ORDER BY id DESC LIMIT 1"
        ).fetchone()

    if not batch:
        return {
            'batch_id': batch_id,
            'can_apply': False,
            'conflicts': ['没有可恢复的翻译层归档批次'],
            'restore_count': 0,
            'digest': '',
            '_items': [],
        }

    bid = int(batch['id'])
    conflicts: list[str] = []
    if batch['status'] != 'archived':
        conflicts.append(f"归档批次 #{bid} 当前状态为 {batch['status']}，不可重复恢复")
    if batch['target_language'] != _active_language(conn):
        conflicts.append('归档目标与当前活动层不一致，请先核对项目设置')

    rows = conn.execute(
        "SELECT id, row_kind, original_row_id, tl_language, tl_unit_key, row_json, refs_json "
        "FROM tl_layer_archive WHERE batch_id=? ORDER BY id",
        (bid,),
    ).fetchall()
    items = []
    id_conflicts: list[dict[str, Any]] = []
    ref_conflicts: list[dict[str, Any]] = []

    for r in rows:
        kind = r['row_kind']
        rid = int(r['original_row_id'])
        table = 'dialogues' if kind == 'dialogue' else 'ui_texts'
        row_data = json.loads(r['row_json'] or '{}')
        refs_data = json.loads(r['refs_json'] or '{}')
        stream = refs_data.get('name_decisions')
        if stream and not conn.execute(
                'SELECT 1 FROM name_decision_rows WHERE kind=? AND row_id IS NULL '
                'AND stream_id=? AND current_snapshot IS ?',
                (kind, stream['stream_id'], stream['current_snapshot'])).fetchone():
            ref_conflicts.append({'table': 'name_decision_rows', 'id': rid})
        items.append({
            'row_kind': kind,
            'original_row_id': rid,
            'tl_language': r['tl_language'],
            'tl_unit_key': r['tl_unit_key'],
            'row': row_data,
            'refs': refs_data,
        })
        for uk in refs_data.get('tl_unit_keys') or ():
            if not conn.execute(
                "SELECT 1 FROM tl_units WHERE unit_key=? AND row_kind=? AND row_id=0",
                (uk, kind),
            ).fetchone():
                ref_conflicts.append({'table': 'tl_units', 'unit_key': uk})
        if conn.execute(
            "SELECT 1 FROM tl_row_unit_links WHERE row_kind=? AND row_id=? LIMIT 1", (kind, rid)
        ).fetchone():
            ref_conflicts.append({'table': 'tl_row_unit_links', 'id': rid})
        exists = conn.execute(f"SELECT 1 FROM {table} WHERE id=?", (rid,)).fetchone()
        if exists:
            id_conflicts.append({'kind': kind, 'id': rid})
        for ur in refs_data.get('update_review') or ():
            if conn.execute("SELECT 1 FROM update_review WHERE id=?", (int(ur['id']),)).fetchone():
                ref_conflicts.append({'table': 'update_review', 'id': int(ur['id'])})
        for lp in refs_data.get('row_language_profiles') or ():
            if conn.execute(
                "SELECT 1 FROM source_language_profiles WHERE scope_type=? AND scope_key=?",
                (lp['scope_type'], lp['scope_key']),
            ).fetchone():
                ref_conflicts.append({'table': 'source_language_profiles', 'scope_key': lp['scope_key']})

    summary = json.loads(batch['summary_json'])
    if (not items or len(items) != summary.get('archive_count')
            or ('items_digest' in summary and summary['items_digest'] != _digest(items))):
        conflicts.append('归档记录缺失或内容发生变化，拒绝不完整恢复')
    if id_conflicts:
        conflicts.append(f"主表已有 {len(id_conflicts)} 个目标 ID 被后续新数据占用，拒绝覆盖恢复")
    if ref_conflicts:
        conflicts.append(f"关联表已有 {len(ref_conflicts)} 条冲突记录，拒绝覆盖恢复")

    digest = _digest({
        'op': 'layer_restore',
        'project': _project_scope(conn),
        'batch_id': bid,
        'status': batch['status'],
        'count': len(items),
        'items': items,
    })
    return {
        'batch_id': bid,
        'target_language': batch['target_language'],
        'restore_count': len(items),
        'id_conflicts': id_conflicts[:20],
        'ref_conflicts': ref_conflicts[:20],
        'conflicts': conflicts,
        'can_apply': len(conflicts) == 0,
        'digest': digest,
        '_items': items,
    }


def preview_layer_restore(db, batch_id: int | None = None) -> dict[str, Any]:
    """预览从归档批次恢复非活动层记录（检查 ID 占用与关联冲突，绝不覆盖新数据）。"""
    with db._lock:
        if db._conn is None:
            db.connect()
        plan = _build_restore_plan_conn(db._conn, batch_id)
    plan.pop('_items', None)
    return plan


def apply_layer_restore(db, batch_id: int | None, digest: str, *,
                        change: tuple[str, int, str] | None = None) -> dict[str, Any]:
    """单库事务原样恢复归档批次（含原 ID、模板、绑定、忽略与全部关联引用），并核验逐行还原。"""
    if not (digest or '').strip():
        raise ValueError('缺少恢复预览摘要，请先预览后再确认恢复')
    now = _now_iso()

    with db.exclusive_transaction() as conn:
        plan = _build_restore_plan_conn(conn, batch_id)
        if plan['conflicts']:
            raise ValueError('；'.join(plan['conflicts']))
        if plan['digest'] != digest:
            raise ValueError('归档或主表状态已变化，请重新预览恢复')

        bid = int(plan['batch_id'])
        items = plan['_items']

        for it in items:
            kind = it['row_kind']
            row = it['row']
            refs = it['refs']
            if kind == 'dialogue':
                cols = DIALOGUE_FULL_COLS
                table = 'dialogues'
            else:
                cols = UI_FULL_COLS
                table = 'ui_texts'
            placeholders = ', '.join('?' for _ in cols)
            col_list = ', '.join(cols)
            conn.execute(
                f"INSERT INTO {table} ({col_list}) VALUES ({placeholders})",
                tuple(row.get(c, 0 if c in ('id', 'line_number', 'is_translated', 'name_reviewed', 'tl_seq', 'tl_block_occ') else '') for c in cols),
            )
            # INSERT 触发器会按当前规则重算模板，须显式写回归档时的精确模板与人工审查状态
            conn.execute(
                f"UPDATE {table} SET original_template=?, translated_template=?, "
                "name_reviewed=?, ignored_binding=? WHERE id=?",
                (
                    row.get('original_template', ''),
                    row.get('translated_template', ''),
                    int(row.get('name_reviewed', 0) or 0),
                    row.get('ignored_binding', ''),
                    int(it['original_row_id']),
                ),
            )
            stream = refs.get('name_decisions')
            if stream:
                conn.execute('UPDATE name_decision_rows SET row_id=? WHERE stream_id=?',
                             (it['original_row_id'], stream['stream_id']))
            for ur in refs.get('update_review') or ():
                conn.execute(
                    "INSERT INTO update_review "
                    "(id, target_kind, target_id, new_original, old_original, old_translation, "
                    "ratio, status, expected_translation, expected_binding) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        int(ur['id']), ur['target_kind'], int(ur['target_id']),
                        ur['new_original'], ur['old_original'], ur['old_translation'],
                        ur['ratio'], ur['status'], ur.get('expected_translation', ''),
                        ur.get('expected_binding', ''),
                    ),
                )
                # 升级时已随语言层移出复核表的旧建议，只在首次恢复时补归档。
                if 'expected_translation' not in ur:
                    db._archive_legacy_reviews_conn(conn, int(ur['id']))
            for lp in refs.get('row_language_profiles') or ():
                conn.execute(
                    "INSERT INTO source_language_profiles "
                    "(scope_type, scope_key, mode, detected_lang, override_lang, "
                    " candidates_json, evidence_json, detector_version, revision, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        lp['scope_type'], lp['scope_key'], lp['mode'],
                        lp['detected_lang'], lp['override_lang'],
                        lp['candidates_json'], lp['evidence_json'],
                        lp['detector_version'], int(lp['revision'] or 1), lp['updated_at'],
                    ),
                )
            for lk in refs.get('row_unit_links') or ():
                conn.execute(
                    "INSERT INTO tl_row_unit_links "
                    "(row_kind, row_id, unit_key, match_type, conflict_status, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        lk['row_kind'], int(lk['row_id']), lk['unit_key'],
                        lk['match_type'], lk['conflict_status'], lk['created_at'],
                    ),
                )
            for uk in refs.get('tl_unit_keys') or ():
                cur = conn.execute(
                    "UPDATE tl_units SET row_id=? WHERE unit_key=? AND row_kind=? AND row_id=0",
                    (int(it['original_row_id']), uk, kind),
                )
                if cur.rowcount != 1:
                    raise ValueError('归档关联的模板单元已变化，请重新预览')

            # 逐行核验还原后的行与归档快照完全一致
            restored = conn.execute(
                f"SELECT * FROM {table} WHERE id=?", (int(it['original_row_id']),)
            ).fetchone()
            if restored is None or _row_snapshot_dict(restored, cols) != {c: row.get(c, 0 if c in ('id', 'line_number', 'is_translated', 'name_reviewed', 'tl_seq', 'tl_block_occ') else '') for c in cols}:
                raise RuntimeError(f'还原一致性校验失败：{table} #{it["original_row_id"]}')

        conn.execute(
            "UPDATE tl_layer_archive_batches SET status='restored', restored_at=? WHERE id=?",
            (now, bid),
        )
        _advance_layer(conn, change)

    if hasattr(db, 'invalidate_name_caches'):
        db.invalidate_name_caches()
    return {
        'batch_id': bid,
        'restored_count': len(items),
        'target_language': plan['target_language'],
    }


def list_archive_batches(db, limit: int = 20) -> list[dict[str, Any]]:
    with db._lock:
        if db._conn is None:
            db.connect()
        rows = db._conn.execute(
            "SELECT id, target_language, status, digest, summary_json, created_at, restored_at "
            "FROM tl_layer_archive_batches ORDER BY id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        try:
            d['summary'] = json.loads(d.pop('summary_json') or '{}')
        except (TypeError, ValueError):
            d['summary'] = {}
        out.append(d)
    return out
