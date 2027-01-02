"""游戏导出：语言切换按钮注入与默认中文启动"""
import asyncio
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from services.export_healer import ExportHealer  # noqa: E402
from services.game_export import GameExporter  # noqa: E402


class FakeDB:
    def __init__(self, store=None, marked=None):
        self.store = dict(store or {})
        self.marked = list(marked or [])

    def get_meta(self, key, default=''):
        return self.store.get(key, default)

    def set_meta(self, key, value):
        self.store[key] = value

    def get_marked_embedded(self):
        return self.marked


@pytest.fixture
def exporter():
    # 注入/默认语言/保留决策都不依赖实例状态（db 按需注入）
    return object.__new__(GameExporter)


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

# 模板被作者改过：间隔行写法不同，只能靠 slider hbox 兜底
CUSTOM_PREFERENCES = '''screen preferences():
    tag menu
    use game_menu(_("Prefs")):
        vbox:
            hbox:
                style_prefix "check"
                label _("Skip")
            hbox:
                style_prefix "slider"
                bar value Preference("text speed")
'''


def _mk_game(tmp_path, screens=None, subdir='game'):
    game = tmp_path / subdir
    game.mkdir(parents=True)
    if screens is not None:
        (game / 'screens.rpy').write_text(screens, encoding='utf-8')
    return tmp_path


def _read(tmp_path):
    return (tmp_path / 'game' / 'screens.rpy').read_text(encoding='utf-8')


class TestAddLanguageSelector:
    def test_template_anchor(self, exporter, tmp_path):
        _mk_game(tmp_path, TEMPLATE_PREFERENCES)
        logs = []
        exporter._add_language_selector(tmp_path, logs.append)
        content = _read(tmp_path)
        assert 'textbutton "中文" action Language("chinese")' in content
        # 注入在 null height 锚点之前，且继承其缩进
        lines = content.split('\n')
        i_label = next(i for i, l in enumerate(lines)
                       if 'label _("Language")' in l)
        i_null = next(i for i, l in enumerate(lines)
                      if 'null height' in l)
        assert i_label < i_null
        assert lines[i_label].startswith('                ')

    def test_slider_hbox_fallback(self, exporter, tmp_path):
        _mk_game(tmp_path, CUSTOM_PREFERENCES)
        logs = []
        exporter._add_language_selector(tmp_path, logs.append)
        content = _read(tmp_path)
        assert 'Language("chinese")' in content
        # 插在 slider hbox 之前
        assert content.index('label _("Language")') < content.index(
            'style_prefix "slider"')

    def test_no_preferences_screen(self, exporter, tmp_path):
        _mk_game(tmp_path, 'screen foo():\n    pass\n')
        logs = []
        exporter._add_language_selector(tmp_path, logs.append)
        assert 'Language("chinese")' not in _read(tmp_path)
        assert any('警告' in m for m in logs)

    def test_no_screens_rpy(self, exporter, tmp_path):
        _mk_game(tmp_path)
        logs = []
        exporter._add_language_selector(tmp_path, logs.append)
        assert any('警告' in m for m in logs)

    def test_idempotent(self, exporter, tmp_path):
        _mk_game(tmp_path, TEMPLATE_PREFERENCES)
        logs = []
        exporter._add_language_selector(tmp_path, logs.append)
        exporter._add_language_selector(tmp_path, logs.append)
        assert _read(tmp_path).count('Language("chinese")') == 1

    def test_scripts_subdir(self, exporter, tmp_path):
        scripts = tmp_path / 'game' / 'scripts'
        scripts.mkdir(parents=True)
        (scripts / 'screens.rpy').write_text(TEMPLATE_PREFERENCES,
                                             encoding='utf-8')
        logs = []
        exporter._add_language_selector(tmp_path, logs.append)
        assert 'Language("chinese")' in (
            scripts / 'screens.rpy').read_text(encoding='utf-8')

    def test_nonstandard_location(self, exporter, tmp_path):
        """非标准位置（game/ui/screens.rpy）也能找到并注入"""
        ui = tmp_path / 'game' / 'ui'
        ui.mkdir(parents=True)
        (ui / 'screens.rpy').write_text(TEMPLATE_PREFERENCES,
                                        encoding='utf-8')
        logs = []
        exporter._add_language_selector(tmp_path, logs.append)
        assert 'Language("chinese")' in (
            ui / 'screens.rpy').read_text(encoding='utf-8')

    def test_tl_skeleton_not_a_candidate(self, exporter, tmp_path):
        """tl/chinese 下的翻译骨架不是注入目标"""
        tl = tmp_path / 'game' / 'tl' / 'chinese'
        tl.mkdir(parents=True)
        (tl / 'screens.rpy').write_text(
            'translate chinese strings:\n    old "OK"\n    new "好"\n',
            encoding='utf-8')
        logs = []
        exporter._add_language_selector(tmp_path, logs.append)
        assert 'Language(' not in (
            tl / 'screens.rpy').read_text(encoding='utf-8')
        assert any('警告' in m for m in logs)


