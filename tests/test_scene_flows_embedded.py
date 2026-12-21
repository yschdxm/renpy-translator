"""内嵌文本扫描、重定位、包裹与拆包测试（真实临时 .rpy 文件）。"""
from pathlib import Path

from embedded_strings import (
    Candidate,
    apply_wrapping,
    find_candidates,
    relocate_wrap_candidates,
    resolve_source_root,
    unwrap_candidates,
)


def test_resolve_source_root_nested_and_flat(tmp_path):
    flat = tmp_path / 'flat'
    flat.mkdir()
    assert resolve_source_root(flat) == flat

    nested = tmp_path / 'nested'
    (nested / 'game').mkdir(parents=True)
    assert resolve_source_root(nested) == nested / 'game'


def test_relocate_wrap_candidates_exact_drift_multi_and_lost(tmp_path):
    f = tmp_path / 'ui.rpy'
    f.write_text(
        'screen s:\n'
        '    text "Open"\n'
        '    text "Save"\n'
        '    text "Save"\n'
        '    text "Moved"\n',
        encoding='utf-8',
    )
    rows = [
        # 原位置命中
        {'id': 1, 'rel_file': 'ui.rpy', 'line': 2, 'col_start': 9,
         'raw': '"Open"', 'text': 'Open', 'kind': 'screen', 'hint': 'h'},
        # 漂移且唯一命中
        {'id': 2, 'rel_file': 'ui.rpy', 'line': 1, 'col_start': 0,
         'raw': '"Moved"', 'text': 'Moved', 'kind': 'screen'},
        # 漂移且多处命中，取距记录行最近者（line 4 而非 line 3）
        {'id': 3, 'rel_file': 'ui.rpy', 'line': 5, 'col_start': 0,
         'raw': '"Save"', 'text': 'Save', 'kind': 'screen'},
        # 文件不存在
        {'id': 4, 'rel_file': 'missing.rpy', 'line': 1, 'col_start': 0,
         'raw': '"X"', 'text': 'X', 'kind': 'screen'},
        # 文件存在但内容已丢失
        {'id': 5, 'rel_file': 'ui.rpy', 'line': 2, 'col_start': 0,
         'raw': '"Gone"', 'text': 'Gone', 'kind': 'screen'},
    ]
    cands, moved, lost = relocate_wrap_candidates(rows, str(tmp_path))
    assert [c.text for c in cands] == ['Open', 'Moved', 'Save']
    assert (2, 5, 9) in moved
    assert (3, 4, 9) in moved
    assert set(lost) == {4, 5}


def test_find_candidates_screen_python_multiline_and_noise_filters(tmp_path):
    game = tmp_path / 'game'
    game.mkdir()
    (tmp_path / 'cache').mkdir()
    (tmp_path / 'cache' / 'ignored.rpy').write_text('text "Ignored Cache"\n', encoding='utf-8')
    # game/ 外层的根目录 .rpy 走 relative_to(game_path) 回退
    (tmp_path / 'root_helper.rpy').write_text(
        'screen root_ui(title="Root Title"):\n'
        '    text "Hello Root" # inline comment\n',
        encoding='utf-8',
    )
    (game / 'ui.rpy').write_text(
        'define hero = Character("Hero")\n'
        'define msg_tbl = [\n'
        '    "First Entry",\n'
        '    "Second Entry",\n'
        ']\n'
        'screen stats(title="Player Info", badge="images/icon.png"):\n'
        '    textbutton ("None!" if not flag else "Research Now") action Notify("Saved ok!")\n'
        '    textbutton _("Already") action Notify(_("Done"))\n'
        '    text "#ff00aa"\n'
        '    text "12345"\n'
        '    text "@handle"\n'
        '    text "[var_only]"\n'
        '    text "%%"\n'
        '    text " "\n'
        '    text "a"\n'
        '    text "bg/room.png"\n'
        '    text "Keep #hash color"\n'
        'init python:\n'
        '    snake_key = "some_internal_key"\n'
        '    note = renpy.notify("Item acquired!")\n'
        '    bad_f = f"Value {x}"\n'
        '    bad_r = r"raw\\path"\n'
        '    already = _("Wrapped")\n'
        '    single_triple = """Single triple line here."""\n'
        '    multi = """\n'
        '    inside multiline\n'
        '    """\n'
        '    joined = "Part one" \\\n'
        '        "Part two"\n'
        '    adjacent = "Foo" "Bar"\n'
        '    paren_join = (\n'
        '        "Line A"\n'
        '        "Line B"\n'
        '    )\n'
        '    plain = "This is a real sentence."\n'
        '    short_py = "Two words"\n'
        '    broken_quote = "unterminated # keep\n',
        encoding='utf-8',
    )
    cands = find_candidates(str(tmp_path))
    texts = {c.text for c in cands}

    assert 'Root Title' in texts
    assert 'Hello Root' in texts
    assert 'Player Info' in texts
    assert 'Research Now' in texts
    assert 'Saved ok!' in texts
    assert 'Keep #hash color' in texts
    assert 'First Entry' in texts
    assert 'Second Entry' in texts
    assert 'Item acquired!' in texts
    assert 'Single triple line here.' in texts
    assert 'This is a real sentence.' in texts

    # 噪音/已包裹/排除目录/前缀串/拼接串不应出现
    for excluded in ('Ignored Cache', 'Already', 'Done', '#ff00aa', '12345',
                     '@handle', 'some_internal_key', 'Wrapped', 'Part one',
                     'Part two', 'Foo', 'Bar', 'Line A', 'Line B', 'Hero',
                     'inside multiline', 'images/icon.png', 'bg/room.png'):
        assert excluded not in texts

    # 显示调用点置信度为 high，普通双词 python 为 low
    notify_c = next(c for c in cands if c.text == 'Item acquired!')
    assert notify_c.confidence == 'high'
    assert '通知' in notify_c.hint
    short_c = next(c for c in cands if c.text == 'Two words')
    assert short_c.confidence == 'low'


