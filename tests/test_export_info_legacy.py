"""导出前预检：未备份原始字节码的旧项目要在校验页提示"""
import asyncio
from types import SimpleNamespace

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


def _state(tmp_path, decompiled):
    pdir = tmp_path / 'projects' / 'demo'
    (pdir / 'game' / 'game').mkdir(parents=True)
    db = ProjectDatabase(str(tmp_path / 'project.db'))
    db.connect()
    db.set_meta('decompiled_rpy_files', decompiled)
    return FakeState(tmp_path, pdir, db), pdir


def test_legacy_project_without_sidecar_is_flagged(tmp_path):
    state, _ = _state(tmp_path, '["game/script.rpy"]')

    info = asyncio.run(export_info(state))

    assert info['legacy_no_backup'] is True


def test_project_with_sidecar_is_not_flagged(tmp_path):
    state, pdir = _state(tmp_path, '["game/script.rpy"]')
    (pdir / 'game' / 'game' / 'script.rpyc.orig').write_bytes(b'original')

    info = asyncio.run(export_info(state))

    assert info['legacy_no_backup'] is False


def test_source_project_is_not_flagged(tmp_path):
    state, _ = _state(tmp_path, '')

    info = asyncio.run(export_info(state))

    assert info['legacy_no_backup'] is False
