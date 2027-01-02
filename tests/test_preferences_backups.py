import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from server.api import backups
from server.api.preferences import (Preferences, keep_preferences, preferences,
                                    read_preferences, save_preferences)
from server.api.projects import _initialize, _prepare_original
from server.errors import ApiError
from server import originals
from server.state import AppState
from translate_options import parse_options


@pytest.fixture
def state(tmp_path, monkeypatch):
    import tempfile
    monkeypatch.setattr(tempfile, 'tempdir', str(tmp_path))
    home = tmp_path / 'data-root'
    monkeypatch.setenv('RT_HOME', str(home))
    home.mkdir()
    app = AppState(home)
    yield app
    app.app_db.close()


@pytest.fixture
def game(tmp_path):
    root = tmp_path / 'source'
    (root / 'game').mkdir(parents=True)
    (root / 'game' / 'script.rpyc').write_bytes(b'original')
    (root / 'game' / 'assets.rpa').write_bytes(b'assets')
    (root / 'run.exe').write_bytes(b'launcher')
    return root


job = SimpleNamespace(check_cancelled=lambda: None, emit_progress=lambda *_: None,
                      emit_log=lambda *_: None, cancel_event=None)


def test_old_user_keep(tmp_path, monkeypatch):
    import tempfile
    monkeypatch.setattr(tempfile, 'tempdir', str(tmp_path))
    monkeypatch.setenv('RT_HOME', str(tmp_path))
    (tmp_path / 'data').mkdir()
    (tmp_path / 'data/app.db').touch()
    state = AppState(tmp_path)
    try:
        state.app_db.set_setting('auto_update_check', '0')
        assert asyncio.run(read_preferences(state))['existing']
        asyncio.run(keep_preferences(state))
        assert asyncio.run(read_preferences(state))['completed']
        assert not preferences(state).auto_check
        assert not preferences(state).backup
        assert not state.app_db.get_setting('project_defaults')
    finally:
        state.app_db.close()


def test_new_defaults_and_project_independence(state):
    p = preferences(state)
    assert p.backup and p.options().preset == 'deep'
    assert not asyncio.run(read_preferences(state))['existing']
    p = Preferences(preset='custom', flags={'glossary':False}, keep_names=True,
                    auto_check=False, style='自然')
    asyncio.run(save_preferences(p, state))
    db = state.project_manager.create_project('demo', '')
    try:
        db.insert_characters([{'variable':'a','display_name':'Alice'}])
        _initialize(db, preferences(state), '')
        asyncio.run(save_preferences(Preferences(preset='bulk'), state))
        options = parse_options(db.get_meta('translate_options'))
        assert options.preset == 'custom' and not options.glossary
        assert db.get_meta('style_guide') == '自然'
        assert db.get_characters()[0]['keep_original']
        db.keep_original_names(False)
        db.insert_characters([{'variable':'b', 'display_name':'Bob'}])
        names = {r['display_name']: r['keep_original'] for r in db.get_characters()}
        assert names == {'Alice':False, 'Bob':True}
        assert not preferences(state).options().context
    finally:
        db.close()


def test_dedup_restore_and_deletion(state, game):
    first = originals.archive(state, game, 'demo', '', job)
    assert originals.archive(state, game, 'alias', '', job) == first
    for name in ('demo', 'alias'):
        db = state.project_manager.create_project(name, str(game))
        originals.link(db, first)
        db.close()
    data = originals.inventory(state, preferences(state))
    assert len(data['items']) == 1
    assert sorted(data['items'][0]['current']) == ['alias', 'demo']
    with pytest.raises(ApiError):
        asyncio.run(backups.delete(backups.Removal(ids=[first]), state))
    (game / 'game/script.rpyc').unlink()
    s = {'backup_id':first}
    asyncio.run(_prepare_original(state, job, 'demo', s, []))
    restored = Path(s['dir'])
    assert (restored / 'game/script.rpyc').read_bytes() == b'original'
    assert (restored / 'run.exe').is_file()
    state.project_manager.delete_project('alias')
    assert originals.inventory(state, preferences(state))['items'][0]['current'] == ['demo']
    asyncio.run(backups.delete(backups.Removal(ids=[first], confirm_linked=True), state))
    assert state.project_manager.project_exists('demo')
    assert not originals.catalog(state)