def test_apply_wrapping_and_unwrap_candidates_edge_cases(tmp_path):
    f = tmp_path / 'sample.rpy'
    f.write_text('text "Alpha" and "Beta"\n', encoding='utf-8')
    c_alpha = Candidate(file=str(f), rel_file='sample.rpy', line=1,
                        col_start=5, col_end=12, raw='"Alpha"',
                        text='Alpha', kind='screen', hint='', confidence='high')
    c_beta = Candidate(file=str(f), rel_file='sample.rpy', line=1,
                       col_start=17, col_end=23, raw='"Beta"',
                       text='Beta', kind='screen', hint='', confidence='high')
    c_bad_line = Candidate(file=str(f), rel_file='sample.rpy', line=99,
                           col_start=0, col_end=3, raw='"Z"',
                           text='Z', kind='screen', hint='', confidence='high')
    c_mismatch = Candidate(file=str(f), rel_file='sample.rpy', line=1,
                           col_start=5, col_end=12, raw='"Wrong"',
                           text='Wrong', kind='screen', hint='', confidence='high')
    c_missing_file = Candidate(file=str(tmp_path / 'nope.rpy'), rel_file='nope.rpy',
                               line=1, col_start=0, col_end=3, raw='"X"',
                               text='X', kind='screen', hint='', confidence='high')

    wrapped, skipped, ok_pos = apply_wrapping(
        [c_alpha, c_beta, c_bad_line, c_mismatch, c_missing_file])
    assert wrapped == 2
    assert skipped == 3
    assert ok_pos == {(str(f), 1, 5), (str(f), 1, 17)}
    assert f.read_text(encoding='utf-8') == 'text __("Alpha") and __("Beta")\n'

    # 拆包兼容旧 _() 与新 __()，并跳过缺失文件/越界/不匹配
    legacy = tmp_path / 'legacy.rpy'
    legacy.write_text('text _("Old") and __("New")\n', encoding='utf-8')
    u_old = Candidate(file=str(legacy), rel_file='legacy.rpy', line=1,
                      col_start=5, col_end=10, raw='"Old"',
                      text='Old', kind='screen', hint='', confidence='high')
    u_new = Candidate(file=str(legacy), rel_file='legacy.rpy', line=1,
                      col_start=18, col_end=23, raw='"New"',
                      text='New', kind='screen', hint='', confidence='high')
    u_bad_prefix = Candidate(file=str(legacy), rel_file='legacy.rpy', line=1,
                             col_start=0, col_end=5, raw='"Old"',
                             text='Old', kind='screen', hint='', confidence='high')
    u_bad_raw = Candidate(file=str(legacy), rel_file='legacy.rpy', line=1,
                          col_start=5, col_end=10, raw='"Nope"',
                          text='Nope', kind='screen', hint='', confidence='high')
    u_bad_line = Candidate(file=str(legacy), rel_file='legacy.rpy', line=50,
                           col_start=0, col_end=3, raw='"X"',
                           text='X', kind='screen', hint='', confidence='high')
    u_missing = Candidate(file=str(tmp_path / 'gone.rpy'), rel_file='gone.rpy',
                          line=1, col_start=0, col_end=3, raw='"X"',
                          text='X', kind='screen', hint='', confidence='high')

    unwrapped, u_skipped = unwrap_candidates(
        [u_old, u_new, u_bad_prefix, u_bad_raw, u_bad_line, u_missing])
    assert [c.text for c in unwrapped] == ['New', 'Old']
    assert u_skipped == 4
    assert legacy.read_text(encoding='utf-8') == 'text "Old" and "New"\n'
