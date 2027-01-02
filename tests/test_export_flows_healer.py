"""导出编译校验与自愈真实流程测试：src/services/export_healer.py。

使用真实 SQLite 项目库、真实 GameExporter 与本地临时导出目录，模拟 SDK 子进程输出与 AI 响应。
"""
import json
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from db import ProjectDatabase
from logger import TranslationLogger
from services.export_healer import ExportHealer
from services.game_export import GameExporter


def _make_healer_env(tmp_path: Path, translator=None):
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
    healer = ExportHealer(db, translator, str(proj_dir), str(tmp_path / 'sdk'), logger, exporter)
    export_dir = tmp_path / 'export'
    (export_dir / 'game' / 'tl' / 'chinese').mkdir(parents=True)
    return db, exporter, healer, export_dir


# ---------- validate_and_heal 与 _validate ----------

_LEXER_CRASH = '''Full traceback:
  File "renpy/parser.py", line 1378, in translate_statement
    l.advance()
  File "renpy/lexer.py", line 712, in advance
    if self.line >= len(self.block):
TypeError: '>=' not supported between instances of 'Lexer' and 'bool'

While parsing "game/tl/chinese/private.rpy".
'''


@pytest.mark.parametrize('outcome', ['ok', 'cancel', 'persistent', 'script', 'other'])
async def test_sdk_lexer_crash_during_export(tmp_path, monkeypatch, outcome):
    from sdk_manager import SDKManager

    db, _, healer, export_dir = _make_healer_env(tmp_path, translator=Mock())
    sdk = Path(healer.sdk_path)
    sdk.mkdir()
    SDKManager(str(sdk)).get_renpy_exe().touch()
    event = threading.Event()
    event.wait = Mock(return_value=outcome == 'cancel')
    healer.logger = Mock()
    healer._heal_round = Mock(side_effect=AssertionError('不能用模型修复引擎内部异常'))
    calls = []

    def run_once(self, cmd, language, cancel_event):
        calls.append(cmd)
        assert cancel_event is event
        if outcome == 'ok' and len(calls) == 2:
            return dict(success=True, output='', returncode=0)
        output = _LEXER_CRASH.replace('/', '\\')
        if outcome == 'script':
            output += '  File "game/tl/chinese/a.rpy", line 4: bad translation\n'
        elif outcome == 'other':
            output = output.replace('Lexer', 'str')
        return dict(success=False, message='failed', output=output, returncode=1)

    monkeypatch.setattr(SDKManager, '_run_once', run_once)
    try:
        if outcome == 'ok':
            assert await healer.validate_and_heal(export_dir, lambda _: None, cancel_event=event) == 'ok'
            assert len(calls) == 2 and calls[0] == calls[1]
        elif outcome == 'script':
            healer._sdk_cancel_event = event
            assert healer._validate(export_dir) == [
                dict(file='game/tl/chinese/a.rpy', line=4, msg='bad translation')]
            assert len(calls) == 1
        else:
            message = {'cancel': '编译校验已取消', 'persistent': '解析器', 'other': '无法定位出错位置'}
            with pytest.raises(RuntimeError, match=message[outcome]):
                await healer.validate_and_heal(export_dir, lambda _: None, cancel_event=event)
            assert len(calls) == (3 if outcome == 'persistent' else 1)
        healer._heal_round.assert_not_called()
        assert 'private.rpy' not in str(healer.logger.mock_calls)
    finally:
        db.close()