class TestPickKeptDecompiled:
    """反编译产物的保留决策：语言按钮载体 + 内嵌标记文件"""

    def _mk_screens(self, tmp_path, rel='game/scripts/screens.rpy'):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(TEMPLATE_PREFERENCES, encoding='utf-8')

    def test_keep_injectable_screens(self, exporter, tmp_path):
        self._mk_screens(tmp_path)
        exporter.db = FakeDB()
        keep = exporter._pick_kept_decompiled(
            tmp_path, ['game/scripts/screens.rpy', 'game/script.rpy'])
        assert keep == ['game/scripts/screens.rpy']

    def test_keep_marked_embedded_files(self, exporter, tmp_path):
        """含内嵌标记 _() 的反编译文件必须保留，否则译文运行时不生效"""
        exporter.db = FakeDB(marked=[
            {'rel_file': 'scripts/specialCharactersData.rpy'},
            {'rel_file': 'scripts/helperFuncs.rpy'},
            {'rel_file': 'scripts/already_gone.rpy'},  # 不在清单里
        ])
        keep = exporter._pick_kept_decompiled(
            tmp_path, ['game/scripts/specialCharactersData.rpy',
                       'game/scripts/helperFuncs.rpy',
                       'game/script.rpy'])
        assert keep == ['game/scripts/helperFuncs.rpy',
                        'game/scripts/specialCharactersData.rpy']

    def test_dropped_files_excluded(self, exporter, tmp_path):
        """自愈判定编译失败的文件永久排除"""
        self._mk_screens(tmp_path)
        exporter.db = FakeDB(
            store={'dropped_decompiled_files':
                   '["game/scripts/screens.rpy"]'},
            marked=[{'rel_file': 'scripts/helperFuncs.rpy'}])
        keep = exporter._pick_kept_decompiled(
            tmp_path, ['game/scripts/screens.rpy',
                       'game/scripts/helperFuncs.rpy'])
        assert keep == ['game/scripts/helperFuncs.rpy']

    def test_original_source_not_kept(self, exporter, tmp_path):
        """注入目标是原始源码（不在反编译清单里）时不需要保留豁免"""
        _mk_game(tmp_path, TEMPLATE_PREFERENCES)
        exporter.db = FakeDB()
        assert exporter._pick_kept_decompiled(
            tmp_path, ['game/script.rpy']) == []

    def test_nothing_to_keep(self, exporter, tmp_path):
        exporter.db = FakeDB()
        assert exporter._pick_kept_decompiled(
            tmp_path, ['game/script.rpy']) == []