def test_update_history_and_corruption(state, game):
    db = state.project_manager.create_project('demo', '')
    try:
        a = originals.archive(state, game, 'demo', '', job)
        originals.link(db, a)
        (game / 'game/script.rpyc').write_bytes(b'v2')
        b = originals.archive(state, game, 'demo', '', job)
        originals.link(db, b)
        rows = originals.inventory(state, preferences(state))['items']
        assert rows[0]['history'] == ['demo'] and rows[0]['retained'] == ['demo']
        assert rows[1]['current'] == ['demo']
        path = Path(rows[1]['folder']) / (b + '.zip')
        path.write_bytes(b'corrupt')
        with pytest.raises(ValueError):
            originals.verify(state, b, job, state.temp_dir / 'bad')
        assert not (state.temp_dir / 'bad').exists()
        assert originals.catalog(state)[b]['verified'] is False
        originals.link(db, '')
        assert not db.get_meta('original_backup')
    finally:
        db.close()


def test_per_request_disable_and_cancel(state, game):
    _, key = asyncio.run(_prepare_original(state,job,'demo',{'dir':str(game),'backup':False},[]))
    assert not key and not originals.catalog(state)
    def cancel():
        raise RuntimeError('cancelled')
    with pytest.raises(RuntimeError):
        originals.archive(state, game, 'demo', '',
                          SimpleNamespace(check_cancelled=cancel, emit_progress=lambda *_: None))
    assert not originals.catalog(state)
    assert not list((state.root / 'backups').rglob('*.part'))


