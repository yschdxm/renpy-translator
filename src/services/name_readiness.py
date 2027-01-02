"""人名数据统一准备服务与项目级并发协调器（Batch B / C 核心）。

职责：
1. 统一入口 `ensure_name_data`：供新建项目、打开旧项目、后台定时任务、重新扫描、
   设置变更与使用前门控共用，离线零模型调用。
2. 旧规则推断与自动升级：与历史默认一致的 v2 旧库自动升级为 v3 并写入独立的
   `name_ruleset_events`，严格保留显式 v2/legacy/und/人工覆盖；历史缺失且有改动痕迹时
   标记 `legacy_unknown` 并保留现状。
3. 写锁外只读快照计算 + 单库独占事务原子提交：绝不在写锁内扫盘或执行全表 UDF 更新；
   仅对实际变化的未人工锁定行做条件差异更新；无变化重扫幂等不递增 generation/revision。
4. 应用级 `NamePreparationCoordinator`：按规范化 `db_path.resolve()` 单飞合并同项目任务、
   支持轻检查期间升级为强制核验、工作线程独占独立 `ProjectDatabase` 连接并在 finally 关闭，
   项目切换/删除/移动/关停前可安全排空并释放 Windows 文件句柄。
"""
from __future__ import annotations

import asyncio
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import threading
import time
from typing import Any, Callable
import uuid

from db.base import Base
from db.character_repo import CharacterRepo
from db.template_repo import TemplateRepo
from services.game_pipeline import extract_character_name_sources
from services.name_matching.analyzer import ANALYZER_VERSION
from services.name_matching.language import (
    DETECTOR_VERSION,
    LanguageConfig,
    plan_language_profile_updates,
)
from services.name_matching.resources import RESOURCE_VERSION, normalize_bcp47
from services.name_policy import validate_policies
from services.name_review import ALGO_VERSION
from services.name_template import NameTemplates, RULESET_LEGACY, RULESET_V2, RULESET_V3, VALID_RULESETS

CHARACTERS_COMPONENT_VERSION = 'char-src-v2'
LANGUAGE_COMPONENT_VERSION = DETECTOR_VERSION
ANALYSIS_COMPONENT_VERSION = f'{ANALYZER_VERSION}|{RESOURCE_VERSION}'
LAYERS_COMPONENT_VERSION = 'layers-diag-v1'
REVIEW_COMPONENT_VERSION = f'review-v{ALGO_VERSION}'

VALID_TRIGGERS = ('open', 'create', 'update', 'rescan', 'settings', 'before_use')


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _stable_hash(payload: Any) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def normalize_project_key(db_path: str | Path) -> str:
    """规范化项目数据库绝对路径作为协调器唯一键（Windows 同时规范大小写）。"""
    p = Path(db_path).resolve()
    return os.path.normcase(str(p))


def _scan_source_inventory(
    game_work_dir: Path | None,
    *,
    force_verify: bool = False,
    cancel: threading.Event | None = None, progress=None,
) -> dict[str, Any]:
    """扫描项目源码文件清单与摘要。

    始终计算基于 (相对路径, 大小, mtime_ns) 的 stat_digest；
    force_verify=True 时额外计算基于文件内容的 content_digest，覆盖同大小同时间戳替换。
    保留 Ren'Py 相对路径大小写。
    """
    if game_work_dir is None or not Path(game_work_dir).is_dir():
        empty_stat = _stable_hash({'exists': False, 'mode': 'stat'})
        empty_content = _stable_hash({'exists': False, 'mode': 'content'})
        return {
            'exists': False,
            'file_count': 0,
            'entries': [],
            'stat_digest': empty_stat,
            'content_digest': empty_content if force_verify else '',
            'digest': empty_stat,
            'failed_files': [],
            'mode': 'content' if force_verify else 'stat',
        }
    root = Path(game_work_dir)
    raw_files = sorted(
        {p for p in root.rglob('*.rpy')} | {p for p in root.rglob('*_ren.py')},
        key=lambda p: p.relative_to(root).as_posix(),
    )
    stat_entries: list[list[Any]] = []
    content_entries: list[list[Any]] = []
    failed_files: list[dict[str, str]] = []
    from services.transfer_progress import tracked
    for path in tracked(raw_files, progress, '正在核验源码'):
        if cancel is not None and cancel.is_set():
            raise InterruptedError('源码清单扫描已取消')
        rel = path.relative_to(root)
        if 'tl' in rel.parts:
            continue
        norm_lower = rel.as_posix().lower()
        if 'unit_test' in norm_lower or 'integration_test' in norm_lower:
            continue
        rel_posix = rel.as_posix()
        try:
            st = path.stat()
            stat_entries.append([rel_posix, int(st.st_size), int(st.st_mtime_ns)])
            if force_verify:
                h = hashlib.sha256()
                with open(path, 'rb') as f:
                    while True:
                        chunk = f.read(65536)
                        if not chunk:
                            break
                        h.update(chunk)
                content_entries.append([rel_posix, int(st.st_size), h.hexdigest()])
        except OSError as exc:
            failed_files.append({'file': rel_posix, 'error': str(exc)})
            stat_entries.append([rel_posix, -1, 'unreadable'])
            if force_verify:
                content_entries.append([rel_posix, -1, 'unreadable'])

    stat_digest = _stable_hash({'exists': True, 'mode': 'stat', 'entries': stat_entries})
    content_digest = (
        _stable_hash({'exists': True, 'mode': 'content', 'entries': content_entries})
        if force_verify else ''
    )
    return {
        'exists': True,
        'file_count': len(stat_entries),
        'entries': content_entries if force_verify else stat_entries,
        'stat_digest': stat_digest,
        'content_digest': content_digest,
        'digest': stat_digest,
        'failed_files': failed_files,
        'mode': 'content' if force_verify else 'stat',
    }


def _compute_content_digest(game_work_dir: Path | None, *, cancel: threading.Event | None = None) -> str:
    """在执行源码解析时顺带计算 content_digest，使首次 open 后立刻具备内容基线，避免 open → rescan 误写。"""
    inv = _scan_source_inventory(game_work_dir, force_verify=True, cancel=cancel)
    return inv['content_digest']


