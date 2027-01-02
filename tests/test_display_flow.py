"""Custom display paths, independent of names, game versions and languages."""
from embedded_strings import find_candidates
from usage_rules import UsageAnalyzer, decide_apply_path, KEEP


def scan(tmp_path, script, ui=""):
    root = tmp_path / "game"
    root.mkdir(exist_ok=True)
    (root / "main.rpy").write_text(script, encoding="utf8")
    (root / "controls.rpy").write_text(ui, encoding="utf8")
    found = find_candidates(str(tmp_path))
    for c in found:
        src = (root / c.rel_file).read_text(encoding="utf8").splitlines()
        assert src[c.line - 1][c.col_start:c.col_end] == c.raw
    return found


def test_cross_file_forwarding_and_logic(tmp_path):
    rows = scan(tmp_path, '''
label start:
    call dispatch("River", "Arriving at dusk.", "internalKey", "dock", "gui/icon.png") from _call_test
    call dispatch(
        tag="unused", name="Cat", body='Ready #1', target="other", icon="gui/nav.png")
    call screen options("Take the boat", "dock", "Stay here", "return")
''', '''
label dispatch(name, body, tag, target, icon):
    if name.lower() == "control":
        pass
    show screen bubble(body, name, icon)
    jump expression target

screen bubble(msg, sender, image):
    add image
    use card(sender, note=msg)

screen card(person, note):
    text person style "sender_style"
    text note

screen options(left, target1, right, target2):
    textbutton "[left]" action Jump(target1)
    textbutton "[right!t]" action Jump(target2)
''')
    assert {c.text for c in rows} == {"River", "Arriving at dusk.", "Cat", "Ready #1",
                                      "Take the boat", "Stay here"}
    UsageAnalyzer(str(tmp_path / "game")).classify_all(rows)
    for c in rows:
        assert c.table_only
        c.static_fragment = True
        c.ai_apply = "wrap"
        assert decide_apply_path(c) == "table"
    assert next(c for c in rows if c.text == "Ready #1").static_verdict == KEEP


def test_translate_alias_actions_and_cycle(tmp_path):
    rows = scan(tmp_path, '''
label origin:
    call title_card("Several days later", "private")
    call cycle("See you later")
    show screen line(body="hello")
    call screen line(_("Already covered"))
screen controls():
    textbutton _("Start") action Show("line", body="Test message")
    textbutton _("Start") action Call("title_card", "Before sunset", "hidden")
    textbutton _("Start") action ShowTransient("line", "A visitor")
''', '''
label title_card(value, ignored):
    $ translated = renpy.translate_string(value)
    show screen line(translated)
label cycle(txt):
    call cycle(txt)
    call screen line(txt)
screen line(body):
    text body
''')
    assert {r.text for r in rows} == {"Several days later", "See you later", "hello",
                                     "Test message", "Before sunset", "A visitor"}


def test_no_unproven_or_ambiguous_edges(tmp_path):
    rows = scan(tmp_path, '''
label origin:
    call dead("An image name")
    call ambiguous("Not safe")
    call unknown("Not here")
    call screen hidden("Hidden by assignment")
    show screen detail(*stuff, "Unknown binding")
    show screen detail("Missing " + flag)
    show screen detail("assets/pic.png")
    show screen detail("skip", key="bad")
    call screen detail("two", body="duplicate")
    call screen detail("ignored", **kwargs)
    call screen detail("one" "two")
    call screen detail("invalid"
    "call screen detail('Not code')"
    # call screen detail("Another fake")
    call screen detail("Real title")
''','''
label dead(key):
    show expression key
    call dead(key)
label ambiguous(x):
    show screen detail(x)
label ambiguous(x):
    pass
screen hidden(key):
    $ key = other
    text key
screen detail(body):
    text body
''')
    assert [r.text for r in rows] == ["Real title"]


