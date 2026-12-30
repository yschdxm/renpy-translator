from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from server.errors import ApiError
from server.tasks import platforms
from server.tasks.export import start_export_game
from services import game_export
from services.export_healer import ExportHealer


@pytest.mark.parametrize('start', [.45, .95])
async def test_android_progress_is_scoped_and_replayable(tmp_path, monkeypatch, start):
    from server.appdb import AppDatabase
    from server.jobs.registry import JobRegistry, Job

    async def invoke(fn, *args):
        return fn(*args)

    def build(folder, info, target, output, root, job):
        if target == 'android':
            job.emit_progress(.15, '正在下载 JDK... (0 B)')
            for n in range(101):
                job.emit_progress(.15 + n * .001, f'正在下载 JDK... ({n}/100 B)')
            for n in range(100):
                job.emit_progress(.75, f'正在下载 Gradle... ({n} B)')
            job.emit_progress(.90, '正在签名 APK...')
        return target

    monkeypatch.setattr(platforms, '_exports_dir', lambda *_: tmp_path)
    monkeypatch.setattr(platforms, 'package', build)
    state = SimpleNamespace(run_sync=invoke, root=tmp_path)
    folder = tmp_path / 'snapshot'
    folder.mkdir()
    info = dict(project='sample', batch='batch', pending=['pc', 'android', 'mac'], published={})
    db = AppDatabase(tmp_path / 'test.db')
    try:
        job_id = db.create_job('export.game', '导出游戏', {})
        job = Job(JobRegistry(db, None), job_id, 'export.game', '导出游戏')
        result = await platforms.publish(state, job, folder, info, start=start)
        assert result['success']
        events = db.get_events(job_id)
        rows = [e['data'] for e in events if e['kind'] == 'progress']
        values = [row['value'] for row in rows]
        assert values == sorted(values) and values[-1] == 1
        end = next(row for row in rows if row['text'] == '正在下载 JDK... (100/100 B)')
        assert end['value'] == pytest.approx(start + (.99 - start) * (1 + 4 * .25) / 6, abs=.0001)
        assert any(row['text'] == '正在下载 JDK... (0/100 B)' for row in rows)
        assert 1 <= sum('Gradle' in e['data']['text'] for e in events if e['kind'] == 'log') <= 2
    finally:
        db.close()


@pytest.mark.parametrize('extra', [[], ['android']])
async def test_one_preparation_failed_only_retry(tmp_path, sample_project, monkeypatch, extra):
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
        if target == 'android':
            job.emit_progress(.15, '正在下载 JDK... (0/100 B)')
            job.emit_progress(.28, '正在下载 JDK... (100/100 B)')
        return target + '.zip'

    monkeypatch.setattr(platforms, 'package', package)
    job = Mock(id='abc123def456')
    sample_project.set_meta_many({'translation_project_id': 'demo-id', 'workspace_generation': '1',
                                  'style_guide': 'en'})
    await start_export_game(state, targets=['pc', 'mac', *extra])
    body = state.jobs.create.call_args.args[3]
    result = await body(job)
    ready = {t: t + '.zip' for t in ['pc', *extra]}
    assert result['packages'] == ready
    events = [c.args for c in job.emit_progress.call_args_list]
    values = [v for v, _ in events]
    assert values == sorted(values)
    assert next(v for v, t in events if '正在打包 PC' in t) == (.45 if extra else .95)
    if extra:
        begin, end = [v for v, t in events if '下载 JDK' in t]
        assert end - begin >= .04
    assert result['platform_errors'] == {'mac': 'SDK 缺少 macOS 应用壳或启动器，请安装完整的对应版本 SDK'}
    state.app_db.get_job.return_value = dict(kind='export.game', status='failed', result=result)
    old = sample_project.get_meta('style_guide')
    sample_project.set_meta('style_guide', 'fr')
    with pytest.raises(ApiError):
        await platforms.retry(state, job.id)
    sample_project.set_meta('style_guide', old)
    await platforms.retry(state, job.id)
    final = await state.jobs.create.call_args.args[3](job)
    assert final['packages'] == {**ready, 'mac': 'mac.zip'}
    assert final['success'] and runs == ['pc', 'mac', *extra, 'mac']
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
        guide = zip_file.read('README.txt').decode('utf-8')
        for name in ('test.apk', 'game-0001.rtdata', 'game-0004.rtdata'):
            assert name in guide
        assert '多选' in guide and '文件夹' in guide and 'Extract' not in guide


def test_volume_guide_follows_translation_target(tmp_path):
    from services.android_offline import bundle
    from zipfile import ZipFile
    apk, part = tmp_path / 'name.apk', tmp_path / 'game-0001.rtdata'
    apk.write_bytes(b'apk')
    part.write_bytes(b'data')
    with ZipFile(bundle(apk, [part], lambda: None, locale='ja')) as archive:
        guide = archive.read('README.txt').decode('utf8')
        assert 'フォルダー' in guide and 'インストール' in guide
        assert 'name.apk' in guide and 'game-0001.rtdata' in guide
        assert '文件夹' not in guide and 'Extract' not in guide


def test_all_target_languages_cover_installer_and_guide(tmp_path):
    import json
    from services.android_install_text import INSTALL_TEXT
    from services.android_offline import _activity, _instructions
    from services.translation_targets import TARGETS

    assert INSTALL_TEXT.keys() == TARGETS.keys()
    parts = [tmp_path / f'game-{n:04}.rtdata' for n in (1, 2)]
    for locale, labels in INSTALL_TEXT.items():
        java = _activity('testtoken', locale)
        guide = _instructions(tmp_path / 'demo.apk', parts, locale)
        assert 'getDefault()' not in java and 'rt_testtoken' in java
        for label in (labels.folder, labels.files, labels.next_file, labels.importing,
                      labels.invalid, labels.alternate, labels.retry):
            assert label.strip() and json.dumps(label) in java, locale
        for label in (labels.folder, labels.files, labels.retry, labels.extract,
                      labels.install, labels.select):
            assert label.strip() and label in guide, locale
        assert all(part.name in guide for part in parts)


def test_mobile_identity():
    from services.android_build import identity
    opt = dict(project_id='1', locale='en')
    assert identity(opt) != identity(dict(opt, locale='de'))
    assert identity(opt) == identity(dict(opt, identity='default'))
    assert identity(dict(opt, package='com.demo.game'))[0] == 'com.demo.game'
    for bad in [dict(package='123'), dict(identity='../dir')]:
        with pytest.raises(ValueError):
            identity(dict(opt, **bad))

def test_snapshot_reports_partial_mib_without_rounding_to_complete(tmp_path):
    from services.transfer_progress import transfer_stage
    assert transfer_stage('正在校验 APK', (2 << 20) - 1, 2 << 20) == '正在校验 APK... (1.99/2 MiB)'
    (tmp_path / 'archive.rpa').write_bytes(b'a' * (2 << 20))
    events = []
    digest = platforms.tree_version(tmp_path, lambda: None, lambda v, text: events.append((v, text)))
    assert (.5, '正在核对游戏目录... (1/2 MiB)') in events
    assert events[-1] == (1., '正在核对游戏目录... (2/2 MiB)')
    assert digest == platforms.tree_version(tmp_path, lambda: None)