class TestHealerDropsBrokenKeptFiles:
    """兜底：保留的反编译文件编译报错 → 记入 dropped 列表 + 重导出"""

    def _healer(self, db):
        h = object.__new__(ExportHealer)
        h._cancel_check = None
        h.db = db
        return h

    def test_kept_file_error_triggers_reexport(self, tmp_path):
        db = FakeDB({'kept_decompiled_files':
                     '["game/scripts/screens.rpy", "game/scripts/init.rpy"]'})
        errors = [{'file': 'game/scripts/screens.rpy', 'line': 42,
                   'msg': 'SyntaxError'},
                  {'file': 'game/scripts/screens.rpy', 'line': 43,
                   'msg': 'SyntaxError'}]
        logs = []
        status = asyncio.run(
            self._healer(db)._heal_round(errors, tmp_path, logs.append))
        assert status == 'reexport'
        assert db.store['dropped_decompiled_files'] == (
            '["game/scripts/screens.rpy"]')

    def test_decompiled_file_error_triggers_reexport(self, tmp_path):
        """未保留的反编译文件编译报错 → 同样放弃并重导出（回退原始 rpyc）"""
        db = FakeDB({
            'kept_decompiled_files': '["game/scripts/screens.rpy"]',
            'decompiled_rpy_files':
                '["game/script.rpy", "game/scripts/screens.rpy"]'})
        errors = [{'file': 'game/script.rpy', 'line': 1, 'msg': 'SyntaxError'}]
        logs = []
        status = asyncio.run(
            self._healer(db)._heal_round(errors, tmp_path, logs.append))
        assert status == 'reexport'
        assert db.store['dropped_decompiled_files'] == '["game/script.rpy"]'

    def test_original_source_error_unaffected(self, tmp_path):
        """报错既不在保留清单也不在反编译清单（游戏自带源码/补丁）→ 内嵌标记路径"""
        db = FakeDB({
            'kept_decompiled_files': '["game/scripts/screens.rpy"]',
            'decompiled_rpy_files': '["game/script.rpy"]'})
        errors = [{'file': 'game/options.rpy', 'line': 1, 'msg': 'boom'}]
        logs = []
        status = asyncio.run(
            self._healer(db)._heal_round(errors, tmp_path, logs.append))
        assert status == 'fail'
        assert 'dropped_decompiled_files' not in db.store


class TestDropDecompiledSources:
    """编译校验之后才移除未保留的反编译 .rpy（打包前）"""

    def test_removes_only_unkept(self, exporter, tmp_path):
        exporter.db = FakeDB({
            'decompiled_rpy_files':
                '["game/script.rpy", "game/scripts/screens.rpy"]',
            'kept_decompiled_files': '["game/scripts/screens.rpy"]'})
        for rel in ('game/script.rpy', 'game/scripts/screens.rpy',
                    'game/options.rpy'):
            p = tmp_path / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text('# source', encoding='utf-8')
        logs = []

        removed = exporter.drop_decompiled_sources(tmp_path, logs.append)

        assert removed == 1
        assert not (tmp_path / 'game' / 'script.rpy').exists()
        assert (tmp_path / 'game' / 'scripts' / 'screens.rpy').exists()
        assert (tmp_path / 'game' / 'options.rpy').exists()
        assert any('已移除 1 个' in m for m in logs)

    def test_no_meta_is_noop(self, exporter, tmp_path):
        exporter.db = FakeDB()
        assert exporter.drop_decompiled_sources(tmp_path, lambda m: None) == 0

    @pytest.mark.parametrize('meta', [
        {'decompiled_rpy_files': 'not-json'},
        {'decompiled_rpy_files': '{}'},
        {'decompiled_rpy_files': '["game/script.rpy"]',
         'kept_decompiled_files': 'not-json'},
    ])
    def test_corrupt_meta_fails(self, exporter, tmp_path, meta):
        """清单损坏必须让移除失败：否则反编译源码会留在导出包里"""
        (tmp_path / 'game').mkdir()
        (tmp_path / 'game' / 'script.rpy').write_text('# decompiled',
                                                       encoding='utf-8')
        exporter.db = FakeDB(meta)

        with pytest.raises(RuntimeError, match='清单损坏'):
            exporter.drop_decompiled_sources(tmp_path, lambda m: None)

        assert (tmp_path / 'game' / 'script.rpy').exists()

    @pytest.mark.parametrize('meta', [
        {}, {'decompiled_rpy_files': ''}, {'decompiled_rpy_files': '[]'}])
    def test_absent_or_empty_meta_is_fine(self, exporter, tmp_path, meta):
        exporter.db = FakeDB(meta)
        assert exporter.drop_decompiled_sources(tmp_path, lambda m: None) == 0

    def test_skips_paths_outside_export_dir(self, exporter, tmp_path):
        """清单来自项目库（导入的项目包不可信）：越界、非 .rpy 的路径一律不删"""
        victim = tmp_path / 'outside' / 'victim.rpy'
        victim.parent.mkdir(parents=True)
        victim.write_text('# precious', encoding='utf-8')
        export_dir = tmp_path / 'export'
        (export_dir / 'game').mkdir(parents=True)
        (export_dir / 'game' / 'script.rpy').write_text('# decompiled',
                                                         encoding='utf-8')
        (export_dir / 'game' / 'notes.txt').write_text('x', encoding='utf-8')
        exporter.db = FakeDB({'decompiled_rpy_files': json.dumps([
            'game/script.rpy',
            '../outside/victim.rpy',
            str(victim),
            'game/notes.txt',
        ])})
        logs = []

        removed = exporter.drop_decompiled_sources(export_dir, logs.append)

        assert removed == 1
        assert not (export_dir / 'game' / 'script.rpy').exists()
        assert victim.exists(), '导出目录外的文件被删了'
        assert (export_dir / 'game' / 'notes.txt').exists()
        assert sum(1 for m in logs if '跳过' in m) == 3


