"""extract_dialogue / DIALOGUE_PATTERNS 测试

背景：图像属性 say（Ren'Py 6.12.1+ 的 `e happy "..."` 形态）自
DIALOGUE_PATTERNS 引入起就未支持——说话人后必须紧跟引号，
Dawn Chorus 约三成台词（如 bad ends.rpy:299 `Mc terrified "..."`）
整行被跳过。本文件覆盖属性 say 各形态与组数约定哨兵。

次级过滤器背景：11 游戏审计确认 VARIABLE_PATTERNS/CODE_IN_TEXT
误杀 1,835/2,112 条（87% FP）——{i}...{/i} 整句标签被当占位符、
"course of action" 被 action  子串杀、$500 价格对白被当 Python 代码。
放行组/仍拦组用例锁死修复后的语义。
"""
import re

from renpy_parser import RenpyParser


def _extract(content):
    return RenpyParser().extract_dialogue(content, 'x.rpy')


def test_attribute_say_extracted():
    """单属性/多属性/连字符属性 say 提取为角色台词"""
    ds = _extract(
        'label start:\n'
        '    Mc terrified "Actual line?"\n'
        '    Mikko serious arms-sides "Multi."\n'
    )
    assert [(d.character, d.original_text) for d in ds] == [
        ('Mc', 'Actual line?'),
        ('Mikko', 'Multi.'),
    ]


def test_temp_and_minus_attribute_say():
    """@ 临时属性与 - 移除属性形态"""
    ds = _extract(
        'label start:\n'
        '    e @ vhappy "Wow!"\n'
        '    e -annoyed "Hmm."\n'
        '    e happy @ vhappy "Mixed."\n'
    )
    assert [(d.character, d.original_text) for d in ds] == [
        ('e', 'Wow!'),
        ('e', 'Hmm.'),
        ('e', 'Mixed.'),
    ]


def test_attribute_say_not_swallowed_as_narration():
    """==2 组哨兵：属性行必须走角色分支。

    若属性段写成捕获组（整条 3 组），extract_dialogue 的
    len(groups())==2 判别会把属性行误判成旁白，text 拿到说话人名，
    产生 character=='' 且 original_text=='Mc' 的垃圾条目。
    """
    ds = _extract('label start:\n    Mc terrified "Actual line?"\n')
    assert len(ds) == 1
    assert ds[0].character == 'Mc'
    assert ds[0].original_text == 'Actual line?'
    # 组数哨兵：pattern[0] 对属性行恒为 2 组
    m = re.match(RenpyParser.DIALOGUE_PATTERNS[0], 'Mc terrified "x"')
    assert m is not None and len(m.groups()) == 2


def test_quoted_speaker_with_attribute():
    """引号说话人+属性：去引号归一并收集进 _quoted_speakers"""
    p = RenpyParser()
    ds = p.extract_dialogue('label start:\n    "Janitor" happy "X."\n', 'x.rpy')
    assert [(d.character, d.original_text) for d in ds] == [('Janitor', 'X.')]
    assert 'Janitor' in p._quoted_speakers


def test_narration_still_one_group():
    """旁白分支仍是 1 组，不受属性段影响"""
    ds = _extract('label start:\n    "Narration."\n')
    assert [(d.character, d.original_text) for d in ds] == [('', 'Narration.')]


def test_code_keyword_not_extracted():
    """CODE_KEYWORDS 过滤不因属性段放开而失效"""
    ds = _extract(
        'label start:\n'
        '    style "some_style"\n'
        '    text "Not a say"\n'
    )
    assert ds == []


def test_nvl_narrator_pattern():
    """nvl_narrator 形态（pattern[2]，现为死代码但保持组约定）仍 2 组"""
    m = re.match(RenpyParser.DIALOGUE_PATTERNS[2], 'e happy "Hello" nvl_narrator')
    assert m is not None and len(m.groups()) == 2
    assert m.group(1) == 'e' and m.group(2) == 'Hello'


# ---- 次级过滤器：放行组（旧 VARIABLE_PATTERNS/CODE_IN_TEXT 误杀的 FP） ----

def test_tagged_narration_passes():
    """整句被 {标签} 包裹的旁白是真实台词（旧 ^\\{.*\\}$ 杀 1532 FP）"""
    ds = _extract(
        'label start:\n'
        '    "{w}Hello{/w}"\n'
        '    "{i}Hi{/i}"\n'
        '    "{w}你好{/w}"\n'
    )
    assert [d.original_text for d in ds] == [
        '{w}Hello{/w}', '{i}Hi{/i}', '{w}你好{/w}']


def test_action_word_in_prose_passes():
    """action  子串命中英文散文（旧过滤杀 258 FP / 0 TP）"""
    ds = _extract(
        'label start:\n'
        '    "The best course of action was to call."\n'
    )
    assert [d.original_text for d in ds] == [
        'The best course of action was to call.']


def test_config_dot_in_prose_passes():
    """config. 子串出现在真实对白（旧过滤杀 29 FP，如 [config.version] 插值）"""
    ds = _extract('label start:\n    "See the config. section later."\n')
    assert [d.original_text for d in ds] == ['See the config. section later.']


def test_style_underscore_with_space_passes():
    """style_ 出现在带空白的散文里是真实台词（旧过滤杀 3 FP）"""
    ds = _extract('label start:\n    "The style_ prefix is odd here."\n')
    assert [d.original_text for d in ds] == ['The style_ prefix is odd here.']


def test_dollar_prefixed_prose_passes():
    """$ 开头的引号内文本是价格对白，不是 Python 代码（旧 ^\\$.* 杀 11 FP）。

    $ 行首代码（$ x = 1）根本进不了 DIALOGUE_PATTERNS，该过滤不可达。
    """
    ds = _extract('label start:\n    "$500 for the job."\n')
    assert [d.original_text for d in ds] == ['$500 for the job.']


def test_interp_with_letters_passes():
    """插值夹着正文（不整条被 [] 包裹）是真实台词"""
    ds = _extract('label start:\n    "[name] is waiting."\n')
    assert [d.original_text for d in ds] == ['[name] is waiting.']


# ---- 次级过滤器：仍拦组（占位符/代码壳语义必须保持） ----

def test_pure_bracket_placeholder_blocked():
    """整条 [..] 纯占位符仍拦（审计 TP 98，保持旧语义）"""
    assert _extract('label start:\n    "[player_name]"\n') == []
    assert _extract('label start:\n    "[a] [b]"\n') == []


def test_pure_tag_placeholder_blocked():
    """剥掉 {...} 标签后无字母的壳句仍拦（审计 163 TP）"""
    assert _extract('label start:\n    "{w}"\n') == []
    assert _extract('label start:\n    "{image=logo.png}"\n') == []
    assert _extract('label start:\n    "{color=#FF2727}......{/color}"\n') == []


def test_style_identifier_no_space_blocked():
    """无空白的 style_ 标识符仍拦（screen 属性语句，审计 14 TP）"""
    assert _extract('label start:\n    "style_normal"\n') == []


def test_function_preference_still_blocked():
    """Function(/Preference( 精确 token 恒拦（11 游戏 0 FP，防御保留）"""
    assert _extract('label start:\n    "call [Function(x)] now"\n') == []
    assert _extract('label start:\n    "Preference(text speed)"\n') == []


def test_empty_text_still_blocked():
    """空文本台词回归"""
    assert _extract('label start:\n    e ""\n') == []


def test_text_style_speaker_blocked():
    """text_style 是 screen 属性名不是角色（说话人级兜底，审计 14 TP）"""
    assert _extract('label start:\n    text_style "menu_side_btns"\n') == []
