"""导出自愈核心件测试：unwrap / 错误解析 / 条目定位

迁移自 tools/test_export_healer.py（模块级脚本）为正式 pytest 用例。
注意 unwrap_candidates 的契约：返回 (成功拆除的 Candidate 列表, skipped 数)，
而非计数——调用方按返回的 Candidate 逐行更新状态。
"""
import pytest

from embedded_strings import apply_wrapping, find_candidates, unwrap_candidates
from services.export_healer import ExportHealer, _ERR_RE

# ---- 1. wrap → unwrap 往返 ----

RPY = '''screen s():
    text "Settings"
    textbutton "Back" action Return()
    $ renpy.notify("Welcome back")
'''


@pytest.fixture
def wrapped_game(tmp_path):
    """构造含 3 个可显示字符串的游戏目录，返回 (游戏根, 源文件, 候选列表)"""
    game = tmp_path / 'game'
    game.mkdir()
    f = game / 's.rpy'
    f.write_text(RPY, encoding='utf-8')
    cands = find_candidates(str(tmp_path))
    return tmp_path, f, cands


def test_find_candidates(wrapped_game):
    _, _, cands = wrapped_game
    assert len(cands) == 3


def test_wrap_unwrap_roundtrip(wrapped_game):
    _, f, cands = wrapped_game
    wrapped, skipped, ok_pos = apply_wrapping(cands)
    assert (wrapped, skipped) == (3, 0)
    # 成功位置集合与候选一一对应（标记层只把 ok 位置标 marked）
    assert ok_pos == {(c.file, c.line, c.col_start) for c in cands}
    assert '_(' in f.read_text(encoding='utf-8')

    removed, skipped = unwrap_candidates(cands)
    assert len(removed) == 3 and skipped == 0
    assert f.read_text(encoding='utf-8') == RPY


def test_unwrap_twice_all_skipped(wrapped_game):
    """位置不匹配（已拆除）时全部跳过，不重复拆"""
    _, f, cands = wrapped_game
    apply_wrapping(cands)
    unwrap_candidates(cands)
    _, skipped = unwrap_candidates(cands)
    assert skipped == 3


# ---- 2. 报错解析 ----

SAMPLE_OUTPUT = '''
I'm sorry, but an uncaught exception occurred.

While running game code:
  File "game/tl/chinese/academy.rpy", line 35: expected ',' or ']'.
    new "学院评价 [rank
                     ^
  File "game/definitions/phone.rpy", line 19, in <module>
SyntaxError: invalid syntax
'''


def _parse_errors(output):
    return [
        {'file': m.group(1).replace('\\', '/'), 'line': int(m.group(2)),
         'msg': m.group(3).strip()[:200]}
        for m in _ERR_RE.finditer(output)
    ]


def test_err_re_parses_all_errors():
    parsed = _parse_errors(SAMPLE_OUTPUT)
    assert len(parsed) == 2


def test_err_re_locations():
    parsed = _parse_errors(SAMPLE_OUTPUT)
    assert parsed[0]['file'] == 'game/tl/chinese/academy.rpy'
    assert parsed[0]['line'] == 35
    assert parsed[1]['file'] == 'game/definitions/phone.rpy'
    assert parsed[1]['line'] == 19


# ---- 3. tl 条目定位 ----

TL_STRINGS = '''translate chinese strings:

    # game/script.rpy:10
    old "Settings"
    new "设置"

    old "ACADEMY EVALUATION"
    new "学院评价 [rank"
'''

TL_DIALOGUE = '''# game/script.rpy:70
translate chinese start_abc:
    # e "Hello there"
    e "你好 [name"

# game/script.rpy:75
translate chinese start_def:
    # Mc terrified "Actual axe"
    Mc terrified "真正的斧头 [broken"
'''


def test_locate_strings_entry(tmp_path):
    """报错在第 8 行（new 行坏）→ 向上找到对应 old"""
    tl_file = tmp_path / 'academy.rpy'
    tl_file.write_text(TL_STRINGS, encoding='utf-8')
    h = ExportHealer.__new__(ExportHealer)
    entry = h._locate_entry(tl_file, 8)
    assert entry == ('ui', 'ACADEMY EVALUATION')


def test_locate_dialogue_entry(tmp_path):
    tl_file = tmp_path / 'dlg.rpy'
    tl_file.write_text(TL_DIALOGUE, encoding='utf-8')
    h = ExportHealer.__new__(ExportHealer)
    entry = h._locate_entry(tl_file, 4)
    assert entry == ('dialogue', 'Hello there')


def test_locate_attribute_say_entry(tmp_path):
    """图像属性 say 注释行（# Mc terrified "..."）能定位原文。

    旧正则说话人只允许一个 \\w+ 单词，属性词使整行匹配失败，
    导出报错自愈定位不到该条。"""
    tl_file = tmp_path / 'dlg.rpy'
    tl_file.write_text(TL_DIALOGUE, encoding='utf-8')
    h = ExportHealer.__new__(ExportHealer)
    entry = h._locate_entry(tl_file, 9)
    assert entry == ('dialogue', 'Actual axe')