def test_only_visible_branches(tmp_path):
    rows = scan(tmp_path, '''
screen controls():
    textbutton ("Take it" if route == "PrivateRoute" else "Walk away") action Jump("SomeLabel") style "ButtonStyle"
    text ("Title" if unlocked else _("Hidden")) color "#abc"
    textbutton ("Open" if enabled else "Close") action SetVariable("some_key", "LogicValue")
''')
    assert {r.text for r in rows} == {"Take it", "Walk away", "Title", "Open", "Close"}


def test_persisted_lookup_keeps_logic_and_exact_export_key(tmp_path):
    import asyncio
    import shutil
    from contextlib import closing
    from db import ProjectDatabase
    from logger import TranslationLogger
    from services.embedded_pipeline import EmbeddedPipeline
    from services.game_export import GameExporter

    proj = tmp_path / "project"
    game = proj / "game/game"
    game.mkdir(parents=True)
    src = '''label start:
    call screen notice("Welcome [pilot]", "Dock [index]")
screen notice(message, key):
    text message
    textbutton _("Back") action Jump("Dock [index]")
    if message == "Welcome [pilot]":
        pass
'''
    (game / "ui.rpy").write_text(src, encoding="utf8")
    path = str(proj / "project.db")
    logger = TranslationLogger()
    with closing(ProjectDatabase(path)) as db:
        pipe = EmbeddedPipeline(db, None, str(proj), None, logger)
        rows = asyncio.run(pipe.scan_and_merge())
        assert [r["candidate"].text for r in rows] == ["Welcome [pilot]"]
        asyncio.run(pipe.screen_undecided(rows, skip_ai_prescreen=True))
        rid = rows[0]["id"]
        assert db.get_embedded_candidate(rid)["ai_danger"]
        db.update_embedded_ai(rid, 1, "test", apply_path="wrap")
        db.update_embedded_apply_paths({rid: "wrap"})
    with closing(ProjectDatabase(path)) as db:
        pipe = EmbeddedPipeline(db, None, str(proj), None, logger)
        saved = pipe.saved_row(db.get_embedded_candidate(rid))
        assert saved["candidate"].table_only
        assert saved["apply_path"] == "table"
        result = asyncio.run(pipe.apply_selection([saved], [saved]))
        assert result["inserted"] == 1
        item, = db.get_all_ui_texts()
        db.update_ui_text(item["id"], "欢迎 [pilot]")
        assert asyncio.run(pipe.scan_and_merge()) == []
        assert db.get_all_ui_texts()[0]["translated_text"] == "欢迎 [pilot]"
        assert not db.get_marked_embedded()
        out = tmp_path / "copy"
        shutil.copytree(proj / "game", out)
        ex = GameExporter(None, db, logger)
        ex._apply_ttag_literals(out, print)
        ex._sweep_ttag(out, print)
        tl = out / "game/tl/chinese"
        ex._fill_strings(tl, ex.build_translation_dict())
        assert (out / "game/ui.rpy").read_text(encoding="utf8") == src
        data = (tl / "zz_embedded.rpy").read_text(encoding="utf8")
        assert 'old "Welcome [pilot]"' in data and 'new "欢迎 [pilot!t]"' in data
        assert (game / "ui.rpy").read_text(encoding="utf8") == src


def test_parameters_stop_at_reassignment_and_logic_only_lookup(tmp_path):
    rows = scan(tmp_path, '''label start:
    show screen overview("Active chapter", "Hidden setting", "Internal label")
    call delayed("Morning shift")
    call screen flag("Never shown")
    call screen direct("Evening shift")
    call screen alternate("Assigned twice")
    call screen choose("Wrong field")
    call screen showit("Early", selection="Title text")
    call screen greet("Change schedule")
''','''
screen overview(title, flag, code):
    $ copy = title
    text copy
    $ status = renpy.translate_string(flag)
    if status == "internal":
        pass
    text code.upper()
label delayed(msg):
    $ header = renpy.translate_string(msg)
    $ first, sep, last = header.partition(" - ")
    show screen direct(first)
screen direct(t):
    text t
screen flag(identifier):
    text (identifier == "hidden")
screen alternate(value):
    $ duplicate = value
    $ duplicate = source
    text duplicate
screen choose(row):
    for row, column in pairs:
        text row
screen showit(internal, *, selection):
    text selection
screen greet(topic):
    text renpy.translate_string(topic)
''')
    assert {r.text for r in rows} == {"Active chapter", "Morning shift", "Evening shift",
                                     "Title text", "Change schedule"}
    UsageAnalyzer(str(tmp_path / 'game')).classify_all(rows)
    assert all(r.static_verdict == KEEP for r in rows)