async def test_validate_and_heal_ok_dedupes_strings_table(tmp_path, monkeypatch):
    """校验通过后必须立即对导出目录执行 strings 去重（覆盖校验新生成的重复 old）。"""
    db, _ex, healer, export_dir = _make_healer_env(tmp_path)
    try:
        tl = export_dir / 'game' / 'tl' / 'chinese'
        (tl / 'a.rpy').write_text(
            'translate chinese strings:\n\n'
            '    old "Dup"\n'
            '    new ""\n',
            encoding='utf-8',
        )
        (tl / 'zz_embedded.rpy').write_text(
            'translate chinese strings:\n\n'
            '    old "Dup"\n'
            '    new "重复"\n',
            encoding='utf-8',
        )
        fake_sdk = Mock()
        fake_sdk.generate_translations.return_value = {'success': True, 'output': ''}
        monkeypatch.setattr('sdk_manager.SDKManager', lambda: fake_sdk)

        logs = []
        status = await healer.validate_and_heal(export_dir, logs.append)
        assert status == 'ok'
        assert 'new "重复"' in (tl / 'a.rpy').read_text(encoding='utf-8')
        assert 'translate chinese strings:' not in (tl / 'zz_embedded.rpy').read_text(encoding='utf-8')
    finally:
        db.close()


async def test_validate_and_heal_cancel_wrapper_and_unlocatable_error(tmp_path, monkeypatch):
    """不传 cancel_event 时包装 cancel_check；取消异常同步置位内部事件；无法定位错误抛 RuntimeError。"""
    db, _ex, healer, export_dir = _make_healer_env(tmp_path)
    try:
        fake_sdk = Mock()
        fake_sdk.generate_translations.return_value = {'success': False, 'cancelled': True}
        monkeypatch.setattr('sdk_manager.SDKManager', lambda: fake_sdk)

        # 有 cancel_check：抛自定义取消异常且 _cancel_event 被置位
        class Cancelled(Exception):
            pass

        calls = 0

        def check():
            nonlocal calls
            calls += 1
            if calls >= 2:
                raise Cancelled()

        with pytest.raises(Cancelled):
            await healer.validate_and_heal(export_dir, lambda _: None, cancel_check=check)
        assert healer._cancel_event.is_set()

        # 无 cancel_check：响亮失败
        healer._cancel_check = None
        with pytest.raises(RuntimeError, match='编译校验已取消'):
            healer._validate(export_dir)

        # 无法定位的报错 -> 记录日志并抛 RuntimeError
        fake_sdk.generate_translations.return_value = {
            'success': False, 'output': 'Fatal unknown engine error without file path'
        }
        with pytest.raises(RuntimeError, match='无法定位出错位置'):
            healer._validate(export_dir)

        # 同文件同行号错误去重
        fake_sdk.generate_translations.return_value = {
            'success': False,
            'output': (
                '  File "game/tl/chinese/a.rpy", line 4: bad 1\n'
                '  File "game/tl/chinese/a.rpy", line 4: bad 2\n'
            ),
        }
        errs = healer._validate(export_dir)
        assert len(errs) == 1
        assert errs[0]['file'] == 'game/tl/chinese/a.rpy'
        assert errs[0]['line'] == 4
    finally:
        db.close()


async def test_validate_and_heal_exhausts_max_rounds(tmp_path, monkeypatch):
    """连续 MAX_ROUNDS 轮修复仍报错则返回 'fail'。"""
    db, _ex, healer, export_dir = _make_healer_env(tmp_path)
    try:
        err = [{'file': 'game/tl/chinese/a.rpy', 'line': 4, 'msg': 'still broken'}]
        monkeypatch.setattr(healer, '_validate', lambda _d: err)
        called = 0

        async def fake_round(_errs, _dir, _log):
            nonlocal called
            called += 1
            return 'fixed'

        monkeypatch.setattr(healer, '_heal_round', fake_round)
        logs = []
        assert await healer.validate_and_heal(export_dir, logs.append) == 'fail'
        assert called == healer.MAX_ROUNDS
        assert any('最大轮数' in m for m in logs)
    finally:
        db.close()


# ---------- _heal_round 分流与保护 ----------

