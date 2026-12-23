"""导出生成的字体替换表：查找时规范化 + 按项目配置生成"""
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from services.game_export import GameExporter  # noqa: E402

# Sileo 实测：文件实际名字与游戏里的 9 种引用写法
SILEO_FILES = ['Interface/Fonts/ARIAL.TTF',
               'Interface/Fonts/Leelawadee UI Bold.TTF',
               'Interface/Fonts/Leelawadee UI.TTF']
SILEO_REFS = [
    '/Interface/Fonts/Leelawadee UI Bold.ttf',
    'Interface/Fonts/Arial.ttf',
    'Interface/Fonts/arial.ttf',
    'Interface/Fonts/Leelawadee UI Bold.ttf',
    'Interface/Fonts/Leelawadee UI.ttf',
    'interface/fonts/leelawadee ui bold.TTF',
    './Interface/Fonts/Arial.TTF',
    'game/Interface/Fonts/Leelawadee UI.TTF',
    'Interface\\Fonts\\ARIAL.ttf',
]


class FakeDB:
    def __init__(self, meta=None):
        self.meta = dict(meta or {})

    def get_meta(self, key, default=''):
        return self.meta.get(key, default)


def _export(tmp_path, fonts=SILEO_FILES, meta=None, user_fonts=('MiSans.ttf',)):
    """搭一个最小导出目录并跑 _add_chinese_font，返回 (override 源码, 日志)"""
    game = tmp_path / 'export' / 'game'
    (game / 'tl' / 'chinese').mkdir(parents=True)
    for rel in fonts:
        p = game / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b'font')
    files = []
    for name in user_fonts:
        f = tmp_path / name
        f.write_bytes(b'user-font')
        files.append(f)
    logs = []
    exporter = object.__new__(GameExporter)
    exporter.db = FakeDB(meta)
    exporter._add_chinese_font(tmp_path / 'export', logs.append, files)
    override = (game / 'tl' / 'chinese' / 'font_override.rpy').read_text(
        encoding='utf-8')
    return override, logs


def _run(override, language='chinese'):
    """执行 override 里的 python 块，返回 config.font_replacement_map"""
    block = textwrap.dedent(override.split('init python:\n', 1)[1])
    compile(block, '<font_override>', 'exec')
    ns = {'config': SimpleNamespace(font_replacement_map={}),
          '_preferences': SimpleNamespace(language=language)}
    exec(block, ns)
    return ns['config'].font_replacement_map


def test_font_map_inactive_for_original_and_other_languages(tmp_path):
    override, _ = _export(tmp_path)
    for language in (None, 'japanese', 'Chinese'):
        assert _run(override, language).get((SILEO_REFS[0], False, False)) is None


def test_override_source_compiles_and_normalizes(tmp_path):
    override, _ = _export(tmp_path)

    fmap = _run(override)

    assert '_RtFontReplacementMap' in override
    for ref in SILEO_REFS:
        for bold, italic in ((False, False), (True, True)):
            assert fmap.get((ref, bold, italic)) == \
                ('fonts/MiSans.ttf', False, False), ref
    # 未映射的字体原样返回
    assert fmap.get(('Interface/Fonts/Unknown.ttf', False, False),
                    'x') == 'x'


def test_engine_fonts_always_mapped(tmp_path):
    override, _ = _export(tmp_path)

    fmap = _run(override)

    for name in ('DejaVuSans.ttf', 'DejaVuSans-Bold.ttf',
                 'DejaVuSans-Oblique.ttf', 'DejaVuSans-BoldOblique.ttf'):
        assert fmap.get((name, False, False)) == ('fonts/MiSans.ttf', False, False)


def test_per_font_replacement_and_keep(tmp_path):
    override, _ = _export(
        tmp_path, fonts=['Interface/Fonts/A.TTF', 'Interface/Fonts/B.TTF'],
        meta={'font_replacements':
              '{"file:Interface/Fonts/A.TTF": "Other.ttf",'
              ' "file:Interface/Fonts/B.TTF": null}'},
        user_fonts=('MiSans.ttf', 'Other.ttf'))

    fmap = _run(override)

    assert fmap.get(('Interface/Fonts/A.ttf', False, False)) == \
        ('fonts/Other.ttf', False, False)
    assert fmap.get(('Interface/Fonts/B.TTF', False, False), 'x') == 'x'


def test_missing_replacement_falls_back_to_default(tmp_path):
    override, logs = _export(
        tmp_path, fonts=['Interface/Fonts/A.TTF'],
        meta={'font_replacements': '{"file:Interface/Fonts/A.TTF": "Gone.ttf"}'})

    fmap = _run(override)

    assert fmap.get(('Interface/Fonts/A.TTF', False, False)) == \
        ('fonts/MiSans.ttf', False, False)
    assert any('不在软件内字体里' in m for m in logs)


def test_path_key_wins_over_basename_key(tmp_path):
    override, _ = _export(
        tmp_path, fonts=['X/Same.TTF', 'Y/Same.TTF'],
        meta={'font_replacements': '{"file:X/Same.TTF": "Other.ttf"}'},
        user_fonts=('MiSans.ttf', 'Other.ttf'))

    fmap = _run(override)

    assert fmap.get(('X/Same.ttf', False, False)) == ('fonts/Other.ttf', False, False)
    assert fmap.get(('Y/Same.ttf', False, False)) == ('fonts/MiSans.ttf', False, False)
    # 文件名键在两个字体替换不同时取默认
    assert fmap.get(('same.ttf', False, False)) == ('fonts/MiSans.ttf', False, False)


def test_legacy_project_maps_all_to_first_font(tmp_path):
    override, _ = _export(tmp_path, fonts=['Interface/Fonts/A.TTF'])

    fmap = _run(override)

    assert fmap.get(('Interface/Fonts/A.TTF', False, False)) == \
        ('fonts/MiSans.ttf', False, False)