def _infer_ruleset_plan(
    meta: dict[str, Any],
    history_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """根据 name_policy_meta 与完整 name_policy_history 推断规则来源与是否自动升级。"""
    cur_ruleset = str(meta.get('ruleset') or RULESET_V3)
    if cur_ruleset not in VALID_RULESETS:
        cur_ruleset = RULESET_V3
    cur_origin = str(meta.get('ruleset_origin') or '')
    cur_rev = int(meta.get('revision') or 1)
    cur_rs_rev = int(meta.get('ruleset_revision') or 1)

    # 已有明确来源：严格尊重用户选择或既有判断
    if cur_origin == 'user':
        return {
            'target_ruleset': cur_ruleset,
            'target_origin': 'user',
            'upgraded': False,
            'origin_changed': False,
            'before_ruleset': cur_ruleset,
            'before_origin': cur_origin,
            'new_ruleset_revision': cur_rs_rev,
            'issues': [],
            'summary': '',
        }
    if cur_origin == 'legacy_unknown':
        return {
            'target_ruleset': cur_ruleset,
            'target_origin': 'legacy_unknown',
            'upgraded': False,
            'origin_changed': False,
            'before_ruleset': cur_ruleset,
            'before_origin': cur_origin,
            'new_ruleset_revision': cur_rs_rev,
            'issues': [{
                'code': 'ruleset_legacy_unknown',
                'message': f'当前规则 {cur_ruleset} 无法确认是否为历史默认值，已保留现状；可在角色策略中预览并手动切换为 v3',
            }],
            'summary': '',
        }
    if cur_origin == 'default':
        if cur_ruleset == RULESET_V2:
            return {
                'target_ruleset': RULESET_V3,
                'target_origin': 'default',
                'upgraded': True,
                'origin_changed': False,
                'before_ruleset': RULESET_V2,
                'before_origin': 'default',
                'new_ruleset_revision': cur_rs_rev + 1,
                'issues': [],
                'summary': '默认规则自动升级：v2 → v3',
            }
        if cur_ruleset == RULESET_LEGACY:
            # legacy 从未作为默认规则存在，归为用户锁定
            return {
                'target_ruleset': RULESET_LEGACY,
                'target_origin': 'user',
                'upgraded': False,
                'origin_changed': True,
                'before_ruleset': RULESET_LEGACY,
                'before_origin': 'default',
                'new_ruleset_revision': cur_rs_rev,
                'issues': [],
                'summary': '',
            }
        return {
            'target_ruleset': cur_ruleset,
            'target_origin': 'default',
            'upgraded': False,
            'origin_changed': False,
            'before_ruleset': cur_ruleset,
            'before_origin': 'default',
            'new_ruleset_revision': cur_rs_rev,
            'issues': [],
            'summary': '',
        }

    # cur_origin == ''：历史旧库首次识别
    if cur_ruleset == RULESET_LEGACY:
        return {
            'target_ruleset': RULESET_LEGACY,
            'target_origin': 'user',
            'upgraded': False,
            'origin_changed': True,
            'before_ruleset': RULESET_LEGACY,
            'before_origin': '',
            'new_ruleset_revision': cur_rs_rev,
            'issues': [],
            'summary': '',
        }

    # 检查历史中是否存在任何显式规则变更
    ruleset_touched_in_history = False
    history_corrupt = False
    ordered_hist = sorted(history_rows, key=lambda h: int(h.get('id') or 0))
    # 旧版本每次策略变更都写入 revision。只见到尾部历史不能证明从未锁定。
    if len(ordered_hist) != cur_rev - 1:
        history_corrupt = True
    for expected_rev, h in enumerate(ordered_hist, start=2):
        if h.get('revision') != expected_rev:
            history_corrupt = True
        # 旧版同值选择只记录在操作摘要中，前后快照里的规则完全相同。
        if any(part.strip() == f'切换规则版本为 {cur_ruleset}'
               for part in str(h.get('summary') or '').split('；')):
            ruleset_touched_in_history = True
        try:
            b_snap = json.loads(h.get('before_snapshot') or '{}')
            a_snap = json.loads(h.get('after_snapshot') or '{}')
        except (TypeError, ValueError):
            history_corrupt = True
            continue
        if not isinstance(b_snap, dict) or not isinstance(a_snap, dict):
            history_corrupt = True
            continue
        b_rs = b_snap.get('ruleset')
        a_rs = a_snap.get('ruleset')
        if b_rs not in VALID_RULESETS or a_rs not in VALID_RULESETS or a_rs != cur_ruleset:
            history_corrupt = True
        if b_rs and a_rs and b_rs != a_rs:
            ruleset_touched_in_history = True

    if cur_ruleset == RULESET_V3:
        inferred_origin = 'user' if ruleset_touched_in_history else 'default'
        return {
            'target_ruleset': RULESET_V3,
            'target_origin': inferred_origin,
            'upgraded': False,
            'origin_changed': True,
            'before_ruleset': RULESET_V3,
            'before_origin': '',
            'new_ruleset_revision': cur_rs_rev,
            'issues': [],
            'summary': '',
        }

    # cur_ruleset == 'v2' 且历史无 origin 列
    if ruleset_touched_in_history:
        # 历史明确出现过规则切换且最终停在 v2 → 尊重用户显式选择
        return {
            'target_ruleset': RULESET_V2,
            'target_origin': 'user',
            'upgraded': False,
            'origin_changed': True,
            'before_ruleset': RULESET_V2,
            'before_origin': '',
            'new_ruleset_revision': cur_rs_rev,
            'issues': [],
            'summary': '',
        }

    # 历史缺失且存在改动痕迹或历史损坏 → 记 legacy_unknown，保留 v2 并提示预览
    if history_corrupt or (cur_rev > 1 and not ordered_hist):
        return {
            'target_ruleset': RULESET_V2,
            'target_origin': 'legacy_unknown',
            'upgraded': False,
            'origin_changed': True,
            'before_ruleset': RULESET_V2,
            'before_origin': '',
            'new_ruleset_revision': cur_rs_rev,
            'issues': [{
                'code': 'ruleset_legacy_unknown',
                'message': '旧项目规则历史不完整且存在修改痕迹，已保守保留 v2，可在角色策略中预览后手动切换 v3',
            }],
            'summary': '',
        }

    # 与历史默认一致、从未显式修改规则且证据完整（含 revision=1 或仅有角色策略修改的历史）→ 自动升级到 v3
    return {
        'target_ruleset': RULESET_V3,
        'target_origin': 'default',
        'upgraded': True,
        'origin_changed': True,
        'before_ruleset': RULESET_V2,
        'before_origin': 'default',
        'new_ruleset_revision': cur_rs_rev + 1,
        'issues': [],
        'summary': '旧项目默认规则自动升级：v2 → v3（如曾手动选择 v2，可在规则历史中一键回退并锁定）',
    }


def _read_readiness_rows(db) -> list[dict[str, Any]]:
    """使用独立只读快照连接（或内存库读锁）快速读取准备所需最小列，避免占用写锁。"""
    db_file = None
    use_ro = False
    with db._lock:
        if db._conn is None:
            db.connect()
        if (db.db_path
                and str(db.db_path) != ':memory:'
                and not db._conn.in_transaction
                and Path(db.db_path).is_file()):
            use_ro = True
            db_file = str(db.db_path)

    raw_batches: list[tuple[str, list[tuple]]] = []
    manual: set[tuple[str, int]] = set()

    def _fetch(conn):
        cur = conn.cursor()
        cur.row_factory = None
        try:
            manual.update(cur.execute(
                'SELECT kind, row_id FROM name_decision_rows '
                'WHERE row_id IS NOT NULL AND current_snapshot IS NOT NULL'
            ))
            for table, kind in (('dialogues', 'dialogue'), ('ui_texts', 'ui')):
                cur.execute(
                    f"SELECT id, file_path, line_number, label, original_text, "
                    f"COALESCE(original_template, ''), COALESCE(translated_template, ''), "
                    f"COALESCE(name_reviewed, 0), COALESCE(is_translated, 0), "
                    f"COALESCE(tl_language, '') FROM {table} ORDER BY id"
                )
                raw_batches.append((kind, cur.fetchall()))
        finally:
            cur.close()

    if use_ro:
        ro = sqlite3.connect(db_file, timeout=5.0)
        try:
            ro.execute('PRAGMA query_only=ON')
            ro.execute('PRAGMA busy_timeout=5000')
            _fetch(ro)
        finally:
            ro.close()
    else:
        with db._lock:
            _fetch(db._conn)

    rows: list[dict[str, Any]] = []
    append = rows.append
    for kind, batch in raw_batches:
        for t in batch:
            append({
                'kind': kind,
                'id': t[0],
                'file': t[1] or '',
                'line': t[2] or 0,
                'label': t[3] or '',
                'original': t[4] or '',
                'src': t[5] or '',
                'dst': t[6] or '',
                'reviewed': int(t[7] or 0),
                '_decisions': (kind, t[0]) in manual,
                'is_translated': int(t[8] or 0),
                'tl_language': t[9] or '',
            })
    return rows


def _corpus_digest(rows: list[dict[str, Any]]) -> str:
    """基于文本行内容与人工状态的稳定摘要（无需完整复制全表 JSON）。"""
    h = hashlib.sha256()
    h.update(f'n={len(rows)}|'.encode('utf-8'))
    for r in rows:
        h.update(
            f"{r['kind']}:{r['id']}:{r['file']}:{r['label']}:{r['reviewed']}:"
            f"{1 if r['dst'] else 0}:{r['tl_language']}:{len(r['original'])}:".encode('utf-8')
        )
        h.update(r['original'].encode('utf-8', errors='replace'))
        h.update(b'\x1e')
    return h.hexdigest()


def _build_language_config_from_profiles(profiles: list[dict[str, Any]]) -> LanguageConfig:
    mode = 'auto'
    project_lang = 'und'
    ui_lang = 'und'
    engine_ui_lang = 'en'
    file_overrides: dict[str, str] = {}
    scene_overrides: dict[str, str] = {}
    row_overrides: dict[str, str] = {}
    auto_file_profiles: dict[str, str] = {}
    auto_scene_profiles: dict[str, str] = {}

    for p in profiles:
        st = p['scope_type']
        sk = p['scope_key']
        p_mode = p.get('mode') or 'auto'
        override_val = normalize_bcp47(p['override_lang']) if p.get('override_lang') else 'und'
        detected_val = normalize_bcp47(p['detected_lang']) if p.get('detected_lang') else 'und'
        eff = 'und' if p_mode == 'und' else (override_val if override_val != 'und' else detected_val)
        if st == 'project' and sk == '':
            mode = p_mode
            project_lang = 'und' if mode == 'und' else eff
        elif st == 'bucket' and sk == 'ui':
            ui_lang = eff
        elif st == 'bucket' and sk == 'engine_ui':
            engine_ui_lang = 'und' if p_mode == 'und' else (eff if eff != 'und' else 'en')
        elif st == 'file' and sk:
            if p_mode == 'und':
                file_overrides[sk] = 'und'
            elif override_val != 'und':
                file_overrides[sk] = override_val
            elif detected_val != 'und':
                auto_file_profiles[sk] = detected_val
        elif st == 'scene' and sk:
            if p_mode == 'und':
                scene_overrides[sk] = 'und'
            elif override_val != 'und':
                scene_overrides[sk] = override_val
            elif detected_val != 'und':
                auto_scene_profiles[sk] = detected_val
        elif st == 'row' and sk:
            if p_mode == 'und':
                row_overrides[sk] = 'und'
            elif eff != 'und':
                row_overrides[sk] = eff

    return LanguageConfig(
        mode=mode,
        project_language=project_lang,
        ui_language=ui_lang,
        engine_ui_language=engine_ui_lang,
        file_overrides=file_overrides,
        scene_overrides=scene_overrides,
        row_overrides=row_overrides,
        auto_file_profiles=auto_file_profiles,
        auto_scene_profiles=auto_scene_profiles,
    )


def _merge_projected_profiles(
    existing_profiles: list[dict[str, Any]],
    upserts: list[dict[str, Any]],
    deletes: list[tuple[str, str]],
) -> list[dict[str, Any]]:
    by_key = {(p['scope_type'], p['scope_key']): dict(p) for p in existing_profiles}
    for k in deletes:
        by_key.pop(k, None)
    for u in upserts:
        by_key[(u['scope_type'], u['scope_key'])] = dict(u)
    return [by_key[k] for k in sorted(by_key)]


def _merge_projected_characters(
    characters: list[dict[str, Any]],
    sources_list: list[dict[str, Any]],
    *,
    existing_sources: dict[str, dict[str, Any]],
    replace_stale: bool,
) -> list[dict[str, Any]]:
    src_map = {} if replace_stale else {k: dict(v) for k, v in existing_sources.items()}
    for s in sources_list:
        var = (s.get('variable') or '').strip()
        if var:
            src_map[var] = s
    out = []
    for c in characters:
        d = dict(c)
        var = (d.get('variable') or '').strip()
        src = src_map.get(var) if var else None
        if src:
            d['dynamic_source_var'] = src.get('name_source_var', '')
            d['name_candidates'] = list(src.get('candidates') or [])
            d['has_hidden_state'] = bool(src.get('has_hidden_state'))
            d['has_player_input'] = bool(src.get('has_player_input') or src.get('player_input_state') == 'true')
            d['player_input_state'] = src.get('player_input_state', 'false')
            d['parse_completeness'] = src.get('parse_completeness', 'complete')
            d['scope_conflict'] = bool(src.get('scope_conflict'))
            d['conflict_reason'] = src.get('conflict_reason', '')
            d['def_file'] = src.get('def_file', '')
            d['def_line'] = int(src.get('def_line', 0) or 0)
        elif replace_stale:
            d['dynamic_source_var'] = ''
            d['name_candidates'] = []
            d['has_hidden_state'] = False
            d['has_player_input'] = False
            d['player_input_state'] = 'unknown'
            d['parse_completeness'] = 'missing'
            d['scope_conflict'] = False
            d['conflict_reason'] = ''
            d['def_file'] = ''
            d['def_line'] = 0
        out.append(d)
    return out


def _normalize_source_compare(src: dict[str, Any]) -> tuple:
    return (
        src.get('variable', ''),
        src.get('def_file', ''),
        int(src.get('def_line', 0) or 0),
        src.get('name_kind', ''),
        src.get('name_source_var', ''),
        src.get('kind_ref', ''),
        tuple(src.get('candidates') or ()),
        bool(src.get('has_hidden_state')),
        bool(src.get('has_player_input')),
        src.get('player_input_state', 'unknown'),
        src.get('parse_completeness', 'complete'),
        bool(src.get('scope_conflict')),
        src.get('conflict_reason', ''),
    )


def _write_component_conn(
    conn,
    component: str,
    *,
    version: str,
    input_digest: str,
    status: str,
    coverage: dict,
    issues: list,
    stats: dict,
    generation: int,
    now: str,
) -> None:
    conn.execute(
        """INSERT OR REPLACE INTO name_data_component
           (component, version, input_digest, status,
            coverage_json, issues_json, stats_json, generation, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            component,
            version,
            input_digest,
            status,
            json.dumps(coverage or {}, ensure_ascii=False, sort_keys=True),
            json.dumps(issues or [], ensure_ascii=False),
            json.dumps(stats or {}, ensure_ascii=False, sort_keys=True),
            int(generation),
            now,
        ),
    )


def _write_state_conn(
    conn,
    *,
    generation: int,
    status: str,
    last_success_generation: int,
    last_success_at: str,
    last_error: str,
    project_instance: str,
    coverage: dict,
    issues: list,
    stats: dict,
    now: str,
) -> None:
    conn.execute(
        """INSERT OR REPLACE INTO name_data_state
           (id, generation, status, last_success_generation, last_success_at,
            last_error, project_instance, coverage_json, issues_json, stats_json, updated_at)
           VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            int(generation),
            status,
            int(last_success_generation),
            last_success_at,
            last_error,
            project_instance,
            json.dumps(coverage or {}, ensure_ascii=False, sort_keys=True),
            json.dumps(issues or [], ensure_ascii=False),
            json.dumps(stats or {}, ensure_ascii=False, sort_keys=True),
            now,
        ),
    )


