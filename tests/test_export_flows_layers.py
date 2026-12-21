"""翻译层隔离与可逆归档/恢复真实流程测试：src/services/tl_layer_isolation.py。

使用真实 SQLite 项目库，覆盖严格大小写隔离、旧行映射歧义保护、关联引用归档与无损恢复。
"""
import json
from pathlib import Path

import pytest

from db import ProjectDatabase
from services.tl_layer_isolation import (
    _norm_rel_source,
    analyze_legacy_row_mapping,
    apply_layer_archive,
    apply_layer_restore,
    assert_review_writable,
    determine_target_language,
    list_archive_batches,
    preview_layer_archive,
    preview_layer_restore,
    review_layer_scope,
)


def _open_db(tmp_path: Path, name: str = 'layers.db') -> ProjectDatabase:
    db = ProjectDatabase(tmp_path / name)
    db.connect()
    return db


def _unit(
    unit_key: str,
    *,
    tl_language: str = 'chinese',
    row_kind: str = 'dialogue',
    tl_file: str = 'script.rpy',
    tl_identifier: str = 'start_1',
    tl_block_occ: int = 0,
    tl_seq: int = 0,
    tl_block_type: str = 'dialogue',
    speaker: str = 'e',
    original_text: str = 'Hello',
    label: str = 'start',
    source_file: str = 'game/script.rpy',
    source_line: int = 10,
):
    return {
        'unit_key': unit_key,
        'tl_language': tl_language,
        'row_kind': row_kind,
        'tl_file': tl_file,
        'tl_identifier': tl_identifier,
        'tl_block_occ': tl_block_occ,
        'tl_seq': tl_seq,
        'tl_block_type': tl_block_type,
        'speaker': speaker,
        'original_text': original_text,
        'label': label,
        'source_file': source_file,
        'source_line': source_line,
    }


def test_norm_rel_source_and_determine_target_language():
    assert _norm_rel_source('') == ''
    assert _norm_rel_source(r'C:\proj\game\scripts\ch1.rpy') == 'scripts/ch1.rpy'
    assert _norm_rel_source('scripts/ch1.rpy') == 'scripts/ch1.rpy'

    assert determine_target_language({'chinese': 1, 'Chinese': 1}, 'Chinese') == {
        'target_language': 'Chinese', 'ambiguous': False,
        'reason': 'configured_match', 'candidates': ['Chinese', 'chinese'],
    }
    assert determine_target_language({'japanese': 2}, '')['reason'] == 'single_layer'
    assert determine_target_language({}, 'english')['target_language'] == 'english'
    assert determine_target_language({}, '')['target_language'] == 'chinese'

    amb = determine_target_language({'chinese': 1, 'japanese': 1}, '')
    assert amb['ambiguous'] is True and amb['reason'] == 'multi_layer_unspecified'

    miss = determine_target_language({'chinese': 1, 'japanese': 1}, 'english')
    assert miss['ambiguous'] is True and miss['reason'] == 'configured_missing'


def test_review_layer_scope_and_assert_review_writable(tmp_path):
    db = _open_db(tmp_path)
    try:
        # 空库未配置
        scope_empty = review_layer_scope(db._conn)
        assert scope_empty.allow_unlocated is True
        assert scope_empty.predicate() == ("COALESCE(tl_language, '')=''", ())

        # 插入单层业务行（无 tl_units）
        db.insert_dialogues([
            dict(file_path='game/s.rpy', label='s', line_number=1,
                 character='e', original_text='One', tl_language='chinese'),
        ])
        scope_single = review_layer_scope(db._conn)
        assert scope_single.target_language == 'chinese'
        assert scope_single.allow_unlocated is True
        assert scope_single.predicate() == ("COALESCE(tl_language, '') IN ('', ?)", ('chinese',))

        # 未知 kind / 不存在 ID / 层变化
        with pytest.raises(ValueError, match='未知'):
            assert_review_writable(db, {'kind': 'bad', 'id': 1})
        with pytest.raises(ValueError, match='已不存在'):
            assert_review_writable(db, {'kind': 'dialogue', 'id': 9999, 'tl_language': 'chinese'})
        with pytest.raises(ValueError, match='已变化'):
            assert_review_writable(db, {'kind': 'dialogue', 'id': 1, 'tl_language': 'Chinese'})

        # 加入第二层但不配置 tl_target_language -> allow_unlocated=False
        db.insert_dialogues([
            dict(file_path='game/s.rpy', label='s', line_number=2,
                 character='e', original_text='Two', tl_language='Chinese'),
        ])
        scope_multi = review_layer_scope(db._conn)
        assert scope_multi.target_language == ''
        assert scope_multi.allow_unlocated is False
        assert scope_multi.predicate() == ('0', ())
        with pytest.raises(ValueError, match='不属于可写'):
            assert_review_writable(db, {'kind': 'dialogue', 'id': 1, 'tl_language': 'chinese'})

        # 显式配置 tl_target_language='chinese' -> 仅允许 chinese，且拒绝跨层
        db.set_meta('tl_target_language', 'chinese')
        assert_review_writable(db, {'kind': 'dialogue', 'id': 1, 'tl_language': 'chinese'})
        with pytest.raises(ValueError, match='不属于可写'):
            assert_review_writable(db, {'kind': 'dialogue', 'id': 2, 'tl_language': 'Chinese'})
    finally:
        db.close()


