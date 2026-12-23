"""项目目标语言参数化导出与自愈测试（非简中语言 + layer/directory 分离 + 混层保护）。"""
import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from services.export_healer import ExportHealer  # noqa: E402
from services.game_export import (  # noqa: E402
    GameExporter,
    _effective_entry_rows,
    dedupe_string_tables,
    iter_markup_issues,
)


class FakeDB:
    def __init__(self, meta=None, characters=None, dialogues=None, ui_texts=None,
                 glossary=None, marked=None):
        self.meta = dict(meta or {})
        self.characters = list(characters or [])
        self.dialogues = list(dialogues or [])
        self.ui_texts = list(ui_texts or [])
        self.glossary = dict(glossary or {})
        self.marked = list(marked or [])

    def get_meta(self, key, default=''):
        return self.meta.get(key, default)

    def set_meta(self, key, value):
        self.meta[key] = value

    def get_characters(self):
        return list(self.characters)

    def get_glossary(self):
        return dict(self.glossary)

    def get_all_dialogues(self):
        return list(self.dialogues)

    def get_all_ui_texts(self):
        return list(self.ui_texts)

    def iter_translated_pairs(self):
        pairs = []
        for rows in (self.dialogues, self.ui_texts):
            for r in rows:
                if r.get('is_translated') and r.get('translated_text'):
                    pairs.append((r['original_text'], r['translated_text']))
        return pairs

    def get_marked_embedded(self, apply_path=None):
        return [r for r in self.marked if apply_path is None or r.get('apply_path') == apply_path]

    def get_table_marked_embedded(self):
        return []

    def get_tl_layer_summary(self):
        return {'has_multiple_layers': False, 'layers': []}

    def find_dialogue_by_original(self, orig, tl_language=None):
        for r in self.dialogues:
            if r['original_text'] == orig and (tl_language is None or r.get('tl_language') == tl_language):
                return r
        return None

    def update_dialogue(self, row_id, new_text):
        for r in self.dialogues:
            if r.get('id') == row_id:
                r['translated_text'] = new_text
                r['is_translated'] = bool(new_text)


TEMPLATE_PREFERENCES = '''screen preferences():
    tag menu
    use game_menu(_("Preferences"), scroll="viewport"):
        vbox:
            hbox:
                style_prefix "check"
                label _("Skip")

            null height (4 * gui.pref_spacing)

            hbox:
                style_prefix "slider"
                bar value Preference("text speed")
'''


def _exporter(meta=None, **db_kwargs):
    exp = object.__new__(GameExporter)
    exp.db = FakeDB(meta=meta, **db_kwargs)
    exp.logger = SimpleNamespace(error=lambda *a, **k: None, info=lambda *a, **k: None)
    exp._cancel_event = None
    exp._blocked = []
    exp._extract_miss = []
    exp._override_conflicts = []
    return exp