class TestChineseFontMapping:
    """游戏自带字体（无 CJK 字形）必须进入字体替换表"""

    def test_gui_respects_project_font_and_keep_original(self, exporter, tmp_path):
        import textwrap
        from types import SimpleNamespace

        game = tmp_path / 'game'
        tl = game / 'tl/chinese'
        tl.mkdir(parents=True)
        (game / 'menu.ttf').write_bytes(b'menu')
        (game / 'name.ttf').write_bytes(b'name')
        gui = game / 'gui.rpy'
        original = 'define gui.text_font = "menu.ttf"\ndefine gui.name_text_font = "name.ttf"\n'
        gui.write_text(original, encoding='utf8')
        fonts = [tmp_path / name for name in ('first.ttf', 'selected.ttf')]
        for font in fonts:
            font.write_bytes(b'font')
        exporter.db = FakeDB({'font_default': 'selected.ttf',
                              'font_replacements': json.dumps({'file:name.ttf': None})})
        exporter._add_language_float(tmp_path, lambda _: None)
        exporter._add_chinese_font(tmp_path, lambda _: None, fonts)
        assert gui.read_text('utf8') == original
        config = SimpleNamespace(font_replacement_map={})
        prefs = SimpleNamespace(language='chinese')
        block = (tl / 'font_override.rpy').read_text('utf8').split('init python:\n')[1]
        env = dict(config=config, _preferences=prefs)
        exec(textwrap.dedent(block), env)
        lookup = config.font_replacement_map.get
        assert lookup(('menu.ttf', False, False)) == ('fonts/selected.ttf', False, False)
        assert lookup(('name.ttf', False, False)) is None
        prefs.language = None
        assert lookup(('menu.ttf', False, False)) is None
        assert env['_rt_lang_font'] == 'fonts/selected.ttf'
        floating = (tl / 'zz_rt_language.rpy').read_text('utf8')
        assert floating.count('text_font _rt_lang_font') == 2
        assert 'text "≡" font _rt_lang_font' in floating

    class _DB:
        def get_meta(self, key, default=''):
            return default

    def _patch_fonts(self, monkeypatch, tmp_path):
        """伪造数据根字体目录（软件不携带字体，用户手动放置）"""
        (tmp_path / 'fonts').mkdir(exist_ok=True)
        (tmp_path / 'fonts' / 'SomeCJK.ttf').write_bytes(b'y')
        import rt_home
        monkeypatch.setattr(rt_home, 'home', lambda: tmp_path)
        monkeypatch.setattr(rt_home, 'exe_dir', lambda: tmp_path)
        return tmp_path / 'fonts'

    def test_game_fonts_mapped(self, exporter, tmp_path, monkeypatch):
        game = tmp_path / 'game'
        (game / 'gui' / 'fonts').mkdir(parents=True)
        (game / 'gui' / 'fonts' / 'Closeness.ttf').write_bytes(b'x')
        (game / 'tl' / 'chinese').mkdir(parents=True)
        self._patch_fonts(monkeypatch, tmp_path)
        exporter.db = self._DB()

        font_files = exporter._require_user_fonts()
        logs = []
        exporter._add_chinese_font(tmp_path, logs.append, font_files)
        override = (game / 'tl' / 'chinese' / 'font_override.rpy')
        content = override.read_text(encoding='utf-8')
        # 表键是规范化后的名字：路径与文件名两种写法
        assert '(u"gui/fonts/closeness.ttf", False, False)' in content
        assert '(u"closeness.ttf", False, False)' in content
        assert '(u"dejavusans.ttf", False, False)' in content
        # 中文字体自身不能被映射（否则自我替换）
        assert 'somecjk.ttf", False, False):' not in content
        # 字体文件已复制
        assert (game / 'fonts' / 'SomeCJK.ttf').exists()

    def test_missing_font_aborts(self, exporter, tmp_path, monkeypatch):
        """用户未放置字体：导出预检直接失败（不允许无字体导出）"""
        import rt_home
        monkeypatch.setattr(rt_home, 'home', lambda: tmp_path)
        monkeypatch.setattr(rt_home, 'exe_dir', lambda: tmp_path)
        with pytest.raises(RuntimeError, match='未找到中文字体'):
            exporter._require_user_fonts()

    def test_empty_fonts_dir_aborts(self, exporter, tmp_path, monkeypatch):
        """fonts 目录存在但没有字体文件同样失败"""
        (tmp_path / 'fonts').mkdir()
        import rt_home
        monkeypatch.setattr(rt_home, 'home', lambda: tmp_path)
        monkeypatch.setattr(rt_home, 'exe_dir', lambda: tmp_path)
        with pytest.raises(RuntimeError, match='未找到中文字体'):
            exporter._require_user_fonts()


