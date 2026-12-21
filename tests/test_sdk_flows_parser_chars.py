"""真实 Ren'Py 翻译文件与角色定义边缘场景测试。

覆盖 src/tl_parser.py 与 src/character_defs.py 的遗漏路径与真实业务语义。
"""
from __future__ import annotations

import threading
from pathlib import Path

import pytest

from character_defs import (
    AssignmentTable,
    extract_definitions,
    iter_statements,
    mask_content,
    resolve_definitions,
    scan_directory_with_report,
)
from tl_parser import (
    _parse_dialogue_blocks,
    _parse_strings_block,
    _rel_tl_file,
    _source_rel_from_tl,
    inspect_tl_layers,
    parse_translation_files,
)


# ---------------- src/tl_parser.py ----------------

def test_rel_and_source_path_fallbacks(tmp_path):
    other = tmp_path / 'elsewhere' / 'script.rpy'
    tl_dir = tmp_path / 'game' / 'tl' / 'chinese'
    assert _rel_tl_file(other, tl_dir) == 'script.rpy'

    with_tl = tmp_path / 'other_game' / 'tl' / 'english' / 'sub' / 'ch1.rpy'
    assert _rel_tl_file(with_tl, tl_dir) == 'sub/ch1.rpy'
    assert _source_rel_from_tl(other).endswith('elsewhere/script.rpy')


def test_parse_dialogue_edge_cases_and_block_termination(tmp_path):
    game_dir = tmp_path / 'proj'
    tl_dir = game_dir / 'game' / 'tl' / 'chinese'
    tl_dir.mkdir(parents=True)
    tl_file = tl_dir / 'story.rpy'
    tl_file.write_text(
        '\n'.join([
            '# game/story.rpy:10',
            'translate chinese start_12345678:',
            '',
            '    #',
            '    # game/story.rpy:11',
            '    # unparseable comment line',
            '    # ""',
            '    # game/story.rpy:12',
            '    # character.e "Hello"',
            '    character.e "你好"',
            '    # "Narration"',
            '    not_a_dialogue_stmt',
            '    # game/story.rpy:15',
            '    # "After loc"',
            '    "位置之后"',
            '',
            'init python:',
            '    x = 1',
            '',
            '# game/story.rpy:30',
            'translate chinese start_12345678:',
            '    # "Dup block"',
            '    "重复块"',
            '',
            'translate chinese strings:',
            '    old "Play"',
            '    new "开始"',
            '    old "Play"',
            '    new "开始"',
        ]),
        encoding='utf-8',
    )

    errors = []

    class _Logger:
        def error(self, msg):
            errors.append(msg)

    parsed = parse_translation_files(tl_dir, str(game_dir), logger=_Logger(), target_language='chinese')
    assert not errors
    assert len(parsed['dialogues']) == 4
    assert parsed['dialogues'][0]['character'] == 'e'
    assert parsed['dialogues'][0]['translated_text'] == '你好'
    assert parsed['dialogues'][1]['translated_text'] == ''
    assert parsed['dialogues'][1]['is_translated'] is False
    assert parsed['dialogues'][2]['original_text'] == 'After loc'
    assert parsed['dialogues'][2]['line_number'] == 15
    assert parsed['dialogues'][2]['tl_block_occ'] == 0
    assert parsed['dialogues'][3]['original_text'] == 'Dup block'
    assert parsed['dialogues'][3]['tl_block_occ'] == 1
    assert parsed['layers']['chinese']['dialogue_count'] == 4

    # 重复块在 inspect_tl_layers 中单独记录，不静默丢弃
    report = inspect_tl_layers(tl_dir, game_dir)
    assert report['exists'] is True
    assert report['has_multiple_layers'] is False
    assert report['unique_dialogue_by_layer']['chinese'] == 4
    assert report['duplicate_olds']['chinese'] == [('Play', 2)]