def test_non_code_and_surrogates(tmp_path):
    rows = scan(tmp_path, r'''label start:
    "text 'Fake message'"
    "Narration with textbutton 'Not a button'"
    call screen line("A broken escape \ud800")
    call screen line("正常 #1")
    call screen line("真实", **cfg)
screen line(body):
    text body
    textbutton "Open" action Jump("text 'Fake target'")
''')
    assert [r.text for r in rows] == ["正常 #1", "Open"]


def test_python_control_escape_exact_key(tmp_path):
    import ast
    from services.embedded_table import write_strings_table
    from tl_parser import parse_translation_files
    rows = scan(tmp_path, r'''init python:
    help_text = ["Start from the \vertical tab here.", "C:\videos\large", "ui\button.png"]
''')
    assert len(rows) == 1
    c = rows[0]
    assert c.table_only and c.text == ast.literal_eval(c.raw)
    UsageAnalyzer(str(tmp_path / "game")).classify_all(rows)
    assert c.static_danger and c.static_verdict != KEEP
    tl = tmp_path / 'game/tl/chinese'
    path = write_strings_table(tl, [dict(text=c.text, file=c.rel_file, line=c.line)], 'chinese')
    line = next(x for x in path.read_text(encoding='utf8').splitlines() if 'old "' in x)
    assert ast.literal_eval(line.strip()[4:]) == c.text
    data = parse_translation_files(tl, str(tmp_path))
    assert data['ui_texts'][0]['original_text'] == r'Start from the \vertical tab here.'


def test_relay_never_uses_future_or_conditional_assignment(tmp_path):
    rows = scan(tmp_path, '''label start:
    call relay("Wrong destination")
    call maybe("No proof")
label relay(key):
    call screen card(caption)
    $ caption = key
    jump expression key
label maybe(key):
    if flag:
        $ local = key
    call screen card(local)
screen card(body):
    text body
''')
    assert not rows


def test_group_preserves_exact_key_and_module_interpolation(tmp_path):
    from contextlib import closing
    from db import ProjectDatabase
    from services.game_export import GameExporter
    from services.embedded_table import regen_embedded_table

    game = tmp_path / 'game'
    game.mkdir()
    src = '''screen panel():
    textbutton "Welcome [pilot]" action Show("card", body="Welcome [pilot]")
screen card(body):
    text body
'''
    (game / 'menu.rpy').write_text(src, encoding='utf8')
    (game / 'extra.rpym').write_text('screen module_panel():\n    text "Ready [pilot]"\n', encoding='utf8')
    with closing(ProjectDatabase(str(tmp_path / 'project.db'))) as db:
        rows = db.merge_embedded_candidates(find_candidates(str(tmp_path)))
        db.set_embedded_status([r['id'] for r in rows], 'marked')
        assert regen_embedded_table(db, tmp_path) == 2
        ex = GameExporter(None, db, None)
        ex._sweep_ttag(tmp_path, print)
        old = (game / 'tl/chinese/zz_embedded.rpy').read_text(encoding='utf8')
        assert 'old "Welcome [pilot]"' in old
        assert (game / 'menu.rpy').read_text(encoding='utf8') == src
        module = (game / 'extra.rpym').read_text(encoding='utf8')
        key = module.split("text ")[1].strip()
        assert "old " + key in old


def test_updated_template_cannot_relocate_into_control_argument(tmp_path):
    from fstring_strings import find_fstring_candidates, transform_fstring_literals
    source = '''label start:
    $ renpy.notify(
        f"Area {index}")
'''
    path = tmp_path / 'script.rpy'
    path.write_text(source, encoding='utf8')
    row, = find_fstring_candidates(str(tmp_path))
    assert row.kind == 'fstring'
    for changed in (source.replace('notify', 'jump'), 'label start:\n    pass\n' + source * 2):
        path.write_text(changed, encoding='utf8')
        assert transform_fstring_literals([dict(vars(row), id=3)], str(tmp_path)) == (0, [], [3])
        assert path.read_text(encoding='utf8') == changed


