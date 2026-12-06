"""rpyc 反编译与 Ren'Py 同基名源文件冲突"""
import pytest

import rpyc_decompiler as rd


def test_find_undecompiled_skips_ren_source_pair(tmp_path):
    rpyc = tmp_path / 'glitch.rpyc'
    rpyc.write_bytes(b'compiled')
    (tmp_path / 'glitch_ren.py').write_text('# game source', encoding='utf-8')
    orphan = tmp_path / 'orphan.rpyc'
    orphan.write_bytes(b'compiled')

    assert rd.find_undecompiled_rpyc(tmp_path) == [orphan]


def test_conflict_precheck_removes_only_registered_artifacts(tmp_path):
    generated = tmp_path / 'glitch.rpy'
    generated.write_text('# decompiled', encoding='utf-8')
    original = tmp_path / 'glitch_ren.py'
    original.write_text('# game source', encoding='utf-8')

    removed = rd.resolve_source_conflicts(tmp_path, {'glitch.rpy'})

    assert removed == ['glitch.rpy']
    assert not generated.exists()
    assert original.exists()


def test_conflict_precheck_rejects_original_conflict(tmp_path):
    (tmp_path / 'glitch.rpy').write_text('# original rpy', encoding='utf-8')
    (tmp_path / 'glitch_ren.py').write_text('# original ren', encoding='utf-8')

    with pytest.raises(RuntimeError, match=r'glitch_ren\.py.*glitch\.rpy'):
        rd.resolve_source_conflicts(tmp_path, set())


def test_unpack_and_decompile_cleans_legacy_conflict(tmp_path, monkeypatch):
    """旧版反编译产物列入历史 meta 时，更新管线应清理而不是再冲突。"""
    import asyncio
    from services.game_pipeline import unpack_and_decompile

    game = tmp_path / 'game'
    game.mkdir()
    (game / 'glitch.rpy').write_text('# legacy artifact', encoding='utf-8')
    (game / 'glitch_ren.py').write_text('# game source', encoding='utf-8')

    class Parser:
        def parse_directory(self, *args, **kwargs):
            return {'decompiled_rpyc_ok': 0, 'decompiled_rpyc_fail': 0,
                    'decompiled_files': []}

    monkeypatch.setattr('renpy_parser.RenpyParser', Parser)

    class DB:
        def __init__(self):
            self.meta = {}

        def get_meta(self, key, default=''):
            return '["glitch.rpy"]'

        def set_meta(self, key, value):
            self.meta[key] = value

    class Logger:
        def __init__(self):
            self.warnings = []

        def info(self, *args, **kwargs):
            pass

        def warning(self, message, **kwargs):
            self.warnings.append(message)

    async def rie(fn, *args):
        return fn(*args)

    db = DB()
    logger = Logger()
    result = asyncio.run(unpack_and_decompile(
        rie, game, db, logger, lambda *args: None))

    assert result == []
    assert not (game / 'glitch.rpy').exists()
    assert (game / 'glitch_ren.py').exists()
    assert db.meta['decompiled_rpy_files'] == '[]'
    assert logger.warnings
