"""建项/更新在跑 SDK 之前备份原始 .rpyc；导出在打包前还原"""
import asyncio
import shutil
import threading
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from database import ProjectDatabase
from services.game_export import GameExporter
from server.api.export import start_export_game
from services.project_creation import ProjectCreator
from services.project_update import ProjectUpdater


class StubLogger:
    def info(self, *args, **kwargs):
        pass

    def warning(self, *args, **kwargs):
        pass

    def error(self, *args, **kwargs):
        pass


class FakeProjectManager:
    """最小项目管理器：建库/开库都返回同一个已连接实例"""

    def __init__(self, root: Path):
        self.root = root
        self._dbs = {}

    def _dir(self, name):
        return self.root / 'projects' / name

    def create_project(self, name, game_dir):
        pdir = self._dir(name)
        pdir.mkdir(parents=True)
        db = ProjectDatabase(str(pdir / 'project.db'))
        db.connect()
        db.set_meta('name', name)
        self._dbs[name] = db
        return db

    def open_project(self, name):
        return self._dbs.get(name)

    def project_dir(self, name):
        return self._dir(name)


def _game(root: Path, rpyc_bytes: bytes) -> Path:
    game = root / 'game'
    game.mkdir(parents=True, exist_ok=True)
    (game / 'script.rpyc').write_bytes(rpyc_bytes)
    return root


async def _noop_async(*args, **kwargs):
    return None


async def _no_unpack(*args, **kwargs):
    return []


def _fake_sdk_path(game_dir=None):
    return '/fake/sdk'


def test_creation_backs_up_before_sdk(tmp_path, monkeypatch):
    src = _game(tmp_path / 'src', b'original')
    pm = FakeProjectManager(tmp_path)
    seen = {}

    async def fake_templates(sdk_path, game_work_dir, *args, **kwargs):
        sidecar = game_work_dir / 'game' / 'script.rpyc.orig'
        seen['sidecar'] = sidecar.read_bytes()
        # SDK 加载 .rpy 时会就地覆盖同名 .rpyc
        (game_work_dir / 'game' / 'script.rpyc').write_bytes(b'sdk')

    monkeypatch.setattr('services.project_creation.unpack_and_decompile', _no_unpack)
    monkeypatch.setattr('services.project_creation.generate_tl_templates', fake_templates)
    monkeypatch.setattr('services.project_creation.refresh_characters', lambda *a, **k: None)
    monkeypatch.setattr('services.project_creation.locate_ui_hints', _noop_async)

    creator = ProjectCreator(pm, StubLogger(), _fake_sdk_path)
    result = asyncio.run(creator.create('demo', str(src), progress=lambda p, t: None))

    assert result['success'] is True
    assert seen['sidecar'] == b'original'


def _read_meta(db_path):
    db = ProjectDatabase(str(db_path))
    db.connect()
    try:
        return db.get_all_meta()
    finally:
        db.close()


def _patch_creation(monkeypatch, fake_templates):
    monkeypatch.setattr('services.project_creation.unpack_and_decompile', _no_unpack)
    monkeypatch.setattr('services.project_creation.generate_tl_templates', fake_templates)
    monkeypatch.setattr('services.project_creation.refresh_characters', lambda *a, **k: None)
    monkeypatch.setattr('services.project_creation.locate_ui_hints', _noop_async)


def test_creation_records_sdk_version(tmp_path, monkeypatch):
    src = _game(tmp_path / 'src', b'original')
    (src / 'game' / 'script_version.txt').write_text('(8, 2, 3)', encoding='utf-8')
    pm = FakeProjectManager(tmp_path)
    sdk = tmp_path / 'renpy-8.2.3-sdk'
    sdk.mkdir()
    _patch_creation(monkeypatch, _templates_making_tl)

    creator = ProjectCreator(pm, StubLogger(), lambda game_dir=None: str(sdk))
    asyncio.run(creator.create('demo', str(src), progress=lambda p, t: None))

    meta = _read_meta(pm.project_dir('demo') / 'project.db')
    assert meta['sdk_version'] == '8.2.3'
    assert meta['sdk_exact'] == '1'


def _seed_update(tmp_path):
    pm = FakeProjectManager(tmp_path)
    pm.create_project('demo', str(tmp_path / 'old'))
    pdir = pm.project_dir('demo')
    _game(pdir / 'game', b'old-original')
    (pdir / 'game' / 'game' / 'script.rpyc.orig').write_bytes(b'old-sidecar')
    new_src = _game(tmp_path / 'new', b'new-original')
    return pm, pdir, new_src


