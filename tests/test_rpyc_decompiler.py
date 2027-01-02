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


def test_decompile_chunk_failures_are_not_counted_as_success(tmp_path, monkeypatch):
    import subprocess
    from types import SimpleNamespace

    assert rd.decompile_game_rpyc(tmp_path)['decompiled'] == []
    for i in range(3):
        (tmp_path / f'{i}.rpyc').write_bytes(b'fixture')
    monkeypatch.setattr(rd, 'UNRPYC', None)
    with pytest.raises(rd.UnrpycMissingError):
        rd.decompile_game_rpyc(tmp_path)
    monkeypatch.setattr(rd, 'UNRPYC', tmp_path / 'tool.py')
    calls = []

    def run(cmd, **kw):
        from pathlib import Path
        src = Path(cmd[-1])
        calls.append(src)
        if len(calls) == 1:
            raise subprocess.TimeoutExpired(cmd, 600)
        if len(calls) == 2:
            raise OSError('fixture error')
        src.with_suffix('.rpy').write_text('label test:', encoding='utf8')
        return SimpleNamespace(stdout='noise\nsummary: decompiled one', stderr='partial', returncode=1)

    monkeypatch.setattr(rd.subprocess, 'run', run)
    output = []
    results = rd.decompile_game_rpyc(tmp_path, 'python', output.append, chunk_size=1)
    assert results == dict(success=calls[2:], failed=calls[:2], decompiled=[calls[2].with_suffix('.rpy')])
    assert any('超时' in msg for msg in output) and any('异常' in msg for msg in output)
    assert any('返回码 1' in msg for msg in output)
    assert all(p.read_bytes() == b'fixture' for p in calls)


async def test_unpack_reports_partial_and_records_only_actual_scripts(tmp_path, monkeypatch):
    import json
    from unittest.mock import Mock
    from services.game_pipeline import unpack_and_decompile

    game = tmp_path / 'game'
    game.mkdir()
    script = game / 'scene.rpy'
    script.write_text('label start:\n    return\n', encoding='utf8')
    monkeypatch.setattr('renpy_parser.RenpyParser.parse_directory', lambda *a, **kw: dict(
        decompiled_rpyc_ok=1, decompiled_rpyc_fail=1, decompiled_files=[str(script)]))
    db, log = Mock(), Mock()
    db.get_meta.return_value = '[]'

    async def run(fn, *args):
        return fn(*args)

    items = await unpack_and_decompile(run, tmp_path, db, log, Mock())
    assert items == ['game/scene.rpy']
    db.set_meta.assert_called_once_with('decompiled_rpy_files', json.dumps(items))
    assert '1 成功, 1 失败' in log.info.call_args.args[0]