class TestJapaneseTarget:
    META = {
        'translation_target_locale': 'ja',
        'tl_target_language': 'japanese',
        'tl_target_dir': 'japanese',
    }

    def test_dedupe_japanese_preserves_other_layer(self, tmp_path):
        tl = tmp_path / 'game' / 'tl' / 'japanese'
        tl.mkdir(parents=True)
        other_block = (
            'translate chinese strings:\n'
            '    old "Play"\n'
            '    new "开始"\n'
            '    old "Play"\n'
            '    new ""\n'
        )
        (tl / 'ui.rpy').write_text(
            other_block
            + '\ntranslate japanese strings:\n'
            '    old "Play"\n'
            '    new "プレイ"\n'
            '    old "Quit"\n'
            '    new "終了"\n',
            encoding='utf-8',
        )
        (tl / 'zz_embedded.rpy').write_text(
            'translate japanese strings:\n'
            '    old "Play"\n'
            '    new "重複"\n',
            encoding='utf-8',
        )
        logs = []
        cleaned = dedupe_string_tables(
            tmp_path, logs.append, target_language='japanese', target_dir='japanese'
        )
        assert cleaned == 1
        ui_text = (tl / 'ui.rpy').read_text(encoding='utf-8')
        assert other_block in ui_text
        zz_text = (tl / 'zz_embedded.rpy').read_text(encoding='utf-8')
        assert 'old "Play"' not in zz_text
        assert 'translate japanese strings:' not in zz_text

    def test_sweep_ttag_only_touches_target_layer(self, tmp_path):
        exp = _exporter(self.META)
        tl = tmp_path / 'game' / 'tl' / 'japanese'
        tl.mkdir(parents=True)
        other_block = 'translate chinese strings:\n    old "Hi [name]"\n    new ""\n'
        (tl / 'ui.rpy').write_text(
            other_block
            + 'translate japanese strings:\n    old "Hi [name]"\n    new ""\n',
            encoding='utf-8',
        )
        exp._sweep_ttag(tmp_path, lambda _: None)
        content = (tl / 'ui.rpy').read_text(encoding='utf-8')
        assert other_block in content
        assert 'translate japanese strings:\n    old "Hi [name!t]"' in content

    def test_write_character_names_japanese(self, tmp_path):
        game = tmp_path / 'game'
        game.mkdir(parents=True)
        (game / 'chars.rpy').write_text('define alice = Character("Alice")\n', encoding='utf-8')
        exp = _exporter(
            self.META,
            characters=[{'variable': 'alice', 'display_name': 'Alice', 'cn_name': 'アリス'}],
        )
        count = exp._write_character_names(tmp_path, lambda _: None)
        assert count == 1
        out = game / 'tl' / 'japanese' / 'zz_char_names.rpy'
        assert out.is_file()
        content = out.read_text(encoding='utf-8')
        assert 'translate japanese python:' in content
        assert 'alice.name = "アリス"' in content
        assert 'translate None python:' in content
        assert 'alice.name = "Alice"' in content

    def test_float_button_uses_original_and_native(self, tmp_path):
        exp = _exporter(self.META)
        (tmp_path / 'game').mkdir(parents=True)
        logs = []
        exp._add_language_float(tmp_path, logs.append)
        out = tmp_path / 'game' / 'tl' / 'japanese' / 'zz_rt_language.rpy'
        assert out.is_file()
        content = out.read_text(encoding='utf-8')
        assert 'textbutton "原版" action Language(None):' in content
        assert 'textbutton "日本語" action Language("japanese"):' in content
        assert 'Language("chinese")' not in content

    def test_inline_selector_uses_original_and_native_and_is_idempotent(self, tmp_path):
        exp = _exporter(self.META)
        game = tmp_path / 'game'
        game.mkdir(parents=True)
        screens = game / 'screens.rpy'
        screens.write_text(TEMPLATE_PREFERENCES, encoding='utf-8')
        logs = []
        exp._add_language_selector(tmp_path, logs.append)
        exp._add_language_selector(tmp_path, logs.append)
        content = screens.read_text(encoding='utf-8')
        assert 'textbutton "原版" action Language(None)' in content
        assert 'textbutton "日本語" action Language("japanese")' in content
        assert content.count('Language("japanese")') == 1

    def test_default_language_and_helpers_japanese(self, tmp_path):
        exp = _exporter(self.META)
        tl = tmp_path / 'game' / 'tl' / 'japanese'
        tl.mkdir(parents=True)
        common = tl / 'common.rpy'
        common.write_text('translate japanese strings:\n    old "OK"\n    new "OK"\n', encoding='utf-8')
        logs = []
        exp._set_default_language(tmp_path, logs.append)
        content = common.read_text(encoding='utf-8')
        assert '_preferences.language = "japanese"' in content
        exp._write_rt_helpers(tmp_path, logs.append)
        assert (tl / 'zz_rt_helpers.rpy').is_file()