async def test_heal_round_other_error_and_decompiled_fallback(tmp_path):
    """game/ 外报错直接 fail；反编译文件报错记入 dropped_decompiled_files 并返回 reexport。"""
    db, _ex, healer, export_dir = _make_healer_env(tmp_path)
    try:
        logs = []
        assert await healer._heal_round(
            [{'file': 'renpy/bootstrap.rpy', 'line': 10, 'msg': 'boom'}],
            export_dir, logs.append,
        ) == 'fail'
        assert any('无法修复' in m for m in logs)

        db.set_meta('kept_decompiled_files', json.dumps(['game/screens.rpy']))
        db.set_meta('decompiled_rpy_files', json.dumps(['game/screens.rpy', 'game/script.rpy']))
        logs.clear()
        res = await healer._heal_round(
            [{'file': 'game/screens.rpy', 'line': 5, 'msg': 'SyntaxError'}],
            export_dir, logs.append,
        )
        assert res == 'reexport'
        assert json.loads(db.get_meta('dropped_decompiled_files')) == ['game/screens.rpy']
        assert any('放弃该文件' in m for m in logs)
    finally:
        db.close()


async def test_heal_round_skips_non_target_layer_and_requires_translator(tmp_path):
    """非目标层 Chinese 报错被跳过不改写；无模型时译文报错返回 fail。"""
    db, _ex, healer, export_dir = _make_healer_env(tmp_path, translator=None)
    try:
        tl_file = export_dir / 'game' / 'tl' / 'chinese' / 'mix.rpy'
        tl_file.write_text(
            'translate Chinese blk_other:\n\n'
            '    # e "Other"\n'
            '    e "OTHER_BAD [x"\n\n'
            'translate chinese blk_cur:\n\n'
            '    # e "Hello"\n'
            '    e "你好 [x"\n',
            encoding='utf-8',
        )
        db.insert_dialogues([
            dict(file_path='game/mix.rpy', label='s', line_number=1,
                 character='e', original_text='Hello', translated_text='你好 [x',
                 is_translated=1, tl_language='chinese'),
        ])
        logs = []
        # 仅非目标层报错 -> 全部跳过，返回 fail（无修复动作）
        assert await healer._heal_round(
            [{'file': 'game/tl/chinese/mix.rpy', 'line': 4, 'msg': 'bad'}],
            export_dir, logs.append,
        ) == 'fail'
        assert any('非目标层' in m for m in logs)

        # 目标层报错但未配置模型 -> 提示配置模型并返回 fail
        logs.clear()
        assert await healer._heal_round(
            [{'file': 'game/tl/chinese/mix.rpy', 'line': 9, 'msg': 'bad'}],
            export_dir, logs.append,
        ) == 'fail'
        assert any('尚未配置模型' in m for m in logs)
    finally:
        db.close()


async def test_heal_round_embedded_hit_and_miss(tmp_path, monkeypatch):
    """game/ 报错命中已标记内嵌候选 -> 标 skipped + 重生成 zz 表 + reexport；未命中 -> fail。"""
    db, _ex, healer, export_dir = _make_healer_env(tmp_path)
    try:
        # 用真实扫描器生成 embedded_strings 候选并标为 marked
        from embedded_strings import find_candidates
        src_dir = tmp_path / 'scan_game'
        (src_dir / 'game').mkdir(parents=True)
        (src_dir / 'game' / 's.rpy').write_text(
            'screen s():\n' * 9 + '    text "Settings"\n', encoding='utf-8')
        cands = find_candidates(str(src_dir))
        assert len(cands) == 1
        db.merge_embedded_candidates(cands)
        with db._lock:
            emb_id = db._conn.execute(
                "SELECT id FROM embedded_candidates WHERE rel_file='s.rpy' AND line=10"
            ).fetchone()[0]
        db.set_embedded_status([emb_id], 'marked')
        regen_mock = Mock()
        monkeypatch.setattr('services.embedded_table.regen_embedded_table', regen_mock)

        # tl 报错命中同一内嵌文本
        tl_file = export_dir / 'game' / 'tl' / 'chinese' / 's.rpy'
        tl_file.write_text(
            'translate chinese strings:\n\n'
            '    old "Settings"\n'
            '    new "设置 [bad"\n',
            encoding='utf-8',
        )
        logs = []
        res = await healer._heal_round(
            [
                {'file': 'game/tl/chinese/s.rpy', 'line': 4, 'msg': 'bad'},
                {'file': 'game/s.rpy', 'line': 11, 'msg': 'SyntaxError'},
            ],
            export_dir, logs.append,
        )
        assert res == 'reexport'
        assert regen_mock.call_count == 1
        assert db.get_marked_embedded() == []  # 已标 skipped

        # 未命中的 game/ 报错 -> fail
        logs.clear()
        assert await healer._heal_embedded(
            [{'file': 'game/nowhere.rpy', 'line': 99, 'msg': 'boom'}],
            [], logs.append,
        ) is False
        assert any('无法自动修复' in m for m in logs)
    finally:
        db.close()