def _patch_update(monkeypatch, fake_templates):
    monkeypatch.setattr('services.project_update.unpack_and_decompile', _no_unpack)
    monkeypatch.setattr('services.project_update.generate_tl_templates', fake_templates)
    monkeypatch.setattr('services.project_update.parse_tl_dir',
                        lambda *a, **k: {'dialogues': [], 'ui_texts': []})
    monkeypatch.setattr('services.project_update.refresh_characters', lambda *a, **k: None)
    monkeypatch.setattr('services.project_update.locate_ui_hints', _noop_async)
    monkeypatch.setattr('services.embedded_table.regen_embedded_table', lambda *a, **k: None)


def test_update_backs_up_before_sdk(tmp_path, monkeypatch):
    pm, pdir, new_src = _seed_update(tmp_path)
    seen = {}

    async def fake_templates(sdk_path, game_work_dir, *args, **kwargs):
        game = game_work_dir / 'game'
        seen['sidecar'] = (game / 'script.rpyc.orig').read_bytes()
        (game / 'script.rpyc').write_bytes(b'sdk')
        (game / 'tl' / 'chinese').mkdir(parents=True)

    _patch_update(monkeypatch, fake_templates)

    updater = ProjectUpdater(pm, StubLogger(), _fake_sdk_path)
    report = asyncio.run(updater.update('demo', str(new_src), progress=lambda p, t: None))

    assert report['success'] is True
    assert seen['sidecar'] == b'new-original'


def test_update_records_sdk_version(tmp_path, monkeypatch):
    pm, pdir, new_src = _seed_update(tmp_path)
    (new_src / 'game' / 'script_version.txt').write_text('(8, 2, 3)',
                                                         encoding='utf-8')
    sdk = tmp_path / 'renpy-8.5.3-sdk'
    sdk.mkdir()
    _patch_update(monkeypatch, _templates_making_tl)

    updater = ProjectUpdater(pm, StubLogger(), lambda game_dir=None: str(sdk))
    asyncio.run(updater.update('demo', str(new_src), progress=lambda p, t: None))

    meta = _read_meta(pdir / 'project.db')
    assert meta['sdk_version'] == '8.5.3'
    assert meta['sdk_exact'] == '0'


def test_update_rollback_restores_old_sidecars(tmp_path, monkeypatch):
    pm, pdir, new_src = _seed_update(tmp_path)

    async def failing_templates(sdk_path, game_work_dir, *args, **kwargs):
        raise RuntimeError('sdk boom')

    _patch_update(monkeypatch, failing_templates)

    updater = ProjectUpdater(pm, StubLogger(), _fake_sdk_path)
    with pytest.raises(RuntimeError, match='sdk boom'):
        asyncio.run(updater.update('demo', str(new_src), progress=lambda p, t: None))

    game = pdir / 'game' / 'game'
    assert (game / 'script.rpyc.orig').read_bytes() == b'old-sidecar'
    assert (game / 'script.rpyc').read_bytes() == b'old-original'


class FakeJob:
    def __init__(self):
        self.cancel_event = threading.Event()
        self.logs = []
        self.progress = []

    def emit_log(self, msg):
        self.logs.append(msg)

    def emit_progress(self, value, text=''):
        self.progress.append((value, text))

    def check_cancelled(self):
        pass


class FakeDB:
    def __init__(self, meta=None):
        self.meta = dict(meta or {})

    def get_dialogue_count(self):
        return {'total': 0, 'translated': 0}

    def get_ui_text_count(self):
        return {'total': 0, 'translated': 0}

    def get_char_dict_count(self):
        return {'total': 0, 'translated': 0}

    def get_meta(self, key, default=''):
        return self.meta.get(key, default)

    def set_meta(self, key, value):
        self.meta[key] = value


class FakeState:
    def __init__(self, root, project_dir, db):
        self.root = root
        self.current_project = 'demo'
        self.project_manager = SimpleNamespace(project_dir=lambda name: project_dir)
        self.db = db
        self.logger = StubLogger()
        self.translator = None
        self.bodies = []
        self.jobs = SimpleNamespace(create=self._create)

    def _create(self, kind, label, payload, body, exclusive=False):
        self.bodies.append(body)
        return SimpleNamespace(id='job-1')

    async def db_call(self, fn, *args):
        return fn(*args)

    async def run_sync(self, fn, *args, **kwargs):
        return fn(*args, **kwargs)