class TestTraditionalChineseLabels:
    def test_zh_hant_uses_original_and_native(self, tmp_path):
        meta = {
            'translation_target_locale': 'zh-Hant',
            'tl_target_language': 'tchinese',
            'tl_target_dir': 'tchinese',
        }
        exp = _exporter(meta)
        game = tmp_path / 'game'
        game.mkdir(parents=True)
        (game / 'screens.rpy').write_text(TEMPLATE_PREFERENCES, encoding='utf-8')
        exp._add_language_float(tmp_path, lambda _: None)
        exp._add_language_selector(tmp_path, lambda _: None)
        flt = (game / 'tl' / 'tchinese' / 'zz_rt_language.rpy').read_text(encoding='utf-8')
        scr = (game / 'screens.rpy').read_text(encoding='utf-8')
        assert 'textbutton "原版" action Language(None):' in flt
        assert 'textbutton "繁體中文" action Language("tchinese"):' in flt
        assert 'textbutton "原版" action Language(None)' in scr
        assert 'textbutton "繁體中文" action Language("tchinese")' in scr


class TestSeparatedLayerAndDirectory:
    """旧库 tl_target_language='Chinese' 与 tl_target_dir='chinese' 分离。"""

    META = {
        'tl_target_language': 'Chinese',
        'tl_target_dir': 'chinese',
    }

    def test_dedupe_respects_dir_and_layer_separately(self, tmp_path):
        tl = tmp_path / 'game' / 'tl' / 'chinese'
        tl.mkdir(parents=True)
        lower_block = (
            'translate chinese strings:\n'
            '    old "Play"\n'
            '    new "保留"\n'
            '    old "Play"\n'
            '    new "重复保留"\n'
        )
        (tl / 'ui.rpy').write_text(
            lower_block
            + '\ntranslate Chinese strings:\n'
            '    old "Play"\n'
            '    new "開始"\n',
            encoding='utf-8',
        )
        (tl / 'zz_embedded.rpy').write_text(
            'translate Chinese strings:\n'
            '    old "Play"\n'
            '    new "重複"\n',
            encoding='utf-8',
        )
        cleaned = dedupe_string_tables(
            tmp_path, lambda _: None, target_language='Chinese', target_dir='chinese'
        )
        assert cleaned == 1
        assert lower_block in (tl / 'ui.rpy').read_text(encoding='utf-8')
        assert 'old "Play"' not in (tl / 'zz_embedded.rpy').read_text(encoding='utf-8')

    def test_legacy_zh_keeps_original_button_labels_and_uses_layer(self, tmp_path):
        exp = _exporter(self.META)
        game = tmp_path / 'game'
        tl = game / 'tl' / 'chinese'
        tl.mkdir(parents=True)
        (tl / 'common.rpy').write_text('translate Chinese strings:\n', encoding='utf-8')
        (game / 'screens.rpy').write_text(TEMPLATE_PREFERENCES, encoding='utf-8')
        (game / 'chars.rpy').write_text('define bob = Character("Bob")\n', encoding='utf-8')
        exp.db.characters = [{'variable': 'bob', 'display_name': 'Bob', 'cn_name': '鲍勃'}]

        exp._add_language_float(tmp_path, lambda _: None)
        exp._add_language_selector(tmp_path, lambda _: None)
        exp._set_default_language(tmp_path, lambda _: None)
        exp._write_character_names(tmp_path, lambda _: None)

        flt = (tl / 'zz_rt_language.rpy').read_text(encoding='utf-8')
        assert 'textbutton "EN" action Language(None):' in flt
        assert 'textbutton "中文" action Language("Chinese"):' in flt
        scr = (game / 'screens.rpy').read_text(encoding='utf-8')
        assert 'textbutton "English" action Language(None)' in scr
        assert 'textbutton "中文" action Language("Chinese")' in scr
        common = (tl / 'common.rpy').read_text(encoding='utf-8')
        assert '_preferences.language = "Chinese"' in common
        chars = (tl / 'zz_char_names.rpy').read_text(encoding='utf-8')
        assert 'translate Chinese python:' in chars


