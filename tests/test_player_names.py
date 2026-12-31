"""只执行合成脚本生成的助手，核对游戏中的值与显示值。"""
import textwrap
from types import SimpleNamespace

import pytest

from services.game_export import _py_ustr
from services.player_names import PlayerNames


def prepare(path, script, translations=None, dropped=()):
    main = path / 'main.rpy'
    main.write_text(script, encoding='utf8')
    plan = PlayerNames()
    log = []
    plan.prepare(path, {'River': '江'} if translations is None else translations,
                 set(dropped), log.append, lambda: None)
    plan.display('[name] [first] [last]')
    plan.apply(path)
    return plan, main.read_text(encoding='utf8'), log


def runtime(plan):
    env = dict(renpy=SimpleNamespace(store=SimpleNamespace()),
               _preferences=SimpleNamespace(language='chinese'))
    code = plan.helpers('chinese', _py_ustr, lambda _: None)
    exec(textwrap.dedent(code.split('translate chinese strings:')[0]), env)
    return env


@pytest.mark.parametrize('answer,expected', [
    ('', '江'), ('   ', '江'), ('River', 'River'), (' River ', 'River'),
    ('Custom', 'Custom'), ('Save', 'Save'),
])
@pytest.mark.parametrize('body', [
    '''name = renpy.input("姓名 #1").strip() or "River"  # one''',
    '''name = renpy.input("姓名 #1")  # one
name = name.strip()
if not name:
    name = "River"''',
    '''name = renpy.input("姓名 #1").strip()  # one
if name == "":
    name = "River"''',
])
def test_runtime_preserves_value_and_tracks_choice(tmp_path, answer, expected, body):
    script = 'label start:\n    python:\n' + textwrap.indent(body, '        ') + '\n'
    plan, result, _ = prepare(tmp_path, script)
    assert result.count('\n') == script.count('\n') and '  # one' in result
    env = runtime(plan)
    calls = []
    env['renpy'].input = lambda prompt: calls.append(prompt) or answer
    store = env['renpy'].store
    exec(textwrap.dedent(result.split('python:\n')[1]), env, vars(store))
    assert calls == ['姓名 #1']
    assert store.name == (answer.strip() or 'River')
    assert env['rt_player_names'].name == expected
    env['_preferences'].language = None
    assert env['rt_player_names'].name == store.name
    env['_preferences'].language = 'chinese'
    assert env['rt_player_names'].name == expected
    store.name = 'Changed'
    assert env['rt_player_names'].name == 'Changed'


def test_old_save_missing_marker_and_independent_fields(tmp_path):
    plan, result, log = prepare(tmp_path, '''label start:
    $ first = renpy.input("Name")
    if not first:
        $ first = "River"
    $ last = renpy.input("Family") or "Hill"
''', {'River':'江', 'Hill':'山'})
    assert 'rt_player_default_first' in result and 'rt_player_default_last' in result
    env = runtime(plan)
    store = env['renpy'].store
    store.first, store.last = 'River', 'Custom'
    assert (env['rt_player_names'].first, env['rt_player_names'].last) == ('江', 'Custom')
    assert not hasattr(store, 'rt_player_default_first')
    assert plan.display('[[first] [first!tq] [first] [last] [last[0]] [other!t] [n:.1f]') == (
        '[[first] [rt_player_names.first!q] [rt_player_names.first] [rt_player_names.last] '
        '[last[0]] [other!t] [n:.1f]')
    assert plan.display('plain') == 'plain'
    assert not plan.protects('[[first] [last[0]]')
    assert plan.protects('Name [first!q]')
    plan.templates.update({'[first]', '[last] [item]'})
    plan.existing.add('[first]')
    helpers = plan.helpers('chinese', _py_ustr, log.append)
    assert 'old "[first]"' not in helpers
    assert 'new "[rt_player_names.last] [item!t]"' in helpers


@pytest.mark.parametrize('extra', [
    'screen badge(name):\n    text name',
    'screen badge():\n    default name = "NPC"\n    text "[name]"',
    'screen badge():\n    $ name = "NPC"\n    text "[name]"',
    'screen badge():\n    $ title, name = ("Dr", "NPC")\n    text "[name]"',
    'label rename:\n    $ name = (renpy.input("Rename"))',
    'screen edit():\n    input value VariableInputValue("name")',
    'screen badge():\n    for name in names:\n        text name',
    'define rt_player_choice = 1',
    'label more:\n    $ name = renpy.input("Other") or "Stone"',
    'label more:\n    $ name = renpy.input("Other")',
])
def test_ambiguous_scope_no_runtime_changes(tmp_path, extra):
    src = 'label start:\n    $ name = renpy.input("Name") or "River"\n' + extra
    plan, result, logs = prepare(tmp_path, src)
    assert src == result and not plan.keep and '不确定' in logs[0]
    assert plan.display('[name!t]') == '[name]'
    assert plan.helpers('chinese', _py_ustr, logs.append) == ''


