"""仅用合成的屏幕、图层语句验证显示证据和源码位置。"""

import pytest

from display_literals import scan_display_literals


def _scan(source):
    rows = scan_display_literals("game/ui.rpy", "ui.rpy", source)
    locations = []
    for row in rows:
        assert (row.file, row.rel_file) == ("game/ui.rpy", "ui.rpy")
        assert source.splitlines()[row.line - 1][row.col_start:row.col_end] == row.raw
        assert row.hint and row.kind == "screen" and row.confidence == "high"
        assert row.table_only
        locations.append((row.line, row.col_start))
    assert locations == sorted(set(locations))
    return [row.text for row in rows]


@pytest.mark.parametrize("control", ["text", "textbutton", "label", "tooltip"])
def test_loop_direct_and_pure_interpolation(control):
    source = f'''screen panel():
    for caption in ("Go home", 'Next stop', "gui/arrow.png", _("Native text")):
        {control} caption
        {control} "[caption!t]"
    for unused in ["Invisible value"]:
        text "[unused] more"
        if unused == "Switch name":
            action Return(unused)
'''
    # 混合模板自身可翻译，但不能作为直接显示 unused 列的证据。
    assert _scan(source) == ["Go home", "Next stop", "[unused!t] more"]


def test_destructuring_and_column_positions():
    source = '''screen panel():
    for code, (title, info), icon in [
("选项", ("First #1", "Read more"), "file.webp"), # )
("路口", ('Second choice', "Learn more"), "other"),
]:
        if code == "First option":
            add icon
            textbutton "[title]" action Jump(code) tooltip info
    for left, right in (("Internal mode", "Visible side"),):
        label (right)
        text left.upper()
    for row in [("Hidden index", "Indexed caption")]:
        text "[row[1]]"
'''
    assert _scan(source) == [
        "First #1", "Read more", "Second choice", "Learn more", "Visible side",
        "Indexed caption",
    ]


def test_loop_scope_and_invalid_bindings():
    source = '''screen first():
    for item in ["Outer value"]:
        for item in ["Inner value"]:
            text item
    text item
    for item in ["Wrong column"]:
        for item in other_items:
            text item
    for x, y in [("Too few",), ("Too", "Many", "Values")]:
        label y
    for x in ["Logic only"]:
        text (x == "Compare only")
        text "Prefix [x]"
        text "[[x]"
        text (lookup(x))
        button action SetVariable("target", x)
screen second():
    text x
'''
    assert _scan(source) == ["Inner value", "Prefix [x!t]"]


def test_actions_only_bind_rendered_screen_variables_in_same_screen():
    source = '''screen first():
    text "[notice!i]"
    button hovered SetScreenVariable("notice", "Ready [name]") unhovered SetScreenVariable("mode", "Not shown")
    textbutton _("More") action [
        SetScreenVariable("detail", "More information"),
        SetScreenVariable("file", "gui/title.png"),
        SetVariable("notice", "Other namespace"),
        SetScreenVariable("later", "Not here"),
        SetScreenVariable("computed", "Changed value"),
    ]
    tooltip detail
    text file
    if mode == "Some mode":
        text computed.lower()
screen second():
    text later
    for mode in ["On screen"]:
        text mode
'''
    assert _scan(source) == ["Ready [name]", "More information", "On screen"]


def test_confirm_and_text_only_take_message_and_display_text():
    source = '''screen confirm_panel():
    button action Confirm(
        "Really leave?", Jump("Internal label"), Return("Keep playing"))
    key "K_ESCAPE" action If(flag == "Check state",
        Confirm(prompt="Are you sure?", yes=Return("Yes value")), NullAction())
    add Text("Text [value]", style="Some style", color="#abc")
    add Text(text='More text', font="ui.ttf")
    button action Confirm(_("Already marked"), NullAction())
    button action Confirm("Fragment " + name, Jump("Destination"))
    add Text("Prefix " "Suffix")
    add Text("Dynamic {}".format(name))
'''
    assert _scan(source) == ["Really leave?", "Are you sure?", "Text [value]", "More text"]


def test_layer_and_atl():
    source = '''image badge = Text("First layer", style="title")
image splash:
    contains:
        Text("Second layer")
        linear 1.0 alpha 0.0
transform fading:
    Text("Transform caption")
label start:
    show expression Text("Shown [name]") as caption at left
    scene expression Text('New scene') onlayer overlay
    show layer overlay:
        Text("On the layer")
    show text "Title card" at truecenter
    show screen elsewhere("Forwarded value")
'''
    assert _scan(source) == [
        "First layer", "Second layer", "Transform caption", "Shown [name]",
        "New scene", "On the layer", "Title card",
    ]


