"""导出前预检：未备份原始字节码的旧项目要在校验页提示"""
import asyncio
from types import SimpleNamespace

import pytest

from database import ProjectDatabase
from server.api.export import export_info


class FakeState:
    def __init__(self, root, project_dir, db):
        self.root = root
        self.current_project = 'demo'
        self.project_manager = SimpleNamespace(project_dir=lambda name: project_dir)
        self.db = db

    async def db_call(self, fn, *args):
        return fn(*args)

    async def run_sync(self, fn, *args, **kwargs):
        return fn(*args, **kwargs)


@pytest.fixture
def state(tmp_path):
    pdir = tmp_path / 'projects' / 'demo'
    (pdir / 'game' / 'game').mkdir(parents=True)
    db = ProjectDatabase(str(tmp_path / 'project.db'))
    db.connect()
    try:
        yield FakeState(tmp_path, pdir, db)
    finally:
        db.close()


def test_legacy_project_without_sidecar_is_flagged(state):
    state.db.set_meta('decompiled_rpy_files', '["game/script.rpy"]')

    info = asyncio.run(export_info(state))

    assert info['legacy_no_backup'] is True


def test_project_with_sidecar_is_not_flagged(state):
    state.db.set_meta('decompiled_rpy_files', '["game/script.rpy"]')
    pdir = state.project_manager.project_dir(state.current_project)
    (pdir / 'game' / 'game' / 'script.rpyc.orig').write_bytes(b'original')

    info = asyncio.run(export_info(state))

    assert info['legacy_no_backup'] is False


@pytest.mark.parametrize('complete', [False, True])
def test_legacy_warning_checks_each_decompiled_path(state, complete):
    state.db.set_meta('decompiled_rpy_files', '["game/script.rpy", "game/sub/script.rpy.broken"]')
    pdir = state.project_manager.project_dir(state.current_project)
    game = pdir / 'game/game'
    (game / 'script.rpyc.orig').write_bytes(b'original')
    (game / 'unrelated.rpyc.orig').write_bytes(b'unrelated')
    (game / 'sub').mkdir()
    if complete:
        (game / 'sub/script.rpyc.orig').write_bytes(b'other')
    assert asyncio.run(export_info(state))['legacy_no_backup'] is (not complete)


@pytest.mark.parametrize('manifest', ['', '[]', ' [ ] '])
def test_source_project_is_not_flagged(state, manifest):
    state.db.set_meta('decompiled_rpy_files', manifest)

    info = asyncio.run(export_info(state))

    assert info['legacy_no_backup'] is False


@pytest.mark.parametrize('manifest', ['not-json', '{}', '["game/script.rpy", null]',
                                      pytest.param('[' * 5000 + ']' * 5000, id='too-deep')])
def test_corrupt_manifest_is_not_a_legacy_warning(state, manifest):
    state.db.set_meta('decompiled_rpy_files', manifest)

    info = asyncio.run(export_info(state))

    assert info['legacy_no_backup'] is False
    assert state.db.get_meta('decompiled_rpy_files') == manifest
