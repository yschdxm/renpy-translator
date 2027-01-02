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


def test_player_names_preflight_is_read_only_and_tracks_available_display(state):
    src = state.project_manager.project_dir('demo') / 'game/game/script.rpy'
    script = 'label start:\n    $ hero = renpy.input("Name") or "Rowan"\n    "Hello [hero]"\n'
    src.write_text(script, encoding='utf8')
    assert asyncio.run(export_info(state))['player_name_warnings'] == ['hero']
    state.db.insert_ui_texts([dict(original_text='Rowan', translated_text='罗文', is_translated=True)])
    assert asyncio.run(export_info(state))['player_name_warnings'] == ['hero']
    state.db.insert_dialogues([dict(original_text='Hello [hero]', translated_text='你好 [hero]',
                                    is_translated=True)])
    assert asyncio.run(export_info(state))['player_name_warnings'] == ['hero']
    tl = src.parent / 'tl/chinese/player.rpy'
    tl.parent.mkdir(parents=True)
    tl.write_text('translate Chinese start_abc:\n    "Hello [hero]"\n', encoding='utf8')
    assert asyncio.run(export_info(state))['player_name_warnings'] == ['hero']
    tl.write_text('translate chinese start_abc:\n    "Hello [hero]"\n', encoding='utf8')
    assert asyncio.run(export_info(state))['player_name_warnings'] == []
    assert src.read_text(encoding='utf8') == script
    state.db.set_meta('dropped_decompiled_files', '["game/script.rpy"]')
    assert asyncio.run(export_info(state))['player_name_warnings'] == ['hero']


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