def test_analyze_legacy_row_mapping_covers_collisions_and_ambiguities(tmp_path):
    db = _open_db(tmp_path, 'mapping.db')
    try:
        db.set_meta('tl_target_language', 'chinese')
        db.insert_dialogues([
            # 1: 精确键完全匹配
            dict(file_path='game/script.rpy', label='s', line_number=1, character='e',
                 original_text='Exact', tl_language='chinese', tl_file='script.rpy',
                 tl_identifier='blk_1', tl_block_occ=0, tl_seq=0, tl_block_type='dialogue',
                 tl_unit_key='uk_exact'),
            # 2: 精确键但原文变化
            dict(file_path='game/script.rpy', label='s', line_number=2, character='e',
                 original_text='OldText', tl_language='chinese', tl_file='script.rpy',
                 tl_identifier='blk_2', tl_block_occ=0, tl_seq=0, tl_block_type='dialogue',
                 tl_unit_key='uk_changed'),
            # 3: 键冲突（template 中有两个相同 unit_key）
            dict(file_path='game/script.rpy', label='s', line_number=3, character='e',
                 original_text='Coll', tl_language='chinese', tl_file='script.rpy',
                 tl_identifier='blk_3', tl_block_occ=0, tl_seq=0, tl_block_type='dialogue',
                 tl_unit_key='uk_coll'),
            # 4: 仅存在 DB（template 无此单元）
            dict(file_path='game/script.rpy', label='s', line_number=4, character='e',
                 original_text='Orphan', tl_language='Chinese', tl_file='script.rpy',
                 tl_identifier='blk_gone', tl_block_occ=0, tl_seq=0, tl_block_type='dialogue',
                 tl_unit_key='uk_gone'),
            # 5: 无键旧对话 -> 唯一自动回填
            dict(file_path='game/script.rpy', label='u_lbl', line_number=5, character='e',
                 original_text='UniqueLegacy'),
            # 6: 无键旧对话 -> 跨层歧义
            dict(file_path='game/script.rpy', label='x_lbl', line_number=6, character='e',
                 original_text='CrossLayer'),
            # 7: 无键旧对话 -> 与已键行重复
            dict(file_path='game/script.rpy', label='s', line_number=7, character='e',
                 original_text='Exact'),
            # 8: 无键旧对话 -> 同层多位置歧义
            dict(file_path='game/script.rpy', label='m_lbl', line_number=8, character='e',
                 original_text='MultiPos'),
            # 9: 无键旧对话 -> db_only
            dict(file_path='game/script.rpy', label='z_lbl', line_number=9, character='e',
                 original_text='NoTemplate'),
        ])
        db.insert_ui_texts([
            # UI 1: 缺锚点
            dict(file_path='', label='', line_number=0, original_text='NoAnchor'),
            # UI 2: 唯一自动回填
            dict(file_path='game/ui.rpy', label='', line_number=10, original_text='Save'),
            # UI 3: 跨层歧义
            dict(file_path='game/ui.rpy', label='', line_number=20, original_text='Load'),
            # UI 4: 锚点歧义（同行号不唯一/多位置）
            dict(file_path='game/ui.rpy', label='', line_number=30, original_text='Menu'),
            # UI 5: db_only
            dict(file_path='game/ui.rpy', label='', line_number=40, original_text='GhostUI'),
        ])

        units = [
            _unit('uk_exact', tl_identifier='blk_1', original_text='Exact', label='s'),
            _unit('uk_changed', tl_identifier='blk_2', original_text='NewText', label='s'),
            _unit('uk_coll', tl_identifier='blk_3', original_text='Coll'),
            _unit('uk_coll', tl_identifier='blk_3', original_text='Coll', tl_seq=1),
            _unit('uk_legacy_d', tl_identifier='blk_leg', original_text='UniqueLegacy', label='u_lbl'),
            _unit('uk_cross_1', tl_language='chinese', original_text='CrossLayer', label='x_lbl'),
            _unit('uk_cross_2', tl_language='Chinese', original_text='CrossLayer', label='x_lbl'),
            _unit('uk_multi_1', tl_identifier='blk_m1', original_text='MultiPos', label='m_lbl'),
            _unit('uk_multi_2', tl_identifier='blk_m2', original_text='MultiPos', label='m_lbl'),
            _unit('uk_ui_save', row_kind='ui', tl_block_type='strings', tl_identifier='strings',
                  speaker='', original_text='Save', source_file='game/ui.rpy', source_line=10),
            _unit('uk_ui_load_1', row_kind='ui', tl_language='chinese', tl_block_type='strings',
                  tl_identifier='strings', speaker='', original_text='Load', source_file='game/ui.rpy', source_line=20),
            _unit('uk_ui_load_2', row_kind='ui', tl_language='Chinese', tl_block_type='strings',
                  tl_identifier='strings', speaker='', original_text='Load', source_file='game/ui.rpy', source_line=20),
            _unit('uk_ui_menu_1', row_kind='ui', tl_block_type='strings', tl_identifier='strings',
                  speaker='', original_text='Menu', source_file='game/ui.rpy', source_line=30),
            _unit('uk_ui_menu_2', row_kind='ui', tl_block_type='strings', tl_identifier='strings',
                  speaker='', original_text='Menu', source_file='game/ui.rpy', source_line=31),
        ]

        rep = analyze_legacy_row_mapping(db, units, target_language='chinese')
        assert rep['collisions'] == ['uk_coll']
        assert rep['exact_matched'] == 1
        assert rep['text_changed_count'] == 1
        assert rep['auto_backfill_candidates'] == 2
        assert rep['inactive_layer_rows_count'] == 1
        reasons = {p['reason'] for p in rep['pending_review']}
        assert {'key_collision', 'cross_layer_ambiguous', 'duplicate_with_keyed_row',
                'multi_position_ambiguous', 'ui_missing_anchor', 'ui_anchor_ambiguous'} <= reasons
    finally:
        db.close()


