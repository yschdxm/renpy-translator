from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from server.errors import ApiError
from server.tasks import platforms
from server.tasks.export import start_export_game
from services import game_export
from services.export_healer import ExportHealer


async def test_one_preparation_failed_only_retry(tmp_path, sample_project, monkeypatch):
    async def invoke(fn, *args, **kwargs):
        return fn(*args, **kwargs)

    state = SimpleNamespace(db=sample_project, db_call=invoke, run_sync=invoke, root=tmp_path,
                            project_manager=Mock(), jobs=Mock(), app_db=Mock(),
                            current_project='demo', translator=None, logger=Mock())
    project = tmp_path / 'projects/demo'
    (project / 'game/game').mkdir(parents=True)
    state.project_manager.project_dir.return_value = project
    monkeypatch.setattr('server.sdk_download.ensure_sdk', AsyncMock(return_value='fixture'))
    exporter = Mock()

    def prepare(*args, export_dir, **kwargs):
        (export_dir / 'game').mkdir(parents=True)
        (export_dir / 'game/test.rpyc').write_bytes(b'validated')
        return {'success': True}
    exporter.export.side_effect = prepare
    monkeypatch.setattr(game_export, 'GameExporter', Mock(return_value=exporter))
    validate = AsyncMock(return_value='ok')
    monkeypatch.setattr(ExportHealer, 'validate_and_heal', validate)
    runs = []

    def package(folder, info, target, output, root, job):
        assert (folder / 'content/game/test.rpyc').read_bytes() == b'validated'
        runs.append(target)
        if runs == ['pc', 'mac']:
            raise ValueError('SDK 缺少 macOS 应用壳或启动器')
        return target + '.zip'

    monkeypatch.setattr(platforms, 'package', package)
    job = Mock(id='abc123def456')
    sample_project.set_meta('style_guide', 'en')
    await start_export_game(state, targets=['pc', 'mac'])
    body = state.jobs.create.call_args.args[3]
    result = await body(job)
    assert result['packages'] == {'pc': 'pc.zip'}
    assert result['platform_errors'] == {'mac': 'SDK 缺少 macOS 应用壳或启动器，请安装完整的对应版本 SDK'}
    state.app_db.get_job.return_value = dict(kind='export.game', status='failed', result=result)
    old = sample_project.get_meta('style_guide')
    sample_project.set_meta('style_guide', 'fr')
    with pytest.raises(ApiError):
        await platforms.retry(state, job.id)
    sample_project.set_meta('style_guide', old)
    await platforms.retry(state, job.id)
    final = await state.jobs.create.call_args.args[3](job)
    assert final['packages'] == {'pc': 'pc.zip', 'mac': 'mac.zip'}
    assert final['success'] and runs == ['pc', 'mac', 'mac']
    with pytest.raises(ApiError):
        await platforms.retry(state, job.id)
    assert exporter.export.call_count == validate.await_count == 1


def test_changed_scripts_only(tmp_path):
    from services.platform_export import changed_bytecode
    from services.android_build import payload
    original, work, edits = [tmp_path / n for n in ('source', 'work', 'edits')]
    for path in [original, work]:
        path.mkdir()
        (path / 'story.rpy').write_text('same')
        (path / 'screen.rpy').write_text('old')
    (work / 'screen.rpy').write_text('new')
    with pytest.raises(ValueError):
        changed_bytecode(original, work, edits)
    (work / 'screen.rpyc').write_bytes(b'new')
    (work / 'story.rpyc').write_bytes(b'validated')
    changed_bytecode(original, work, edits)
    for name in ('screen', 'story'):
        (work / (name + '.rpyc')).write_bytes(b'original')
    assert {name: p.read_bytes() for p, name in payload(work, edits)} == {
        'screen.rpyc': b'new', 'story.rpyc': b'original'}


def test_volume_boundaries(tmp_path):
    import hashlib
    import json
    from services.android_offline import split, bundle
    data = tmp_path / 'script'
    data.write_bytes(b'0123456789')
    parts, index = split(tmp_path, [(data, 'script.rpyc'), (data, 'other')], lambda: None, 6)
    assert len(parts) == 4
    assert b''.join(p.read_bytes() for p in parts) == data.read_bytes() * 2
    for part, rows in zip(parts, json.loads(index), strict=True):
        pos = 0
        for name, offset, length, sha in rows:
            blob = part.read_bytes()[pos:pos + length]
            assert blob == data.read_bytes()[offset:offset + length]
            assert hashlib.sha256(blob).hexdigest() == sha
            pos += length
    apk = tmp_path / 'test.apk'
    apk.write_bytes(b'apk')
    from zipfile import ZipFile
    with ZipFile(bundle(apk, parts, lambda: None)) as zip_file:
        assert zip_file.read('test.apk') == b'apk'
        assert zip_file.read('game-0001.rtdata') == b'012345'


def test_mobile_identity():
    from services.android_build import identity
    opt = dict(project_id='1', locale='en')
    assert identity(opt) != identity(dict(opt, locale='de'))
    assert identity(opt) == identity(dict(opt, identity='default'))
    assert identity(dict(opt, package='com.demo.game'))[0] == 'com.demo.game'
    for bad in [dict(package='123'), dict(identity='../dir')]:
        with pytest.raises(ValueError):
            identity(dict(opt, **bad))