def test_parse_translation_files_logs_read_error(tmp_path, monkeypatch):
    tl_dir = tmp_path / 'game' / 'tl' / 'chinese'
    tl_dir.mkdir(parents=True)
    bad = tl_dir / 'bad.rpy'
    bad.write_text('translate chinese a_00000001:\n    # "Hi"\n    "嗨"\n', encoding='utf-8')

    orig_open = open

    def _fail_open(path, *a, **kw):
        if Path(path) == bad:
            raise PermissionError('denied')
        return orig_open(path, *a, **kw)

    monkeypatch.setattr('builtins.open', _fail_open)
    errors = []

    class _Logger:
        def error(self, msg):
            errors.append(msg)

    res = parse_translation_files(tl_dir, str(tmp_path), logger=_Logger())
    assert res['dialogues'] == []
    assert any('bad.rpy' in e for e in errors)


def test_inspect_tl_layers_missing_and_multilayer_shared_untranslated(tmp_path):
    assert inspect_tl_layers(tmp_path / 'nope')['exists'] is False

    game_dir = tmp_path / 'game_root'
    tl_dir = game_dir / 'game' / 'tl' / 'mixed'
    tl_dir.mkdir(parents=True)
    (tl_dir / 'ch.rpy').write_text(
        '\n'.join([
            'translate chinese scene_00000001:',
            '    # e "Shared line"',
            '    e "Shared line"',
            'translate chinese scene_00000001:',
            '    # e "Second block"',
            '    e "Second block"',
            'translate Chinese scene_00000001:',
            '    # e "Shared line"',
            '    e "Shared line"',
            'translate Chinese only_upper_00000002:',
            '    # "Only upper"',
            '    "Only upper"',
        ]),
        encoding='utf-8',
    )
    report = inspect_tl_layers(tl_dir, game_dir)
    assert report['has_multiple_layers'] is True
    assert report['shared_dialogue_units'] == 1
    assert report['shared_untranslated_pairs'] == 1
    assert report['unique_dialogue_by_layer']['chinese'] == 1
    assert report['unique_dialogue_by_layer']['Chinese'] == 1
    assert len(report['duplicate_blocks']['chinese']) == 1


def test_legacy_parse_helpers(tmp_path):
    tl_file = tmp_path / 'game' / 'tl' / 'chinese' / 'a.rpy'
    game_path = tmp_path

    dlgs, uis = [], []
    _parse_dialogue_blocks(
        [
            'translate chinese intro_11112222:\n',
            '    # "Hello"\n',
            '    "你好"\n',
            'translate chinese strings:\n',
            '    old "Skip"\n',
            '    new "跳过"\n',
        ],
        tl_file, game_path, dlgs, uis,
    )
    assert len(dlgs) == 1 and dlgs[0]['translated_text'] == '你好'

    dlgs2, uis2 = [], []
    _parse_dialogue_blocks(['    # "Raw body"\n', '    "原文体"\n'], tl_file, game_path, dlgs2, uis2)
    assert len(dlgs2) == 1 and dlgs2[0]['translated_text'] == '原文体'

    strs, strs2 = [], []
    _parse_strings_block(
        [
            'translate chinese strings:\n',
            '    old "Save"\n',
            '    new "保存"\n',
            'translate chinese intro_11112222:\n',
            '    # "Skip me"\n',
            '    "跳过我"\n',
        ],
        tl_file, game_path, strs,
    )
    assert len(strs) == 1 and strs[0]['translated_text'] == '保存'

    _parse_strings_block(['    old "Load"\n', '    new "读取"\n'], tl_file, game_path, strs2)
    assert len(strs2) == 1 and strs2[0]['translated_text'] == '读取'


# ---------------- src/character_defs.py ----------------

def test_mask_and_statements_edge_cases():
    # 未闭合字符串/三引号保持原样不崩溃
    assert mask_content('x = "unclosed\ny = 1') == 'x = "unclosed\ny = 1'
    masked = mask_content('x = """multi\nline""" # note')
    assert 'multi' not in masked and 'note' not in masked
    assert masked.count('\n') == 1

    # 顶层分号拆分与行尾反斜杠续行
    stmts = iter_statements('define a = 1; define b = 2\n$ c = \\\n    3\n')
    assert [s.text.strip() for s in stmts] == ['define a = 1', 'define b = 2', '$ c = \\\n    3']


