"""动态说话人游戏解析测试：带点说话人台词入库

背景：Lab Rats 2 的主角台词全是 `mc.name "..."` 带点说话人形式，
tl_parser 原正则只认单词变量导致其 20% 台词被静默丢弃。
"""
import pytest
from pathlib import Path

from renpy_parser import RenpyParser
from tl_parser import parse_translation_files

TL_CONTENT = '''\
# 来自 Ren'Py 模板结构：location 注释 + 原语注释 + 重放行成对

translate chinese test_label_12345678:

    # game/scripts/foo.rpy:10
    # mom "Hello there."
    mom "Hello there."

# game/scripts/foo.rpy:11
    # mc.name "Hey [lily.title]."
    mc.name "Hey [lily.title]."

# game/scripts/foo.rpy:12
    # "Narration line."
    "Narration line."

# game/scripts/foo.rpy:13
    # "Janitor" "Hey, who's making all that noise?"
    "Janitor" "Hey, who's making all that noise?"

# game/scripts/foo.rpy:14
    # the_group[0] "We say hi together."
    the_group[0] "We say hi together."

# game/scripts/foo.rpy:15
    # "Narration with args." (what_color="#8c8")
    "Narration with args." (what_color="#8c8")

# game/scripts/foo.rpy:16
    # mc terrified "Axe {i}check{/i}."
    mc terrified "斧头检查。"

# game/scripts/foo.rpy:17
    # Mikko serious arms-sides "Multi."
    Mikko serious arms-sides "Multi."

# game/scripts/foo.rpy:18
    # e @ vhappy "Wow."
    e @ vhappy "哇。"

translate chinese strings:

    # game/scripts/foo.rpy:20
    old "Menu Choice"
    new ""
'''


@pytest.fixture
def tl_project(tmp_path):
    """构造含三种说话人形式的 tl 模板目录与游戏目录

    目录层级须与真实项目一致：<root>/game/tl/chinese/…，tl_parser 依
    relative_to 剥离 tl/<语言> 前缀还原源脚本路径
    """
    tl_dir = tmp_path / 'game' / 'tl' / 'chinese' / 'scripts'
    tl_dir.mkdir(parents=True)
    (tl_dir / 'foo.rpy').write_text(TL_CONTENT, encoding='utf-8')
    return parse_translation_files(
        tmp_path / 'game' / 'tl' / 'chinese', tmp_path)


def test_dotted_speaker_parsed(tl_project):
    """mc.name 等带点说话人入库并归一为根标识符 mc"""
    by_char = {(d['character'], d['original_text']) for d in tl_project['dialogues']}
    assert ('mc', 'Hey [lily.title].') in by_char
    assert ('mom', 'Hello there.') in by_char
    assert ('', 'Narration line.') in by_char


def test_quoted_speaker_parsed(tl_project):
    """字符串字面量说话人（"Janitor" "..."，动态角色名）整句入库，
    去引号归一——原实现被旁白模式误吞成 original_text='Janitor' 的
    垃圾旁白，真实台词完全丢失"""
    by_char = {(d['character'], d['original_text']) for d in tl_project['dialogues']}
    assert ('Janitor', "Hey, who's making all that noise?") in by_char
    # 不得产出误吞的垃圾旁白
    assert ('', 'Janitor') not in by_char


def test_subscript_speaker_parsed(tl_project):
    """下标说话人 the_group[0] 入库并归一为根变量 the_group"""
    by_char = {(d['character'], d['original_text']) for d in tl_project['dialogues']}
    assert ('the_group', 'We say hi together.') in by_char


def test_narration_with_say_args(tl_project):
    """带 say 参数的旁白：参数里的引号不得混进原文"""
    by_char = {(d['character'], d['original_text']) for d in tl_project['dialogues']}
    assert ('', 'Narration with args.') in by_char


