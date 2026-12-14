"""角色定义提取（character_defs + RenpyParser.extract_characters）

覆盖官方文档里的角色名写法：静态名、翻译函数包装、占位符、dynamic 表达式
名、kind 继承、character 命名空间、关键字与多行调用；以及语句切分的边界
（字符串/注释里的伪调用、函数与类体里的局部赋值、列表/字典参数）。
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))

import character_defs  # noqa: E402
from renpy_parser import RenpyParser  # noqa: E402


def chars(src: str, path: str = 'x.rpy'):
    return {c.variable: c for c in RenpyParser().extract_characters(src, path)}


def defs_of(*sources):
    """多份源码 → 合并赋值表后统一解析的定义列表（模拟 parse_directory）"""
    all_defs, merged = [], character_defs.AssignmentTable()
    for i, src in enumerate(sources):
        defs, table = character_defs.extract_definitions(src, f'{i}.rpy', i)
        all_defs.extend(defs)
        merged.merge(table)
    character_defs.resolve_definitions(all_defs, merged)
    return {d.variable: d for d in all_defs}


# ---- 静态名与官方写法变体 ----

@pytest.mark.parametrize('src', [
    'define e = Character("Eileen")',
    'default e = Character("Eileen")',
    'e = Character("Eileen")',
    'e = renpy.Character("Eileen")',
    '$ e = Character("Eileen")',
    'store.e = Character("Eileen")',
    'define store.e = Character("Eileen")',
    'define e = Character(name="Eileen")',
    'define e = Character("Eileen", color="#fff", image="e")',
])
def test_static_variants(src):
    c = chars(src)['e']
    assert c.name == 'Eileen'
    assert not c.dynamic and not c.wrapped


def test_translate_wrapped_names():
    for fn in ('_', '__', '___'):
        c = chars(f'define e = Character({fn}("Eileen"))')['e']
        assert c.name == 'Eileen' and c.wrapped


def test_character_namespace_identity_and_lhs():
    c = chars('define character.e = Character("Eileen")')['e']
    assert c.name == 'Eileen'
    assert c.lhs == 'character.e'          # 导出目标保留命名空间前缀
    c = chars('define store.e = Character("Eileen")')['e']
    assert c.lhs == 'store.e'


def test_character_namespace_wins_over_default_store():
    """同一身份键两处定义：库表以 character.e 为准（say 先查 store.character）"""
    c = chars('define e = Character("Plain")\n'
              'define character.e = Character("Namespaced")')['e']
    assert c.name == 'Namespaced' and c.lhs == 'character.e'


def test_multiline_and_continuation():
    c = chars('define e = Character(\n    "Eileen",\n    color="#fff")')['e']
    assert c.name == 'Eileen'
    c = chars('define e = \\\n    Character("Eileen")')['e']
    assert c.name == 'Eileen'
    c = chars('define e = Character("Eileen")  # ) and "quote\n'
              'define f = Character("F")')['f']
    assert c.name == 'F'


def test_same_line_semicolon():
    assert chars('a = 1; e = Character("Eileen")')['e'].name == 'Eileen'


def test_list_and_dict_arguments():
    """列表参数里的逗号不影响切分"""
    c = chars('define b = Character("Beth", callback=[record_b, BethName], '
              'props={"a": 1, "b": 2})')['b']
    assert c.name == 'Beth'
    c = chars('define d = Character("diegoName", callback=[a, b], dynamic=True)\n'
              '$ diegoName = "Diego"')['d']
    assert c.name == 'Diego' and c.dynamic


def test_triple_quoted_and_escaped_names():
    assert chars("define s = Character('''Eileen''')")['s'].name == 'Eileen'
    assert chars('define e = Character("Say \\"hi\\"")')['e'].name == 'Say "hi"'


def test_nested_person_character():
    c = chars('$ pris = Person(Character(_("Priestess")), _("Priestess"), [0,0])')
    assert c['pris'].name == 'Priestess' and c['pris'].wrapped


def test_person_factory_and_nameless_class_kept():
    """原有两条正则（Person 工厂、无名类构造）不受影响"""
    c = chars('lily = create_random_person(name = "Lily", age = 19)')
    assert c['lily'].name == 'Lily'
    c = chars('mc = MainCharacter(bedroom, character_name, last_name)')
    assert c['mc'].name == ''


# ---- 占位符、无名 ----

def test_bracket_literal_is_placeholder_regardless_of_dynamic():
    for src in ('define mc = Character("[chad_name]")',
                'define mc = Character("[chad_name]", dynamic=True)',
                'define mc = DynamicCharacter("[player_call]")'):
        c = chars(src)['mc']
        expected = '[chad_name]' if 'chad' in src else '[player_call]'
        assert c.name == expected
        assert c.dynamic == ('dynamic=True' in src or 'Dynamic' in src)


def test_explicit_none_and_missing_name_build_no_row():
    """明确没有名字的构造是叙述样式，不建行（与旧行为一致）"""
    assert chars('define n = Character(None, kind=nvl)') == {}
    assert chars('define n = Character()') == {}
    assert chars('define n = Character(kind=nvl)') == {}


def test_blank_literal_becomes_nameless_row():
    c = chars("define n = Character(' ')")['n']
    assert c.name == '' and not c.dynamic


def test_unresolved_runtime_names_are_nameless_rows():
    """名字运行时才定的角色保留变量（可见、可分析），不再包成 [表达式]"""
    for src in ('define e = DynamicCharacter("persistent.name")',
                'define e = Character("get_name()", dynamic=True)',
                'define e = Character(get_name, dynamic=True)',
                'define e = Character("unknownVar", dynamic=True)',
                'define e = Character(mc_name)'):
        c = chars(src)['e']
        assert c.name == '' and not c.wrapped
    assert chars('define e = Character("persistent.name", dynamic=True)')['e'].dynamic


def test_unknown_kind_is_conservative_dynamic():
    """kind 解析不到角色定义（命名空间、自定义 kind）：保守按动态处理，
    名字字面量随之按表达式解析（与引擎一致），导出侧宁可不写覆盖"""
    c = chars('define x = Character("X", kind=store.ns)')['x']
    assert c.dynamic and c.name == ''


def test_builtin_kind_is_static():
    c = chars('define x = Character("X", kind=nvl)')['x']
    assert c.name == 'X' and not c.dynamic


# ---- dynamic 名字变量解析 ----

def test_dynamic_variable_resolution_with_aliases():
    c = chars('define s = Character("spencerName", dynamic=True)\n'
              'default spencerName = "???"\n'
              '$ spencerName = "Spencer"\n'
              '$ spencerName = "Apollo"\n'
              '$ spencerName = "Spencer"\n'
              '$ spencerName = "Solomon"')['s']
    assert c.name == 'Spencer'
    assert c.aliases == ['Apollo', 'Solomon']    # ??? 被过滤
    assert c.dynamic


def test_dynamic_candidate_filter_and_tie_order():
    # 次数多者优先
    c = chars('define d = Character("v", dynamic=True)\n'
              '$ v = "A"\n$ v = "B"\n$ v = "B"')['d']
    assert c.name == 'B' and c.aliases == ['A']
    # 次数相同：init 级优先于运行时
    c = chars('define d = Character("v", dynamic=True)\n'
              '$ v = "Run"\ndefault v = "Init"')['d']
    assert c.name == 'Init' and c.aliases == ['Run']
    # 空白、标签、插值都不算名字
    c = chars('define d = Character("v", dynamic=True)\n'
              '$ v = " "\n$ v = "{b}Bold{/b}"\n$ v = "[player]"')['d']
    assert c.name == ''


def test_dynamic_too_many_candidates_is_unresolved():
    src = 'define d = Character("v", dynamic=True)\n' + ''.join(
        f'$ v = "N{i}"\n' for i in range(9))
    assert chars(src)['d'].name == ''


def test_dynamic_quoted_expression_literal():
    c = chars("define e = Character(\"'Eileen'\", dynamic=True)")['e']
    assert c.name == 'Eileen' and c.dynamic


def test_static_identifier_uses_init_value_only():
    c = chars('define c = Character(mc_name)\n'
              'default mc_name = "Chad"\n'
              'label a:\n    $ mc_name = "Later"')['c']
    assert c.name == 'Chad' and not c.dynamic
    # 只有运行时赋值：define 时没有值 → 无名
    assert chars('define c = Character(mc_name)\n'
                 'label a:\n    $ mc_name = "Later"')['c'].name == ''


def test_static_identifier_bracket_value_is_placeholder():
    c = chars('define c = Character(name_var)\n'
              'default name_var = "[player]"')['c']
    assert c.name == '[player]'


def test_static_identifier_init_order_by_priority():
    c = chars('init -1 python:\n    x = "Early"\n'
              'init 5 python:\n    x = "Late"\n'
              'define c = Character(x)')['c']
    assert c.name == 'Late'
    c = chars('init python:\n    x = "First"\n'
              'init python:\n    x = "Second"\n'
              'define c = Character(x)')['c']
    assert c.name == 'Second'


def test_store_prefix_level_follows_block():
    """label 里 python: 块的 store. 赋值是运行时来源，不算 init 值"""
    c = chars('define c = Character(x)\n'
              'label a:\n    python:\n        store.x = "Runtime"')['c']
    assert c.name == ''
    c = chars('define c = Character(x)\n'
              'init python:\n    store.x = "Init"')['c']
    assert c.name == 'Init'


# ---- kind 继承 ----

def test_kind_inherits_name_and_dynamic():
    c = chars('define tpl = Character("diegoName", dynamic=True)\n'
              '$ diegoName = "Diego"\n'
              'define role = Character(kind=tpl)\n'
              'define role2 = Character("Static", kind=tpl)\n'
              'define role3 = Character("Static", kind=tpl, dynamic=False)')
    assert c['role'].name == 'Diego' and c['role'].dynamic
    # 名字给了但 dynamic 仍从 kind 继承：字面量被当表达式，解析不出
    assert c['role2'].dynamic and c['role2'].name == ''
    assert not c['role3'].dynamic and c['role3'].name == 'Static'


def test_kind_chain_and_cycle():
    c = chars('define a = Character(kind=b)\n'
              'define b = Character(kind=c)\n'
              'define c = Character("C")')
    assert c['a'].name == 'C' and c['b'].name == 'C'
    d = defs_of('define a = Character(kind=b)\ndefine b = Character(kind=a)')
    assert d['a'].name == '' and d['b'].name == '' and not d['a'].dynamic


def test_explicit_none_does_not_inherit_kind_name():
    c = chars('define tpl = Character("T")\n'
              'define x = Character(None, kind=tpl)')
    assert set(c) == {'tpl'}


# ---- 语句切分边界 ----

def test_pseudo_calls_in_strings_and_comments_ignored():
    c = chars('x = "Character(\\"A\\")"\n'
              '# define y = Character("B")\n'
              'define z = Character("Z")')
    assert set(c) == {'z'} and c['z'].name == 'Z'


def test_calls_inside_containers_ignored():
    src = ('what_if = [\n'
           '    (f"s_{i:02}", Character("Gissell")),\n'
           '    (f"g_{i:02}", Character("[persistent.mcnickname]")),\n'
           ']\n')
    assert chars(src) == {}


def test_local_scope_assignments_skipped():
    c = chars('init python:\n'
              '    def make():\n'
              '        tmp = Character("Local")\n'
              '    bar = Character("Bar")\n'
              '    class K:\n'
              '        attr = Character("Attr")\n')
    assert set(c) == {'bar'}


def test_global_declaration_allows_function_assignment():
    c = chars('init python:\n'
              '    def make():\n'
              '        global g\n'
              '        g = Character("Global")\n')
    assert c['g'].name == 'Global'


def test_attribute_assignment_skipped():
    src = ('class Person:\n'
           '    def __init__(self, name):\n'
           '        self.char = Character("???", # comment with )\n'
           '            what_font = font)\n')
    assert chars(src) == {}


def test_unit_test_paths_skipped():
    assert chars('define e = Character("Eileen")', 'game/unit_test_x.rpy') == {}
    assert chars('define e = Character("Eileen")', 'game/integration_test.rpy') == {}


def test_stray_apostrophe_does_not_swallow_code():
    src = ("# don't worry\n"
           "define e = Character(\"Eileen\")\n"
           "label a:\n"
           "    e \"It's fine.\"\n"
           "define f = Character(\"F\")\n")
    c = chars(src)
    assert c['e'].name == 'Eileen' and c['f'].name == 'F'


# ---- 跨文件解析与目录扫描 ----

def test_cross_file_variable_and_kind():
    d = defs_of('define p = Character("player_name", dynamic=True)\n'
                'define q = Character(kind=p)',
                'default player_name = "Chad"')
    assert d['p'].name == 'Chad'
    assert d['q'].name == 'Chad' and d['q'].dynamic


def test_scan_directory_sorted_and_skips_tl(tmp_path):
    game = tmp_path / 'game'
    (game / 'tl' / 'chinese').mkdir(parents=True)
    (game / 'a_defs.rpy').write_text(
        'define d = Character("diegoName", dynamic=True)\n', encoding='utf-8')
    (game / 'b_values.rpy').write_text(
        'default diegoName = "???"\n$ diegoName = "Diego"\n', encoding='utf-8')
    (game / 'c_ren.py').write_text(
        'extra = Character("Extra")\n', encoding='utf-8')
    (game / 'tl' / 'chinese' / 'x.rpy').write_text(
        'define leak = Character("Leak")\n', encoding='utf-8')
    (game / 'unit_test_x.rpy').write_text(
        'define t = Character("T")\n', encoding='utf-8')
    found = character_defs.scan_directory(game)
    assert [(d.variable, d.name) for d in found] == [('d', 'Diego'),
                                                     ('extra', 'Extra')]
