"""导出自愈核心件测试：unwrap / 错误解析 / 条目定位

迁移自 tools/test_export_healer.py（模块级脚本）为正式 pytest 用例。
注意 unwrap_candidates 的契约：返回 (成功拆除的 Candidate 列表, skipped 数)，
而非计数——调用方按返回的 Candidate 逐行更新状态。
"""
import pytest

from types import SimpleNamespace

from embedded_strings import apply_wrapping, find_candidates, unwrap_candidates
from services.export_healer import ExportHealer, _ERR_RE
from services.game_export import GameExporter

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


@pytest.mark.parametrize('action', ['fix', 'blank'])
async def test_heal_translations_refills_updated_dialogue(tmp_path, action):
    """fix 写入新译文；blank 清空库后必须真正恢复英文原文。"""
    original = 'Original.'
    old_translation = '旧译文。'
    new_translation = '新译文。' if action == 'fix' else ''
    expected_statement = new_translation if action == 'fix' else original
    tl_file = tmp_path / 'game/tl/chinese/d.rpy'
    tl_file.parent.mkdir(parents=True)
    tl_file.write_text(
        'translate chinese start_abc:\n\n'
        f'    # e "{original}"\n'
        f'    e "{old_translation}"\n', encoding='utf-8')

    class DB:
        def __init__(self):
            self.translation = old_translation

        def find_dialogue_by_original(self, text):
            assert text == original
            return {'id': 1, 'original_text': original,
                    'translated_text': self.translation}

        def update_dialogue(self, item_id, text):
            assert item_id == 1
            self.translation = text

        def iter_translated_pairs(self):
            return [(original, self.translation)] if self.translation else []

        def get_characters(self):
            return []

        def get_glossary(self):
            return {}

    db = DB()
    exporter = object.__new__(GameExporter)
    exporter.db = db
    exporter.logger = SimpleNamespace(error=lambda *args, **kwargs: None)
    exporter._blocked = []
    exporter._extract_miss = []
    exporter._cancel_event = None
    healer = ExportHealer.__new__(ExportHealer)
    healer.db = db
    healer.exporter = exporter
    healer._cancel_check = None
    healer._ai_fix = lambda *args: (action, new_translation)
    errors = [{'file': 'game/tl/chinese/d.rpy', 'line': 4,
               'msg': 'synthetic error'}]

    assert await healer._heal_translations(errors, tmp_path, lambda _msg: None)
    assert db.translation == new_translation
    assert f'e "{expected_statement}"' in tl_file.read_text(encoding='utf-8')
    assert old_translation not in tl_file.read_text(encoding='utf-8')
    assert exporter._extract_miss == []


def _stub_healer(db):
    exporter = object.__new__(GameExporter)
    exporter.db = db
    exporter.logger = SimpleNamespace(error=lambda *args, **kwargs: None)
    exporter._blocked = []
    exporter._extract_miss = []
    exporter._cancel_event = None
    healer = ExportHealer.__new__(ExportHealer)
    healer.db = db
    healer.exporter = exporter
    healer._cancel_check = None
    return healer, exporter


async def test_heal_blank_strings_restores_percent_escaped_old(tmp_path):
    """定向 blank strings 时恢复 old，并执行与正常导出相同的 % 转义。"""
    original = 'Plain UI string 100%'
    tl_file = tmp_path / 'game/tl/chinese/s.rpy'
    tl_file.parent.mkdir(parents=True)
    tl_file.write_text(
        'translate chinese strings:\n\n'
        f'    old "{original}"\n'
        '    new "旧界面译文。"\n', encoding='utf-8')

    class DB:
        translation = '旧界面译文。'

        def find_ui_text_by_original(self, text):
            assert text == original
            return {'id': 1, 'translated_text': self.translation}

        def update_ui_text(self, item_id, text):
            self.translation = text

        def iter_translated_pairs(self):
            return [(original, self.translation)] if self.translation else []

        def get_characters(self):
            return []

        def get_glossary(self):
            return {}

    db = DB()
    healer, _exporter = _stub_healer(db)
    healer._ai_fix = lambda *args: ('blank', '')
    errors = [{'file': 'game/tl/chinese/s.rpy', 'line': 4,
               'msg': 'synthetic error'}]
    assert await healer._heal_translations(errors, tmp_path, lambda _msg: None)
    assert db.translation == ''
    out = tl_file.read_text(encoding='utf-8')
    assert 'new "Plain UI string 100%%"' in out
    assert '旧界面译文' not in out


