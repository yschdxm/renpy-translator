"""extract_dialogue / DIALOGUE_PATTERNS 测试

背景：图像属性 say（Ren'Py 6.12.1+ 的 `e happy "..."` 形态）自
DIALOGUE_PATTERNS 引入起就未支持——说话人后必须紧跟引号，
Dawn Chorus 约三成台词（如 bad ends.rpy:299 `Mc terrified "..."`）
整行被跳过。本文件覆盖属性 say 各形态与组数约定哨兵。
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