class TestSetDefaultLanguage:
    @pytest.mark.parametrize('saved, applied, expected', [
        (None, False, 'chinese'),
        ('english', True, 'chinese'),  # 旧版被强制到不存在的语言层
        (None, True, None),  # 玩家已主动选择原文
        ('spanish', False, 'spanish'),
    ])
    def test_game_forced_language_and_font(self, exporter, tmp_path, saved, applied, expected):
        import re
        import textwrap
        from types import SimpleNamespace
        from services.game_export import build_font_override

        tl = tmp_path / 'game/tl/chinese'
        tl.mkdir(parents=True)
        (tl / 'common.rpy').touch()
        exporter._apply_language_switch(tmp_path, lambda _: None, 'default')
        script = (tl / 'common.rpy').read_text('utf8')
        priority, block = re.search(r'init (-?\d+) python:\n(.*)', script, re.S).groups()
        config = SimpleNamespace(language=None, font_replacement_map={})
        prefs = SimpleNamespace(language=saved)
        env = dict(config=config, _preferences=prefs,
                   persistent=SimpleNamespace(_rt_default_lang=applied),
                   renpy=SimpleNamespace(known_languages=lambda: {'chinese', 'spanish'}))
        key = ('menu.ttf', False, False)
        replacement = ('fonts/cjk.ttf', False, False)
        fonts = build_font_override({key: replacement}).split('init python:\n')[1]
        exec(textwrap.dedent(fonts), env)
        # 游戏 define 在优先级 0 执行，启动时 config.language 优先于偏好。
        for _, code in sorted([(0, 'config.language = "english"'), (int(priority), textwrap.dedent(block))]):
            exec(code, env)
        prefs.language = config.language or prefs.language
        assert prefs.language == expected
        assert config.font_replacement_map.get(key, key) == (replacement if expected == 'chinese' else key)

    def test_appends_to_common(self, exporter, tmp_path):
        tl = tmp_path / 'game' / 'tl' / 'chinese'
        tl.mkdir(parents=True)
        (tl / 'script.rpy').write_text('translate chinese s_1:\n    e "hi"\n',
                                       encoding='utf-8')
        (tl / 'common.rpy').write_text('translate chinese strings:\n',
                                       encoding='utf-8')
        logs = []
        exporter._set_default_language(tmp_path, logs.append)
        content = (tl / 'common.rpy').read_text(encoding='utf-8')
        assert '_preferences.language = "chinese"' in content
        assert 'persistent._rt_default_lang' in content
        assert '_preferences.language = "chinese"' not in (
            tl / 'script.rpy').read_text(encoding='utf-8')

    def test_fallback_to_first_file(self, exporter, tmp_path):
        tl = tmp_path / 'game' / 'tl' / 'chinese'
        tl.mkdir(parents=True)
        (tl / 'script.rpy').write_text('translate chinese s_1:\n    e "hi"\n',
                                       encoding='utf-8')
        exporter._set_default_language(tmp_path, lambda m: None)
        assert '_preferences.language' in (
            tl / 'script.rpy').read_text(encoding='utf-8')

    def test_idempotent(self, exporter, tmp_path):
        tl = tmp_path / 'game' / 'tl' / 'chinese'
        tl.mkdir(parents=True)
        (tl / 'common.rpy').write_text('translate chinese strings:\n',
                                       encoding='utf-8')
        exporter._set_default_language(tmp_path, lambda m: None)
        exporter._set_default_language(tmp_path, lambda m: None)
        assert (tl / 'common.rpy').read_text(encoding='utf-8').count(
            '_rt_default_lang') == 2  # getattr + 赋值两行，只追加一次

    def test_no_tl_dir(self, exporter, tmp_path):
        logs = []
        exporter._set_default_language(tmp_path, logs.append)
        assert any('警告' in m for m in logs)