def test_extract_headers_calls_and_single_line_blocks():
    src = '\n'.join([
        'python:',
        '    p = Character("PyChar")',
        'menu "Choice":',
        '    "Opt":',
        '        pass',
        'def helper():',
        '    local_c = Character("Local")',
        'class Box:',
        '    pass',
        'transform fade_in:',
        '    alpha 1.0',
        'define wrapped_bad = Character(_("A") + "B")',
        'define expr_quote = Character("A" + "B")',
        'define one_line = Character("Inline")',
        'label s: $ tmp = "x"',
        'def quick(): global g; g = "FromGlobal"',
        'define dyn_expr = DynamicCharacter(get_name())',
        'define dyn_bad = DynamicCharacter("1 + 2")',
        'define cyc_a = Character(kind=cyc_b)',
        'define cyc_b = Character(kind=cyc_a)',
        'define dup = Character("One")',
        'define dup = Character("Two")',
        'define broken = Character("Unclosed"',
    ])
    defs, table = extract_definitions(src, 'script.rpy')
    resolve_definitions(defs, table)
    by_var = {}
    for d in defs:
        by_var.setdefault(d.variable, []).append(d)

    assert by_var['p'][0].name == 'PyChar'
    assert 'local_c' not in by_var
    assert 'broken' not in by_var
    assert by_var['wrapped_bad'][0].name_kind == 'expr'
    assert by_var['expr_quote'][0].name_kind == 'expr'
    assert table.resolve_static('g') == 'FromGlobal'
    assert by_var['dyn_expr'][0].scope_conflict is True
    assert by_var['dyn_expr'][0].player_input_state == 'unknown'
    assert by_var['dyn_bad'][0].scope_conflict is True
    assert by_var['cyc_a'][0].scope_conflict is True
    assert by_var['dup'][0].scope_conflict is True


def test_assignment_table_dynamic_overflow_and_merge():
    t1 = AssignmentTable()
    t2 = AssignmentTable()
    for i in range(9):
        t1.add('var', f'Name{i}', 'runtime', 0)
    assert t1.resolve_dynamic('var') is None

    t2.add('other', 'Alice', 'init', 0)
    t2.mark_player_input('other')
    t1.merge(t2)
    cands, has_hidden, has_input = t1.inspect_variable('other')
    assert cands == ['Alice'] and has_hidden is False and has_input is True


def test_scan_directory_with_report_missing_cancel_progress_and_oserror(tmp_path, monkeypatch):
    assert scan_directory_with_report(tmp_path / 'missing')['parse_completeness'] == 'missing'

    game = tmp_path / 'game'
    game.mkdir()
    ok_file = game / 'a.rpy'
    bad_file = game / 'b.rpy'
    ok_file.write_text('define e = Character("Eileen")\n', encoding='utf-8')
    bad_file.write_text('define x = Character("X")\n', encoding='utf-8')

    # 取消
    ev = threading.Event()
    ev.set()
    with pytest.raises(InterruptedError):
        scan_directory_with_report(game, cancel=ev)

    # 读取错误导致 partial，并把 player_input_state 从 false 降为 unknown
    orig_read = Path.read_text

    def _fail_bad(self, *a, **kw):
        if self == bad_file:
            raise OSError('unreadable')
        return orig_read(self, *a, **kw)

    monkeypatch.setattr(Path, 'read_text', _fail_bad)
    events = []
    report = scan_directory_with_report(game, progress_cb=lambda i, t, f: events.append((i, t, f)))
    assert report['parse_completeness'] == 'partial'
    assert report['failed_files'][0]['file'] == 'b.rpy'
    assert report['defs'][0].player_input_state == 'unknown'
    assert events[-1][0] == events[-1][1] == 2
