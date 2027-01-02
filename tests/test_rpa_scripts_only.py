"""rpa 只解脚本、资源留在包里：导出包的资源布局与原游戏一致"""
import pickle
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from renpy_parser import RenpyParser  # noqa: E402
from rpa_extractor import RPAExtractor, classify_rpa, is_script_entry  # noqa: E402
from services.project_creation import cleanup_conflicts  # noqa: E402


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


def test_is_script_entry():
    assert is_script_entry('Scripts/Day 01.rpyc')
    assert is_script_entry('scripts/a.rpy')
    assert is_script_entry('game/x.rpym')
    assert is_script_entry('game/x.rpymc')
    assert is_script_entry('game/logic_ren.py')
    assert not is_script_entry('Audio/Advance.opus')
    assert not is_script_entry('Interface/icon.ico')
    assert not is_script_entry('fonts/Game.ttf')


def test_classify_rpa():
    assert classify_rpa(['Scripts/a.rpyc', 'Scripts/b.rpyc']) == 'scripts'
    assert classify_rpa(['Audio/a.opus', 'Interface/icon.ico']) == 'assets'
    assert classify_rpa(['Scripts/a.rpyc', 'Audio/a.opus']) == 'mixed'
    assert classify_rpa([]) == 'assets'


def test_extract_rpa_only_writes_filtered_entries(tmp_path):
    rpa = _make_rpa(tmp_path / 'game.rpa', {
        'Scripts/a.rpyc': b'script-bytes',
        'Interface/icon.ico': b'icon-bytes',
    })
    out = tmp_path / 'out'

    stages = []
    extracted = RPAExtractor().extract_rpa(
        str(rpa), str(out), only=is_script_entry,
        progress=lambda value, text: stages.append((value, text)))
    assert stages[-1] == (1., '正在检查归档条目... (2/2)')

    assert set(extracted) == {'Scripts/a.rpyc'}
    assert (out / 'Scripts' / 'a.rpyc').read_bytes() == b'script-bytes'
    assert not (out / 'Interface').exists()


def test_parse_directory_extracts_scripts_and_keeps_asset_archives(tmp_path):
    game = tmp_path / 'game'
    game.mkdir()
    _make_rpa(game / 'scripts.rpa', {'Scripts/a.rpyc': b'script-bytes'})
    _make_rpa(game / 'interface.rpa', {'Interface/icon.ico': b'icon-bytes'})

    RenpyParser().parse_directory(str(tmp_path), extract_rpa=True,
                                  work_dir=str(tmp_path))

    assert (game / 'Scripts' / 'a.rpyc').read_bytes() == b'script-bytes'
    assert not (game / 'Interface').exists(), '资源包不应解包'
    assert (game / 'scripts.rpa').exists()
    assert (game / 'interface.rpa').exists()


def test_cleanup_conflicts_keeps_asset_only_archives(tmp_path):
    game = tmp_path / 'game'
    game.mkdir()
    _make_rpa(game / 'scripts.rpa', {'Scripts/a.rpyc': b's'})
    _make_rpa(game / 'interface.rpa', {'Interface/icon.ico': b'i'})
    _make_rpa(game / 'mixed.rpa', {'Scripts/b.rpyc': b's', 'Audio/a.opus': b'a'})

    cleanup_conflicts(tmp_path)

    assert not (game / 'scripts.rpa').exists()
    assert not (game / 'mixed.rpa').exists(), '混合包解全量后删除，避免脚本重复'
    assert (game / 'interface.rpa').exists(), '纯资源包必须保留'


def test_cleanup_conflicts_deletes_unreadable_archive(tmp_path):
    game = tmp_path / 'game'
    game.mkdir()
    (game / 'broken.rpa').write_bytes(b'not an rpa')

    cleanup_conflicts(tmp_path)

    assert not (game / 'broken.rpa').exists()