class TestHelperFunctionsUseFromDb:
    def test_effective_entry_rows_and_markup_issues_filter_by_target_layer(self):
        db = FakeDB(
            meta={'translation_target_locale': 'ja', 'tl_target_language': 'japanese'},
            dialogues=[
                {
                    'id': 1, 'original_text': 'Hello [name]', 'translated_text': 'こんにちは',
                    'is_translated': 1, 'tl_language': 'japanese',
                },
                {
                    'id': 2, 'original_text': 'Other [x]', 'translated_text': '其他',
                    'is_translated': 1, 'tl_language': 'chinese',
                },
            ],
        )
        rows = _effective_entry_rows(db)
        assert list(rows.keys()) == ['Hello [name]']
        issues = list(iter_markup_issues(db))
        assert [i['id'] for i in issues] == [1]


class TestExportHealerTarget:
    def test_validate_and_heal_use_target_layer_and_dir(self, tmp_path, monkeypatch):
        captured = {}

        class FakeSDK:
            def __init__(self):
                self.sdk_path = None

            def generate_translations(self, export_dir, lang, cancel_event=None):
                captured['lang'] = lang
                return {'success': True, 'output': ''}

        import sdk_manager
        monkeypatch.setattr(sdk_manager, 'SDKManager', FakeSDK)

        db = FakeDB(meta={'tl_target_language': 'Chinese', 'tl_target_dir': 'chinese'})
        tl = tmp_path / 'game' / 'tl' / 'chinese'
        tl.mkdir(parents=True)
        (tl / 'ui.rpy').write_text(
            'translate chinese strings:\n    old "A"\n    new "a1"\n'
            '    old "A"\n    new "a2"\n'
            'translate Chinese strings:\n    old "A"\n    new "A1"\n'
            '    old "A"\n    new "A2"\n',
            encoding='utf-8',
        )

        healer = ExportHealer(db, None, str(tmp_path), str(tmp_path), SimpleNamespace(error=lambda *a, **k: None), None)
        status = asyncio.run(healer.validate_and_heal(tmp_path, lambda _: None))
        assert status == 'ok'
        assert captured['lang'] == 'Chinese'
        ui_text = (tl / 'ui.rpy').read_text(encoding='utf-8')
        assert ui_text.count('new "a1"') == 1
        assert ui_text.count('new "a2"') == 1
        assert ui_text.count('new "A1"') == 1
        assert ui_text.count('new "A2"') == 0

    def test_heal_translations_refills_target_directory(self, tmp_path):
        tl = tmp_path / 'game' / 'tl' / 'japanese'
        tl.mkdir(parents=True)
        tl_file = tl / 'script.rpy'
        tl_file.write_text(
            'translate japanese start_1:\n'
            '    # "Hello"\n'
            '    "こんにちは[bad"\n',
            encoding='utf-8',
        )
        db = FakeDB(
            meta={
                'translation_target_locale': 'ja',
                'tl_target_language': 'japanese',
                'tl_target_dir': 'japanese',
            },
            dialogues=[
                {
                    'id': 1, 'original_text': 'Hello', 'translated_text': 'こんにちは[bad',
                    'is_translated': 1, 'tl_language': 'japanese',
                },
            ],
        )
        refill_dirs = []

        class FakeExporter:
            def build_translation_dict(self):
                return {'Hello': 'こんにちは'}

            def _fill_dialogue(self, tl_dir, translation_dict, cb):
                refill_dirs.append(tl_dir)
                return 1

            def _fill_strings(self, tl_dir, translation_dict, cb):
                refill_dirs.append(tl_dir)
                return 0

            def _report_extract_miss(self, log):
                pass

            def _report_override_conflicts(self, log):
                pass

        class FakeTranslator:
            def analyze_text(self, prompt, task_type='export_fix'):
                return '{"action": "fix", "text": "こんにちは"}'

        healer = ExportHealer(
            db, FakeTranslator(), str(tmp_path), str(tmp_path),
            SimpleNamespace(error=lambda *a, **k: None), FakeExporter(),
        )
        fixed = asyncio.run(
            healer._heal_translations(
                [{'file': 'game/tl/japanese/script.rpy', 'line': 3, 'msg': 'err'}],
                tmp_path,
                lambda _: None,
            )
        )
        assert fixed is True
        assert refill_dirs == [tl, tl]