@pytest.mark.parametrize('android', [False, True, 'wrapped'])
async def test_create_then_repair_from_archive_without_source(state, game, monkeypatch, android):
    from server.api.projects import _make_create_body, _make_update_body
    import shutil

    async def no_work(*a, **kw):
        return []

    async def sdk(*a, **kw):
        return '/fake/sdk'

    async def generate(sdk_path, work, *a, **kw):
        scripts = work / 'game'
        assert (scripts / 'script.rpyc').read_bytes() == b'original'
        if android == 'wrapped':
            assert (scripts / 'images.rpa').read_bytes() == b'images'
            assert Path(sdk_path).name == 'renpy-8.5.3-sdk'
            assert (scripts / 'script_version.txt').read_bytes() == b'(8, 3, 4)'
        (scripts / 'script.rpyc').write_bytes(b'recompiled')
        (scripts / 'tl/chinese').mkdir(parents=True)

    logs = []
    monkeypatch.setattr(job, 'emit_log', logs.append)
    if android == 'wrapped':
        monkeypatch.setattr('sdk_manager.find_installed_sdks', lambda: [
            ((8, 3, 4), '/fake/renpy-8.3.4-sdk'), ((8, 5, 3), '/fake/renpy-8.5.3-sdk')])
        monkeypatch.setattr('server.sdk_download.make_download_body',
                            lambda *a, **kw: pytest.fail('不应下载 SDK'))
    for module in ('services.project_creation', 'services.project_update'):
        if android != 'wrapped':
            monkeypatch.setattr(module + '.resolve_sdk_or_raise', sdk)
        monkeypatch.setattr(module + '.unpack_and_decompile', no_work)
        monkeypatch.setattr(module + '.generate_tl_templates', generate)
        monkeypatch.setattr(module + '.refresh_characters', lambda *a: None)
        monkeypatch.setattr(module + '.locate_ui_hints', no_work)
        monkeypatch.setattr(module + '.parse_tl_dir', lambda *a: {'dialogues': [], 'ui_texts': []})
    monkeypatch.setattr('server.api.embedded.schedule_local_scan', lambda *a: None)
    await save_preferences(Preferences(preset='light', style='原项目'), state)
    if android:
        from zipfile import ZipFile
        upload = state.temp_dir / 'uploads/demo'
        upload.mkdir(parents=True)
        base = upload / 'app.apk'
        with ZipFile(base, 'w') as z:
            z.writestr('AndroidManifest.xml', '<manifest package="org.example" versionCode="1"/>')
            z.writestr('assets/x-game/x-script.rpyc', b'original')
            if android == 'wrapped':
                import io
                import tarfile
                binary = io.BytesIO()
                stamp = b"version = '8.5.3.26051504'"
                with tarfile.open(fileobj=binary, mode='w:gz') as tar:
                    member = tarfile.TarInfo('renpy/vc_version.py')
                    member.size = len(stamp)
                    tar.addfile(member, io.BytesIO(stamp))
                z.writestr('assets/private.mp3', binary.getvalue())
                z.writestr('assets/x-game/x-script_version.txt', '(8, 3, 4)')
        if android == 'wrapped':
            data = base.read_bytes()
            base.unlink()
            base = upload / 'edition.zip'
            with ZipFile(base, 'w') as z:
                z.writestr('files/app.apk', data)
                z.writestr('data/images.rpa', b'images')
        source = {'zip_path': base, 'parts': [base]}
        await _make_create_body(state, 'demo', source, [upload])(job)
        assert not base.exists()
    else:
        await _make_create_body(state, 'demo', {'dir': str(game)}, [])(job)
    data = originals.inventory(state, preferences(state))
    key = data['items'][0]['id']
    shutil.rmtree(game)
    await save_preferences(Preferences(preset='bulk', style='新项目'), state)
    await _make_update_body(state, 'demo', {'backup_id': key}, [])(job)
    assert not list(state.temp_dir.glob('restore-*'))
    db = state.project_manager.open_project('demo')
    try:
        assert db.get_meta('original_backup') == key
        assert db.get_meta('source_platform') == ('android' if android else 'pc')
        if android == 'wrapped':
            assert db.get_meta('source_engine') == '8.5.3'
            assert db.get_meta('sdk_version') == '8.5.3'
            assert db.get_meta('sdk_exact') == '1'
            assert sum('Ren’Py 8.5.3' in line for line in logs) == 2
        assert db.get_meta('style_guide') == '原项目'
        assert parse_options(db.get_meta('translate_options')).preset == 'light'
    finally:
        db.close()


def test_backup_byte_progress_and_cancel(state, game):
    (game / 'game' / 'assets.rpa').write_bytes(b'x' * (3 << 20))
    events = []
    tracker = SimpleNamespace(**(vars(job) | dict(emit_progress=lambda p, t: events.append((p, t)))))
    key = originals.archive(state, game, 'demo', '', tracker)
    assert any('校验值' in text and 'MiB' in text for _, text in events)
    for extract in (None, state.temp_dir / 'restored'):
        events.clear()
        originals.verify(state, key, tracker, extract)
        assert any(0 < p < 1 and '校验' in t and 'MiB' in t for p, t in events)
        assert [p for p, _ in events] == sorted(p for p, _ in events)
        if extract:
            assert any('解压' in t and 'MiB' in t for _, t in events)
            assert events[-1][0] <= 0.05
            assert (extract / 'original' / 'game' / 'assets.rpa').stat().st_size == 3 << 20
        else:
            assert events[-1][0] >= 0.95
    events.clear()

    def cancel():
        if any('MiB' in t and p > 0.01 for p, t in events):
            raise InterruptedError

    tracker.check_cancelled = cancel
    with pytest.raises(InterruptedError):
        originals.verify(state, key, tracker, state.temp_dir / 'cancelled')
    assert originals.catalog(state)[key]['verified'] is True
    assert not (state.temp_dir / 'cancelled').exists()
