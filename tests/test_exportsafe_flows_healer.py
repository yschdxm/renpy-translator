"""导出自愈剩余边界与数据安全回归测试：src/services/export_healer.py。

补充 test_export_flows_healer.py 未覆盖的真实故障与保护路径：
- 外部 cancel_event 透传且不被清除，reexport / fail 终态正确传递
- 无模型配置时 tl 报错不改写文件与数据库
- 损坏/缺失 tl 文件及定向写回失败时数据库译文保持原样
- 层摘要查询异常时的降级索引构建
- game/ 内嵌报错按行号容差命中并去重标 skipped、重建 zz 表
- 多语句块错误回退、非目标层、无块头及无 game/ 前缀路径边界
"""
import json
import threading
from pathlib import Path
from unittest.mock import Mock

import pytest

from db import ProjectDatabase
from logger import TranslationLogger
from services.export_healer import ExportHealer
from services.game_export import GameExporter


def _make_env(tmp_path: Path, translator=None):
    proj_dir = tmp_path / 'proj'
    game_dir = proj_dir / 'game'
    game_dir.mkdir(parents=True)
    db = ProjectDatabase(proj_dir / 'project.db')
    db.connect()
    db.set_meta('tl_target_language', 'chinese')
    logger = TranslationLogger(root=tmp_path)
    pm = Mock()
    pm.project_dir.return_value = proj_dir
    exporter = GameExporter(pm, db, logger)
    healer = ExportHealer(
        db, translator, str(proj_dir), str(tmp_path / 'sdk'), logger, exporter,
    )
    export_dir = tmp_path / 'export'
    (export_dir / 'game' / 'tl' / 'chinese').mkdir(parents=True)
    return db, exporter, healer, export_dir


async def test_validate_and_heal_preserves_external_cancel_event_and_returns_reexport(
    tmp_path, monkeypatch
):
    """传入外部 cancel_event 时必须原样透传且不清除其状态；反编译文件报错应返回 reexport 并记录放弃清单。"""
    db, _ex, healer, export_dir = _make_env(tmp_path)
    try:
        db.set_meta('decompiled_rpy_files', json.dumps(['game/screens.rpy']))
        ext_event = threading.Event()
        ext_event.set()
        seen_events = []

        def fake_gen(_export_dir, _lang, cancel_event=None):
            seen_events.append(cancel_event)
            return {
                'success': False,
                'output': 'File "game/screens.rpy", line 10: invalid syntax',
            }

        fake_sdk = Mock()
        fake_sdk.generate_translations.side_effect = fake_gen
        monkeypatch.setattr('sdk_manager.SDKManager', lambda: fake_sdk)

        logs = []
        status = await healer.validate_and_heal(
            export_dir, logs.append, cancel_event=ext_event,
        )

        assert status == 'reexport'
        assert seen_events == [ext_event]
        assert ext_event.is_set()
        assert json.loads(db.get_meta('dropped_decompiled_files')) == ['game/screens.rpy']
        assert any('放弃该文件' in m for m in logs)
    finally:
        db.close()


async def test_validate_and_heal_tl_error_without_translator_fails_safely(
    tmp_path, monkeypatch
):
    """译文报错且未配置模型时，validate_and_heal 返回 fail，不修改导出文件与数据库。"""
    db, _ex, healer, export_dir = _make_env(tmp_path, translator=None)
    try:
        db.insert_dialogues([
            dict(
                file_path='game/script.rpy', label='start', line_number=3,
                character='e', original_text='Hello [name',
                translated_text='你好 [name', is_translated=1,
            ),
        ])
        tl_file = export_dir / 'game' / 'tl' / 'chinese' / 'script.rpy'
        original_content = (
            'translate chinese start_1:\n\n'
            '    # e "Hello [name"\n'
            '    e "你好 [name"\n'
        )
        tl_file.write_text(original_content, encoding='utf-8')

        fake_sdk = Mock()
        fake_sdk.generate_translations.return_value = {
            'success': False,
            'output': 'File "game/tl/chinese/script.rpy", line 4: malformed interpolation',
        }
        monkeypatch.setattr('sdk_manager.SDKManager', lambda: fake_sdk)

        logs = []
        status = await healer.validate_and_heal(export_dir, logs.append)

        assert status == 'fail'
        assert any('尚未配置模型' in m for m in logs)
        assert tl_file.read_text(encoding='utf-8') == original_content
        assert db.get_all_dialogues()[0]['translated_text'] == '你好 [name'
    finally:
        db.close()