def check_name_readiness_fast(
    db,
    *,
    game_work_dir: Path | str | None = None,
) -> dict[str, Any]:
    """轻量同步只读判断：项目人名数据是否已就绪，或是否需要启动后台准备（不写库、不扫内容）。"""
    state = db.get_name_data_state()
    comps = db.get_name_data_components()
    meta = db.get_name_policy_meta()
    gen = int(state.get('generation') or 0)
    status = state.get('status') or 'unchecked'
    reasons: list[str] = []

    if gen <= 0 or status in ('unchecked', 'failed'):
        reasons.append('never_prepared' if gen <= 0 else 'last_failed')
    if not meta.get('ruleset_origin'):
        reasons.append('ruleset_origin_missing')
    if meta.get('ruleset_origin') == 'default' and meta.get('ruleset') == RULESET_V2:
        reasons.append('ruleset_default_outdated')

    lang_c = comps.get('language')
    if not lang_c or lang_c.get('version') != LANGUAGE_COMPONENT_VERSION:
        reasons.append('language_component_stale')
    char_c = comps.get('characters')
    if not char_c or char_c.get('version') != CHARACTERS_COMPONENT_VERSION:
        reasons.append('characters_component_stale')
    an_c = comps.get('analysis')
    if not an_c or an_c.get('version') != ANALYSIS_COMPONENT_VERSION:
        reasons.append('analysis_component_stale')

    if game_work_dir is not None and not reasons:
        # 读权限和检测器故障恢复时文件时间可能完全不变。仅在打开项目时重试。
        if lang_c.get('status') == 'partial' or char_c.get('status') == 'partial':
            reasons.append('retry_incomplete_scan')
        inv = _scan_source_inventory(Path(game_work_dir), force_verify=False)
        if char_c and char_c.get('input_digest') != inv['stat_digest']:
            reasons.append('source_files_changed')

    return {
        'needs_prepare': bool(reasons),
        'reasons': reasons,
        'generation': gen,
        'status': status,
        'last_success_generation': int(state.get('last_success_generation') or 0),
        'last_success_at': state.get('last_success_at') or '',
        'last_error': state.get('last_error') or '',
        'ruleset': str(meta.get('ruleset') or RULESET_V3),
        'ruleset_origin': str(meta.get('ruleset_origin') or ''),
        'ruleset_revision': int(meta.get('ruleset_revision') or 1),
        'coverage': state.get('coverage') or {},
        'issues': state.get('issues') or [],
        'stats': state.get('stats') or {},
        'components': comps,
    }