# ---------- _heal_translations / _ai_fix / _write_entry_text / _locate_entry ----------

async def test_heal_translations_rejected_fix_preserves_database_and_handles_noop(tmp_path):
    """修复破坏标记时只在导出文件恢复原文，库中保留修订前的内容。"""
    translator = Mock()
    db, _ex, healer, export_dir = _make_healer_env(tmp_path, translator=translator)
    try:
        db.insert_dialogues([
            dict(file_path='game/d.rpy', label='s', line_number=1,
                 character='e', original_text='Hello [name]',
                 translated_text='坏译文 [wrong]', is_translated=1,
                 tl_language='chinese'),
            dict(file_path='game/d.rpy', label='s', line_number=2,
                 character='e', original_text='Bye!',
                 translated_text='再见！', is_translated=1,
                 tl_language='chinese'),
        ])
        tl_file = export_dir / 'game' / 'tl' / 'chinese' / 'd.rpy'
        tl_file.write_text(
            'translate chinese blk_1:\n\n'
            '    # e "Hello [name]"\n'
            '    e "坏译文 [wrong]"\n\n'
            'translate chinese blk_2:\n\n'
            '    # e "Bye!"\n'
            '    e "再见！"\n',
            encoding='utf-8',
        )
        translator.analyze_text.side_effect = [
            json.dumps({'action': 'fix', 'text': '依然坏 [oops]'}),
            'not json at all',
        ]
        logs = []
        fixed = await healer._heal_translations(
            [
                {'file': 'game/tl/chinese/d.rpy', 'line': 4, 'msg': 'bad'},
                {'file': 'game/tl/chinese/d.rpy', 'line': 9, 'msg': 'bad'},
            ],
            export_dir, logs.append,
        )
        assert fixed is True
        row1 = db.find_dialogue_by_original('Hello [name]')
        assert row1['translated_text'] == '坏译文 [wrong]'
        row2 = db.find_dialogue_by_original('Bye!')
        assert row2['translated_text'] == '再见！'  # AI 未能修复时保留
        out = tl_file.read_text(encoding='utf-8')
        assert '    e "Hello [name]"' in out.splitlines()
        assert any('仍未通过标记校验' in m for m in logs)
        assert any('AI 无法修复该句' in m for m in logs)
    finally:
        db.close()


