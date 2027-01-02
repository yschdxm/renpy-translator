# -*- coding: utf-8 -*-
"""_ren.py 显示调用、旧数据规则、控制参数排除和源码定位测试。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from renpy_module_strings import find_module_string_candidates


def _mk_game(tmp_path, files: dict) -> Path:
    root = tmp_path / 'game'
    sub = root / 'game'
    sub.mkdir(parents=True)
    for rel, content in files.items():
        p = sub / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
    return root


def test_ctor_first_positional(tmp_path):
    root = _mk_game(tmp_path, {'goals_ren.py':
        'work_goal = Goal("Work-A-Day", "You learn something every day.",\n'
        '                 "general_work")\n'
        'trait = SerumTrait(name = "Synthetic Hair Bleach", tier = 0)\n'})
    texts = {c.text for c in find_module_string_candidates(str(root))}
    assert 'Work-A-Day' in texts
    assert 'You learn something every day.' in texts  # 第二参数=描述
    assert 'Synthetic Hair Bleach' in texts
    assert 'general_work' not in texts  # 第三参数（键名）不提


def test_display_kwargs(tmp_path):
    root = _mk_game(tmp_path, {'x_ren.py':
        'a = Action("Sleep for the night", req, "sleep_desc",\n'
        '           menu_tooltip = "Too early to sleep")\n'
        'b = Thing(category = "weapons", slot = 3)\n'})
    texts = {c.text for c in find_module_string_candidates(str(root))}
    assert 'Sleep for the night' in texts       # Action 首参
    assert 'sleep_desc' not in texts  # Action 第三位置参数不提（只取首参+次参）
    assert 'Too early to sleep' in texts          # menu_tooltip kwarg
    assert 'weapons' not in texts                 # 非显示 kwarg


def test_string_return_rule(tmp_path):
    root = _mk_game(tmp_path, {'conv_ren.py':
        'def get_obedience_string(amount):\n'
        '    if amount > 100:\n'
        '        return "Respectful"\n'
        '    return "Rebellious"\n'
        'def compute_damage(x):\n'
        '    return "not a string func result"\n'})
    texts = {c.text for c in find_module_string_candidates(str(root))}
    assert 'Respectful' in texts
    assert 'Rebellious' in texts
    assert 'not a string func result' not in texts  # 函数名不含 string/name/title


def test_noise_filtered(tmp_path):
    root = _mk_game(tmp_path, {'y_ren.py':
        'a = Room("gui/icons/room.png", x = 1)\n'
        'b = Clothing("white skin", "Breast region", 1)\n'})
    texts = {c.text for c in find_module_string_candidates(str(root))}
    assert 'gui/icons/room.png' not in texts   # 路径样过滤
    assert 'white skin' in texts


def test_raw_reconstruction_and_positions(tmp_path):
    root = _mk_game(tmp_path, {'z_ren.py':
        'x = Goal("Test Goal", "desc", "key")\n'})
    cands = find_module_string_candidates(str(root))
    c = next(c for c in cands if c.text == 'Test Goal')
    assert c.raw == '"Test Goal"'
    content = (root / 'game' / 'z_ren.py').read_text(encoding='utf-8')
    line = content.split('\n')[c.line - 1]
    assert line[c.col_start:c.col_end] == c.raw  # 坐标精确可定位


def test_dict_keys_and_values(tmp_path):
    """话题映射 dict 的键（话题名）与值（显示短语）都提取"""
    root = _mk_game(tmp_path, {'d_ren.py':
        'topic_phrases = {\n'
        '    "flirting": "flirty talk",\n'
        '    "skirts": "girls in skirts",\n'
        '}\n'})
    texts = {c.text for c in find_module_string_candidates(str(root))}
    assert 'flirting' in texts
    assert 'flirty talk' in texts
    assert 'girls in skirts' in texts


def test_return_string_list(tmp_path):
    """return [ ... ] 的字符串列表（init_list_of_opinions 的观点话题表）"""
    root = _mk_game(tmp_path, {'e_ren.py':
        'def init_list_of_opinions():\n'
        '    return [\n'
        '        "boots",\n'
        '        "flirting",\n'
        '        "classical music",\n'
        '    ]\n'})
    texts = {c.text for c in find_module_string_candidates(str(root))}
    assert 'boots' in texts
    assert 'flirting' in texts
    assert 'classical music' in texts


def test_display_calls_bind_only_visible_arguments(tmp_path):
    source = '''renpy.say("Speaker only", "Hello [player]", name="Voice id")
renpy.say(what="Second line", who="Speaker id")
renpy.notify("saved")
renpy.display_notify(message="New message")
renpy.input("Enter name", "Default value", screen="Input screen")
renpy.input(prompt="Choose [item]", default="Old value", allow="ABC")
renpy.confirm(message="Continue?", title="Screen option")
renpy.translate_string("Original [key]", "Target language")
renpy.translation.translate_string(language="Other language", s="Lookup key")
Text("Panel title", style="Panel style")
Text(text="Panel [value]", scope={"key": "Scope value"})
renpy.text.text.Text(text="Caption")
Notify(message="Done")
Confirm(prompt="Really leave?", yes=Jump(label="Next scene"))
ui.textbutton(label="Next page", clicked=Return("Button result"))
'''
    root = _mk_game(tmp_path, {'ui_ren.py': source})
    rows = find_module_string_candidates(str(root))
    assert [c.text for c in rows] == [
        'Hello [player]', 'Second line', 'saved', 'New message', 'Enter name',
        'Choose [item]', 'Continue?', 'Original [key]', 'Lookup key',
        'Panel title', 'Panel [value]', 'Caption', 'Done', 'Really leave?', 'Next page',
    ]
    assert all(c.table_only and c.kind == 'python' and c.confidence == 'high' for c in rows)
    assert rows == find_module_string_candidates(str(root))
    assert (root / 'game/ui_ren.py').read_text(encoding='utf-8') == source


def test_utf8_columns_and_legacy_interpolation(tmp_path):
    source = r'''说明 = "🍀"; 目标 = Goal("第一项", "Résumé [name]", title='More info')
renpy.say("说话人", 'It\'s [name]\u0021'); Text("確認")
renpy.notify(
    message="次")
'''
    root = _mk_game(tmp_path, {'sub/ui_ren.py': source})
    rows = find_module_string_candidates(str(root))
    assert [c.text for c in rows] == [
        '第一项', 'Résumé [name!t]', 'More info', "It's [name]!", '確認', '次']
    assert [c.table_only for c in rows] == [False] * 3 + [True] * 3
    for c in rows:
        assert c.rel_file == 'sub/ui_ren.py'
        assert source.splitlines()[c.line - 1][c.col_start:c.col_end] == c.raw
    assert rows[3].raw == r"'It\'s [name]\u0021'"


def test_reject_partial_or_dynamic_literals(tmp_path):
    source = r'''Goal("First part " "second part", """Triple quotes""")
Goal("Two lines "
     "joined", r"Raw name")
Text("Merged" "")
Text(text="First " + suffix)
renpy.notify(f"Value {n}")
renpy.input(_("Translated prompt"))
renpy.confirm("Ready %s?" % who)
renpy.say(who, "Welcome {}".format(name))
renpy.notify("gui/notice.png")
renpy.notify("Bad\x00value")
renpy.notify("Bad\ud800value")
renpy.translate_string(s="internal_key")
renpy.say(*args, "Ambiguous argument")
renpy.say(who, "Duplicate positional", what="Duplicate keyword")
Text(text="Valid text")
'''
    root = _mk_game(tmp_path, {'literals_ren.py': source, 'broken_ren.py': 'Goal("Broken"',
                               'tl/skip_ren.py': 'Text("Excluded file")'})
    assert [c.text for c in find_module_string_candidates(str(root))] == ['Valid text']


def test_control_arguments_and_nested_scopes_are_not_display_text(tmp_path):
    source = '''renpy.jump(label="Next scene")
renpy.show(name="Image tag")
renpy.call_screen("Screen name", title="Forwarded title")
Show(name="Screen id", text="Forwarded text")
Call(label="Entry point")
other.notify("Foreign message")
widget.Text(text="Foreign text")
renpy.say("Speaker only", value, text="Control text")
renpy.input(prompt=prompt, default="Default text", name="Input id")
def get_title():
    def compute_state():
        return "Internal state"
    return "Visible title"
def compute_state():
    return "Not a label"
    return ["internal_state", "other_key"]
mapping = {"screen": "Internal screen", "jump": "Jump target", "slot_id": "slot_key"}
screen_names = ["Internal screen", "Another screen"]
items.insert("Index value", "Visible option")
'''
    root = _mk_game(tmp_path, {'logic_ren.py': source})
    assert [c.text for c in find_module_string_candidates(str(root))] == [
        'Visible title', 'Visible option']


def test_control_collections_and_legacy_display_rules(tmp_path):
    source = '''screen_names.append("Extra screen")
labels.insert(0, "Entry point")
file_list = ["Temporary file"]
mapping = {"screen_name": "Screen tag", "image_id": "Image id", "title": "Menu title"}
def get_label_name():
    return "Internal label"
async def get_title():
    return "Visible title"
def unlock_requirement():
    return "Level too low"
topic_names = other_names = ("winter", "rain", "internal_code")
items.append("Extra choice")
pkg.Goal(*args, "Unknown position", description="A description")
'''
    root = _mk_game(tmp_path, {'data_ren.py': source})
    rows = find_module_string_candidates(str(root))
    assert [c.text for c in rows] == [
        'Menu title', 'Visible title', 'Level too low', 'winter', 'rain',
        'Extra choice', 'A description']
    assert all(not c.table_only and c.confidence == 'low' for c in rows)


def test_module_encoding_and_markup_noise(tmp_path):
    source = '\ufeffText("按钮"); renpy.notify("Hello [name]")\n'
    root = _mk_game(tmp_path, {'bom_ren.py': source, 'empty_ren.py': '',
                               'tags_ren.py': '''Text("{b}[count]{/b}")
Text("F12")
Text("K_RETURN")
Text("A")
renpy.confirm("Continue?", **kwargs)
'''})
    (root / 'game/invalid_ren.py').write_bytes(b'Goal("Bad\xff encoding")')
    rows = find_module_string_candidates(str(root))
    assert [c.text for c in rows] == ['按钮', 'Hello [name]']
    for c in rows:
        assert source[c.col_start:c.col_end] == c.raw


def test_module_at_root_and_nested_legacy_data(tmp_path):
    root = _mk_game(tmp_path, {'extra/data_ren.py': '''def action_requirement():
    return "Requires access"
def get_screen_title():
    return "Settings panel"
data = {1: "First heading", **more}
'''})
    (root / 'main_ren.py').write_text(
        'renpy.exports.say(None, what="Message [number]")\n', encoding='utf-8')
    rows = find_module_string_candidates(str(root))
    assert [(c.rel_file, c.text, c.table_only) for c in rows] == [
        ('extra/data_ren.py', 'Requires access', False),
        ('extra/data_ren.py', 'Settings panel', False),
        ('extra/data_ren.py', 'First heading', False),
        ('main_ren.py', 'Message [number]', True),
    ]
