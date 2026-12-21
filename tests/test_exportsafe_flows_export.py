"""导出流水线剩余边界与数据安全回归测试：src/services/game_export.py。

补充 test_export_flows_pipeline.py / test_export_flows_layers.py 未覆盖的真实边界：
- 路径穿越保护：drop_decompiled_sources 拒绝删除导出目录外文件
- 冲突与歧义保护：同一物理单元/同说话人/同文件多译文冲突时跳过防覆盖并报告
- 多层隔离保护：严格空层过滤、层摘要异常降级、非目标层不污染译文字典
- 保留人名与未解析标记闸门、截断汇总日志（>10 条）
- 嵌入 f-string / t-flag 位置漂移、丢失与额外列扩展边界
- 各类不可读/缺失文件的安全降级与字体替换配置容错
"""
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from db import ProjectDatabase
from logger import TranslationLogger
from services import game_export
from services.game_export import (
    GameExporter,
    _has_multi_layer_evidence,
    _translated_rows_for_export_check,
    assemble_app_shell,
    dedupe_string_tables,
    game_has_language_switch,
    iter_markup_issues,
)


def _make_env(tmp_path: Path, name: str = 'proj'):
    proj_dir = tmp_path / name
    game_dir = proj_dir / 'game' / 'game'
    tl_zh = game_dir / 'tl' / 'chinese'
    tl_zh.mkdir(parents=True, exist_ok=True)
    db = ProjectDatabase(proj_dir / 'project.db')
    db.connect()
    db.set_meta('tl_target_language', 'chinese')
    logger = TranslationLogger(root=tmp_path)
    pm = Mock()
    pm.project_dir.return_value = proj_dir
    exporter = GameExporter(pm, db, logger)
    return db, exporter, proj_dir, game_dir, tl_zh


def test_layer_helpers_markup_issues_and_dedupe_edge_cases(tmp_path):
    """无 get_all_* 时返回空列表；层摘要检测异常降级；空原文/译文不进标记问题；缺失 tl 目录安全返回 0。"""
    assert _translated_rows_for_export_check(object(), 'dialogue') == []

    db_layer = Mock()
    db_layer.get_all_dialogues.return_value = []
    db_layer.get_all_ui_texts.return_value = []
    db_layer.get_tl_layer_summary.return_value = {
        'has_multiple_layers': False,
        'layers': [{'tl_language': 'french'}],
    }
    assert _has_multi_layer_evidence(db_layer, 'chinese') is True

    db_layer.get_tl_layer_summary.side_effect = RuntimeError('boom')
    assert _has_multi_layer_evidence(db_layer, 'chinese') is False

    # iter_markup_issues 跳过空原文或空译文
    db, _ex, _proj, _game, _tl = _make_env(tmp_path)
    try:
        db.insert_dialogues([
            dict(file_path='game/a.rpy', label='s', line_number=1,
                 character='e', original_text='', translated_text='空', is_translated=1),
            dict(file_path='game/a.rpy', label='s', line_number=2,
                 character='e', original_text='Hello', translated_text='', is_translated=1),
        ])
        assert list(iter_markup_issues(db)) == []
    finally:
        db.close()

    # dedupe_string_tables：无 tl/chinese 返回 0
    empty_export = tmp_path / 'empty_out'
    empty_export.mkdir()
    assert dedupe_string_tables(empty_export, lambda _: None) == 0

    # 存在目录且其中某 .rpy 读取失败（用子目录同名 *.rpy 触发 OSError）
    bad_export = tmp_path / 'bad_out'
    tl_bad = bad_export / 'game' / 'tl' / 'chinese'
    tl_bad.mkdir(parents=True)
    (tl_bad / 'dir_as_file.rpy').mkdir()
    assert dedupe_string_tables(bad_export, lambda _: None) == 0


def test_assemble_app_shell_replaces_existing_bundle(tmp_path):
    """目标 .app 已存在时必须先清理旧包再重新组装，不残留旧版本文件。"""
    work_dir = tmp_path / 'out'
    work_dir.mkdir()
    (work_dir / 'new_marker.txt').write_text('new', encoding='utf-8')
    shell_dir = tmp_path / 'shell'
    (shell_dir / 'Contents' / 'MacOS').mkdir(parents=True)
    (shell_dir / 'Contents' / 'MacOS' / 'run').write_text('#!/bin/sh\n', encoding='utf-8')

    old_app = tmp_path / 'Demo.app'
    old_app.mkdir()
    (old_app / 'stale.txt').write_text('old', encoding='utf-8')

    assembled = assemble_app_shell(work_dir, shell_dir, 'Demo.app')
    assert assembled == old_app
    assert not (assembled / 'stale.txt').exists()
    assert (assembled / 'Contents' / 'Resources' / 'autorun' / 'new_marker.txt').read_text(
        encoding='utf-8'
    ) == 'new'


