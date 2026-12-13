"""游戏字体检测与读取（导出与字体配置页共用）"""
import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

import rt_home  # noqa: E402
from services.game_fonts import (  # noqa: E402
    DetectedFont,
    detect_game_fonts,
    list_software_fonts,
    normalize_font_name,
    read_font_bytes,
)


def _make_rpa(path: Path, entries: dict):
    """写一个最小 RPA-2.0 包：索引是未压缩的 pickle。"""
    head_len = len(b'RPA-2.0 ') + 8 + 1
    body = bytearray()
    index = {}
    for name, blob in entries.items():
        index[name] = [(head_len + len(body), len(blob))]
        body += blob
    offset = head_len + len(body)
    path.write_bytes(b'RPA-2.0 ' + f'{offset:08x}'.encode() + b'\n'
                     + bytes(body) + pickle.dumps(index))
    return path


def test_normalize_font_name():
    assert normalize_font_name('Interface/Fonts/Leelawadee UI.TTF') == \
        'interface/fonts/leelawadee ui.ttf'
    assert normalize_font_name('/Interface/Fonts/Leelawadee UI Bold.ttf') == \
        'interface/fonts/leelawadee ui bold.ttf'
    assert normalize_font_name('./Interface/Fonts/Arial.ttf') == \
        'interface/fonts/arial.ttf'
    assert normalize_font_name('game/Interface/Fonts/arial.ttf') == \
        'interface/fonts/arial.ttf'
    assert normalize_font_name('/game//Interface/Fonts/arial.ttf') == \
        'interface/fonts/arial.ttf'
    assert normalize_font_name('Interface\\Fonts\\ARIAL.TTF') == \
        'interface/fonts/arial.ttf'
    # NFC：分解形式（e + 组合重音）与预组合形式归一
    assert normalize_font_name('fonts/Cafe\u0301.ttf') == \
        normalize_font_name('fonts/Caf\u00e9.ttf')


def test_detect_engine_file_rpa(tmp_path):
    game = tmp_path / 'game'
    (game / 'Interface' / 'Fonts').mkdir(parents=True)
    (game / 'Interface' / 'Fonts' / 'Loose.TTF').write_bytes(b'loose')
    (game / 'tl' / 'chinese').mkdir(parents=True)
    (game / 'tl' / 'chinese' / 'Ignored.ttf').write_bytes(b'tl')
    _make_rpa(game / 'interface.rpa', {
        'Interface/Fonts/Packed.TTF': b'packed',
        'Interface/Fonts/Loose.TTF': b'loose-in-rpa',
        'Interface/icon.ico': b'icon',
    })

    fonts = detect_game_fonts(tmp_path)
    by_id = {f.id: f for f in fonts}

    assert [f.name for f in fonts if f.source == 'engine'] == [
        'DejaVuSans.ttf', 'DejaVuSans-Bold.ttf',
        'DejaVuSans-Oblique.ttf', 'DejaVuSans-BoldOblique.ttf']
    assert by_id['file:Interface/Fonts/Loose.TTF'].source == 'file'
    packed = by_id['rpa:interface.rpa:Interface/Fonts/Packed.TTF']
    assert packed.source == 'rpa' and packed.archive == 'interface.rpa'
    # 散文件与包内同名：只留散文件
    assert 'rpa:interface.rpa:Interface/Fonts/Loose.TTF' not in by_id
    assert not any('Ignored.ttf' in f.id for f in fonts)
    assert not any(f.name == 'icon.ico' for f in fonts)


def test_read_font_bytes(tmp_path):
    game = tmp_path / 'game'
    (game / 'Interface' / 'Fonts').mkdir(parents=True)
    (game / 'Interface' / 'Fonts' / 'Loose.TTF').write_bytes(b'loose')
    _make_rpa(game / 'interface.rpa', {'Interface/Fonts/Packed.TTF': b'packed'})
    common = tmp_path / 'renpy' / 'common'
    common.mkdir(parents=True)
    (common / 'DejaVuSans.ttf').write_bytes(b'engine')
    fonts = {f.id: f for f in detect_game_fonts(tmp_path)}

    assert read_font_bytes(tmp_path, fonts['file:Interface/Fonts/Loose.TTF']) == b'loose'
    assert read_font_bytes(
        tmp_path, fonts['rpa:interface.rpa:Interface/Fonts/Packed.TTF']) == b'packed'
    assert read_font_bytes(tmp_path, fonts['engine:DejaVuSans.ttf']) == b'engine'
    # 引擎字体文件缺失
    assert read_font_bytes(tmp_path, fonts['engine:DejaVuSans-Bold.ttf']) is None


def test_read_entry_rejects_traversal(tmp_path):
    from rpa_extractor import RPAExtractor
    rpa = _make_rpa(tmp_path / 'evil.rpa', {'../evil.ttf': b'evil'})

    assert RPAExtractor().read_entry(str(rpa), '../evil.ttf') is None
    assert RPAExtractor().read_entry(str(rpa), 'missing.ttf') is None


def test_list_software_fonts_prefers_data_root(tmp_path, monkeypatch):
    data = tmp_path / 'data'
    app = tmp_path / 'app'
    (data / 'fonts').mkdir(parents=True)
    (app / 'fonts').mkdir(parents=True)
    (data / 'fonts' / 'MiSans.ttf').write_bytes(b'data')
    (app / 'fonts' / 'MiSans.ttf').write_bytes(b'app')
    (app / 'fonts' / 'Other.otf').write_bytes(b'app')
    (data / 'fonts' / 'notes.txt').write_text('x', encoding='utf-8')
    monkeypatch.setattr(rt_home, 'home', lambda: data)
    monkeypatch.setattr(rt_home, 'exe_dir', lambda: app)

    fonts = list_software_fonts()

    assert [f.name for f in fonts] == ['MiSans.ttf', 'Other.otf']
    assert fonts[0].read_bytes() == b'data'


def test_detected_font_is_hashable():
    font = DetectedFont(id='engine:DejaVuSans.ttf', name='DejaVuSans.ttf',
                        path='DejaVuSans.ttf', source='engine')
    assert font.archive is None
    assert {font}