def ensure_name_data(
    project: Any,
    trigger: str = 'open',
    *,
    game_work_dir: Path | str | None = None,
    force_verify: bool = False,
    cancel: threading.Event | None = None,
    progress: Callable[[float, str], None] | None = None,
    inject_before_commit: Callable[[], None] | None = None,
) -> dict[str, Any]:
    """统一准备人名关联依赖数据（规则升级、角色动态来源、离线源语言、模板差异）。

    project: 支持传数据库路径 (str/Path)——工作线程自建并关闭独立连接；
             或传已有 ProjectDatabase 实例（供单测 / 建项管线直接调用，不关闭调用方连接）。
    """
    from database import ProjectDatabase

    if trigger not in VALID_TRIGGERS:
        trigger = 'open'

    if cancel is not None and cancel.is_set():
        raise InterruptedError('人名数据准备已取消')

    owns_db = isinstance(project, (str, Path))
    if owns_db:
        db_path = Path(project)
        db = ProjectDatabase(str(db_path))
        db.connect()
    else:
        db = project
        db_path = Path(db.db_path) if getattr(db, 'db_path', None) and str(db.db_path) != ':memory:' else None

    if game_work_dir is None and db_path is not None:
        cand_game = db_path.parent / 'game'
        game_work_dir = cand_game

    resolved_game_dir = Path(game_work_dir) if game_work_dir is not None else None
    t0 = time.monotonic()

    from services.transfer_progress import subprogress
    floor = 0.

    def _emit(pct: float, msg: str):
        if progress is not None:
            try:
                progress(floor + (1 - floor) * pct, msg)
            except Exception:
                pass

    def _check_cancel():
        if cancel is not None and cancel.is_set():
            raise InterruptedError('人名数据准备已取消')

    try:
        for attempt in range(2):
            _check_cancel()
            if attempt:
                floor = .96
                _emit(.05, '项目数据有变化，正在重新核验...')
            else:
                _emit(0.05, '正在检查人名数据状态...')

            # ---- 1) 短读快照（不持写事务） ----
            with db._lock:
                if db._conn is None:
                    db.connect()
                db._sync_external_changes_locked()
                snap_dv = db._conn.execute('PRAGMA data_version').fetchone()[0]
                snap_changes = db._conn.total_changes
                state_row = db.get_name_data_state()
                comps = db.get_name_data_components()
                meta = db.get_name_policy_meta()
                history_rows = db.get_name_policy_history(limit=-1) if not meta.get('ruleset_origin') else []
                characters = db.get_characters()
                existing_sources = db.get_character_name_sources()
                existing_profiles = db.get_source_language_profiles()
                policy_rows = db.get_name_mention_policies()
                identity_rows = db.get_name_identity_members()
                distinct_rows = db.get_name_identity_distinct()
                surface_forms = db.get_name_surface_forms()
                tl_units_cnt = int(db._conn.execute('SELECT COUNT(*) FROM tl_units').fetchone()[0])
                tl_target_lang = db.get_meta('tl_target_language') or 'chinese'

            snap_gen = int(state_row.get('generation') or 0)
            project_instance = state_row.get('project_instance') or uuid.uuid4().hex[:16]
            rows = _read_readiness_rows(db)
            _check_cancel()

            # ---- 2) 扫描文件清单与输入摘要 ----
            _emit(0.15, '正在核验源码与语言输入...')
            src_inv = _scan_source_inventory(resolved_game_dir, force_verify=force_verify, cancel=cancel,
                                             progress=subprogress(_emit, .15, .28))
            corpus_sig = _corpus_digest(rows)
            known_names = sorted({
                (c.get('display_name') or '').strip()
                for c in characters
                if (c.get('display_name') or '').strip() and not c.get('is_placeholder')
            })
            user_lock_sig = _stable_hash([
                (p['scope_type'], p['scope_key'], p.get('mode'), p.get('override_lang'))
                for p in existing_profiles
                if (p.get('mode') or 'auto') != 'auto' or (p.get('override_lang') or '')
            ])
            lang_input_digest = _stable_hash({
                'version': LANGUAGE_COMPONENT_VERSION,
                'corpus': corpus_sig,
                'known_names': _stable_hash(known_names),
                'user_locks': user_lock_sig,
            })

            # 规则推断
            ruleset_plan = _infer_ruleset_plan(meta, history_rows)
            target_ruleset = ruleset_plan['target_ruleset']
            target_origin = ruleset_plan['target_origin']

            # 判断各组件是否需要重算
            prev_char_c = comps.get('characters') or {}
            prev_lang_c = comps.get('language') or {}
            prev_an_c = comps.get('analysis') or {}
            prev_layer_c = comps.get('layers') or {}

            has_dynamic_without_source = any(
                c.get('is_dynamic') and (c.get('variable') or '') and (c.get('variable') not in existing_sources)
                for c in characters
            )
            prev_content_digest = (prev_char_c.get('coverage') or {}).get('content_digest', '')
            char_digest_changed = (
                (src_inv['content_digest'] != prev_content_digest)
                if force_verify
                else (src_inv['stat_digest'] != prev_char_c.get('input_digest'))
            )
            need_chars = (
                force_verify
                or prev_char_c.get('version') != CHARACTERS_COMPONENT_VERSION
                or char_digest_changed
                or prev_char_c.get('status') not in ('ready', 'empty')
                or (src_inv['exists'] and src_inv['file_count'] > 0 and has_dynamic_without_source)
            )
            has_project_lang_profile = any(
                p['scope_type'] == 'project' and p['scope_key'] == ''
                for p in existing_profiles
            )
            need_lang = (
                force_verify
                or prev_lang_c.get('version') != LANGUAGE_COMPONENT_VERSION
                or prev_lang_c.get('input_digest') != lang_input_digest
                or prev_lang_c.get('status') not in ('ready', 'no_corpus', 'low_confidence')
                or (bool(rows) and not has_project_lang_profile)
            )
            # 首轮 layers 仅做库内现状诊断，不扫描模板磁盘
            tl_rows_with_lang = sum(1 for r in rows if r.get('tl_language'))
            layer_diag_digest = _stable_hash({
                'v': LAYERS_COMPONENT_VERSION,
                'tl_units': tl_units_cnt,
                'target': tl_target_lang,
                'rows_with_tl_lang': tl_rows_with_lang,
                'total_rows': len(rows),
            })
            need_layers_diag = (
                prev_layer_c.get('version') != LAYERS_COMPONENT_VERSION
                or prev_layer_c.get('input_digest') != layer_diag_digest
            )

            # ---- 3) 锁外纯计算：角色来源 ----
            issues: list[dict[str, Any]] = list(ruleset_plan['issues'])
            changed_components: list[str] = []
            char_sources_to_write: list[dict[str, Any]] | None = None
            char_replace_stale = False
            char_comp_status = prev_char_c.get('status') or 'ready'
            char_comp_coverage = prev_char_c.get('coverage') or {}
            char_comp_issues: list[dict[str, Any]] = list(prev_char_c.get('issues') or [])
            char_comp_stats = prev_char_c.get('stats') or {}

            char_content_digest = src_inv['content_digest'] or prev_content_digest
            if need_chars:
                _emit(0.30, '正在静态分析角色动态来源...')
                if not src_inv['exists'] or (
                    not src_inv['file_count'] and
                    (existing_sources or any(c.get('is_dynamic') for c in characters))
                ):
                    # 缺少源码目录：绝不删除已有证据！
                    char_comp_issues = [{
                        'code': 'source_files_missing' if src_inv['exists'] else 'source_dir_missing',
                        'message': '未找到项目游戏源码，已保留既有角色来源记录并暂停依赖旧来源的自动确认',
                    }]
                    char_comp_status = 'partial' if existing_sources or any(c.get('is_dynamic') for c in characters) else 'ready'
                    char_content_digest = _compute_content_digest(resolved_game_dir, cancel=cancel)
                    char_comp_coverage = {
                        'source_dir_exists': src_inv['exists'],
                        'parse_completeness': 'missing',
                        'scanned_files': 0,
                        'failed_files': 0,
                        'preserved_existing_sources': len(existing_sources),
                        'content_digest': char_content_digest,
                    }
                    char_comp_stats = {'sources_count': len(existing_sources)}
                    issues.extend(char_comp_issues)
                else:
                    if not char_content_digest or not force_verify:
                        char_content_digest = _compute_content_digest(resolved_game_dir, cancel=cancel)
                    ext = extract_character_name_sources(
                        resolved_game_dir,
                        cancel=cancel,
                        progress=lambda done, total, _p: _emit(
                            0.30 + 0.20 * (done / max(total, 1)),
                            f'正在扫描角色定义... ({done}/{total})',
                        ),
                    )
                    char_comp_issues = list(ext['issues'])
                    issues.extend(char_comp_issues)
                    new_sources = ext['sources']
                    is_complete = (ext['parse_completeness'] == 'complete')
                    char_comp_status = 'partial' if not is_complete else ('ready' if new_sources or src_inv['file_count'] > 0 else 'empty')
                    char_comp_coverage = {
                        'source_dir_exists': True,
                        'scanned_files': len(ext['scanned_files']),
                        'failed_files': len(ext['failed_files']),
                        'parse_completeness': ext['parse_completeness'],
                        'content_digest': char_content_digest,
                    }
                    char_comp_stats = {
                        'sources_count': len(new_sources),
                        'dynamic_vars': len({s['name_source_var'] for s in new_sources if s.get('name_source_var')}),
                    }
                    # 比较是否有实质变化；仅解析完整时允许清理已删定义
                    old_cmp = {k: _normalize_source_compare(v) for k, v in existing_sources.items()}
                    new_cmp = {s['variable']: _normalize_source_compare(s) for s in new_sources}
                    if is_complete:
                        if new_cmp != old_cmp:
                            char_sources_to_write = new_sources
                            char_replace_stale = True
                            changed_components.append('characters')
                    else:
                        # 解析不完整：仅补充/更新成功解析到的条目，绝不删已有证据
                        partial_updates = [
                            s for s in new_sources
                            if old_cmp.get(s['variable']) != new_cmp[s['variable']]
                        ]
                        if partial_updates:
                            char_sources_to_write = partial_updates
                            char_replace_stale = False
                            changed_components.append('characters')

                # 旧定义可能在读取失败的文件中。保留证据，但不能继续当作已完整核验。
                if char_comp_status == 'partial':
                    updates = {s['variable']: s for s in (char_sources_to_write or [])}
                    for var, old in existing_sources.items():
                        if var not in updates and old.get('parse_completeness') != 'partial':
                            updates[var] = dict(old, parse_completeness='partial')
                    if updates:
                        char_sources_to_write = list(updates.values())
                        if 'characters' not in changed_components:
                            changed_components.append('characters')
                    char_comp_stats = {**char_comp_stats, 'sources_count': len(existing_sources.keys() | updates.keys())}

            projected_characters = (
                _merge_projected_characters(
                    characters,
                    char_sources_to_write or [],
                    existing_sources=existing_sources,
                    replace_stale=char_replace_stale,
                )
                if char_sources_to_write is not None else characters
            )

            # ---- 4) 锁外纯计算：源语言检测 ----
            lang_upserts: list[dict[str, Any]] = []
            lang_deletes: list[tuple[str, str]] = []
            lang_comp_status = prev_lang_c.get('status') or 'ready'
            lang_comp_coverage = prev_lang_c.get('coverage') or {}
            lang_comp_issues: list[dict[str, Any]] = list(prev_lang_c.get('issues') or [])
            lang_comp_stats = prev_lang_c.get('stats') or {}

            if need_lang:
                _check_cancel()
                _emit(0.55, '正在离线检测原文语言...')
                try:
                    lang_plan = plan_language_profile_updates(
                        rows,
                        known_names=known_names,
                        existing_profiles=existing_profiles,
                        progress=subprogress(_emit, .55, .69),
                    )
                    lang_comp_status = lang_plan['status']
                    lang_comp_issues = list(lang_plan['issues'])
                    issues.extend(lang_comp_issues)
                    lang_upserts = lang_plan['upserts']
                    lang_deletes = lang_plan['deletes']
                    det = lang_plan['detected']
                    lang_comp_coverage = {
                        'row_count': len(rows),
                        'project_sample_count': det['project'].get('sample_count', 0),
                        'file_exceptions': len(det.get('file_exceptions') or {}),
                    }
                    lang_comp_stats = {
                        'detected_project_lang': det['project'].get('language', 'und'),
                        'detected_confidence': det['project'].get('confidence', 'none'),
                    }
                    if lang_plan['changed']:
                        changed_components.append('language')
                except Exception as exc:
                    lang_comp_status = 'partial'
                    lang_comp_issues = [{'code': 'language_detect_failed', 'message': f'语言检测失败：{exc}'}]
                    issues.extend(lang_comp_issues)

            issues = [*ruleset_plan['issues'], *char_comp_issues, *lang_comp_issues]
            projected_profiles = _merge_projected_profiles(existing_profiles, lang_upserts, lang_deletes)
            projected_lang_cfg = _build_language_config_from_profiles(projected_profiles)

            if ruleset_plan['upgraded'] or ruleset_plan['origin_changed']:
                changed_components.append('ruleset')

            # ---- 5) 锁外纯计算：分析输入摘要与模板差异 ----
            val = validate_policies(projected_characters, policy_rows, identity_rows, distinct_rows)
            analysis_input_digest = _stable_hash({
                'version': ANALYSIS_COMPONENT_VERSION,
                'ruleset': target_ruleset,
                'ruleset_origin': target_origin,
                'policy_rev': int(meta.get('revision') or 1),
                'lang_cfg': {
                    'mode': projected_lang_cfg.mode,
                    'project': projected_lang_cfg.project_language,
                    'ui': projected_lang_cfg.ui_language,
                    'engine_ui': projected_lang_cfg.engine_ui_language,
                    'files': sorted(projected_lang_cfg.file_overrides.items()),
                    'scenes': sorted(projected_lang_cfg.scene_overrides.items()),
                    'rows': sorted(projected_lang_cfg.row_overrides.items()),
                    'auto_files': sorted(projected_lang_cfg.auto_file_profiles.items()),
                    'auto_scenes': sorted(projected_lang_cfg.auto_scene_profiles.items()),
                },
                'chars': _stable_hash([
                    (
                        c.get('id'), c.get('variable'), c.get('display_name'),
                        c.get('is_dynamic'), c.get('is_placeholder'),
                        c.get('dynamic_source_var'), c.get('has_player_input'),
                        c.get('player_input_state'), c.get('parse_completeness'),
                        c.get('scope_conflict'), tuple(c.get('aliases') or ()),
                        tuple(c.get('name_candidates') or ()),
                    )
                    for c in projected_characters
                ]),
                'surface_forms': _stable_hash([
                    (sf.get('character_id'), sf.get('lang'), sf.get('surface_form'),
                     sf.get('form_type'), sf.get('auto_link'), sf.get('custom_cn_name'))
                    for sf in surface_forms
                ]),
                'corpus': corpus_sig,
            })

            need_analysis = (
                force_verify
                or bool(changed_components)
                or prev_an_c.get('version') != ANALYSIS_COMPONENT_VERSION
                or prev_an_c.get('input_digest') != analysis_input_digest
                or prev_an_c.get('status') != 'ready'
            )

            # 幂等快路径：若所有组件版本与摘要一致且已有成功 generation 且非强制检查
            if (not need_chars and not need_lang and not need_analysis
                    and not need_layers_diag and not changed_components
                    and snap_gen > 0 and state_row.get('status') in ('ready', 'partial')):
                return {
                    'state': state_row.get('status') or 'ready',
                    'generation': snap_gen,
                    'changed_components': [],
                    'coverage': state_row.get('coverage') or {},
                    'issues': state_row.get('issues') or [],
                    'stats': {
                        **(state_row.get('stats') or {}),
                        'elapsed_ms': int((time.monotonic() - t0) * 1000),
                        'fast_path': True,
                    },
                    'ruleset': target_ruleset,
                    'ruleset_origin': target_origin,
                    'auto_upgraded': False,
                    'template_diffs_applied': 0,
                }

            template_diffs: list[tuple[str, int, str, str, str]] = []
            if need_analysis:
                _check_cancel()
                _emit(0.70, '正在计算自动人名模板差异...')
                projected_names = NameTemplates(
                    projected_characters,
                    policies=val['active_policies'],
                    identity_map=val['active_identity_map'],
                    distinct_display_names=val['active_distinct_names'],
                    ruleset=target_ruleset,
                    language_config=projected_lang_cfg,
                    surface_forms=surface_forms,
                )
                template_diffs = TemplateRepo.compute_template_diffs(
                    projected_names, rows, cancel=cancel,
                    progress=lambda n, total: _emit(.70 + .17 * n / max(total, 1),
                                                    f'正在核对人名模板... ({n}/{total})'))
                if template_diffs:
                    changed_components.append('analysis')

            # 计算整体状态与覆盖信息
            has_partial = (
                char_comp_status == 'partial'
                or lang_comp_status == 'partial'
                or target_origin == 'legacy_unknown'
            )
            overall_status = 'partial' if has_partial else 'ready'
            has_semantic_change = bool(changed_components)
            first_completion = (snap_gen <= 0)
            need_component_write = (
                first_completion
                or has_semantic_change
                or need_layers_diag
                or prev_char_c.get('input_digest') != src_inv['stat_digest']
                or prev_content_digest != char_content_digest
                or prev_char_c.get('version') != CHARACTERS_COMPONENT_VERSION
                or prev_lang_c.get('input_digest') != lang_input_digest
                or prev_lang_c.get('version') != LANGUAGE_COMPONENT_VERSION
                or prev_an_c.get('input_digest') != analysis_input_digest
                or prev_an_c.get('version') != ANALYSIS_COMPONENT_VERSION
                or state_row.get('status') != overall_status
                or prev_char_c.get('status') != char_comp_status
                or prev_lang_c.get('status') != lang_comp_status
                or state_row.get('issues') != issues
            )

            # 强制重扫但所有内容与持久化摘要完全一致且已有有效 generation → 零写入幂等返回
            if not need_component_write and snap_gen > 0:
                return {
                    'state': overall_status,
                    'generation': snap_gen,
                    'changed_components': [],
                    'coverage': state_row.get('coverage') or {},
                    'issues': issues,
                    'stats': {
                        **(state_row.get('stats') or {}),
                        'elapsed_ms': int((time.monotonic() - t0) * 1000),
                        'template_diffs_applied': 0,
                        'noop_verified': True,
                    },
                    'ruleset': target_ruleset,
                    'ruleset_origin': target_origin,
                    'auto_upgraded': False,
                    'template_diffs_applied': 0,
                }

            # 测试/并发注入点（提交前）
            if inject_before_commit is not None:
                inject_before_commit()

            _check_cancel()
            _emit(0.88, '正在提交准备结果...')
            verified = _scan_source_inventory(resolved_game_dir, force_verify=force_verify, cancel=cancel,
                                              progress=subprogress(_emit, .88, .95))
            if (verified['stat_digest'] != src_inv['stat_digest']
                    or (force_verify and verified['content_digest'] != src_inv['content_digest'])):
                if attempt == 0:
                    continue
                return dict(state='deferred', generation=snap_gen, changed_components=[],
                            issues=[dict(code='source_changed', message='源码持续变化，请稍后重新扫描')],
                            stats={}, coverage=state_row.get('coverage') or {}, template_diffs_applied=0)

            # ---- 6) 单库独占事务提交 + 写锁内冲突复核（含模板行冲突安全重试） ----
            now = _now_iso()
            retry_needed = False
            reused_other_commit = False
            final_gen = snap_gen
            applied_diffs = 0
            coverage_summary: dict[str, Any] = {}
            stats_summary: dict[str, Any] = {}

            try:
                with db.exclusive_transaction() as conn:
                    _check_cancel()
                    cur_dv = conn.execute('PRAGMA data_version').fetchone()[0]
                    cur_state_row = conn.execute(
                        'SELECT generation, status, last_success_generation, last_success_at '
                        'FROM name_data_state WHERE id=1'
                    ).fetchone()
                    cur_gen = int(cur_state_row['generation'] or 0) if cur_state_row else 0
                    cur_last_ok_gen = int(cur_state_row['last_success_generation'] or 0) if cur_state_row else 0
                    cur_last_ok_at = (cur_state_row['last_success_at'] or '') if cur_state_row else ''

                    if conn.total_changes != snap_changes:
                        # 调用方复用连接时，本连接提交不会改变 PRAGMA data_version。
                        retry_needed = True
                    elif cur_dv != snap_dv:
                        # 检查外部连接是否已经提交了完全一致的新一代结果
                        other_an = conn.execute(
                            "SELECT version, input_digest, status FROM name_data_component WHERE component='analysis'"
                        ).fetchone()
                        if (other_an and other_an['version'] == ANALYSIS_COMPONENT_VERSION
                                and other_an['input_digest'] == analysis_input_digest
                                and cur_gen > snap_gen):
                            reused_other_commit = True
                            final_gen = cur_gen
                        else:
                            retry_needed = True

                    if not retry_needed and not reused_other_commit:
                        # 1. 写入角色静态来源
                        if char_sources_to_write is not None:
                            CharacterRepo._write_character_name_sources_conn(
                                conn,
                                char_sources_to_write,
                                replace_stale=char_replace_stale,
                                now=now,
                            )
                        # 2. 写入源语言档案差异
                        for st, sk in lang_deletes:
                            TemplateRepo._delete_source_language_profile_conn(conn, st, sk)
                        for u in lang_upserts:
                            TemplateRepo._write_source_language_profile_conn(
                                conn,
                                u['scope_type'],
                                u['scope_key'],
                                mode=u['mode'],
                                detected_lang=u['detected_lang'],
                                override_lang=u['override_lang'],
                                candidates=u.get('candidates'),
                                evidence=u.get('evidence'),
                                detector_version=u.get('detector_version', ''),
                                now=now,
                            )
                        # 3. 写入规则自动升级 / 来源初始化（不写 name_policy_history）
                        if ruleset_plan['upgraded'] or ruleset_plan['origin_changed']:
                            conn.execute(
                                'UPDATE name_policy_meta SET ruleset=?, ruleset_origin=?, ruleset_revision=?, '
                                'lang_resource_version=?, analyzer_version=?, updated_at=? WHERE id=1',
                                (
                                    target_ruleset,
                                    target_origin,
                                    ruleset_plan['new_ruleset_revision'],
                                    RESOURCE_VERSION,
                                    ANALYZER_VERSION,
                                    now,
                                ),
                            )
                            if ruleset_plan['upgraded']:
                                conn.execute(
                                    'INSERT INTO name_ruleset_events '
                                    '(before_ruleset, after_ruleset, before_origin, after_origin, '
                                    ' ruleset_revision, trigger, summary, reverted_event_id, created_at) '
                                    'VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?)',
                                    (
                                        ruleset_plan['before_ruleset'],
                                        target_ruleset,
                                        ruleset_plan['before_origin'] or 'default',
                                        target_origin,
                                        ruleset_plan['new_ruleset_revision'],
                                        'auto_upgrade',
                                        ruleset_plan['summary'],
                                        now,
                                    ),
                                )
                        # 4. 条件差异写入 original_template（任一行状态已变则抛 ValueError 整批回滚并在外层重试）
                        applied_diffs = TemplateRepo._apply_template_diffs_conn(conn, template_diffs)

                        # 5. 写入组件与主状态（仅在有语义变更或首次完成时递增 generation）
                        final_gen = (cur_gen + 1) if (first_completion or has_semantic_change) else cur_gen
                        new_last_ok_gen = final_gen if overall_status in ('ready', 'partial') else cur_last_ok_gen
                        new_last_ok_at = now if overall_status in ('ready', 'partial') else cur_last_ok_at

                        coverage_summary = {
                            'characters': char_comp_coverage,
                            'language': lang_comp_coverage,
                            'layers': {
                                'mode': 'diagnostic_only',
                                'tl_units': tl_units_cnt,
                                'rows_with_tl_lang': tl_rows_with_lang,
                                'total_rows': len(rows),
                                'target_language': tl_target_lang,
                            },
                            'rows_total': len(rows),
                        }
                        stats_summary = {
                            'characters_total': len(projected_characters),
                            'sources_count': char_comp_stats.get('sources_count', len(existing_sources)),
                            'detected_project_lang': lang_comp_stats.get('detected_project_lang', projected_lang_cfg.project_language),
                            'effective_project_lang': projected_lang_cfg.project_language,
                            'template_diffs_applied': applied_diffs,
                            'elapsed_ms': int((time.monotonic() - t0) * 1000),
                        }

                        _write_component_conn(
                            conn, 'characters',
                            version=CHARACTERS_COMPONENT_VERSION,
                            input_digest=src_inv['stat_digest'],
                            status=char_comp_status,
                            coverage=char_comp_coverage,
                            issues=char_comp_issues,
                            stats=char_comp_stats,
                            generation=final_gen,
                            now=now,
                        )
                        _write_component_conn(
                            conn, 'language',
                            version=LANGUAGE_COMPONENT_VERSION,
                            input_digest=lang_input_digest,
                            status=lang_comp_status,
                            coverage=lang_comp_coverage,
                            issues=lang_comp_issues,
                            stats=lang_comp_stats,
                            generation=final_gen,
                            now=now,
                        )
                        _write_component_conn(
                            conn, 'analysis',
                            version=ANALYSIS_COMPONENT_VERSION,
                            input_digest=analysis_input_digest,
                            status='ready',
                            coverage={'rows_total': len(rows)},
                            issues=ruleset_plan['issues'],
                            stats={'template_diffs_applied': applied_diffs},
                            generation=final_gen,
                            now=now,
                        )
                        _write_component_conn(
                            conn, 'layers',
                            version=LAYERS_COMPONENT_VERSION,
                            input_digest=layer_diag_digest,
                            status='unrebuilt',
                            coverage=coverage_summary['layers'],
                            issues=[],
                            stats={'tl_units': tl_units_cnt},
                            generation=final_gen,
                            now=now,
                        )
                        _write_state_conn(
                            conn,
                            generation=final_gen,
                            status=overall_status,
                            last_success_generation=new_last_ok_gen,
                            last_success_at=new_last_ok_at,
                            last_error='',
                            project_instance=project_instance,
                            coverage=coverage_summary,
                            issues=issues,
                            stats=stats_summary,
                            now=now,
                        )
                        _check_cancel()
            except ValueError as exc:
                if '中止模板差异写入' in str(exc):
                    retry_needed = True
                else:
                    raise

            if reused_other_commit:
                db.invalidate_name_caches()
                fresh = db.get_name_data_state()
                fresh_meta = db.get_name_policy_meta()
                return {
                    'state': fresh.get('status') or 'ready',
                    'generation': int(fresh.get('generation') or final_gen),
                    'changed_components': [],
                    'coverage': fresh.get('coverage') or {},
                    'issues': fresh.get('issues') or [],
                    'stats': {**(fresh.get('stats') or {}), 'reused_external_commit': True},
                    'ruleset': str(fresh_meta.get('ruleset') or RULESET_V3),
                    'ruleset_origin': str(fresh_meta.get('ruleset_origin') or ''),
                    'auto_upgraded': False,
                    'template_diffs_applied': 0,
                }

            if retry_needed:
                if attempt == 0:
                    continue
                return {
                    'state': 'deferred',
                    'generation': snap_gen,
                    'changed_components': [],
                    'coverage': state_row.get('coverage') or {},
                    'issues': [{'code': 'concurrent_write_deferred', 'message': '项目数据持续写入中，已延后重试准备'}],
                    'stats': {'elapsed_ms': int((time.monotonic() - t0) * 1000)},
                    'ruleset': str(meta.get('ruleset') or RULESET_V3),
                    'ruleset_origin': str(meta.get('ruleset_origin') or ''),
                    'auto_upgraded': False,
                    'template_diffs_applied': 0,
                }

            # 提交成功，释放写锁后失效内存缓存并复核文件系统是否有并发修改
            db.invalidate_name_caches()
            if resolved_game_dir is not None and src_inv['exists']:
                post_inv = _scan_source_inventory(resolved_game_dir, force_verify=False)
                if post_inv['stat_digest'] != src_inv['stat_digest']:
                    issues.append({
                        'code': 'source_changed_during_commit',
                        'message': '提交期间检测到源码文件发生变化，下次检查或重扫将自动同步',
                    })
            _emit(1.0, '人名数据准备完成')
            return {
                'state': overall_status,
                'generation': final_gen,
                'changed_components': list(dict.fromkeys(changed_components)),
                'coverage': coverage_summary,
                'issues': issues,
                'stats': stats_summary,
                'ruleset': target_ruleset,
                'ruleset_origin': target_origin,
                'auto_upgraded': bool(ruleset_plan['upgraded']),
                'template_diffs_applied': applied_diffs,
            }

        return {
            'state': 'deferred',
            'generation': 0,
            'changed_components': [],
            'coverage': {},
            'issues': [],
            'stats': {},
            'ruleset': RULESET_V3,
            'ruleset_origin': 'default',
            'auto_upgraded': False,
            'template_diffs_applied': 0,
        }
    except InterruptedError:
        raise
    except Exception as exc:
        # 保留历史成功 generation，仅记录 last_error
        try:
            with db.exclusive_transaction() as conn:
                conn.execute(
                    "UPDATE name_data_state SET status='failed', last_error=?, updated_at=? WHERE id=1",
                    (str(exc)[:500], _now_iso()),
                )
        except Exception:
            pass
        raise
    finally:
        if owns_db:
            try:
                db.close()
            except Exception:
                pass