def test_attribute_say_parsed(tl_project):
    """图像属性 say（Ren'Py 6.12.1+ 的 e happy / @ / - / 多属性形态）
    整句入库——原正则要求说话人后紧跟引号，Dawn Chorus 三成台词
    （如 bad ends.rpy:299 `Mc terrified "..."`）被整条跳过"""
    by_char = {(d['character'], d['original_text']) for d in tl_project['dialogues']}
    assert ('mc', 'Axe {i}check{/i}.') in by_char
    assert ('Mikko', 'Multi.') in by_char
    assert ('e', 'Wow.') in by_char


def test_attribute_say_translation_extracted(tl_project):
    """属性 say 的官中代码行译文照常提取（code_char 同步加属性段）"""
    d = next(d for d in tl_project['dialogues']
             if d['original_text'] == 'Axe {i}check{/i}.')
    assert d['character'] == 'mc'
    assert d['translated_text'] == '斧头检查。'
    assert d['is_translated'] is True
    # 未译的属性 say（代码行==原文）保持未译
    d2 = next(d for d in tl_project['dialogues'] if d['original_text'] == 'Multi.')
    assert d2['is_translated'] is False
    assert d2['translated_text'] == ''


def test_say_line_number_from_comment(tl_project):
    mc = next(d for d in tl_project['dialogues'] if d['character'] == 'mc')
    assert mc['line_number'] == 11
    assert mc['file_path'].endswith(str(Path('game') / 'scripts' / 'foo.rpy'))


def test_subdir_file_has_no_lang_layer(tl_project):
    """tl 子目录文件的 file_path 不应多一层语言段（回归：Lab Rats 2
    曾有 5112 条指向不存在的 game\\chinese\\…）"""
    mc = next(d for d in tl_project['dialogues'] if d['character'] == 'mc')
    assert str(Path('game', 'chinese')) not in mc['file_path']


def test_strings_still_go_to_ui(tl_project):
    assert len(tl_project['ui_texts']) == 1
    assert tl_project['ui_texts'][0]['original_text'] == 'Menu Choice'


@pytest.mark.parametrize('old,new', [
    ('Oh', 'Oh!t'),
    ('Literal [[', 'Literal [[!t'),
])
def test_strings_literal_bang_t_translation_preserved(tmp_path, old, new):
    """无插值文本末尾的 !t 是字面内容，不得归一后误判未翻译。"""
    tl_dir = tmp_path / 'game/tl/chinese'
    tl_dir.mkdir(parents=True)
    (tl_dir / 'literal.rpy').write_text(
        'translate chinese strings:\n\n'
        '    # game/script.rpy:1\n'
        f'    old "{old}"\n'
        f'    new "{new}"\n', encoding='utf-8')
    result = parse_translation_files(tl_dir, tmp_path)
    assert result['ui_texts'][0]['original_text'] == old
    assert result['ui_texts'][0]['translated_text'] == new
    assert result['ui_texts'][0]['is_translated'] is True


# ---- 工厂函数构造的角色名提取(Lab Rats 2 型游戏) ----

def test_factory_person_name_extracted():
    """lily = create_random_person(name = "Lily") 提取出显示名"""
    p = RenpyParser()
    chars = p.extract_characters(
        'lily = create_random_person(name = "Lily", age = 19)', 'x.rpy')
    assert [(c.variable, c.name) for c in chars] == [('lily', 'Lily')]


def test_factory_positional_name():
    """x = Person("Lily", ...) 位置参数形式同样提取"""
    p = RenpyParser()
    chars = p.extract_characters(
        'x = Person("Lily", "Smith", 19)', 'x.rpy')
    assert [(c.variable, c.name) for c in chars] == [('x', 'Lily')]


def test_factory_name_not_marked_dynamic():
    """工厂提取的名字不是动态名，不应被 [name] 包裹"""
    p = RenpyParser()
    chars = p.extract_characters(
        'mom = create_random_person(name = "Jennifer")', 'x.rpy')
    assert chars[0].name == 'Jennifer'