async def test_heal_missing_tl_file_and_writeback_failure_protect_db(
    tmp_path, monkeypatch
):
    """tl 文件缺失时安全跳过；定向写回失败时不得更新数据库译文，防止库与导出包不一致。"""
    translator = Mock()
    translator.analyze_text.return_value = json.dumps(
        {'action': 'fix', 'text': '已修复 [name]'}
    )
    db, _ex, healer, export_dir = _make_env(tmp_path, translator=translator)
    try:
        # 1) tl 文件不存在：_heal_round 与 _heal_translations 均容忍 OSError
        logs = []
        status = await healer._heal_round(
            [{'file': 'game/tl/chinese/missing.rpy', 'line': 5, 'msg': 'err'}],
            export_dir, logs.append,
        )
        assert status == 'fail'

        db.insert_ui_texts([
            dict(
                file_path='game/common.rpy', line_number=2,
                original_text='Save [slot]', translated_text='保存 [slot',
                is_translated=1,
            ),
        ])
        missing_tl = 'game/tl/chinese/gone.rpy'
        fixed = await healer._heal_translations(
            [{'file': missing_tl, 'line': 3, 'msg': 'err'}],
            export_dir, logs.append,
        )
        assert fixed is False
        assert db.get_all_ui_texts()[0]['translated_text'] == '保存 [slot'

        # 2) 文件存在但目标行不可按 new 语句定向写回（如为注释/不合法结构），
        #    定位成功后 AI 返回 fix，但 _write_entry_text 失败 -> DB 必须保持旧值
        tl_file = export_dir / 'game' / 'tl' / 'chinese' / 'ui.rpy'
        tl_file.write_text(
            'translate chinese strings:\n\n'
            '    old "Save [slot]"\n'
            '    new "保存 [slot"\n',
            encoding='utf-8',
        )
        monkeypatch.setattr(ExportHealer, '_write_entry_text', staticmethod(lambda *a, **kw: False))
        # 传入已有 identity 覆盖跳过重建分支
        identity = healer._build_identity_index()
        logs.clear()
        fixed = await healer._heal_translations(
            [{'file': 'game/tl/chinese/ui.rpy', 'line': 4, 'msg': 'bad interp'}],
            export_dir, logs.append, identity=identity,
        )
        assert fixed is False
        assert any('无法定向写回' in m for m in logs)
        assert db.get_all_ui_texts()[0]['translated_text'] == '保存 [slot'
    finally:
        db.close()


def test_build_identity_index_tolerates_layer_summary_exception(tmp_path):
    """get_tl_layer_summary 异常时，_build_identity_index 仍可从库内条目构建有效索引。"""
    db, _ex, healer, _export_dir = _make_env(tmp_path)
    try:
        db.insert_dialogues([
            dict(
                file_path='game/script.rpy', label='start', line_number=1,
                character='e', original_text='Dawn breaks',
                translated_text='黎明到来', is_translated=1,
            ),
        ])
        db.get_tl_layer_summary = Mock(side_effect=RuntimeError('summary unavailable'))
        from services.game_export import resolve_statement_identity
        identity = healer._build_identity_index()
        assert identity is not None
        assert resolve_statement_identity('Dawn breaks', None, False, identity) == ('ok', 'Dawn breaks')
    finally:
        db.close()


async def test_heal_embedded_matches_game_error_dedupes_and_updates_db(tmp_path):
    """game/ 源码报错按容差命中内嵌候选时去重标 skipped，并支持无 game/ 前缀路径；重生成 zz 表移除该条目。"""
    db, _ex, healer, _export_dir = _make_env(tmp_path)
    try:
        from embedded_strings import find_candidates
        scan_root = tmp_path / 'scan_game'
        (scan_root / 'game').mkdir(parents=True)
        (scan_root / 'game' / 'screens.rpy').write_text(
            'screen hud():\n' * 19 + '    text "HP: [hp]"\n',
            encoding='utf-8',
        )
        cands = find_candidates(str(scan_root))
        assert len(cands) == 1
        db.merge_embedded_candidates(cands)
        with db._lock:
            row_id = db._conn.execute(
                "SELECT id FROM embedded_candidates WHERE rel_file='screens.rpy' AND line=20"
            ).fetchone()[0]
        db.set_embedded_status([row_id], 'marked')
        rows = db.get_marked_embedded()
        # 模拟同一候选同时作为 direct_rows 与 game 报错命中
        logs = []
        ok = await healer._heal_embedded(
            [
                {'file': 'game/screens.rpy', 'line': 21, 'msg': 'bad wrap'},
                {'file': 'screens.rpy', 'line': 20, 'msg': 'same hit no prefix'},
            ],
            [rows[0]],
            logs.append,
        )
        assert ok is True
        assert db.get_marked_embedded() == []
        with db._lock:
            status = db._conn.execute(
                "SELECT status FROM embedded_candidates WHERE id=?", (row_id,)
            ).fetchone()[0]
        assert status == 'skipped'
        # 去重后只应记录一次放弃日志
        skip_logs = [m for m in logs if '标 skipped' in m]
        assert len(skip_logs) == 1
    finally:
        db.close()


def test_locate_entry_multistatement_block_and_unheaded_block_language(tmp_path):
    """无 translate 块头返回空语言；多语句块无 identity 时回退至 s_start 并按位置配对原文。"""
    db, _ex, healer, export_dir = _make_env(tmp_path)
    try:
        assert ExportHealer._block_language_at(['# stray comment', '    e "hi"'], 1) == ''

        tl_file = export_dir / 'game' / 'tl' / 'chinese' / 'multi.rpy'
        tl_file.write_text(
            'translate chinese blk_1:\n'
            '    # e "Line one"\n'
            '    # e "Line two"\n'
            '    e "第一句"\n'
            '    e "第二句"\n',
            encoding='utf-8',
        )
        # 报错在第 5 行（第二句），无 identity 时回退到 s_start=第4行 并通过位置配对定位 Line two
        located = healer._locate_entry(tl_file, 5, identity=None)
        assert located == ('dialogue', 'Line two')

        # 首行即为非注释语句（无 translate 头）也不越界
        tl_file2 = export_dir / 'game' / 'tl' / 'chinese' / 'plain.rpy'
        tl_file2.write_text('    e "Orphan line"\n', encoding='utf-8')
        assert healer._locate_entry(tl_file2, 1, identity=None) is None
    finally:
        db.close()