@pytest.mark.parametrize('statement', [
    'name = renpy.input("Text") or variable',
    'name = renpy.input("Text") or "[expr]"',
    'name = renpy.input("Text") or 45',
    'name = renpy.input("Text").strip("v") or "River"',
    'name = renpy.input("Text").upper() or "River"',
    'name = renpy.input("Text") or "River"; x = 2',
    'name = renpy.input("Text")\n        if name:\n            name = "River"',
    'name = renpy.input("Text")\n        if not name:\n            other = "River"',
    'name = renpy.input("Text")\n        if not name:\n            name = func()',
    'name = renpy.input("Text"\n        ) or "River"',
    'def f():\n            name = renpy.input("Text") or "River"',
    '"""name = renpy.input("Text") or "River" """',
    '# name = renpy.input("Text") or "River"',
    'name = renpy.input("Text")',
    'name = renpy.input("Text", !)',
])
def test_ignore_unproven_source(tmp_path, statement):
    src = 'label start:\n    python:\n        ' + statement
    plan, result, _ = prepare(tmp_path, src)
    assert src == result and not plan.names and not plan.keep


def test_missing_unsafe_and_dropped(tmp_path):
    src = 'label start:\n    $ first = renpy.input("Name") or "River"'
    for translations, dropped in (({}, ()), ({'River': '[x]'}, ()), (None, ('game/main.rpy',))):
        plan, result, log = prepare(tmp_path, src, translations, dropped)
        assert src == result and not plan.keep and '默认姓名' in log[0]
    assert prepare(tmp_path, src, {'River': 'River'})[1] == src
    plan, _, logs = prepare(tmp_path, src)
    plan.shown.clear()
    plan.helpers('chinese', _py_ustr, logs.append)
    assert any('未找到' in s for s in logs)


def test_protected_ui_alias_still_works_without_a_default_translation(tmp_path):
    src = 'label start:\n    $ name = renpy.input("Name") or "River"'
    plan, result, logs = prepare(tmp_path, src, {})
    plan.templates.add('Hello [name]')
    plan.aliases['Hello [name!t]'] = plan.display('你好 [name!t]')
    code = plan.helpers('chinese', _py_ustr, logs.append)
    assert 'old "Hello [name]"\n    new "你好 [name]"' in code
    assert 'rt_player_' not in code and result == src


def test_preflight_skips_untranslated_rows(tmp_path):
    from services.player_names import player_name_warnings
    (tmp_path / 'start.rpy').write_text(
        'label start:\n    $ name = renpy.input("Name") or "River"', encoding='utf-8')
    rows = [('ui', dict(original_text='River', translated_text='江', is_translated=0)),
            ('dialogue', dict(original_text='Hi [name]', translated_text='你好 [name]', is_translated=1))]
    target = dict(directory='cn', layer='chinese')
    tl = tmp_path / 'tl/cn/main.rpy'
    tl.parent.mkdir(parents=True)
    tl.write_text('translate chinese start_123:\n    "Hi [name]"\n', encoding='utf8')
    assert player_name_warnings(tmp_path, rows, [], set(), target) == ['name']
    rows[0][1]['is_translated'] = 1
    assert player_name_warnings(tmp_path, rows, [], set(), target) == []


def test_input_does_not_depend_on_loading_the_target_language(tmp_path):
    plan, result, _ = prepare(tmp_path, 'label start:\n    $ name = renpy.input("Name") or "River"')
    ns = {'renpy': SimpleNamespace(input=lambda prompt: '')}
    exec(result.split('$ ')[1], ns)
    assert ns['name'] == 'River' and ns['rt_player_default_name'] is True


def test_dynamic_character_expression_used_in_logic_is_not_replaced(tmp_path):
    src = '''define p = DynamicCharacter("name")
label start:
    $ name = renpy.input("Name") or "River"
    $ raw = getattr(renpy.store, p.name)
'''
    plan, _, logs = prepare(tmp_path, src)
    assert 'p.name =' not in plan.helpers('chinese', _py_ustr, logs.append)
    assert 'name' in plan.unresolved


def test_purged_rollback_input_preserves_python_node(tmp_path):
    src = '''label start:
    $ renpy.block_rollback(purge=True)
    $ name = renpy.input("Name") or "River"'''
    plan, result, logs = prepare(tmp_path, src)
    assert src == result and 'name' in plan.unresolved