def test_reports_truncate_after_ten_items(tmp_path):
    """解析异常、同名冲突与导出闸门拦截超过 10 条时均汇总输出“...其余 N 条同理”并清空清单。"""
    db, exporter, _proj, _game, _tl = _make_env(tmp_path)
    try:
        exporter._extract_miss = [(f'orig_{i}', f'reason_{i}') for i in range(12)]
        logs = []
        exporter._report_extract_miss(logs.append)
        assert any('其余 2 条同理' in m for m in logs)
        assert exporter._extract_miss == []

        exporter._override_conflicts = [
            {'original': f'orig_{i}', 'entry': f'entry_{i}', 'label': '术语', 'injected': f'val_{i}'}
            for i in range(12)
        ]
        logs.clear()
        exporter._report_override_conflicts(logs.append)
        assert any('其余 2 条同理' in m for m in logs)
        assert exporter._override_conflicts == []
    finally:
        db.close()


def test_build_translation_dict_layer_errors_unlocated_and_reserved_marker(tmp_path):
    """层摘要异常安全降级；存在其他层时未标注层的已译条目计入 _unlocated_layer_rows 且不混入；保留人名跳过注入；未解析标记抛 ValueError。"""
    db, exporter, _proj, _game, _tl = _make_env(tmp_path)
    try:
        db.insert_dialogues([
            dict(file_path='game/s.rpy', label='a', line_number=1,
                 character='e', original_text='French line',
                 translated_text='Ligne FR', is_translated=1, tl_language='french'),
        ])
        db.insert_ui_texts([
            dict(file_path='game/ui.rpy', line_number=1,
                 original_text='Orphan UI', translated_text='孤立界面',
                 is_translated=1, tl_language=''),
            dict(file_path='game/ui.rpy', line_number=2,
                 original_text='Price {0!s}', translated_text='价格 {0!s}',
                 is_translated=1, tl_language='chinese'),
        ])
        db.get_tl_layer_summary = Mock(side_effect=RuntimeError('summary fail'))
        td = exporter.build_translation_dict()
        assert 'Orphan UI' not in td
        assert exporter._unlocated_layer_rows == 1
        assert td['Price {0!s}'] == '价格 {0!s}'

        # 保留原名的角色不注入 glossary
        db.insert_characters([
            dict(variable='a', display_name='Alice', cn_name='爱丽丝', keep_original=True),
        ])
        db.add_glossary_term('Alice', '错译爱丽丝')
        td = exporter.build_translation_dict()
        assert td.get('Alice') != '错译爱丽丝'

        # 未解析的保留标记必须响亮报错，防止坏标记进包
        db.add_glossary_term('Hero', '@RTN0@勇士')
        with pytest.raises(ValueError, match='未解析标记'):
            exporter.build_translation_dict()
    finally:
        db.close()


def test_dialogue_and_ui_conflict_guards_prevent_overwrite(tmp_path):
    """同一物理单元、同说话人、同文件多译文冲突时必须跳过并记录异常，不得覆盖防线。"""
    db, exporter, _proj, _game, tl_zh = _make_env(tmp_path)
    try:
        # 构造同一 tl_id + seq 的冲突对话与同说话人无单元标识的冲突对话
        db.insert_dialogues([
            dict(file_path='game/script.rpy', label='start', line_number=3,
                 character='e', original_text='Clash',
                 translated_text='译文一', is_translated=1,
                 tl_language='chinese', tl_file='script.rpy',
                 tl_id='blk_1', tl_occ=0, tl_seq=0),
            dict(file_path='game/script.rpy', label='start', line_number=4,
                 character='e', original_text='Clash',
                 translated_text='译文二', is_translated=1,
                 tl_language='chinese', tl_file='script.rpy',
                 tl_id='blk_1', tl_occ=0, tl_seq=0),
        ])
        tl_file = tl_zh / 'script.rpy'
        content = (
            'translate chinese blk_1:\n\n'
            '    # e "Clash"\n'
            '    e "Clash"\n'
        )
        tl_file.write_text(content, encoding='utf-8')
        td = exporter.build_translation_dict()
        exporter._fill_dialogue(tl_zh, td, None)
        assert 'e "Clash"' in tl_file.read_text(encoding='utf-8')
        assert any('冲突' in r or '不同译文' in r for _t, r in exporter._extract_miss)

        # 同文件 UI 原文存在多个不同译文 -> 跳过并报告
        db.insert_ui_texts([
            dict(file_path='game/common.rpy', line_number=1,
                 original_text='Play', translated_text='开始',
                 is_translated=1, tl_language='chinese',
                 tl_file='common.rpy', tl_occ=0, tl_seq=0),
            dict(file_path='game/common.rpy', line_number=2,
                 original_text='Play', translated_text='播放',
                 is_translated=1, tl_language='chinese',
                 tl_file='common.rpy', tl_occ=0, tl_seq=1),
        ])
        ui_file = tl_zh / 'common.rpy'
        ui_file.write_text(
            'translate chinese strings:\n\n'
            '    old "Play"\n'
            '    new "Play"\n',
            encoding='utf-8',
        )
        exporter._extract_miss = []
        td = exporter.build_translation_dict()
        exporter._fill_strings(tl_zh, td, None)
        assert 'new "Play"' in ui_file.read_text(encoding='utf-8')
        assert any('多个不同译文' in r for _t, r in exporter._extract_miss)
    finally:
        db.close()