def _setup_export(tmp_path, monkeypatch, meta):
    """搭好导出任务体（假 state / 导出器 / 校验器 / SDK 取用）并创建任务。

    导出器只负责搭出导出目录，移除反编译源码走真实的 GameExporter 逻辑。
    返回 (state, job)；任务体由调用方执行。
    """
    project_dir = tmp_path / 'projects' / 'demo'
    (project_dir / 'game' / 'game').mkdir(parents=True)
    (project_dir / 'game' / 'game' / 'script_version.txt').write_text(
        '(8, 2, 3)', encoding='utf-8')
    sdk_dir = tmp_path / 'renpy-8.5.3-sdk'
    sdk_dir.mkdir()
    state = FakeState(tmp_path, project_dir, FakeDB(meta=meta))
    seen = {}

    class FakeExporter:
        def __init__(self, project_manager, db, logger):
            self._db = db

        def drop_decompiled_sources(self, export_dir, log):
            real = object.__new__(GameExporter)
            real.db = self._db
            return real.drop_decompiled_sources(export_dir, log)

        def export(self, project_name, log, progress, export_dir,
                   cancel_event=None, language_switch='inline'):
            game = Path(export_dir) / 'game'
            (game / 'tl' / 'chinese').mkdir(parents=True)
            (game / 'x.rpyc').write_bytes(b'sdk')
            (game / 'x.rpyc.orig').write_bytes(b'original')
            (game / 'x.rpy').write_text('label start:\n', encoding='utf-8')
            (game / 'k.rpy').write_text('screen k():\n', encoding='utf-8')
            (game / 'tl' / 'chinese' / 'y.rpy').write_text(
                'translate chinese strings:\n', encoding='utf-8')
            (game / 'tl' / 'chinese' / 'y.rpyc').write_bytes(b'sdk-tl')
            seen['exported'] = True
            return {'success': True, 'message': ''}

    class FakeHealer:
        def __init__(self, *args, **kwargs):
            pass

        async def validate_and_heal(self, export_dir, log, cancel_check=None,
                                    cancel_event=None):
            game = Path(export_dir) / 'game'
            seen['rpyc_at_validation'] = (game / 'x.rpyc').read_bytes()
            seen['sidecar_at_validation'] = (game / 'x.rpyc.orig').exists()
            seen['decompiled_at_validation'] = (game / 'x.rpy').exists()
            return 'ok'

    monkeypatch.setattr('services.game_export.GameExporter', FakeExporter)
    monkeypatch.setattr('services.export_healer.ExportHealer', FakeHealer)

    async def fake_ensure(state_, game_dir, job, *, action='创建', progress=None):
        seen['ensure_action'] = action
        if progress is not None:
            progress(1.0, 'sdk ready')
        return str(sdk_dir)

    monkeypatch.setattr('server.sdk_download.ensure_sdk', fake_ensure)

    asyncio.run(start_export_game(state))
    job = FakeJob()
    state.seen = seen
    return state, job


def _run_export(tmp_path, monkeypatch, meta):
    """搭好并跑完导出任务体，返回 (state, job)。"""
    state, job = _setup_export(tmp_path, monkeypatch, meta)
    asyncio.run(state.bodies[0](job))
    return state, job


def _zip_path(tmp_path):
    return tmp_path / 'exports' / 'demo' / 'demo-translated.zip'


def test_export_zip_has_no_sidecar_and_original_bytes(tmp_path, monkeypatch):
    """导出任务体：校验时 SDK 字节码与反编译源码都在；打包前源码已移除、
    字节码已还原为游戏原始字节码，保留清单里的反编译文件留在包内"""
    state, job = _run_export(tmp_path, monkeypatch, {
        'decompiled_rpy_files': '["game/x.rpy", "game/k.rpy"]',
        'kept_decompiled_files': '["game/k.rpy"]'})

    with zipfile.ZipFile(_zip_path(tmp_path)) as zf:
        names = zf.namelist()
        assert not any(n.endswith('.orig') for n in names)
        assert 'game/x.rpy' not in names
        assert 'game/k.rpy' in names
        assert zf.read('game/x.rpyc') == b'original'
    assert state.seen == {'rpyc_at_validation': b'sdk', 'sidecar_at_validation': True,
                          'decompiled_at_validation': True, 'ensure_action': '导出',
                          'exported': True}
    assert any('已还原 1 个' in msg for msg in job.logs)


@pytest.mark.parametrize('manifest,missing', [
    ('["game/x.rpy", "game/k.rpy"]', True),
    ('["game/k.rpy"]', True),
    ('["game/x.rpy", "game/x.rpy.broken"]', False),
])
def test_export_warns_for_missing_originals_by_path(tmp_path, monkeypatch, manifest, missing):
    _, job = _run_export(tmp_path, monkeypatch, {'decompiled_rpy_files': manifest})
    assert any('未备份' in msg for msg in job.logs) is missing


