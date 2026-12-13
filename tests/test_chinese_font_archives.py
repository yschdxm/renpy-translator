"""字体映射要把 rpa 里的游戏字体也算上（资源留在包里后目录里扫不到）"""
import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from services.game_export import GameExporter  # noqa: E402


def _make_rpa(path: Path, entries: dict):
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


def test_font_map_includes_fonts_inside_archives(tmp_path):
    game = tmp_path / 'export' / 'game'
    (game / 'tl' / 'chinese').mkdir(parents=True)
    _make_rpa(game / 'interface.rpa', {
        'fonts/GameFont.ttf': b'font-bytes',
        'Interface/icon.ico': b'icon-bytes',
    })
    user_font = tmp_path / 'UserFont.ttf'
    user_font.write_bytes(b'user-font')
    exporter = object.__new__(GameExporter)
    exporter.db = _FakeDB()

    exporter._add_chinese_font(tmp_path / 'export', lambda m: None, [user_font])

    content = (game / 'tl' / 'chinese' / 'font_override.rpy').read_text(
        encoding='utf-8')
    # 表键是规范化后的名字：路径与文件名两种写法都能命中
    assert '(u"fonts/gamefont.ttf", False, False)' in content
    assert '(u"gamefont.ttf", False, False)' in content
    assert 'icon.ico' not in content
    assert '(u"fonts/UserFont.ttf", False, False)' in content


class _FakeDB:
    def get_meta(self, key, default=''):
        return default