# =============================================================================
# 应用级项目并发协调器（NamePreparationCoordinator）
# =============================================================================

@dataclass
class _PrepTaskEntry:
    project_key: str
    db_path: Path
    game_work_dir: Path | None
    job_id: str
    trigger: str
    target_force: bool
    executed_force: bool = False
    subscribers: set[str] = field(default_factory=set)
    cancel_event: threading.Event = field(default_factory=threading.Event)
    done_event: threading.Event = field(default_factory=threading.Event)
    future: Future = field(default_factory=Future)
    started_at: float = field(default_factory=time.monotonic)
    start_generation: int = 0
    result: dict[str, Any] | None = None
    error: str = ''


class NamePreparationCoordinator:
    """以规范化 `db_path.resolve()` 为键的项目级人名准备单飞协调器。

    - 同项目并发请求复用同一运行中任务与进度；轻检查期间收到强制核验请求自动升级强度。
    - 不同项目彼此隔离、独立运行，总并发受 `max_workers` 限制。
    - 工作线程独占独立 `ProjectDatabase` 连接并在 `finally` 关闭，绝不捕获外部 `state.db`。
    - 切换项目、删除、重命名、恢复备份与关停前支持取消并排空句柄。
    """

    def __init__(self, *, max_workers: int = 2):
        self._lock = threading.Lock()
        self._tasks: dict[str, _PrepTaskEntry] = {}
        self._draining: set[str] = set()
        self._mutating: set[str] = set()
        self._moving_all = False
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix='name-prep')
        self._shutdown = False

    def get_active(self, db_path: str | Path) -> dict[str, Any] | None:
        key = normalize_project_key(db_path)
        with self._lock:
            entry = self._tasks.get(key)
            if entry is None:
                return None
            return {
                'job_id': entry.job_id,
                'trigger': entry.trigger,
                'force_verify': entry.target_force,
                'subscribers': sorted(entry.subscribers),
                'start_generation': entry.start_generation,
            }

    def request(
        self,
        db_path: str | Path,
        *,
        game_work_dir: str | Path | None = None,
        trigger: str = 'open',
        force_verify: bool = False,
        subscriber: str = 'ui',
        start_generation: int = 0,
        jobs=None,
        on_committed: Callable[[str, dict[str, Any]], None] | None = None,
        on_index_ready: Callable | None = None,
        project_label: str = '',
    ) -> dict[str, Any]:
        """登记或加入该项目的人名准备任务（同步短临界区，立即返回，不阻塞事件循环）。"""
        p_db = Path(db_path).resolve()
        key = normalize_project_key(p_db)
        gdir = Path(game_work_dir) if game_work_dir is not None else (p_db.parent / 'game')

        with self._lock:
            if self._shutdown or self._moving_all or key in self._draining or key in self._mutating:
                raise RuntimeError('项目正在关闭或变更中，暂不可启动人名数据准备')
            existing = self._tasks.get(key)
            if existing is not None and not existing.done_event.is_set():
                if existing.cancel_event.is_set():
                    raise RuntimeError('上一次人名数据准备正在取消，请稍后重试')
                existing.subscribers.add(subscriber)
                if force_verify and not existing.target_force:
                    existing.target_force = True
                return {
                    'job_id': existing.job_id,
                    'project_id': key,
                    'generation': existing.start_generation,
                    'reused': True,
                    'state': 'preparing',
                    'future': existing.future,
                }

            cancel_ev = threading.Event()
            entry = _PrepTaskEntry(
                project_key=key,
                db_path=p_db,
                game_work_dir=gdir,
                job_id=f'prep-{uuid.uuid4().hex[:10]}',
                trigger=trigger,
                target_force=bool(force_verify),
                subscribers={subscriber},
                cancel_event=cancel_ev,
                start_generation=int(start_generation or 0),
            )

            def _worker_sync(progress_cb=None):
                from services.transfer_progress import subprogress
                original_report = progress_cb
                res: dict[str, Any] = {}
                try:
                    while True:
                        with self._lock:
                            if entry.cancel_event.is_set():
                                raise InterruptedError()
                            run_force = entry.target_force
                            entry.executed_force = run_force
                        reuse_sources = (entry.trigger == 'refresh_review' or
                                         (entry.trigger == 'before_use' and entry.start_generation)) and not run_force
                        if reuse_sources:
                            # 老版本已有角色来源与语言，但没有持久化列表。只从库内数据构建列表。
                            res = dict(state='ready', generation=entry.start_generation)
                        else:
                            res = ensure_name_data(
                                entry.db_path,
                                'rescan' if entry.trigger == 'refresh_review' else entry.trigger,
                                game_work_dir=entry.game_work_dir,
                                force_verify=run_force,
                                cancel=entry.cancel_event,
                                progress=(lambda value, msg: progress_cb(value * .35, msg))
                                if progress_cb else None,
                            )
                        if res.get('state') == 'deferred' and entry.trigger in ('before_use', 'rescan'):
                            raise RuntimeError('项目内容正在变化，请稍后重新扫描')
                        scan_db = None
                        try:
                            if (entry.trigger in ('before_use', 'rescan', 'refresh_review')
                                    and res.get('state') in ('ready', 'partial')):
                                from database import ProjectDatabase
                                from services.name_snapshot import save_scan
                                start = .01 if reuse_sources else .35
                                scan_db = ProjectDatabase(str(entry.db_path))
                                summary = save_scan(
                                    scan_db, force=True, cancel=entry.cancel_event,
                                    progress=(lambda value, msg: progress_cb(
                                        start + (.99 - start) * value, msg)) if progress_cb else None)
                                if progress_cb:
                                    progress_cb(.99, f"已保存审查列表 {summary['row_count']} 条，"
                                                f"待核对 {summary['occurrence_check']} 条，"
                                                f"角色问题 {summary['role_issues']} 项，冲突 {summary['conflict']} 条")
                            if on_committed is not None:
                                try:
                                    on_committed(key, res)
                                except Exception:
                                    pass
                            if scan_db is not None and on_index_ready is not None:
                                try:
                                    on_index_ready(key, scan_db)
                                except Exception:
                                    # 可选的内存复用失败时仍能读取已提交的快照。
                                    pass
                        finally:
                            if scan_db is not None:
                                scan_db.close()
                        # 在同一协调锁下检查是否有新到达的强制核验请求需要补做
                        with self._lock:
                            if entry.cancel_event.is_set():
                                raise InterruptedError()
                            if entry.target_force and not entry.executed_force:
                                entry.trigger = 'rescan'
                                if original_report:
                                    original_report(.99, '正在按新请求重新核验人名数据...')
                                    progress_cb = subprogress(original_report, .99, 1.)
                                continue
                            entry.result = res
                            self._tasks.pop(key, None)
                            entry.done_event.set()
                            break
                    if progress_cb:
                        final = '人名关联扫描完成' if scan_db is not None else '人名数据检查结束'
                        if res['state'] == 'partial':
                            final = '人名数据部分就绪'
                        elif res['state'] == 'deferred':
                            final = '人名数据准备已延后'
                        progress_cb(1.0, final)
                    if not entry.future.done():
                        entry.future.set_result(res)
                    return res
                except InterruptedError:
                    with self._lock:
                        entry.error = 'cancelled'
                        self._tasks.pop(key, None)
                        entry.done_event.set()
                    if not entry.future.done():
                        entry.future.set_exception(InterruptedError('人名数据准备已取消'))
                    raise
                except Exception as exc:
                    with self._lock:
                        entry.error = str(exc)
                        self._tasks.pop(key, None)
                        entry.done_event.set()
                    if not entry.future.done():
                        entry.future.set_exception(exc)
                    raise

            # 在发布到 self._tasks 之前同步确定最终 job_id（避免并发请求拿到临时 prep-xxxx 导致 404）
            job_obj = None
            if jobs is not None:
                try:
                    loop = asyncio.get_running_loop()
                except RuntimeError:
                    loop = None
                if loop is not None:
                    title = (
                        f'重新扫描人名数据（{project_label}）' if (force_verify and project_label)
                        else ('重新扫描人名数据' if force_verify else '准备人名数据')
                    )

                    async def _job_body(job):
                        try:
                            def _prog(pct: float, msg: str):
                                job.emit_progress(pct, msg)

                            try:
                                work = loop.run_in_executor(self._executor, _worker_sync, _prog)
                            except Exception as exc:
                                with self._lock:
                                    self._tasks.pop(key, None)
                                    entry.done_event.set()
                                entry.future.set_exception(exc)
                                raise
                            res = await asyncio.shield(work)
                            job.check_cancelled()
                            status = {'ready': '已就绪', 'partial': '部分就绪',
                                      'deferred': '已延后'}.get(res['state'], '未就绪')
                            job.emit_log(f"人名数据{status}，更新模板 {res.get('template_diffs_applied', 0)} 条，"
                                         f"发现问题 {len(res.get('issues') or [])} 项",
                                         category='partial' if res['state'] in ('partial', 'deferred') else 'detail')
                            return res
                        except InterruptedError:
                            from services.cancellation import JobCancelled
                            raise JobCancelled()
                        except asyncio.CancelledError:
                            entry.cancel_event.set()
                            raise

                    job_obj = jobs.create(
                        'names.prepare',
                        title,
                        {'project_key': key, 'trigger': trigger, 'force_verify': bool(force_verify)},
                        _job_body,
                        exclusive=False,
                    )
                    entry.job_id = job_obj.id
                    # 直接共享取消信号，避免在轮询间隙加入已取消任务。
                    entry.cancel_event = job_obj.cancel_event

            self._tasks[key] = entry
            if job_obj is None:
                try:
                    self._executor.submit(_worker_sync, None)
                except Exception:
                    self._tasks.pop(key, None)
                    entry.done_event.set()
                    raise

            return {
                'job_id': entry.job_id,
                'project_id': key,
                'generation': entry.start_generation,
                'reused': False,
                'state': 'preparing',
                'future': entry.future,
            }

    def release_subscriber(self, db_path: str | Path, subscriber: str) -> bool:
        """解除订阅；若该项目已无其他使用者则请求取消，仍有定时任务等订阅者时继续完成。"""
        key = normalize_project_key(db_path)
        with self._lock:
            entry = self._tasks.get(key)
            if entry is None:
                return False
            entry.subscribers.discard(subscriber)
            if not entry.subscribers:
                entry.cancel_event.set()
                return True
            return False

    def cancel_project(self, db_path: str | Path) -> bool:
        key = normalize_project_key(db_path)
        with self._lock:
            entry = self._tasks.get(key)
            if entry is None:
                return False
            entry.cancel_event.set()
            return True

    def reserve_mutation(self, db_path: str | Path | None):
        """阻止排空结束后至目录变更结束前重新启动准备，None 表示整个数据目录。"""
        key = normalize_project_key(db_path) if db_path is not None else None
        with self._lock:
            if self._moving_all or (self._mutating if key is None else key in self._mutating):
                raise RuntimeError('项目目录正在变更中，请稍后重试')
            if key is None:
                self._moving_all = True
            else:
                self._mutating.add(key)
        return key

    def release_mutation(self, key: str | None):
        with self._lock:
            if key is None:
                self._moving_all = False
            else:
                self._mutating.discard(key)

    def drain_project(self, db_path: str | Path, *, timeout: float = 10.0) -> bool:
        """停止接收该项目的新准备任务并等待在途工作线程退出、关闭 SQLite 连接（释放 Windows 句柄）。"""
        key = normalize_project_key(db_path)
        with self._lock:
            self._draining.add(key)
            entry = self._tasks.get(key)
            if entry is not None:
                entry.cancel_event.set()
        try:
            if entry is not None:
                return entry.done_event.wait(timeout=timeout)
            return True
        finally:
            with self._lock:
                self._draining.discard(key)

    async def drain_project_async(self, db_path: str | Path, *, timeout: float = 10.0) -> bool:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, lambda: self.drain_project(db_path, timeout=timeout))

    async def wait_project_async(self, db_path: str | Path, *, timeout: float = 120.0,
                                 future: Future | None = None) -> dict[str, Any] | None:
        """异步等待该项目正在进行的准备任务结束（等待期间不持有任何数据库锁）。"""
        key = normalize_project_key(db_path)
        with self._lock:
            entry = self._tasks.get(key)
        if future is None:
            if entry is None:
                return None
            future = entry.future
        # 超时或取消本次等待不能取消其他订阅者的共享任务。
        task = asyncio.wrap_future(future)
        task.add_done_callback(lambda f: None if f.cancelled() else f.exception())
        try:
            return await asyncio.wait_for(asyncio.shield(task), timeout=timeout)
        except asyncio.TimeoutError as exc:
            raise TimeoutError('等待人名数据准备超时') from exc

    def drain_all(self, *, timeout: float = 10.0) -> bool:
        """排空全部活跃项目的准备任务但不永久关闭协调器（用于目录迁移前释放句柄）。"""
        with self._lock:
            entries = list(self._tasks.values())
            keys = list(self._tasks.keys())
            for k in keys:
                self._draining.add(k)
            for e in entries:
                e.cancel_event.set()
        ok = True
        try:
            deadline = time.monotonic() + timeout
            for e in entries:
                rem = max(0.05, deadline - time.monotonic())
                if not e.done_event.wait(timeout=rem):
                    ok = False
            return ok
        finally:
            with self._lock:
                for k in keys:
                    self._draining.discard(k)

    async def drain_all_async(self, *, timeout: float = 10.0) -> bool:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, lambda: self.drain_all(timeout=timeout))

    def shutdown(self, *, timeout: float = 10.0) -> None:
        with self._lock:
            self._shutdown = True
            entries = list(self._tasks.values())
            for e in entries:
                e.cancel_event.set()
        deadline = time.monotonic() + timeout
        for e in entries:
            rem = max(0.05, deadline - time.monotonic())
            e.done_event.wait(timeout=rem)
        self._executor.shutdown(wait=False)