def test_inline_displayables_and_label_alt():
    source = '''screen options():
    imagebutton idle Text("Resting") hover Text("Point here") action Return("State")
    button:
        background Text("Button background")
        action Confirm("Proceed [name]?", yes=SetScreenVariable("answer", "Agreed"))
    text answer
    textbutton "Pick [name]" action Confirm("Choose [name]?", Jump("Target"))
    text ("Grouped [name]")
    alt "Description [name]"
label story:
    alt "Scene description"
    "alt 'Not a description'"
    if enabled:
        show expression Text(text="Caption #1") as subtitle
'''
    assert _scan(source) == [
        "Resting", "Point here", "Button background", "Proceed [name]?", "Agreed",
        "Pick [name!t]", "Choose [name]?", "Grouped [name]", "Description [name]",
        "Scene description", "Caption #1",
    ]


def test_layered_image_and_short_interpolated_captions_only_on_layers():
    source = '''layeredimage badge:
    group style:
        attribute text:
            Text("Layered caption")
            Text("x [count] ")
            Text("A")
            Text("F1")
            Text("K_ESCAPE")
            Text("[count]")
image counter = Text("y [total]")
label start:
    show expression Text("z [amount]") as count
screen tally():
    add Text("x [count] ")
    text "x [count]"
    textbutton "X" action NullAction()
'''
    assert _scan(source) == ["Layered caption", "x [count] ", "y [total]", "z [amount]"]


def test_negative_and_unbounded_indices():
    huge = "9" * 5000
    source = f'''screen panel():
    for row in [("Hidden key", "Second value", "Last value")]:
        text row[-1]
        label "[row[-2]!t]"
        text row[-4]
        text row[index]
        text row[True]
        text "[row[-99]]"
        text "[row[{huge}]]"
        text "[row[-{huge}]]"
        text row[{huge}]
        text row[-{huge}]
    text "After indices"
'''
    assert _scan(source) == ["Second value", "Last value", "After indices"]


def test_reject_uncertain_calls_and_interpolation():
    source = '''screen options():
    for row in [("Unused", "Selected"), ("Other", "Last")]:
        text "[row[1]!t]"
        text row[1]
        text row[9]
    for item in ["Implicit reference"]:
        text ("[" "item]")
    for a, a in [("First copy", "Second copy")]:
        text a
    for key in ["Only a shortcut"]:
        key key action Return(key)
    text "[rows[index].label!t]"
    textbutton _("Continue") action Confirm(*args, prompt="Expanded prompt")
    action SetScreenVariable(dynamic, "Unknown variable")
    add Text("Duplicate text", text="Other text")
    add Text("file.pdf")
    add Text("Ctrl+S")
    add Text("https://example.invalid/pic.jpg")
    text "Ctrl+Shift+S"
'''
    assert _scan(source) == ["Selected", "Last"]


def test_exact_keys_and_exceptions_to_noise_filter():
    source = r'''screen panel():
    text"Hello [name]"
    textbutton'@team Please read this' action NullAction() alt "Read the notice"
    alt "Descriptive label"
    text "Visit https://example.invalid/help for help"
    text "@team"
    text "https://example.invalid/help"
    text "返"
    text "A"
    textbutton "X" action NullAction()
    text "F1"
    text "K_RETURN"
    text "ctrl_K_a"
    text "ui_internal_id"
    text "#ff9933"
    text "files/test.AVIF"
    text "[only]"
    text "{b}[value]{/b}"
    text "Read \"this\" now"
    text "Use [name!t]"
    text "Bad \q escape"
'''
    assert _scan(source) == [
        "Hello [name!t]", "@team Please read this", "Read the notice", "Descriptive label",
        "Visit https://example.invalid/help for help", "返", 'Read "this" now', "Use [name!t]",
    ]


def test_ignore_non_display_contexts_and_malformed_expressions():
    source = """# screen fake():
label story:
    'show expression Text("Dialogue snippet")'
    narrator 'action Confirm("Question", NullAction())'
    "text 'False caption'"
    '''Example
    show expression Text("Inside triple quotes")
    '''
screen menu_test():
    # alt "Comment"
    if Text("Condition call") == "Only checking":
        pass
    button action Return("Logic value") sensitive state == "Not a caption"
    button action SetVariable("key", "Action argument")
    button action Function(fn, "Function argument")
    key "K_A" action Jump("Some location")
    text ("Not visible" == state)
    text "String fragment" + title
    text "Formatted %s" % value
    text _("Wrapped text")
    text f"String {name}"
    text "Internal value" if ready else "Other branch"
    python:
        text = "Python string"
        for opt in ["Not a screen loop"]:
            print(opt)
    add Text(, "Broken call")
    text"After error"
"""
    assert _scan(source) == ["After error"]
    assert _scan("") == []
    assert _scan('screen broken():\n    add Text("Incomplete"') == []