def test_rewrite_tl_files_one_arg_handler_and_per_file_error_isolation(tmp_path):
    """_rewrite_tl_files 兼容单参 handler；单文件失败不中断其余文件。"""
    db, exporter, _proj, _game, tl_zh = _make_env(tmp_path)
    try:
        (tl_zh / 'a.rpy').write_text('hello', encoding='utf-8')
        (tl_zh / 'b.rpy').write_text('world', encoding='utf-8')
        seen = []

        def one_arg(lines):
            seen.append(lines[0])
            if lines[0] == 'hello':
                raise RuntimeError('boom')
            return ['WORLD'], 1

        filled = exporter._rewrite_tl_files(tl_zh, one_arg, None)
        assert filled == 1
        assert seen == ['hello', 'world']
        assert (tl_zh / 'b.rpy').read_text(encoding='utf-8') == 'WORLD'
        assert (tl_zh / 'a.rpy').read_text(encoding='utf-8') == 'hello'
    finally:
        db.close()


def test_drop_decompiled_sources_blocks_path_traversal(tmp_path):
    """drop_decompiled_sources 必须拒绝越界相对路径，不得删除导出目录以外的文件。"""
    db, exporter, _proj, _game, _tl = _make_env(tmp_path)
    try:
        export_dir = tmp_path / 'export'
        export_dir.mkdir()
        outside = tmp_path / 'secret.rpy'
        outside.write_text('keep me', encoding='utf-8')
        db.set_meta('decompiled_rpy_files', json.dumps(['../secret.rpy']))

        logs = []
        removed = exporter.drop_decompiled_sources(export_dir, logs.append)
        assert removed == 0
        assert outside.exists()
        assert outside.read_text(encoding='utf-8') == 'keep me'
        assert any('可疑的反编译路径' in m for m in logs)
    finally:
        db.close()