TL_TAIL_ARGS = '''# game/script.rpy:80
translate chinese start_tail:
    # nvl_d_unknown "Took you long enough." (color="#487269")
    nvl_d_unknown "你可算来了。 [broken" (color="#487269")

# game/script.rpy:85
translate chinese start_quoted:
    # "Janitor" "They left with it." (color="#123")
    "Janitor" "他们带着它走了。 [bad" (color="#123")
'''


def test_locate_tail_args_entry(tmp_path):
    """行尾参数注释行（# who "text" (color="...")）能定位到正确原文。

    旧正则文本组贪婪 + \s*$ 锚定：尾参行整行不匹配、定位失败静默
    跳过自愈；贪婪还会把引号说话人的 who 并进文本。"""
    tl_file = tmp_path / 'tail.rpy'
    tl_file.write_text(TL_TAIL_ARGS, encoding='utf-8')
    h = ExportHealer.__new__(ExportHealer)
    assert h._locate_entry(tl_file, 4) == ('dialogue', 'Took you long enough.')
    assert h._locate_entry(tl_file, 9) == ('dialogue', 'They left with it.')


# ---- 4. tl 条目对照内嵌标记库 ----

MARKED = [
    {'id': 1, 'rel_file': 's.rpy', 'line': 2, 'text': 'Settings'},
    {'id': 2, 'rel_file': 's.rpy', 'line': 5, 'text': '第一行\n第二行'},
]


def test_match_embedded_hit():
    assert ExportHealer._match_embedded('Settings', MARKED)['id'] == 1


def test_match_embedded_escaped_newline():
    assert ExportHealer._match_embedded('第一行\\n第二行', MARKED)['id'] == 2


def test_match_embedded_miss():
    assert ExportHealer._match_embedded('Unknown Text', MARKED) is None


def test_match_embedded_none():
    assert ExportHealer._match_embedded(None, MARKED) is None


def test_locate_quoted_speaker_with_attrs(tmp_path):
    """引号说话人 + 属性词 + 文本（# "Janitor" happy "text"）定位文本而非 who"""
    tl_file = tmp_path / 'qa.rpy'
    tl_file.write_text(
        '# game/script.rpy:90\n'
        'translate chinese start_q:\n'
        '    # "Janitor" happy "Sweeping the yard."\n'
        '    "Janitor" happy "正在打扫院子。 [x"\n', encoding='utf-8')
    h = ExportHealer.__new__(ExportHealer)
    assert h._locate_entry(tl_file, 4) == ('dialogue', 'Sweeping the yard.')


def test_locate_tail_nested_parens(tmp_path):
    """尾参括号体内嵌括号的注释行仍能定位"""
    tl_file = tmp_path / 'np.rpy'
    tl_file.write_text(
        '# game/script.rpy:95\n'
        'translate chinese start_n:\n'
        '    # "He waited." (at_transform=dissolve(0.5))\n'
        '    "他等待着。 [y"\n', encoding='utf-8')
    h = ExportHealer.__new__(ExportHealer)
    assert h._locate_entry(tl_file, 4) == ('dialogue', 'He waited.')


def test_locate_multi_statement_block(tmp_path):
    """多语句块（注释序列+语句序列）报错行按位置定位到对应注释。

    注释全在前的排布下，向上找最近注释会把任何语句的报错都映射到
    最后一条注释的原文——自愈会修/清空无辜条目。"""
    tl_file = tmp_path / 'ms.rpy'
    tl_file.write_text(
        '# game/script.rpy:50\n'
        'translate chinese start_ms:\n'
        '    # e "First."\n'
        '    # e "Second."\n'
        '    # e "Third."\n'
        '    e "第一句。 [x"\n'
        '    e "Second."\n'
        '    e "Third."\n', encoding='utf-8')
    h = ExportHealer.__new__(ExportHealer)
    # 报错在第 6 行（语句序列第 1 条）→ 注释序列第 1 条
    assert h._locate_entry(tl_file, 6) == ('dialogue', 'First.')
    # 报错在第 7 行（语句序列第 2 条）→ 注释序列第 2 条
    assert h._locate_entry(tl_file, 7) == ('dialogue', 'Second.')
    # 报错在第 8 行（语句序列第 3 条）→ 注释序列第 3 条
    assert h._locate_entry(tl_file, 8) == ('dialogue', 'Third.')


def test_locate_non_say_comment_in_block(tmp_path):
    """块内混有非台词语句注释（# show e happy / # nvl clear）时按位置
    对齐——收集遇非台词注释即停会让后续注释漏收、位置错位（实测：
    报错在首句却定位到末句）。"""
    tl_file = tmp_path / 'mixed.rpy'
    tl_file.write_text(
        'translate chinese start_abc:\n'
        '\n'
        '    # e "Hello"\n'
        '    # show e happy\n'
        '    # e "Bye"\n'
        '    e "你好"\n'
        '    show e happy\n'
        '    e "再见"\n', encoding='utf-8')
    h = ExportHealer.__new__(ExportHealer)
    assert h._locate_entry(tl_file, 6) == ('dialogue', 'Hello')
    assert h._locate_entry(tl_file, 8) == ('dialogue', 'Bye')