def test_nameless_character_constructor():
    """mc = MainCharacter(...) 玩家命名主角：display_name 留空——
    名字运行时才有，AI 不翻译空名（避免把 mc 译成"麦克"），只做分析"""
    p = RenpyParser()
    chars = p.extract_characters(
        'mc = MainCharacter(bedroom, character_name, last_name)', 'x.rpy')
    assert [(c.variable, c.name) for c in chars] == [('mc', '')]


def test_generic_variable_not_character():
    """普通变量赋值（非角色构造）不误判为角色"""
    p = RenpyParser()
    chars = p.extract_characters(
        'the_person = some_list[0]\nwinner = "Alice"\n', 'x.rpy')
    assert chars == []


def test_character_define_variants():
    """官方与社区常见的 Character 定义变体都识别"""
    for line in (
        'define e = Character("Eileen")',
        'default e = Character("Eileen")',
        'e = renpy.Character("Eileen")',
        '$ e = Character("Eileen")',
        'store.e = Character("Eileen")',
        'define e = DynamicCharacter("persistent.name")',
    ):
        # 每行新实例：RenpyParser 按变量名跨文件去重
        chars = RenpyParser().extract_characters(line, 'x.rpy')
        assert len(chars) == 1 and chars[0].variable == 'e', line


# ---- 官方中文（已译）文件解析：保留官中功能 ----

OFFICIAL_CONTENT = '''\
# game/script.rpy:39
translate chinese start_8cba0c84:

    # "Hello world."
    "你好世界"

# game/script.rpy:40
translate chinese start_9dcaab85:

    # "Second line."
    "第二行。"

# game/script.rpy:41
translate chinese start_aaed3db5:

    # mc.name "Third line."
    mc.name "第三行。"

# game/script.rpy:42
translate chinese start_0c268043:

    # "Untranslated line."
    "Untranslated line."

translate chinese strings:

    # game/options.rpy:20
    old "Menu Choice"
    new "菜单选择"

    # game/options.rpy:21
    old "Empty New"
    new ""
'''


def _parse_official(tmp_path):
    tl = tmp_path / 'game' / 'tl' / 'chinese'
    tl.mkdir(parents=True)
    (tl / 'script.rpy').write_text(OFFICIAL_CONTENT, encoding='utf-8')
    from tl_parser import parse_translation_files
    return parse_translation_files(tmp_path / 'game' / 'tl' / 'chinese', tmp_path)


def test_official_dialogue_translation_extracted(tmp_path):
    """官中文件代码行是译文：必须提取为已译（此前解析丢弃译文、全部入库为待译）"""
    result = _parse_official(tmp_path)
    by_text = {d['original_text']: d for d in result['dialogues']}
    assert by_text['Hello world.']['translated_text'] == '你好世界'
    assert by_text['Hello world.']['is_translated'] is True


def test_official_dotted_speaker_translation(tmp_path):
    """带点说话人的官中代码行同样提取译文"""
    result = _parse_official(tmp_path)
    d = next(d for d in result['dialogues'] if d['original_text'] == 'Third line.')
    assert d['translated_text'] == '第三行。'
    assert d['is_translated'] is True
    assert d['character'] == 'mc'


def test_untranslated_stays_untranslated(tmp_path):
    """代码行与注释原文一致 = 未翻译（SDK 模板回归）"""
    result = _parse_official(tmp_path)
    d = next(d for d in result['dialogues'] if d['original_text'] == 'Untranslated line.')
    assert d['is_translated'] is False
    assert d['translated_text'] == ''


def test_official_strings_new_extracted(tmp_path):
    """strings 块 new 行是译文：必须提取（此前一律空串）"""
    result = _parse_official(tmp_path)
    u = next(u for u in result['ui_texts'] if u['original_text'] == 'Menu Choice')
    assert u['translated_text'] == '菜单选择'
    assert u['is_translated'] is True


