"""目录迁移中途失败与旧版残留清单，全部操作限于临时文件。"""
import json
import shutil
import tempfile
from pathlib import Path

import pytest

from server.state import AppState


async def test_fallback_listener_moves_with_data_and_rejects_second_owner(state, tmp_path):
    from local_service import publish_port, recorded_port
    old, new = state.root, tmp_path / 'new'
    new.mkdir()
    with publish_port(old, 17894) as move:
        state.move_service_port = move
        with publish_port(new, 17895):
            with pytest.raises(BlockingIOError):
                await state.relocate_home(new)
            assert state.root == old and recorded_port(old) == 17894
            assert recorded_port(new) == 17895
            assert state.app_db.get_setting('sentinel') == 'before'
        await state.relocate_home(new)
        assert recorded_port(new) == 17894 and recorded_port(old) is None
        with pytest.raises(BlockingIOError):
            with publish_port(new, 12345):
                pytest.fail('迁移后新目录仍须保持服务锁')
    assert recorded_port(new) is None


@pytest.fixture
def state(tmp_path, monkeypatch):
    old = tmp_path / 'old'
    monkeypatch.setenv('RT_HOME', str(old))
    monkeypatch.setattr(tempfile, 'tempdir', tempfile.tempdir)
    monkeypatch.setattr('rt_home.set_home', lambda p: monkeypatch.setenv('RT_HOME', str(p)))
    app = AppState(old)
    app.app_db.set_setting('sentinel', 'before')
    game = old / 'projects' / 'fixture'
    game.mkdir(parents=True)
    (game / 'manual.txt').write_bytes(b'private translation')
    (old / 'config').mkdir(exist_ok=True)
    (old / 'config' / 'marker.txt').write_bytes(b'preferences')
    yield app
    app.app_db.close()


@pytest.mark.parametrize('failure', ['copy', 'pointer', 'short_copy'])
async def test_failure_preserves_old_root_and_can_retry(state, tmp_path, monkeypatch, failure):
    old, new = state.root, tmp_path / 'new'
    marker = Path('android-identities/example/version')
    (old / marker).parent.mkdir(parents=True)
    (old / marker).write_text('42')
    copy = shutil.copy2

    def copy_fault(src, dst, *args, **kwargs):
        if Path(src).name == 'marker.txt':
            if failure == 'copy':
                raise OSError('disk full')
            if failure == 'short_copy':
                Path(dst).write_bytes(b'broken')
                return str(dst)
        return copy(src, dst, *args, **kwargs)

    def fail(*args, **kwargs):
        raise OSError('storage unavailable')

    with monkeypatch.context() as m:
        m.setattr(shutil, 'move', fail)
        m.setattr(shutil, 'copy2', copy_fault)
        if failure == 'pointer':
            m.setattr('rt_home.set_home', fail)
        with pytest.raises(OSError):
            await state.relocate_home(new)

    assert state.root == old
    assert state.app_db.get_setting('sentinel') == 'before'
    assert state.app_db is state.jobs.app_db
    assert not state.app_db.get_setting('pending_cleanup')
    state._run_pending_cleanup()
    assert (old / 'projects/fixture/manual.txt').read_bytes() == b'private translation'
    assert (old / 'config/marker.txt').read_bytes() == b'preferences'

    assert (old / marker).read_text() == '42'
    await state.relocate_home(new)
    assert (new / marker).read_text() == '42'
    assert state.root == new
    assert state.app_db.get_setting('sentinel') == 'before'
    assert not (old / 'projects').exists()
    assert (new / 'projects/fixture/manual.txt').read_bytes() == b'private translation'
    assert (new / 'config/marker.txt').read_bytes() == b'preferences'