class TestLanguageSwitchModes:
    """导出选项：默认中文 / 浮标 / 内嵌按钮"""

    FLOAT = 'game/tl/chinese/zz_rt_language.rpy'

    def _mk_tl(self, tmp_path):
        tl = tmp_path / 'game' / 'tl' / 'chinese'
        tl.mkdir(parents=True, exist_ok=True)
        (tl / 'common.rpy').write_text('translate chinese strings:\n',
                                       encoding='utf-8')
        return tl

    def test_default_mode_only_sets_chinese(self, exporter, tmp_path):
        _mk_game(tmp_path, TEMPLATE_PREFERENCES)
        tl = self._mk_tl(tmp_path)
        logs = []
        exporter._apply_language_switch(tmp_path, logs.append, 'default')
        assert 'Language("chinese")' not in _read(tmp_path)
        assert not (tmp_path / self.FLOAT).exists()
        assert '_preferences.language = "chinese"' in (
            tl / 'common.rpy').read_text(encoding='utf-8')

    def test_inline_mode_injects(self, exporter, tmp_path):
        _mk_game(tmp_path, TEMPLATE_PREFERENCES)
        self._mk_tl(tmp_path)
        logs = []
        exporter._apply_language_switch(tmp_path, logs.append, 'inline')
        assert 'Language("chinese")' in _read(tmp_path)
        assert not (tmp_path / self.FLOAT).exists()

    def test_inline_without_position_falls_back(self, exporter, tmp_path):
        _mk_game(tmp_path, 'screen foo():\n    pass\n')
        self._mk_tl(tmp_path)
        logs = []
        exporter._apply_language_switch(tmp_path, logs.append, 'inline')
        assert 'Language("chinese")' not in _read(tmp_path)
        assert not (tmp_path / self.FLOAT).exists()
        assert any('未找到可添加内嵌语言按钮的位置' in m for m in logs)

    def test_float_mode_writes_overlay_and_keeps_screens(self, exporter,
                                                         tmp_path):
        _mk_game(tmp_path, TEMPLATE_PREFERENCES)
        before = _read(tmp_path)
        self._mk_tl(tmp_path)
        logs = []
        exporter._apply_language_switch(tmp_path, logs.append, 'float')
        # 游戏自己的屏幕脚本一个字都不改
        assert _read(tmp_path) == before
        source = (tmp_path / self.FLOAT).read_text(encoding='utf-8')
        # 8.x 用 always_shown_screens（不受 suppress_overlay 影响），旧引擎退回浮层
        assert 'hasattr(config, "always_shown_screens")' in source
        assert 'config.always_shown_screens.append("rt_language_switch")' in source
        assert 'config.overlay_screens.append("rt_language_switch")' in source
        assert 'Language("chinese")' in source and 'Language(None)' in source
        # 只在主菜单与设置界面显示，游戏进行中隐藏
        assert 'renpy.get_screen("main_menu")' in source
        assert 'renpy.get_screen("preferences")' in source
        # 没有 get_screen 的老引擎不崩
        assert 'hasattr(renpy, "get_screen")' in source
        # 可拖动：把手可拖、按钮条跟着走，位置记住
        assert 'draggroup' in source
        assert 'draggable True' in source and 'draggable False' in source
        assert 'dragged _rt_lang_dragged' in source
        assert 'drag_joined _rt_lang_joined' in source
        assert 'persistent._rt_lang_x' in source
        assert any('浮标' in m for m in logs)

    def test_float_source_python_compiles(self):
        import textwrap

        from services.game_export import _LANGUAGE_FLOAT_SOURCE
        # 只取 init python 块（到 screen 定义之前），屏幕语言部分不是 Python
        block = textwrap.dedent(_LANGUAGE_FLOAT_SOURCE.split(
            'init 999 python:\n', 1)[1].split('\nscreen rt_language_switch', 1)[0])
        compile(block, '<rt_language_float>', 'exec')

    def test_float_skipped_when_game_has_own_switch(self, exporter, tmp_path):
        _mk_game(tmp_path, TEMPLATE_PREFERENCES + (
            '\n    textbutton "中文" action Language("chinese")\n'))
        tl = self._mk_tl(tmp_path)
        logs = []
        exporter._apply_language_switch(tmp_path, logs.append, 'float')
        assert not (tmp_path / self.FLOAT).exists()
        assert any('游戏自带语言切换按钮' in m for m in logs)
        # 也不替玩家选语言
        assert '_rt_default_lang' not in (tl / 'common.rpy').read_text(
            encoding='utf-8')

    def test_default_skipped_when_game_has_own_switch(self, exporter, tmp_path):
        """游戏自带语言切换（哪怕切的是别的语言）：不设置默认中文"""
        _mk_game(tmp_path, TEMPLATE_PREFERENCES + (
            '\n    textbutton "Español" action Language("spanish")\n'))
        tl = self._mk_tl(tmp_path)
        logs = []
        exporter._apply_language_switch(tmp_path, logs.append, 'default')
        assert '_rt_default_lang' not in (tl / 'common.rpy').read_text(
            encoding='utf-8')
        assert any('游戏自带语言切换按钮' in m for m in logs)

    def test_game_has_language_switch(self, tmp_path):
        from services.game_export import game_has_language_switch
        # 参数是引擎目录（其下有 game/）
        plain = tmp_path / 'plain'
        _mk_game(plain, TEMPLATE_PREFERENCES)
        assert game_has_language_switch(plain) is False

        own = tmp_path / 'own'
        _mk_game(own, TEMPLATE_PREFERENCES + (
            '\n    textbutton "EN" action Language(None)\n'))
        assert game_has_language_switch(own) is True

        # 翻译目录里的不算游戏自带；别的标识符后缀也不算
        tl_only = tmp_path / 'tl_only'
        _mk_game(tl_only, TEMPLATE_PREFERENCES)
        tl = tl_only / 'game' / 'tl' / 'chinese'
        tl.mkdir(parents=True)
        (tl / 'screens.rpy').write_text(
            'translate chinese strings:\n'
            '    old "Language(None)"\n    new "语言(None)"\n',
            encoding='utf-8')
        assert game_has_language_switch(tl_only) is False

        other = tmp_path / 'other'
        _mk_game(other, TEMPLATE_PREFERENCES + (
            '\n    $ x = MyLanguage("chinese")\n'))
        assert game_has_language_switch(other) is False
        assert game_has_language_switch(tmp_path / 'missing') is False

    def test_unknown_mode_treated_as_default(self, exporter, tmp_path):
        _mk_game(tmp_path, TEMPLATE_PREFERENCES)
        self._mk_tl(tmp_path)
        logs = []
        exporter._apply_language_switch(tmp_path, logs.append, 'nope')
        assert 'Language("chinese")' not in _read(tmp_path)
        assert not (tmp_path / self.FLOAT).exists()
        assert any('未知的语言切换方式' in m for m in logs)

    def test_language_inline_available(self, tmp_path):
        from services.game_export import language_inline_available
        # 参数是引擎目录（其下有 game/），与导出时的目录层级一致
        good = tmp_path / 'good'
        _mk_game(good, TEMPLATE_PREFERENCES)
        assert language_inline_available(good) is True
        bad = tmp_path / 'bad'
        _mk_game(bad, 'screen foo():\n    pass\n')
        assert language_inline_available(bad) is False
        assert language_inline_available(tmp_path / 'missing') is False

    def test_float_does_not_keep_decompiled_screens(self, exporter, tmp_path):
        """浮标方式不碰游戏屏幕脚本：反编译的 screens.rpy 不必保留"""
        p = tmp_path / 'game' / 'scripts' / 'screens.rpy'
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(TEMPLATE_PREFERENCES, encoding='utf-8')
        exporter.db = FakeDB()
        rels = ['game/scripts/screens.rpy', 'game/scripts/script.rpy']
        assert exporter._pick_kept_decompiled(tmp_path, rels) == [
            'game/scripts/screens.rpy']
        assert exporter._pick_kept_decompiled(tmp_path, rels, inline=False) == []