def test_embedded_ttag_drift_and_fstring_move_lost_and_repeat_positions(tmp_path, monkeypatch):
    """f-string 改写支持漂移重定位与丢失告警；!t 标记跳过缺失/失配源码并按最近行消歧；repeat_positions 容忍缺失与失配。"""
    db, exporter, proj_dir, game_dir, _tl = _make_env(tmp_path)
    try:
        export_dir = proj_dir / 'game'
        src = game_dir / 'screens.rpy'
        src.write_text(
            'screen hud():\n'
            '    text "HP"\n'
            '    text "HP"\n',
            encoding='utf-8',
        )
        # 1) _repeat_positions: 无 embedded_extra_columns 方法时原样返回
        sample_rows = [{'id': 1, 'rel_file': 'screens.rpy', 'line': 2, 'col_start': 9, 'raw': '"HP"'}]
        db_no_extra = Mock(spec=['get_marked_embedded'])
        ex_no_extra = GameExporter(exporter.project_manager, db_no_extra, exporter.logger)
        assert ex_no_extra._repeat_positions(sample_rows, 'screens.rpy', game_dir) == sample_rows

        # 2) _repeat_positions: 行号越界时跳过扩展
        from embedded_strings import find_candidates
        cands = find_candidates(str(export_dir))
        assert cands
        db.merge_embedded_candidates(cands)
        with db._lock:
            row_id = db._conn.execute(
                "SELECT id FROM embedded_candidates WHERE rel_file='screens.rpy' AND line=2"
            ).fetchone()[0]
        db.set_embedded_status([row_id], 'marked')
        real_row = [r for r in db.get_marked_embedded() if r['id'] == row_id][0]
        bad_row = dict(real_row, line=99)
        monkeypatch.setattr(db, 'embedded_extra_columns', lambda _p: {bad_row['id']: [5]})
        expanded = exporter._repeat_positions([bad_row], 'screens.rpy', game_dir)
        assert len(expanded) == 1

        # 3) _apply_ttag_literals: 缺失文件（含插值、apply_path='table' 才会进入改写）
        with db._lock:
            db._conn.execute(
                "INSERT INTO embedded_candidates (rel_file, line, col_start, raw, text, status, apply_path)"
                " VALUES ('missing.rpy', 1, 0, '\"HP [hp]\"', 'HP [hp]', 'marked', 'table')"
            )
        logs = []
        exporter._apply_ttag_literals(export_dir, logs.append)
        assert any('定位' in m or '丢失' in m or '跳过' in m or '未能' in m or '失败' in m for m in logs)

        # 4) _transform_fstrings: moved_ids 与 lost_ids 日志与 DB 更新
        db.update_embedded_apply_paths({row_id: 'fstring'})
        import fstring_strings
        monkeypatch.setattr(
            fstring_strings, 'transform_fstring_literals',
            lambda _rows, _root: (1, [(row_id, 3, 9)], [888]),
        )
        logs.clear()
        exporter._transform_fstrings(export_dir, logs.append)
        assert any('漂移' in m for m in logs)
        assert any('失败' in m for m in logs)
        with db._lock:
            new_line = db._conn.execute(
                "SELECT line FROM embedded_candidates WHERE id=?", (row_id,)
            ).fetchone()[0]
        assert new_line == 3
    finally:
        db.close()


def test_unreadable_files_and_font_replacements_non_dict_tolerance(tmp_path):
    """不可读文件在语言切换探测、默认语言注入、字体复制与非 dict 字体映射中均安全降级。"""
    db, exporter, proj_dir, game_dir, tl_zh = _make_env(tmp_path)
    try:
        export_dir = proj_dir / 'game'
        # 用同名目录制造 OSError
        (game_dir / 'bad_switch.rpy').mkdir()
        assert game_has_language_switch(game_dir) is False

        # _add_tooltip_title_entries 遇到目录型 .rpy 跳过，空段跳过
        (tl_zh / 'bad_tip.rpy').mkdir()
        assert exporter._add_tooltip_title_entries(tl_zh, {}) == 0

        # _set_default_language 遇到目录型 .rpy 不抛错（存在可用 common.rpy 骨架）
        (tl_zh / 'bad_lang.rpy').mkdir()
        (tl_zh / 'common.rpy').write_text('translate chinese strings:\n', encoding='utf-8')
        logs = []
        exporter._set_default_language(export_dir, logs.append)
        assert '_rt_default_lang' in (tl_zh / 'common.rpy').read_text(encoding='utf-8')

        # 非 dict font_replacements 容错回退 {}，且坏字体文件复制失败不崩溃
        db.set_meta('font_replacements', '["not-a-dict"]')
        bad_font = tmp_path / 'nonexistent.ttf'
        exporter._add_chinese_font(export_dir, logs.append, [bad_font])
        assert any('复制字体失败' in m for m in logs)
    finally:
        db.close()


def test_fill_dialogue_skips_path_comments_and_unreadable_screens_anchor(tmp_path):
    """对话填充跳过路径/空注释不误配对；screens 候选读取异常或缺少 slider 锚点时返回 None。"""
    db, exporter, proj_dir, game_dir, tl_zh = _make_env(tmp_path)
    try:
        export_dir = proj_dir / 'game'
        db.insert_dialogues([
            dict(file_path='game/script.rpy', label='s', line_number=2,
                 character='e', original_text='Hello',
                 translated_text='你好', is_translated=1),
        ])
        tl_file = tl_zh / 'script.rpy'
        tl_file.write_text(
            'translate chinese s_1:\n'
            '    # game/script.rpy:1\n'
            '    # \n'
            '    # e "Hello"\n'
            '    e "Hello"\n',
            encoding='utf-8',
        )
        td = exporter.build_translation_dict()
        exporter._fill_dialogue(tl_zh, td, None)
        assert 'e "你好"' in tl_file.read_text(encoding='utf-8')

        # screens 候选不可读与无 slider
        (game_dir / 'screens.rpy').mkdir()
        assert exporter._find_injectable_screens(export_dir) is None
    finally:
        db.close()