def test_upgrade_cleanup_requires_matching_copy_and_valid_relative_path(state, tmp_path):
    old = tmp_path / 'legacy'
    old_project = old / 'projects/fixture'
    old_project.mkdir(parents=True)
    new_project = state.root / 'projects/fixture'
    files = []
    for name in ['missing', 'changed', 'copied']:
        source = old_project / name
        source.write_bytes(b'old')
        files.append(str(source))
        if name != 'missing':
            (new_project / name).write_bytes(b'old' if name == 'copied' else b'new')
    outsider = tmp_path / 'independent.txt'
    outsider.write_bytes(b'keep')
    files.append(str(outsider))
    (old / 'other-folder').mkdir()
    state.app_db.set_setting('pending_cleanup', json.dumps({'old_home': str(old), 'files': files}))
    state._run_pending_cleanup()
    assert (old_project / 'missing').read_bytes() == b'old'
    assert (old_project / 'changed').read_bytes() == b'old'
    assert not (old_project / 'copied').exists()
    assert outsider.read_bytes() == b'keep'
    assert (old / 'other-folder').is_dir()
    assert not state.app_db.get_setting('pending_cleanup')


@pytest.mark.parametrize('invalid', ['null', '[]', '{"files": [null]}', '{"old_home":"."}'])
def test_invalid_cleanup_record_is_discarded_without_traversal(state, invalid, monkeypatch):
    monkeypatch.chdir(state.root)
    state.app_db.set_setting('pending_cleanup', invalid)
    state._run_pending_cleanup()
    assert (state.root / 'projects/fixture/manual.txt').exists()
    assert not state.app_db.get_setting('pending_cleanup')

async def test_relocation_rejects_foreign_target_even_if_source_subdir_absent(state, tmp_path):
    from server.errors import ApiError
    new = tmp_path / 'new'
    target = new / 'backups/other.bin'
    target.parent.mkdir(parents=True)
    target.write_bytes(b'preserve')
    with pytest.raises(ApiError) as exc:
        await state.relocate_home(new)
    assert exc.value.code == 'DEST_CONFLICT'
    assert target.read_bytes() == b'preserve'


async def test_disconnect_and_duplicate_submission_do_not_split_roots(state, tmp_path, monkeypatch):
    import asyncio
    import threading
    from server import state as module
    from server.errors import ApiError

    started, resume = threading.Event(), threading.Event()
    copy = module._copy_tree

    def pause_once(src, dst):
        if not started.is_set():
            started.set()
            assert resume.wait(10)
        return copy(src, dst)

    monkeypatch.setattr(module, '_copy_tree', pause_once)
    new = tmp_path / 'new'
    task = asyncio.create_task(state.relocate_home(new))
    try:
        assert await asyncio.to_thread(started.wait, 5)
        with pytest.raises(ApiError) as exc:
            await state.relocate_home(tmp_path / 'other')
        assert exc.value.status == 409
    finally:
        task.cancel()
        resume.set()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert state.root == new
    assert state.jobs.app_db is state.app_db
    assert state.app_db.get_setting('sentinel') == 'before'
    assert (new / 'projects/fixture/manual.txt').read_bytes() == b'private translation'


async def test_catalog_drafts_and_quota_rebind_after_move(state, tmp_path):
    from server.private_drafts import access
    from server.api.drafts import Edit, Reader
    from server.workspaces import ProjectState
    from server.project_delete import recover_project_deletions
    await state.run_sync(recover_project_deletions, state.app_db, state.project_manager)
    db = state.project_manager.create_project('A', '')
    ident = db.get_meta('translation_project_id')
    db.close()
    reader = Reader(profile='a' * 64)
    edit = Edit(profile=reader.profile, language='', revision=0, resource='prompts',
                dirty=True, value={'entries':[]})
    await state.run_sync(access, ProjectState(state), edit, True)
    await state.relocate_home(tmp_path / 'new')
    assert state.project_manager.catalog.db is state.app_db
    assert state.quota.path == state.root / 'data' / 'app.db'
    assert state.project_manager.catalog.check('A') == (ident, 1)
    assert (await state.run_sync(access, ProjectState(state), reader, False))['records']['prompts']['dirty']