def test_archive_and_restore_full_roundtrip_with_refs_and_guards(tmp_path):
    db = _open_db(tmp_path, 'archive.db')
    try:
        db.set_meta('tl_target_language', 'chinese')
        db.insert_dialogues([
            dict(file_path='game/s.rpy', label='s', line_number=1, character='e',
                 original_text='KeepMe', translated_text='保留我', is_translated=1,
                 tl_language='chinese', tl_unit_key='uk_keep'),
            dict(file_path='game/s.rpy', label='s', line_number=2, character='e',
                 original_text='ArchiveMe', translated_text='归档我', is_translated=1,
                 tl_language='Chinese', tl_unit_key='uk_arch'),
        ])
        db.insert_ui_texts([
            dict(file_path='game/u.rpy', label='', line_number=1,
                 original_text='ArchUI', translated_text='归档界面', is_translated=1,
                 tl_language='Chinese', tl_unit_key='uk_arch_ui'),
        ])

        # 找到待归档行 ID 并挂上所有关联表记录
        with db.exclusive_transaction() as conn:
            arch_dlg_id = conn.execute(
                "SELECT id FROM dialogues WHERE original_text='ArchiveMe'"
            ).fetchone()[0]
            arch_ui_id = conn.execute(
                "SELECT id FROM ui_texts WHERE original_text='ArchUI'"
            ).fetchone()[0]
            conn.execute(
                "INSERT INTO update_review (target_kind, target_id, new_original, old_original, old_translation, ratio, status) "
                "VALUES ('dialogue', ?, 'ArchiveMe', 'OldArch', '旧归档', 0.9, 'pending')",
                (arch_dlg_id,),
            )
            conn.execute(
                "INSERT INTO source_language_profiles "
                "(scope_type, scope_key, mode, detected_lang, override_lang, candidates_json, evidence_json, detector_version, revision, updated_at) "
                "VALUES ('row', ?, 'auto', 'en', '', '[]', '{}', 'v1', 1, '2026-01-01T00:00:00+00:00')",
                (f'dialogue-{arch_dlg_id}',),
            )
            conn.execute(
                "INSERT INTO tl_units (unit_key, tl_language, tl_file, tl_block_type, tl_identifier, tl_block_occ, tl_seq, "
                "row_kind, row_id, original_text, source_file, source_line, is_active_layer) "
                "VALUES ('uk_arch', 'Chinese', 's.rpy', 'dialogue', 'b1', 0, 0, 'dialogue', ?, 'ArchiveMe', 'game/s.rpy', 2, 0)",
                (arch_dlg_id,),
            )
            conn.execute(
                "INSERT INTO tl_row_unit_links (row_kind, row_id, unit_key, match_type, conflict_status, created_at) "
                "VALUES ('dialogue', ?, 'uk_arch', 'exact', '', '2026-01-01T00:00:00+00:00')",
                (arch_dlg_id,),
            )
            conn.execute(
                "INSERT INTO name_decision_rows (stream_id, kind, row_id, current_snapshot) "
                "VALUES (1, 'dialogue', ?, '{\"manual\":true}')",
                (arch_dlg_id,),
            )
            # 先注入损坏的 failed_batches 和引用待归档行的 failed_batches 验证阻断
            conn.execute(
                "INSERT INTO failed_batches (content_type, items_json) VALUES ('dialogue', '{bad')"
            )
            conn.execute(
                "INSERT INTO failed_batches (content_type, items_json) VALUES ('dialogue', ?)",
                (json.dumps([{'id': arch_dlg_id}]),),
            )

        # 1) 目标层不一致 & failed_batches 阻断
        bad_tgt = preview_layer_archive(db, target_language='japanese')
        assert bad_tgt['can_apply'] is False
        blocked_plan = preview_layer_archive(db, target_language='chinese')
        assert blocked_plan['can_apply'] is False
        assert len(blocked_plan['blocking_refs']) == 2
        with pytest.raises(ValueError):
            apply_layer_archive(db, blocked_plan['digest'], 'chinese')

        # 移除阻断批次后再预览归档
        with db.exclusive_transaction() as conn:
            conn.execute("DELETE FROM failed_batches")

        plan = preview_layer_archive(db, 'chinese')
        assert plan['can_apply'] is True
        assert plan['archive_count'] == 2
        assert plan['archive_translated'] == 2
        assert plan['archive_manual_or_bound'] == 1

        # 缺摘要 / 过期摘要拒绝
        with pytest.raises(ValueError, match='缺少'):
            apply_layer_archive(db, '', 'chinese')
        with pytest.raises(ValueError, match='已变化'):
            apply_layer_archive(db, 'wrong-digest', 'chinese')

        # 正式归档
        res = apply_layer_archive(db, plan['digest'], 'chinese')
        assert res['archived_count'] == 2
        batch_id = res['batch_id']
        with db._lock:
            assert db._conn.execute("SELECT COUNT(*) FROM dialogues").fetchone()[0] == 1
            assert db._conn.execute("SELECT COUNT(*) FROM ui_texts").fetchone()[0] == 0
            assert db._conn.execute("SELECT COUNT(*) FROM update_review").fetchone()[0] == 0
            assert db._conn.execute("SELECT COUNT(*) FROM tl_row_unit_links").fetchone()[0] == 0
            assert db._conn.execute(
                "SELECT row_id FROM name_decision_rows WHERE stream_id=1"
            ).fetchone()[0] is None

        # 无更多可归档记录
        empty_arch = preview_layer_archive(db, 'chinese')
        assert empty_arch['can_apply'] is False

        # 列表查询（包含损坏 summary_json 兜底）
        batches = list_archive_batches(db)
        assert len(batches) == 1 and batches[0]['id'] == batch_id

        # 2) 恢复预览与冲突拒绝：占住原 ID 后必须拒绝覆盖恢复
        with db.exclusive_transaction() as conn:
            conn.execute(
                "INSERT INTO dialogues (id, file_path, line_number, label, character, original_text, tl_language) "
                "VALUES (?, 'game/new.rpy', 1, 'new', 'e', 'NewData', 'chinese')",
                (arch_dlg_id,),
            )
        conflict_restore = preview_layer_restore(db, batch_id)
        assert conflict_restore['can_apply'] is False
        assert conflict_restore['id_conflicts']
        with pytest.raises(ValueError, match='拒绝覆盖'):
            apply_layer_restore(db, batch_id, conflict_restore['digest'])

        # 清理冲突行后执行正式恢复
        with db.exclusive_transaction() as conn:
            conn.execute("DELETE FROM dialogues WHERE id=?", (arch_dlg_id,))
        rplan = preview_layer_restore(db, None)  # 默认取最新 archived 批次
        assert rplan['can_apply'] is True
        with pytest.raises(ValueError, match='缺少'):
            apply_layer_restore(db, batch_id, '')
        with pytest.raises(ValueError, match='已变化'):
            apply_layer_restore(db, batch_id, 'stale-digest')

        rres = apply_layer_restore(db, batch_id, rplan['digest'])
        assert rres['restored_count'] == 2
        with db._lock:
            assert db._conn.execute("SELECT original_text FROM dialogues WHERE id=?", (arch_dlg_id,)).fetchone()[0] == 'ArchiveMe'
            assert db._conn.execute("SELECT original_text FROM ui_texts WHERE id=?", (arch_ui_id,)).fetchone()[0] == 'ArchUI'
            assert db._conn.execute("SELECT COUNT(*) FROM update_review").fetchone()[0] == 1
            assert db._conn.execute("SELECT COUNT(*) FROM source_language_profiles").fetchone()[0] == 1
            assert db._conn.execute("SELECT COUNT(*) FROM tl_row_unit_links").fetchone()[0] == 1
            assert db._conn.execute("SELECT row_id FROM tl_units WHERE unit_key='uk_arch'").fetchone()[0] == arch_dlg_id
            assert db._conn.execute(
                "SELECT row_id FROM name_decision_rows WHERE stream_id=1"
            ).fetchone()[0] == arch_dlg_id

        # 已恢复批次不可重复恢复；无 archived 批次时返回不可应用
        assert preview_layer_restore(db, batch_id)['can_apply'] is False
        assert preview_layer_restore(db, None)['can_apply'] is False

        # 损坏 summary_json 的批次在列表查询中优雅兜底为空字典
        with db.exclusive_transaction() as conn:
            conn.execute(
                "INSERT INTO tl_layer_archive_batches "
                "(target_language, status, digest, summary_json, created_at, restored_at) "
                "VALUES ('chinese', 'archived', 'd', '{bad', '2026-01-01', '')"
            )
        assert list_archive_batches(db)[0]['summary'] == {}
    finally:
        db.close()