class TestFullExportTarget:
    def test_export_japanese_with_isolated_rt_home(self, tmp_path, monkeypatch):
        rt_home = tmp_path / 'rt_home'
        fonts_dir = rt_home / 'fonts'
        fonts_dir.mkdir(parents=True)
        (fonts_dir / 'dummy.ttf').write_bytes(b'dummy-font')
        monkeypatch.setenv('RT_HOME', str(rt_home))

        proj_dir = tmp_path / 'proj'
        game_dir = proj_dir / 'game' / 'game'
        tl_ja = game_dir / 'tl' / 'japanese'
        tl_ja.mkdir(parents=True)
        (game_dir / 'gui.rpy').write_text('define gui.text_font = "DejaVuSans.ttf"\n', encoding='utf-8')
        (game_dir / 'screens.rpy').write_text(TEMPLATE_PREFERENCES, encoding='utf-8')
        (game_dir / 'chars.rpy').write_text('define alice = Character("Alice")\n', encoding='utf-8')
        (tl_ja / 'common.rpy').write_text(
            'translate japanese strings:\n    old "Play"\n    new ""\n', encoding='utf-8'
        )
        other_block = (
            'translate chinese start_1:\n'
            '    # "Hello"\n'
            '    "你好"\n'
        )
        (tl_ja / 'script.rpy').write_text(
            other_block
            + '\ntranslate japanese start_1:\n'
            '    # "Hello"\n'
            '    "Hello"\n',
            encoding='utf-8',
        )

        db = FakeDB(
            meta={
                'translation_target_locale': 'ja',
                'tl_target_language': 'japanese',
                'tl_target_dir': 'japanese',
            },
            characters=[{'variable': 'alice', 'display_name': 'Alice', 'cn_name': 'アリス'}],
            dialogues=[
                {
                    'id': 1, 'original_text': 'Hello', 'translated_text': 'こんにちは',
                    'is_translated': 1, 'tl_language': 'japanese',
                    'tl_file': 'script.rpy', 'tl_identifier': 'start_1',
                    'tl_block_occ': 0, 'tl_seq': 0, 'tl_block_type': 'dialogue',
                },
            ],
            ui_texts=[
                {
                    'id': 1, 'original_text': 'Play', 'translated_text': 'プレイ',
                    'is_translated': 1, 'tl_language': 'japanese',
                    'tl_file': 'common.rpy', 'tl_identifier': 'strings',
                    'tl_block_occ': 0, 'tl_seq': 0, 'tl_block_type': 'strings',
                },
            ],
        )
        pm = SimpleNamespace(project_dir=lambda name: proj_dir)
        exp = GameExporter(pm, db, SimpleNamespace(error=lambda *a, **k: None, info=lambda *a, **k: None))
        out_dir = tmp_path / 'export_out'
        res = exp.export('demo', lambda _: None, lambda v, t: None, export_dir=out_dir, language_switch='float')
        assert res['success'] is True, res

        out_tl = out_dir / 'game' / 'tl' / 'japanese'
        script_txt = (out_tl / 'script.rpy').read_text(encoding='utf-8')
        assert other_block in script_txt
        assert '"こんにちは"' in script_txt
        assert '"プレイ"' in (out_tl / 'common.rpy').read_text(encoding='utf-8')
        assert '_preferences.language = "japanese"' in (out_tl / 'common.rpy').read_text(encoding='utf-8')
        assert (out_tl / 'zz_rt_helpers.rpy').is_file()
        assert (out_tl / 'zz_char_names.rpy').is_file()
        assert (out_tl / 'zz_rt_language.rpy').is_file()
        assert (out_tl / 'font_override.rpy').is_file()
        assert 'textbutton "日本語" action Language("japanese"):' in (
            out_tl / 'zz_rt_language.rpy'
        ).read_text(encoding='utf-8')
