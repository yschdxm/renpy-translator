"""游戏原始 .rpyc 的备份（.rpyc.orig 旁路文件）与导出还原"""
import shutil

import pytest

import rpyc_decompiler as rd
from services.original_rpyc import (
    backup_original_rpyc,
    restore_original_rpyc,
)


def _write(path, data=b'original'):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def _make_root(tmp_path):
    """最小工程根：game/ 下三个脚本字节码，game/ 外一个引擎字节码"""
    root = tmp_path / 'proj'
    _write(root / 'game' / 'a.rpyc', b'a-original')
    _write(root / 'game' / 'sub' / 'b.rpyc', b'b-original')
    _write(root / 'game' / 'tl' / 'chinese' / 'c.rpyc', b'c-original')
    _write(root / 'renpy' / 'common' / '00console.rpyc', b'engine')
    return root


def test_backup_copies_every_rpyc_under_game(tmp_path):
    root = _make_root(tmp_path)

    assert backup_original_rpyc(root) == 3

    assert (root / 'game' / 'a.rpyc.orig').read_bytes() == b'a-original'
    assert (root / 'game' / 'sub' / 'b.rpyc.orig').read_bytes() == b'b-original'
    assert (root / 'game' / 'tl' / 'chinese' / 'c.rpyc.orig').read_bytes() == b'c-original'
    assert not (root / 'renpy' / 'common' / '00console.rpyc.orig').exists()


def test_backup_never_overwrites_existing_sidecar(tmp_path):
    root = _make_root(tmp_path)
    sidecar = _write(root / 'game' / 'a.rpyc.orig', b'sentinel')
    # a.rpyc 已被 SDK 覆盖：已有备份不得被它顶掉
    (root / 'game' / 'a.rpyc').write_bytes(b'sdk')

    assert backup_original_rpyc(root) == 2

    assert sidecar.read_bytes() == b'sentinel'


def test_backup_raises_on_copy_failure(tmp_path, monkeypatch):
    root = _make_root(tmp_path)
    real = shutil.copy2

    def flaky(src, dst, *args, **kwargs):
        if str(src).endswith('b.rpyc'):
            raise OSError('file is locked')
        return real(src, dst, *args, **kwargs)

    monkeypatch.setattr('services.original_rpyc.shutil.copy2', flaky)

    with pytest.raises(RuntimeError, match='b.rpyc'):
        backup_original_rpyc(root)


def test_restore_overwrites_sdk_bytes_and_removes_sidecar(tmp_path):
    root = tmp_path / 'proj'
    _write(root / 'game' / 'a.rpyc', b'a-original')
    backup_original_rpyc(root)
    (root / 'game' / 'a.rpyc').write_bytes(b'sdk')
    _write(root / 'game' / 'c.rpyc', b'c-no-backup')

    stats = restore_original_rpyc(root, lambda msg: None)

    assert stats == {'restored': 1, 'orphans': 0, 'kept': 1}
    assert (root / 'game' / 'a.rpyc').read_bytes() == b'a-original'
    assert not (root / 'game' / 'a.rpyc.orig').exists()
    assert (root / 'game' / 'c.rpyc').read_bytes() == b'c-no-backup'


def test_restore_removes_orphan_sidecar(tmp_path):
    root = tmp_path / 'proj'
    _write(root / 'game' / 'd.rpyc.orig', b'orphan')
    logs = []

    stats = restore_original_rpyc(root, logs.append)

    assert stats == {'restored': 0, 'orphans': 1, 'kept': 0}
    assert not (root / 'game' / 'd.rpyc.orig').exists()
    assert logs == []


def test_restore_raises_on_copy_failure(tmp_path, monkeypatch):
    root = tmp_path / 'proj'
    _write(root / 'game' / 'a.rpyc', b'a-original')
    backup_original_rpyc(root)
    (root / 'game' / 'a.rpyc').write_bytes(b'sdk')

    def failing(src, dst, *args, **kwargs):
        raise OSError('disk full')

    monkeypatch.setattr('services.original_rpyc.shutil.copy2', failing)

    with pytest.raises(RuntimeError, match='a.rpyc'):
        restore_original_rpyc(root, lambda msg: None)


def test_restore_warns_for_legacy_project(tmp_path):
    root = _make_root(tmp_path)
    logs = []

    stats = restore_original_rpyc(root, logs.append, decompiled_count=3)

    assert stats['restored'] == 0
    assert any('未备份' in msg for msg in logs)


def test_sidecar_not_treated_as_rpyc(tmp_path):
    """旁路文件不是 .rpyc：反编译扫描不得把它当成脚本，两个 .rpyc 照常入选"""
    game = tmp_path / 'game'
    _write(game / 'a.rpyc')
    (game / 'a.rpyc.orig').write_bytes(b'backup')
    _write(game / 'orphan.rpyc')

    found = rd.find_undecompiled_rpyc(game)

    assert set(found) == {game / 'a.rpyc', game / 'orphan.rpyc'}