async def test_heal_fix_mismatched_block_updates_error_line(tmp_path):
    """畸形块禁用全局锚点覆盖时，自愈仍须直接修复已定位的报错行。"""
    tl_file = tmp_path / 'game/tl/chinese/d.rpy'
    tl_file.parent.mkdir(parents=True)
    tl_file.write_text(
        'translate chinese start_mismatch:\n\n'
        '    # e "A"\n'
        '    # e "A"\n'
        '    # e "B"\n'
        '    e "旧甲。"\n'
        '    e "旧乙。"\n', encoding='utf-8')

    class DB:
        translation = '旧甲。'

        def find_dialogue_by_original(self, text):
            assert text == 'A'
            return {'id': 1, 'translated_text': self.translation}

        def update_dialogue(self, item_id, text):
            self.translation = text

        def iter_translated_pairs(self):
            return [('A', self.translation)] if self.translation else []

        def get_characters(self):
            return []

        def get_glossary(self):
            return {}

    db = DB()
    healer, _exporter = _stub_healer(db)
    healer._ai_fix = lambda *args: ('fix', '新甲。')
    errors = [{'file': 'game/tl/chinese/d.rpy', 'line': 6,
               'msg': 'synthetic error'}]
    assert await healer._heal_translations(errors, tmp_path, lambda _msg: None)
    lines = tl_file.read_text(encoding='utf-8').splitlines()
    assert lines[5] == '    e "新甲。"'
    assert db.translation == '新甲。'


async def test_heal_mismatched_second_statement_uses_reverse_translation(tmp_path):
    """第二条报错语句由当前译文反查为 B，不能按重复注释误更新 A。"""
    tl_file = tmp_path / 'game/tl/chinese/d.rpy'
    tl_file.parent.mkdir(parents=True)
    tl_file.write_text(
        'translate chinese start_mismatch:\n\n'
        '    # e "A"\n'
        '    # e "A"\n'
        '    # e "B"\n'
        '    e "旧甲。"\n'
        '    e "旧乙。"\n', encoding='utf-8')

    class DB:
        def __init__(self):
            self.translations = {'A': '旧甲。', 'B': '旧乙。'}
            self.updates = []

        def find_dialogue_by_original(self, text):
            return {'id': text, 'translated_text': self.translations[text]}

        def update_dialogue(self, item_id, text):
            self.updates.append((item_id, text))
            self.translations[item_id] = text

        def iter_translated_pairs(self):
            return list(self.translations.items())

        def get_characters(self):
            return []

        def get_glossary(self):
            return {}

    db = DB()
    healer, _exporter = _stub_healer(db)
    healer._ai_fix = lambda *args: ('fix', '新乙。')
    errors = [{'file': 'game/tl/chinese/d.rpy', 'line': 7,
               'msg': 'synthetic error'}]
    assert await healer._heal_translations(errors, tmp_path, lambda _msg: None)
    assert db.updates == [('B', '新乙。')]
    assert tl_file.read_text(encoding='utf-8').splitlines()[6] == '    e "新乙。"'


def test_write_entry_text_oserror_returns_false(tmp_path, monkeypatch):
    """Windows 文件占用等写入异常应进入现有失败流程，而非逃出任务。"""
    from pathlib import Path
    tl_file = tmp_path / 'd.rpy'
    tl_file.write_text(
        'translate chinese start_abc:\n\n'
        '    # e "Original."\n'
        '    e "旧译文。"\n', encoding='utf-8')

    def fail_write(*args, **kwargs):
        raise PermissionError('locked')

    monkeypatch.setattr(Path, 'write_text', fail_write)
    assert not ExportHealer._write_entry_text(tl_file, 4, 'dialogue', '新译文。')


def test_locate_tooltip_strings_with_lookup(tmp_path):
    """old/new 前的普通说明注释不参与对话数量配对保护。"""
    tl_file = tmp_path / 'tooltip.rpy'
    tl_file.write_text(
        'translate chinese strings:\n\n'
        '    # (tooltip) 拆分派生\n'
        '    old "Tip"\n'
        '    new "旧译文。"\n', encoding='utf-8')
    healer = ExportHealer.__new__(ExportHealer)
    identity = {'originals': {'Tip'}, 'translations': {'Tip': '旧译文。'},
                'origins': {'旧译文。': {'Tip'}}}
    entry = healer._locate_entry(tl_file, 5, identity)
    assert entry == ('ui', 'Tip')


