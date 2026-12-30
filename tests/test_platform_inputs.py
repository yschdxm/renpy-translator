"""多平台尝试共用校验结果，模拟工具只在临时发布目录写合成成品。"""
from collections import Counter
import os
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from server.tasks import platforms


@pytest.fixture
def batch(tmp_path, monkeypatch):
    sdk = tmp_path / 'sdk'
    out = tmp_path / 'out'
    folder = tmp_path / 'snapshot'
    work = tmp_path / 'work'
    source = tmp_path / 'source'
    for path in (sdk / 'lib', sdk / 'rapt', source, work / 'game', out):
        path.mkdir(parents=True)
    (sdk / 'lib/runtime').write_bytes(b'engine')
    (sdk / 'rapt/android').write_bytes(b'mobile')
    (work / 'game/data').write_bytes(b'game')
    info = dict(project='demo', batch='123456abcdef', pending=['pc', 'android', 'mac'], published={},
                sdk=str(sdk), source_root=str(source), supplements={},
                android=dict(project_id='demo', locale='fr', identity='default'))
    calls = Counter()
    digest = platforms.build.digest

    def counted(path, *args):
        calls[path] += 1
        return digest(path, *args)

    def desktop(temp, sdk, game, name, dest, target, check, progress):
        dest.write_bytes(target.encode())

    def android(temp, sdk, version, game, edits, name, dest, root, options, job, progress):
        dest.write_bytes(b'android')
        return dest

    async def invoke(fn, *args):
        return fn(*args)

    monkeypatch.setattr(platforms.build, 'digest', counted)
    monkeypatch.setattr(platforms.build, 'verify_sdk', lambda *_: '8.3.0')
    monkeypatch.setattr(platforms.build, 'desktop', desktop)
    monkeypatch.setattr('services.android_build.android', android)
    monkeypatch.setattr(platforms, '_exports_dir', lambda *_: out)
    state = SimpleNamespace(root=tmp_path, run_sync=invoke)
    job = SimpleNamespace(check_cancelled=lambda: None, emit_progress=lambda *_: None, emit_log=lambda *_: None)
    return SimpleNamespace(tmp_path=tmp_path, sdk=sdk, out=out, source=source, work=work,
                           info=info, job=job, state=state, folder=folder, android=android, calls=calls)


async def _export(b):
    manifests = platforms.snapshot(b.folder, b.work, b.tmp_path / 'edits', b.source, b.job.check_cancelled, b.info)
    return await platforms.publish(b.state, b.job, b.folder, b.info, manifests=manifests)


@pytest.mark.parametrize(('key', 'value', 'hint'), [
    ('package', 'invalid', '包名'), ('identity', 'bad id', '签名 ID'),
])
async def test_bad_android_options_do_not_block_desktop(batch, key, value, hint):
    batch.info['android'][key] = value
    result = await _export(batch)
    assert set(result['platform_errors']) == {'android'}
    assert hint in result['platform_errors']['android']
    assert batch.info['pending'] == ['android']
    assert set(result['packages']) == {'pc', 'mac'}
    assert {p.read_bytes() for p in batch.out.iterdir()} == {b'pc', b'mac'}


async def test_multi_platform_hashes_once_and_never_reads_another_platforms_package(batch, monkeypatch):
    extra = batch.tmp_path / 'pc.zip'
    extra.write_bytes(b'supplement')
    batch.info['supplements'] = {'pc': str(extra)}
    monkeypatch.setattr('services.target_package.enrich', lambda *args: (args[4], '', 0))
    monkeypatch.setattr(platforms.build, 'repack',
                        lambda src, dest, *args, **kwargs: dest.write_bytes(b'pc'))
    original = batch.android

    def build_android(*args, **kwargs):
        extra.unlink()  # PC 已经发布，删除 PC 专属原包不应中断其他平台。
        return original(*args, **kwargs)

    monkeypatch.setattr('services.android_build.android', build_android)
    result = await _export(batch)
    assert result['success'] and len(result['packages']) == 3
    for path in (batch.sdk / 'lib/runtime', batch.sdk / 'rapt/android', extra, batch.folder / 'content/game/data'):
        assert batch.calls[path] == 1


@pytest.mark.parametrize('change', ['overwrite', 'add', 'remove', 'supplement'])
async def test_publish_rechecks_inputs_before_rename(batch, monkeypatch, change):
    batch.info['pending'] = ['pc']
    runtime = batch.sdk / 'lib/runtime'
    if change == 'supplement':
        runtime = batch.tmp_path / 'pc.zip'
        runtime.write_bytes(b'origin')
        batch.info['supplements'] = {'pc': str(runtime)}
        monkeypatch.setattr('services.target_package.enrich', lambda *args: (args[4], '', 0))

    def mutate(dest):
        dest.write_bytes(b'unpublishable')
        if change == 'add':
            (runtime.parent / 'other').write_bytes(b'new')
        elif change == 'remove':
            runtime.unlink()
        else:
            old = runtime.stat()
            runtime.write_bytes(b'edited')
            os.utime(runtime, ns=(old.st_atime_ns, old.st_mtime_ns))

    monkeypatch.setattr(platforms.build, 'desktop', lambda *args, **kwargs: mutate(args[4]))
    monkeypatch.setattr(platforms.build, 'repack', lambda *args, **kwargs: mutate(args[1]))
    result = await _export(batch)
    assert set(result['platform_errors']) == {'pc'}
    assert not list(batch.out.iterdir())
    assert batch.calls[batch.sdk / 'rapt/android'] == 0