@pytest.mark.parametrize('key,manifest', [
    ('decompiled_rpy_files', 'not-json'),
    pytest.param('decompiled_rpy_files', '[' * 5000 + ']' * 5000, id='deep-decompiled'),
    pytest.param('kept_decompiled_files', '[' * 5000 + ']' * 5000, id='deep-kept'),
])
def test_export_fails_early_on_corrupt_decompiled_list(tmp_path, monkeypatch, key, manifest):
    """项目库里的反编译清单损坏：导出开始就终止，不产出 zip"""
    state, job = _setup_export(tmp_path, monkeypatch, {key: manifest})

    with pytest.raises(RuntimeError, match='清单损坏'):
        asyncio.run(state.bodies[0](job))

    assert not state.seen, '清单损坏时不应取用 SDK 或开始导出'
    assert not _zip_path(tmp_path).exists()


def test_export_progress_never_goes_backwards(tmp_path, monkeypatch):
    """SDK 下载的进度映射不超过导出起点，下载完进度不回退"""
    _, job = _run_export(tmp_path, monkeypatch,
                         {'decompiled_rpy_files': '["game/x.rpy"]'})

    values = [value for value, _ in job.progress]
    assert values and values[0] <= 0.01
    assert values == sorted(values)


def test_export_records_sdk_version(tmp_path, monkeypatch):
    """导出用到的 SDK 版本写进项目库；与引擎不一致时记为 0"""
    state, _ = _run_export(tmp_path, monkeypatch,
                           {'decompiled_rpy_files': '["game/x.rpy"]'})

    assert state.db.meta['sdk_version'] == '8.5.3'
    assert state.db.meta['sdk_exact'] == '0'


def test_export_failure_after_validation_writes_no_zip(tmp_path, monkeypatch):
    """还原原始字节码失败：任务失败，不产出 zip"""
    def failing(src, dst, *args, **kwargs):
        raise OSError('disk full')

    monkeypatch.setattr(shutil, 'copy2', failing)

    with pytest.raises(RuntimeError, match='还原'):
        _run_export(tmp_path, monkeypatch,
                    {'decompiled_rpy_files': '["game/x.rpy"]'})

    assert not _zip_path(tmp_path).exists()


def _fake_ensurer(seen):
    async def _ensure(game_dir, action, progress):
        seen['game_dir'] = game_dir
        seen['action'] = action
        progress(0.5, 'x')
        return '/fake/sdk'
    return _ensure


async def _templates_making_tl(sdk_path, game_work_dir, *args, **kwargs):
    (game_work_dir / 'game' / 'tl' / 'chinese').mkdir(parents=True)


def test_creation_passes_ensurer_and_progress_range(tmp_path, monkeypatch):
    src = _game(tmp_path / 'src', b'original')
    pm = FakeProjectManager(tmp_path)
    seen = {}
    progress_seen = []

    monkeypatch.setattr('services.project_creation.unpack_and_decompile', _no_unpack)
    monkeypatch.setattr('services.project_creation.generate_tl_templates', _templates_making_tl)
    monkeypatch.setattr('services.project_creation.refresh_characters', lambda *a, **k: None)
    monkeypatch.setattr('services.project_creation.locate_ui_hints', _noop_async)

    creator = ProjectCreator(pm, StubLogger(), ensure_sdk=_fake_ensurer(seen))
    asyncio.run(creator.create(
        'demo', str(src), progress=lambda p, t: progress_seen.append((p, t))))

    assert seen['action'] == '创建'
    assert Path(seen['game_dir']) == pm.project_dir('demo') / 'game'
    assert any(0.50 <= p <= 0.55 and t == 'x' for p, t in progress_seen)


def test_update_passes_ensurer_and_progress_range(tmp_path, monkeypatch):
    pm, pdir, new_src = _seed_update(tmp_path)
    seen = {}
    progress_seen = []

    _patch_update(monkeypatch, _templates_making_tl)

    updater = ProjectUpdater(pm, StubLogger(), ensure_sdk=_fake_ensurer(seen))
    report = asyncio.run(updater.update(
        'demo', str(new_src), progress=lambda p, t: progress_seen.append((p, t))))

    assert report['success'] is True
    assert seen['action'] == '更新'
    assert Path(seen['game_dir']) == pdir / 'game'
    assert any(0.50 <= p <= 0.55 and t == 'x' for p, t in progress_seen)