async def test_heal_translations_skips_missing_and_non_target_and_handles_ai_exception(tmp_path):
    translator = Mock()
    translator.analyze_text.side_effect = RuntimeError('upstream down')
    db, _ex, healer, export_dir = _make_healer_env(tmp_path, translator=translator)
    try:
        db.insert_dialogues([
            dict(file_path='game/d.rpy', label='s', line_number=1,
                 character='e', original_text='Known', translated_text='已知',
                 is_translated=1, tl_language='chinese'),
        ])
        tl_file = export_dir / 'game' / 'tl' / 'chinese' / 'd.rpy'
        tl_file.write_text(
            'translate Chinese other_blk:\n\n'
            '    # e "Other"\n'
            '    e "OTHER"\n\n'
            'translate chinese unknown_blk:\n\n'
            '    # e "Missing"\n'
            '    e "Missing"\n\n'
            'translate chinese known_blk:\n\n'
            '    # e "Known"\n'
            '    e "已知"\n',
            encoding='utf-8',
        )
        logs = []
        assert await healer._heal_translations(
            [
                {'file': 'game/tl/chinese/d.rpy', 'line': 4, 'msg': 'bad'},
                {'file': 'game/tl/chinese/d.rpy', 'line': 9, 'msg': 'bad'},
                {'file': 'game/tl/chinese/d.rpy', 'line': 14, 'msg': 'bad'},
                {'file': 'game/tl/chinese/d.rpy', 'line': 99, 'msg': 'bad'},
            ],
            export_dir, logs.append,
        ) is False
        assert any('非目标层' in m for m in logs)
        assert any('未找到对应译文' in m for m in logs)

        # _ai_fix 遇到无法读取的文件仍能正常调用模型并处理异常
        assert healer._ai_fix(
            {'file': 'missing.rpy', 'line': 1, 'msg': 'err'},
            'orig', 'cur', tmp_path / 'does_not_exist.rpy',
        ) == ('', '')
    finally:
        db.close()


def test_write_entry_text_and_locate_entry_edge_cases(tmp_path):
    # 不存在文件 / 越界行 / 非目标层 / 不可解析行
    missing = tmp_path / 'no.rpy'
    assert ExportHealer._write_entry_text(missing, 1, 'dialogue', 'x') is False

    tl = tmp_path / 'edge.rpy'
    tl.write_text(
        'translate Chinese keep_blk:\n\n'
        '    # e "A"\n'
        '    e "KEEP"\n\n'
        'translate chinese cur_blk:\n\n'
        '    pass\n',
        encoding='utf-8',
    )
    assert ExportHealer._write_entry_text(tl, 99, 'dialogue', 'x') is False
    assert ExportHealer._write_entry_text(tl, 4, 'dialogue', 'NO_TOUCH', 'chinese') is False
    assert ExportHealer._write_entry_text(tl, 8, 'dialogue', 'x', 'chinese') is False
    assert 'e "KEEP"' in tl.read_text(encoding='utf-8')

    # _locate_entry 异常与边界
    h = ExportHealer.__new__(ExportHealer)
    assert h._locate_entry(missing, 1) is None

    orphan = tmp_path / 'orphan.rpy'
    orphan.write_text('    new "lonely"\n', encoding='utf-8')
    assert h._locate_entry(orphan, 1) is None

    multi = tmp_path / 'multi.rpy'
    multi.write_text(
        'translate chinese blk:\n\n'
        '    # e "A"\n'
        '    # e "B"\n'
        '    e "U1"\n'
        '    e "U2"\n',
        encoding='utf-8',
    )
    identity = {'originals': {'A', 'B'}, 'translations': {}, 'origins': {}}
    assert h._locate_entry(multi, 5, identity) is None  # 多台词且无语句级命中 -> 不猜位置

    mismatch = tmp_path / 'mismatch.rpy'
    mismatch.write_text(
        'translate chinese blk:\n\n'
        '    # e "A"\n'
        '    # e "B"\n'
        '    e "U1"\n',
        encoding='utf-8',
    )
    assert h._locate_entry(mismatch, 5, identity) is None  # 数量不配对 -> 不猜位置

    # 空行位置退化向上查找 comment / old / None
    fb = tmp_path / 'fb.rpy'
    fb.write_text(
        'translate chinese strings:\n\n'
        '    old "Tip"\n'
        '    # game/s.rpy:1\n'
        '\n',
        encoding='utf-8',
    )
    assert h._locate_entry(fb, 5) == ('ui', 'Tip')

    empty = tmp_path / 'empty.rpy'
    empty.write_text('\n\n', encoding='utf-8')
    assert h._locate_entry(empty, 2) is None