@pytest.mark.parametrize('when', ['during', 'between', 'edits', 'new'])
async def test_changed_shared_content_never_publishes_mixed_versions(batch, monkeypatch, when):
    batch.info['pending'] = ['pc', 'mac']
    edits = batch.tmp_path / 'edits'
    edits.mkdir()
    (edits / 'code').write_bytes(b'edit')
    content = batch.folder / 'content'
    data = content / ('edits/code' if when == 'edits' else 'game/data')

    def mutate():
        if when == 'new':
            (content / 'game/extra.log').write_bytes(b'new')
        else:
            before = data.stat()
            data.write_bytes(b'new!')
            os.utime(data, ns=(before.st_atime_ns, before.st_mtime_ns))

    def desktop(temp, sdk, game, name, dest, target, check, progress):
        dest.write_bytes(data.read_bytes())
        if target == 'pc' and when == 'during':
            mutate()

    def log(message):
        if message.startswith('pc 已生成') and when != 'during':
            mutate()

    batch.job.emit_log = log
    monkeypatch.setattr(platforms.build, 'desktop', desktop)
    result = await _export(batch)
    assert set(result['platform_errors']) == ({'pc', 'mac'} if when == 'during' else {'mac'})
    assert set(result['packages']) == (set() if when == 'during' else {'pc'})
    assert all(p.read_bytes() in (b'game', b'edit') for p in batch.out.iterdir())


async def test_unreadable_android_supplement_is_a_local_failure(batch, monkeypatch):
    extra = batch.tmp_path / 'android.apk'
    extra.write_bytes(b'demo')
    batch.info['supplements'] = {'android': str(extra)}
    original = platforms.build.digest

    def denied(path, *args):
        if path == extra:
            raise PermissionError('private path')
        return original(path, *args)

    monkeypatch.setattr(platforms.build, 'digest', denied)
    result = await _export(batch)
    assert set(result['packages']) == {'pc', 'mac'}
    assert set(result['platform_errors']) == {'android'}
    assert 'private path' not in str(result)
    assert '访问被拒绝' in result['platform_errors']['android']


async def test_changed_android_signing_reference_blocks_only_android(batch, monkeypatch):
    def changed(*args, **kwargs):
        batch.info['android']['identity'] = 'different'
        return batch.android(*args, **kwargs)

    monkeypatch.setattr('services.android_build.android', changed)
    result = await _export(batch)
    assert set(result['packages']) == {'pc', 'mac'}
    assert set(result['platform_errors']) == {'android'}
    assert not list(batch.out.glob('*.apk'))


async def test_retry_rehashes_only_pending_targets(batch, sample_project, monkeypatch):
    state = batch.state
    state.current_project = 'demo'
    state.db = sample_project
    state.db_call = state.run_sync
    state.project_manager = Mock()
    state.project_manager.project_dir.return_value = batch.tmp_path / 'demo'
    state.jobs = Mock()
    state.app_db = Mock()
    sample_project.set_meta_many({'translation_project_id': 'demo-id', 'workspace_generation': '1'})
    monkeypatch.setattr('services.game_fonts.font_manifest', lambda _: {})
    batch.source = batch.tmp_path / 'demo/game'
    batch.source.mkdir(parents=True)
    batch.folder = platforms.cache_path(state, batch.info['batch'])
    batch.info.update(project_id='demo-id', generation=1, fonts={}, source_root=str(batch.source),
                      db=platforms.content_version(sample_project))
    desktop = platforms.build.desktop

    def fail_mac(*args, **kwargs):
        if args[5] == 'mac':
            raise ValueError('SDK 缺少 macOS 应用壳')
        desktop(*args, **kwargs)

    monkeypatch.setattr(platforms.build, 'desktop', fail_mac)
    failed = await _export(batch)
    assert set(failed['packages']) == {'android', 'pc'}
    assert set(failed['platform_errors']) == {'mac'}
    state.app_db.get_job.return_value = dict(kind='export.game', status='failed', result=failed)
    monkeypatch.setattr(platforms.build, 'desktop', desktop)

    # 新尝试不能沿用上次的内存清单，公共组件变化仍应阻止重试。
    engine = batch.sdk / 'lib/runtime'
    engine.write_bytes(b'edited')
    await platforms.retry(state, batch.info['batch'])
    with pytest.raises(ValueError, match='快照已改变'):
        await state.jobs.create.call_args.args[3](batch.job)
    engine.write_bytes(b'engine')
    mobile = batch.sdk / 'rapt/android'
    mobile.write_bytes(b'changed')
    batch.calls.clear()
    await platforms.retry(state, batch.info['batch'])
    result = await state.jobs.create.call_args.args[3](batch.job)
    assert result['success'] and set(result['packages']) == {'pc', 'mac', 'android'}
    assert batch.calls[mobile] == 0 and batch.calls[engine] == 1
    assert {p.read_bytes() for p in batch.out.iterdir()} == {b'pc', b'mac', b'android'}