class _IdentityDB:
    """可覆盖全部原文集合的自愈测试库。"""
    def __init__(self, pairs, all_originals, kind='dialogue'):
        self.translations = dict(pairs)
        self.all_originals = set(all_originals)
        self.kind = kind
        self.updates = []

    def iter_translated_pairs(self):
        return list(self.translations.items())

    def get_all_dialogues(self):
        return ([{'original_text': x} for x in self.all_originals]
                if self.kind == 'dialogue' else [])

    def get_all_ui_texts(self):
        return ([{'original_text': x} for x in self.all_originals]
                if self.kind == 'ui' else [])

    def find_dialogue_by_original(self, text):
        if text not in self.all_originals:
            return None
        return {'id': text, 'original_text': text,
                'translated_text': self.translations.get(text, '')}

    def find_ui_text_by_original(self, text):
        return self.find_dialogue_by_original(text)

    def update_dialogue(self, item_id, text):
        self.updates.append((item_id, text))
        self.translations[item_id] = text

    def update_ui_text(self, item_id, text):
        self.update_dialogue(item_id, text)

    def get_characters(self):
        return []

    def get_glossary(self):
        return {}


async def test_heal_duplicate_translation_origin_skips_ambiguous(tmp_path):
    """A/D 同译文 X 时，不得把 X 当作原文 X 并更新其数据库记录。"""
    tl_file = tmp_path / 'game/tl/chinese/d.rpy'
    tl_file.parent.mkdir(parents=True)
    tl_file.write_text(
        'translate chinese start_abc:\n\n'
        '    # e "A"\n'
        '    e "X"\n', encoding='utf-8')
    db = _IdentityDB([('A', 'X'), ('D', 'X'), ('X', 'Z')], {'A', 'D', 'X'})
    healer, _exporter = _stub_healer(db)
    healer._ai_fix = lambda *args: ('fix', '新译文。')
    errors = [{'file': 'game/tl/chinese/d.rpy', 'line': 4, 'msg': 'bad'}]
    assert not await healer._heal_translations(errors, tmp_path, lambda _msg: None)
    assert db.updates == []


async def test_heal_untranslated_original_not_reverse_misidentified(tmp_path):
    """B 虽未翻译但属于完整原文，不得因 A→B 而更新 A。"""
    tl_file = tmp_path / 'game/tl/chinese/d.rpy'
    tl_file.parent.mkdir(parents=True)
    tl_file.write_text(
        'translate chinese start_abc:\n\n'
        '    # e "B"\n'
        '    e "B"\n', encoding='utf-8')
    db = _IdentityDB([('A', 'B')], {'A', 'B'})
    healer, _exporter = _stub_healer(db)
    healer._ai_fix = lambda *args: ('fix', '新译文。')
    errors = [{'file': 'game/tl/chinese/d.rpy', 'line': 4, 'msg': 'bad'}]
    assert not await healer._heal_translations(errors, tmp_path, lambda _msg: None)
    assert db.updates == []


async def test_heal_blank_strings_tflag_old_finds_canonical_original(tmp_path):
    """old 含真实插值 !t 时回查无旗标原文，blank 保留文件 old 形态。"""
    file_original = 'Hello [name!t]'
    canonical = 'Hello [name]'
    tl_file = tmp_path / 'game/tl/chinese/s.rpy'
    tl_file.parent.mkdir(parents=True)
    tl_file.write_text(
        'translate chinese strings:\n\n'
        f'    old "{file_original}"\n'
        '    new "旧译文 [broken"\n', encoding='utf-8')
    db = _IdentityDB([(canonical, '旧译文 [broken')], {canonical}, kind='ui')
    healer, _exporter = _stub_healer(db)
    healer._ai_fix = lambda *args: ('blank', '')
    errors = [{'file': 'game/tl/chinese/s.rpy', 'line': 4, 'msg': 'bad'}]
    assert await healer._heal_translations(errors, tmp_path, lambda _msg: None)
    assert db.updates == [(canonical, '')]
    assert f'new "{file_original}"' in tl_file.read_text(encoding='utf-8')