def test_screen_fragments_and_module_usage(tmp_path):
    from source_tree import SourceTree
    from fstring_strings import find_fstring_candidates
    rows = scan(tmp_path, '''screen board():
    text "Score: " + str(score) + " points left" style "StatusStyle"
    textbutton "Result " + data["Internal key"] action Jump("Internal route")
    text ("Prefix " + name + " middle " + str(value))
''')
    assert {r.text for r in rows} == {"Score: ", " points left", "Result ", "Prefix ", " middle "}
    UsageAnalyzer(str(tmp_path / "game")).classify_all(rows)
    assert all(decide_apply_path(r) == "wrap" for r in rows)
    module = tmp_path / "game/card.rpym"
    module.write_text('screen card():\n    text f"Rank {rank}"\n', encoding="utf8")
    assert "card.rpym" in SourceTree(tmp_path / "game").as_dict()
    assert "card.rpym" in UsageAnalyzer(str(tmp_path / "game")).files
    assert [r.rel_file for r in find_fstring_candidates(str(tmp_path))] == ["card.rpym"]


def test_reject_condition_as_display_sink(tmp_path):
    rows = scan(tmp_path, '''label start:
    call screen panel("Internal choice", "Private flag")
screen panel(key, flag):
    text renpy.translate_string(key) == other
    text "[flag]" + suffix
''')
    assert not rows


def test_stale_screen_marks_do_not_follow_literals_into_actions(tmp_path):
    from contextlib import closing
    from db import ProjectDatabase
    from services.game_export import GameExporter
    rows = scan(tmp_path, '''screen board():
    text "Menu [index]"
    text ("Branch " + str(route))
''')
    path = tmp_path / "game/main.rpy"
    changed = '''screen board():
    textbutton _("Go") action Jump("Menu [index]")
    textbutton _("Go") action Jump("Branch " + str(route))
'''
    with closing(ProjectDatabase(str(tmp_path / "db.sqlite"))) as db:
        first, second = db.merge_embedded_candidates(rows)
        db.update_embedded_apply_paths({first["id"]: "table", second["id"]: "wrap"})
        db.set_embedded_status([first["id"], second["id"]], "marked")
        path.write_text(changed, encoding="utf8")
        ex = GameExporter(None, db, None)
        ex._apply_ttag_literals(tmp_path, print)
        ex._apply_marked_wraps(tmp_path, print)
        ex._sweep_ttag(tmp_path, print)
        assert path.read_text(encoding="utf8") == changed


def test_unverified_defaults_cannot_change_a_jump(tmp_path):
    rows = scan(tmp_path, '''screen panel(title="Card [level]", route="Next Route"):
    text title
    textbutton _("Go") action Jump(route)
''')
    assert {c.text for c in rows} == {"Card [level]", "Next Route"}
    UsageAnalyzer(str(tmp_path / "game")).classify_all(rows)
    for c in rows:
        c.ai_apply = "wrap"
        assert c.static_verdict != KEEP and decide_apply_path(c) == "table"


def test_check_current_screen_role_before_rewriting():
    from embedded_strings import is_rewrite_site
    row = dict(raw='"Caption"', kind='screen')
    def check(line):
        return is_rewrite_site(row, line, line.index(row['raw']))
    assert check('    text "Caption"')
    assert check('    action Notify("Caption")')
    assert check('    text ("Caption" if ok else body)')
    assert check('    text name + "Caption"')
    assert not check('    action SetVariable("Caption", value)')
    assert not check('    text other # "Caption"')
    assert not check('    text _("Caption")')
    assert not check('    text f"Caption"')
    assert not check('    text ("Visible" if key == "Caption" else label)')
    assert not check('screen board(route="Caption"):')