def test_strings_empty_new_untranslated(tmp_path):
    """new 为空 = 未翻译"""
    result = _parse_official(tmp_path)
    u = next(u for u in result['ui_texts'] if u['original_text'] == 'Empty New')
    assert u['is_translated'] is False
    assert u['translated_text'] == ''


def test_strings_new_same_as_old_untranslated(tmp_path):
    """SDK 模板（null_filter）把原文原样回填进 new：译文==原文 = 未翻译。

    Motherless 实测：translate 默认不带 --empty，生成的模板
    `new "Click to play..."` 与 old 相同，旧逻辑按「new 非空 = 已译」
    误判 1046 条 UI 字符串全部已翻译且译文==原文。"""
    tl = tmp_path / 'game' / 'tl' / 'chinese'
    tl.mkdir(parents=True)
    content = (
        'translate chinese strings:\n'
        '\n'
        '    # renpy/common/00accessibility.rpy:28\n'
        '    old "Click to play the video."\n'
        '    new "Click to play the video."\n'
    )
    (tl / 'common.rpy').write_text(content, encoding='utf-8')
    from tl_parser import parse_translation_files
    result = parse_translation_files(tmp_path / 'game' / 'tl' / 'chinese', tmp_path)
    u = next(u for u in result['ui_texts']
             if u['original_text'] == 'Click to play the video.')
    assert u['is_translated'] is False
    assert u['translated_text'] == ''


def test_reimport_tflag_only_english_new_untranslated(tmp_path):
    """导出器重导入：old 自动补 !t、new 英文回填没补，不等于已翻译。"""
    tl = tmp_path / 'game' / 'tl' / 'chinese'
    tl.mkdir(parents=True)
    text = ('More details can be found in the '
            '{a=[url]}documentation{/a}.')
    flagged = text.replace('[url]', '[url!t]')
    (tl / 'common.rpy').write_text(
        'translate chinese strings:\n\n'
        '    # renpy/common/00gltest.rpy:229\n'
        f'    old "{flagged}"\n'
        f'    new "{text}"\n', encoding='utf-8')

    result = parse_translation_files(tl, tmp_path)
    row = next(r for r in result['ui_texts'] if 'More details' in r['original_text'])
    assert row['is_translated'] is False
    assert row['translated_text'] == ''


# ---- 多语句 translate 块（注释序列 + 语句序列位置配对） ----

MULTI_STMT_TL = '''\
translate chinese multi_12345678:

    # game/scripts/foo.rpy:30
    # e "First."
    # e "Second."
    e "First."
    e "Second."

# game/scripts/foo.rpy:40
    # e "One."
    # e "Two."
    # e "Three."
    e "One."
    e "Two."
    e "Three."
'''


def test_multi_statement_block_import(tmp_path):
    """多语句块按位置一一配对入库。

    Ren'Py SDK 的多语句块排布是注释全部在前、语句全部在后。旧解析
    假设「注释的代码行是紧随下一行」：2 语句块丢第二条；3 语句块把
    第一句的英文当第三条的「译文」错配入库（is_translated=1 的错误
    内容，导出时写进游戏）。"""
    tl_dir = tmp_path / 'game' / 'tl' / 'chinese' / 'scripts'
    tl_dir.mkdir(parents=True)
    (tl_dir / 'foo.rpy').write_text(MULTI_STMT_TL, encoding='utf-8')
    result = parse_translation_files(
        tmp_path / 'game' / 'tl' / 'chinese', tmp_path)
    by_orig = {d['original_text']: d for d in result['dialogues']}
    # 2 语句块：两条都入库
    assert 'First.' in by_orig and 'Second.' in by_orig
    # 3 语句块：三条都入库，且不得错配「已译」
    for orig in ('One.', 'Two.', 'Three.'):
        assert orig in by_orig, f'{orig} 丢失'
        assert not by_orig[orig]['is_translated'], \
            f'{orig!r} 被错配为已译: {by_orig[orig]["translated_text"]!r}'