def test_archive_blocks_when_no_active_rows_and_restore_blocks_tampered_batch(tmp_path):
    """主表零活动行时拒绝全量归档；归档内容被篡改或缺失时拒绝不完整恢复。"""
    db = _open_db(tmp_path, 'guards.db')
    try:
        db.set_meta('tl_target_language', 'chinese')
        db.insert_dialogues([
            dict(file_path='game/s.rpy', label='s', line_number=1, character='e',
                 original_text='OnlyOther', tl_language='Chinese', tl_unit_key='uk_o'),
        ])
        plan = preview_layer_archive(db, 'chinese')
        assert plan['can_apply'] is False
        assert any('不存在任何属于目标层' in c for c in plan['conflicts'])

        # 写入一个摘要不匹配的归档批次，恢复必须拒绝
        with db.exclusive_transaction() as conn:
            cur = conn.execute(
                "INSERT INTO tl_layer_archive_batches "
                "(target_language, status, digest, summary_json, created_at, restored_at) "
                "VALUES ('chinese', 'archived', 'd', ?, '2026-01-01', '')",
                (json.dumps({'archive_count': 1, 'items_digest': 'bad-digest'}),),
            )
            bid = int(cur.lastrowid)
            conn.execute(
                "INSERT INTO tl_layer_archive "
                "(batch_id, row_kind, original_row_id, tl_language, tl_unit_key, row_json, refs_json, created_at) "
                "VALUES (?, 'dialogue', 99, 'Chinese', 'uk_o', '{}', '{}', '2026-01-01')",
                (bid,),
            )
        rplan = preview_layer_restore(db, bid)
        assert rplan['can_apply'] is False
        assert any('拒绝不完整恢复' in c for c in rplan['conflicts'])
    finally:
        db.close()
