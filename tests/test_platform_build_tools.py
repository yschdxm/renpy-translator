"""Exercise provisioning and per-target assembly without a network, game or signing key."""
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace
from zipfile import ZipFile, ZipInfo

import pytest

from server.tasks import platforms
from services import android_build, android_tools as tools, platform_export


def write(path, text='fixture'):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf8')
    return path


def check():
    pass


def zipped(files):
    buf = io.BytesIO()
    with ZipFile(buf, 'w') as z:
        for k, v in files.items():
            z.writestr(k, v)
    return buf.getvalue()


def test_range_download_validates_segments(tmp_path, monkeypatch):
    data = b'a' * (9 << 20) + b'b'
    retries = []
    def serve(req, timeout):
        if getattr(req, 'method', '') == 'HEAD':
            result = io.BytesIO()
            result.headers = {'Content-Length': str(len(data)), 'Accept-Ranges': 'bytes'}
        else:
            first, last = map(int, req.get_header('Range').split('=')[1].split('-'))
            if not first and not retries:
                retries.append(first)
                raise OSError('retry first block')
            result = io.BytesIO(data[first:last + 1])
            result.status = 206
            result.headers = {'Content-Range': f'bytes {first}-{last}/{len(data)}'}
        return result
    monkeypatch.setattr(tools, 'urlopen', serve)
    target = tmp_path / 'fixture'
    updates = []
    tools.download(tools.GOOGLE + 'test', target, hashlib.sha256(data).hexdigest(), check,
                   lambda done, total: updates.append((done, total)))
    assert target.read_bytes() == data
    assert retries == [0]
    assert updates[-1] == (len(data), len(data))
    assert any(0 < n < len(data) and total == len(data) for n, total in updates)
    assert [n for n, _ in updates] == sorted(n for n, _ in updates)


@pytest.mark.parametrize('length', [None, 'bad', '524288'])
def test_android_stream_reports_bytes_without_guessing_size(tmp_path, monkeypatch, length):
    data = b'a' * 524288
    stream = io.BytesIO(data)
    stream.headers = {'Content-Length': length} if length else {}
    monkeypatch.setattr(tools, 'urlopen', lambda *args, **kwargs: stream)
    updates = []
    tools.download('https://example.invalid/tool', tmp_path / 'tool', hashlib.sha256(data).hexdigest(),
                   check, lambda done, total: updates.append((done, total)))
    assert updates[-1] == (len(data), len(data) if length == '524288' else None)
    assert any(0 < n < len(data) for n, _ in updates)


def test_cancel_download_never_installs_partial_file(tmp_path, monkeypatch):
    updates = []
    monkeypatch.setattr(tools, 'urlopen', lambda *a, **k: io.BytesIO(b'b' * (512 << 10)))

    def cancel():
        if any(updates):
            raise InterruptedError('stop')

    with pytest.raises(InterruptedError, match='stop'):
        tools.install('https://example.invalid/t.zip', '0' * 64, tmp_path / 'kit',
                      cancel, progress=lambda done, total: updates.append(done))
    assert updates == [0, 128 << 10]
    assert not list(tmp_path.iterdir())


def test_external_tool_elapsed_time_keeps_overall_progress(tmp_path, monkeypatch):
    from services import transfer_progress

    clock = SimpleNamespace(monotonic=lambda: now)
    monkeypatch.setattr(transfer_progress, 'time', clock)
    monkeypatch.setattr(android_build, 'time', clock)
    events = []

    def report(value, text):
        events.append((value, text))

    now = 10
    poll = transfer_progress.timed_check(check, report, .87, '正在校验 APK 签名')
    poll()
    now = 12.1
    poll()
    assert events == [(.87, '正在校验 APK 签名... (0 s)'), (.87, '正在校验 APK 签名... (2 s)')]
    poll = android_build._gradle_check(tmp_path, check, report)
    now = 15.2
    poll()
    assert events[-1] == (.75, '正在运行 RAPT 和 Gradle... (3 s)')


def test_gradle_parallel_downloads_ignore_stale_files(tmp_path):
    write(tmp_path / '.tmp/gradle_download1bin', 'stale')
    updates = []
    poll = android_build._gradle_check(tmp_path, check, lambda _, text: updates.append(text))
    poll()
    assert not updates
    first = write(tmp_path / '.tmp/gradle_download2bin', '123')
    second = write(tmp_path / '.tmp/gradle_download3bin', '4567')
    poll()
    first.unlink()
    second.write_bytes(b'456789')
    poll()
    second.unlink()
    poll()
    assert updates == ['正在下载 Gradle Maven... (7 B)', '正在下载 Gradle Maven... (9 B)', '正在运行 RAPT 和 Gradle...']


def test_rapt_jdk_and_offline_reuse(tmp_path, monkeypatch):
    kit = zipped({'rapt/build.py': 'official'})
    java = zipped({'jdk/release': 'JAVA_VERSION="11.0.1"'})
    assets = [{'binary': {'package': {'link': 'https://example.invalid/jdk.zip',
                                       'checksum': hashlib.sha256(java).hexdigest()}}}]

    def serve(req, timeout):
        if isinstance(req, str) and 'checksums' in req:
            return io.BytesIO((hashlib.sha256(kit).hexdigest() + ' renpy-7.4.11-rapt.zip\n').encode())
        if isinstance(req, str) and 'adoptium' in req:
            return io.BytesIO(json.dumps(assets).encode())
        if isinstance(req, str) and 'jdk' in req:
            return io.BytesIO(java)
        result = io.BytesIO(kit)
        result.headers = {}
        return result

    monkeypatch.setattr(tools, 'urlopen', serve)
    monkeypatch.delenv('JAVA_HOME', raising=False)
    monkeypatch.delenv('RT_JAVA_11_HOME', raising=False)
    sizes = []
    report = lambda done, total: sizes.append(done)
    assert (tools.rapt(tmp_path, '7.4.11', check, report) / 'build.py').read_text() == 'official'
    assert sizes[-1] == len(kit)
    with pytest.raises(ValueError):
        tools.rapt(tmp_path, '8.5.3', check)
    with pytest.raises(ValueError):
        tools.rapt(tmp_path, '../8', check)
    jdk = tools.java_home(tmp_path, 11, check, report)
    assert sizes[-1] == len(java)
    assert '11.' in (jdk / 'release').read_text('utf8')
    monkeypatch.setattr(tools, 'urlopen', lambda *a, **kw: pytest.fail('unexpected download'))
    assert tools.java_home(tmp_path, 11, check) == jdk
    assert tools.rapt(tmp_path, '7.4.11', check).is_dir()


def test_sdk_install_authorized_components_only(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.delenv('ANDROID_SDK_ROOT', raising=False)
    monkeypatch.delenv('ANDROID_HOME', raising=False)
    blobs = {'p.zip': zipped({'platform/android.jar': b'platform'}),
             'b.zip': zipped({'tools/lib/apksigner.jar': b'signer'})}
    xml = '<repository>'
    for component, name in [('platforms;android-36', 'p.zip'), ('build-tools;35.0.0', 'b.zip')]:
        checksum = hashlib.sha1(blobs[name]).hexdigest()
        xml += (f'<remotePackage path="{component}"><uses-license ref="android-sdk-license"/>'
                f'<archives><archive><complete><checksum>{checksum}</checksum><url>{name}</url>'
                '</complete></archive></archives></remotePackage>')
    blobs['repository2-1.xml'] = (xml + '</repository>').encode()

    def serve(req, timeout):
        addr = req if isinstance(req, str) else req.full_url
        result = io.BytesIO(blobs[addr.split('/')[-1]])
        result.headers = {}
        return result
    monkeypatch.setattr(tools, 'urlopen', serve)
    progress = {}
    sdk, ver = tools.sdk_home(tmp_path, '36', '35.0.0', True, check,
                              lambda name, done, total: progress.update({name: done}))
    assert progress == {'Android SDK Platform': len(blobs['p.zip']), 'Android SDK Build-Tools': len(blobs['b.zip'])}
    assert (sdk / 'platforms/android-36/android.jar').read_bytes() == b'platform'
    assert (sdk / 'build-tools' / ver / 'lib/apksigner.jar').read_bytes() == b'signer'
    write(sdk / 'licenses/android-sdk-license')
    monkeypatch.setenv('ANDROID_HOME', str(sdk))
    cloned, _ = tools.sdk_home(tmp_path / 'isolated', '36', ver, False, check)
    assert cloned != sdk and (cloned / 'platforms/android-36/android.jar').is_file()


@pytest.fixture
def build_case(tmp_path):
    sdk = tmp_path / 'renpy-8.5.3-sdk'
    write(sdk / 'renpy.py', 'android_game = os.path.join(os.environ["ANDROID_PUBLIC"], "game")')
    write(sdk / 'lib/py3-windows-x86_64/python.exe')
    write(sdk / 'launcher/test.jks')
    source = tmp_path / 'source'
    write(source / 'game/script_version.txt', '(8, 5, 3)')
    content = tmp_path / 'cache/content'
    write(content / 'game/script.rpyc', 'original')
    write(content / 'edits/script.rpyc', 'verified')
    output = tmp_path / 'out'
    output.mkdir()
    job = SimpleNamespace(check_cancelled=check, emit_log=lambda m: None, emit_progress=lambda *_: None)
    info = dict(project='sample', batch='abc', sdk=str(sdk), source_root=str(source), supplements={},
                android=dict(project_id='abc', locale='en'))
    return content.parent, info, output, job


def stub_kit(tmp_path):
    manager = tmp_path / 'tools/android'
    kit = manager / 'rapt/8.5.3'
    proto = kit / 'prototype'
    write(proto / 'gradlew')
    write(proto / 'gradle/wrapper/gradle-wrapper.properties', 'gradle-9.1.0-bin.zip')
    write(proto / 'renpyandroid/src/main/java/org/renpy/android/Example.java')
    write(proto / 'build.gradle', 'test')
    write(kit / 'buildlib/rapt/plat.py', 'jdk_requirement = 21')
    write(kit / 'buildlib/rapt/build.py', '    private_dir, assets_dir = split_renpy(directory)')
    write(kit / 'templates/app-build.gradle', 'android {\n    compileSdkVersion 36\n'
          '    signingConfigs {\n    }\n    signingConfig = signingConfigs.release\n}')
    write(kit / 'templates/app-AndroidManifest.xml', '<application><activity android:exported="true">'
          '<intent-filter><action android:name="android.intent.action.MAIN"/></intent-filter>'
          '</activity></application>')
    write(manager / 'sdk/platforms/android-36/android.jar')
    write(manager / 'sdk/build-tools/35.0.0/lib/apksigner.jar')
    return manager


def test_download_in_android_package_reports_bytes_before_verification(build_case, tmp_path, monkeypatch):
    folder, info, output, job = build_case
    monkeypatch.setattr(android_build.platform, 'machine', lambda: 'x86_64')
    events = []
    job.emit_progress = lambda value, text: events.append((value, text))
    data = b'x' * (512 << 10)

    def serve(req, timeout):
        if isinstance(req, str) and req.endswith('checksums.txt'):
            return io.BytesIO(('0' * 64 + ' renpy-8.5.3-rapt.zip\n').encode())
        result = io.BytesIO(data)
        result.headers = {'Content-Length': str(len(data))}
        return result

    monkeypatch.setattr(tools, 'urlopen', serve)
    with pytest.raises(ValueError, match='工具下载校验失败'):
        platforms.package(folder, info, 'android', output, tmp_path, job)
    assert (.075, '正在下载 RAPT... (256/512 KiB)') in events
    assert (.13, '正在下载 RAPT... (512/512 KiB)') in events
    assert events[-1] == (.13, '正在校验 RAPT... (0/512 KiB)')
    assert not any('解压' in text for _, text in events)
    assert not list(output.iterdir())
    assert not (tmp_path / 'tools/android/rapt/8.5.3').exists()


@pytest.mark.parametrize('offline', [False, True])
def test_staged_android_pipeline(build_case, tmp_path, monkeypatch, offline):
    folder, info, output, job = build_case
    manager = stub_kit(tmp_path)
    assert tools.inventory(tmp_path)['8.5.3']['platform']
    monkeypatch.setenv('RT_JAVA_21_HOME', str(write(tmp_path / 'java/release', 'JAVA_VERSION="21"').parent))
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.setattr(android_build.platform, 'machine', lambda: 'x86_64')
    for env in ['ANDROID_HOME', 'ANDROID_SDK_ROOT']:
        monkeypatch.delenv(env, raising=False)
    info['android']['offline'] = offline
    info['android']['locale'] = 'ja'
    ran = []
    progress = []
    job.emit_progress = lambda value, text: progress.append((value, text))

    def fake_launcher(local, temp, check, args, env):
        gradle = Path(env['GRADLE_USER_HOME'])
        for rel in ('wrapper/dists/gradle-9-bin/test/gradle-9-bin.zip.part', '.tmp/gradle_download123bin'):
            part = write(gradle / rel, 'a' * 2048)
            check()
            part.unlink()
            check()
        assert local.is_relative_to(output) and not (local / 'launcher/test.jks').exists()
        assert 'signingConfig' not in (local / 'rapt/templates/app-build.gradle').read_text()
        assert 'RT_STAGED_GAME' in (local / 'rapt/buildlib/rapt/build.py').read_text()
        assert not any(local.rglob('*.p12'))
        cfg = json.loads((args[1] / 'android.json').read_text())
        assert cfg['update_keystores'] is False
        payload = Path(env['RT_STAGED_GAME'])
        if offline:
            assert (payload / 'volume-index.json').is_file()
            assert (temp / 'game-0001.rtdata').read_bytes() == b'verified'
            assert 'app_rt_' in (local / 'renpy.py').read_text()
            java = next(local.rglob('ImportGame.java')).read_text('utf8')
            assert 'Locale.getDefault' not in java
            assert json.dumps('フォルダーを選択') in java
        else:
            assert (payload / 'script.rpyc').read_bytes() == b'verified'
        with ZipFile(args[-1] / 'unsigned.apk', 'w') as z:
            z.writestr('AndroidManifest.xml', '<manifest package="{}" versionCode="{}"/>'.format(
                cfg['package'], cfg['numeric_version']))
            z.writestr('lib/arm64-v8a/test.so', b'lib')
            for asset in payload.iterdir():
                z.write(asset, 'assets/x-game/x-' + asset.name)
        ran.append('build')

    def fake_java(cmd, cwd, *args, **kwargs):
        if '-genkeypair' in cmd:
            write(cwd / 'release.p12')
        elif 'sign' in cmd:
            assert '--ks-key-alias' in cmd and 'stdin' in cmd
            shutil.copyfile(cmd[-1], cmd[-2])
            ran.append('sign')
        else:
            assert 'verify' in cmd
            ran.append('verify')
    monkeypatch.setattr(android_build, 'launcher', fake_launcher)
    monkeypatch.setattr(android_build, 'run_command', fake_java)
    result = platforms.package(folder, info, 'android', output, tmp_path, job)
    assert ran == ['build', 'sign', 'verify']
    stages = [text for _, text in progress]
    assert '正在下载 Gradle... (2 KiB)' in stages
    assert '正在下载 Gradle Maven... (2 KiB)' in stages
    assert not any('gradle_download' in text or 'release.p12' in text for text in stages)
    assert not any('下载 RAPT' in text or '下载 JDK' in text for text in stages)
    assert any(s.startswith('正在准备 RAPT... (') for s in stages)
    assert any(s.startswith('正在复制 Android 资源... (') for s in stages)
    assert any(s.startswith('正在校验 APK 签名... (') for s in stages)
    assert any(s.startswith('正在校验 APK... (') for s in stages)
    if offline:
        assert '正在写入资源分卷... (8/8 B)' in stages
        assert stages[-1].startswith('正在打包资源分卷... (')
    else:
        assert stages[-1] == '正在校验 APK... (8/8 B)'
    assert [p for p, _ in progress] == sorted(p for p, _ in progress)
    assert result.endswith('.zip' if offline else '.apk')
    if offline:
        with ZipFile(output / result) as archive:
            assert 'フォルダーを選択' in archive.read('README.txt').decode('utf8')
    assert not list(manager.rglob('*.p12'))
    assert list(output.iterdir()) == [output / result]
    assert (folder / 'content/game/script.rpyc').read_bytes() == b'original'


def test_pc_template_launcher_and_publication(build_case, tmp_path, monkeypatch):
    folder, info, output, job = build_case
    original = write(Path(info['sdk']) / 'renpy/common/00library.rpyc', 'installed')
    write(Path(info['sdk']) / 'LICENSE.txt', 'license')
    info['pending'] = ['pc', 'android']
    info['inputs'] = platforms.build_inputs(info, check)

    def launcher(cmd, sdk, env, check, timeout):
        assert 'distribute' in cmd and '--no-update' in cmd and cmd[-1] == 'pc'
        assert Path(env['APPDATA']).is_relative_to(output)
        # Ren'Py distribute 默认强制重编 common，不能改变本批次其他平台的输入。
        common = sdk / 'renpy/common/00library.rpyc'
        assert common.read_bytes() == b'installed'
        common.write_bytes(b'recompiled')
        assert (sdk / 'LICENSE.txt').read_bytes() == b'license'
        dest = cmd[cmd.index('--destination') + 1]
        dest.mkdir()
        with ZipFile(dest / 'sample-pc.zip', 'w') as z:
            for name in ('game/script.rpyc', 'demo.exe', 'demo.sh', 'lib/windows-x86_64/demo.exe'):
                z.writestr('demo/' + name, b'fixture')
            binary = ZipInfo('demo/lib/linux-x86_64/demo')
            binary.external_attr = 0o100755 << 16
            z.writestr(binary, b'fixture')

    monkeypatch.setattr(platform_export, 'run_command', launcher)
    progress = []
    job.emit_progress = lambda value, text: progress.append((value, text))
    result = platforms.package(folder, info, 'pc', output, tmp_path, job)
    assert original.read_bytes() == b'installed'
    assert platforms.build_inputs(info, check) == info['inputs']
    assert any('正在打包 PC... (' in text for _, text in progress)
    assert progress[-1][0] == 1
    with ZipFile(output / result) as z:
        assert z.read('demo/game/script.rpyc') == b'original'
        assert z.getinfo('demo/demo.sh').external_attr >> 16 & 0o111
    with pytest.raises(ValueError, match='覆盖'):
        platforms.package(folder, info, 'pc', output, tmp_path, job)


def test_command_timeout_and_failure(tmp_path):
    cmd = [sys.executable, '-c']
    platform_export.run_command(cmd + ['assert input()=="probe"'], tmp_path, os.environ, check,
                                stdin=b'probe\n')
    with pytest.raises(RuntimeError, match='超时'):
        platform_export.run_command(cmd + ['import time; time.sleep(3)'], tmp_path, os.environ, check, timeout=.01)
    with pytest.raises(RuntimeError, match='退出码'):
        platform_export.run_command(cmd + ['raise SystemExit(2)'], tmp_path, os.environ, check)


def test_lint_staging_and_failure_fallback(tmp_path, monkeypatch):
    manager = stub_kit(tmp_path)
    sdk = manager / 'rapt/8.5.3'
    # This fixture uses a disposable RAPT project.
    write(sdk / 'prototype/build.gradle', 'version "8.13.0"')
    settings = write(sdk / 'templates/settings.gradle', 'google()')
    local = tmp_path / 'build'
    local.mkdir()
    shutil.copytree(sdk, local / 'rapt')
    calls = []

    def fetch(url, tmp, sha, check, progress, label, verify):
        assert url.startswith('https://dl.google.com/dl/android/maven2/')
        assert len(sha) == 64
        calls.append(url)
        tmp.write_bytes(b'synthetic')
        progress(9, 9)
    monkeypatch.setattr(tools, 'download', fetch)
    updates = []
    tools.prepare_lint(local, manager, check, lambda name, *_: updates.append(name))
    assert updates == ['intellij-core.pom', 'intellij-core.jar', 'kotlin-compiler.pom', 'kotlin-compiler.jar']
    assert len(calls) == 4
    assert (manager / 'lint').as_uri() in (local / 'rapt/templates/settings.gradle').read_text()
    assert settings.read_text() == 'google()'

    def broken(*args):
        raise OSError('network')
    monkeypatch.setattr(tools, 'download', broken)
    tools.prepare_lint(local, manager, check)
    assert not list(manager.rglob('download'))


def test_package_rejects_missing_version_or_invalid_source(build_case, tmp_path):
    folder, info, output, job = build_case
    info['compile_error'] = True
    with pytest.raises(ValueError, match='脚本'):
        platforms.package(folder, info, 'android', output, tmp_path, job)
    info['supplements']['pc'] = '../not-a-package'
    with pytest.raises(ValueError, match='原包'):
        platforms.package(folder, info, 'pc', output, tmp_path, job)
    info['sdk'] = str(tmp_path / 'renpy-7.4.11-sdk')
    with pytest.raises(ValueError, match='版本'):
        platforms.package(folder, info, 'mac', output, tmp_path, job)
    with pytest.raises(ValueError):
        platforms.cache_path(None, '../')
    assert not list(output.iterdir())


def test_failed_snapshot_cleans_staging(tmp_path):
    old = tmp_path / 'source'
    write(old / 'script.rpyc')
    work = tmp_path / 'work'
    write(work / 'game/script.rpyc')
    def fail():
        raise OSError('cancelled')
    folder = tmp_path / 'snapshot'
    with pytest.raises(OSError, match='cancelled'):
        platforms.snapshot(folder, work, tmp_path / 'edits', old, fail, {})
    assert not folder.exists()
    assert (old / 'script.rpyc').is_file()


def test_external_signing_does_not_create_key_on_bad_input(build_case, tmp_path, monkeypatch):
    folder, info, output, job = build_case
    stub_kit(tmp_path)
    monkeypatch.setattr(android_build.platform, 'machine', lambda: 'x86_64')
    monkeypatch.setenv('RT_JAVA_21_HOME', str(write(tmp_path / 'java/release', 'JAVA_VERSION="21"').parent))
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    for env in ['RT_ANDROID_KEYSTORE', 'RT_ANDROID_KEY_ALIAS', 'RT_ANDROID_PASSWORD_FILE',
                'ANDROID_HOME', 'ANDROID_SDK_ROOT']:
        monkeypatch.delenv(env, raising=False)
    info['android']['identity'] = 'external'
    with pytest.raises(ValueError, match='external'):
        platforms.package(folder, info, 'android', output, tmp_path, job)
    assert not (tmp_path / 'android-identities').exists()


def test_malformed_toolkit_does_not_block_other_versions(tmp_path):
    manager = stub_kit(tmp_path)
    kit = manager / 'rapt'
    (kit / '7.4.11').mkdir()
    (kit / 'not-a-version').mkdir()
    assert list(tools.inventory(tmp_path)) == ['8.5.3']
    write(kit / '8.5.3/templates/app-build.gradle', 'unrecognized')
    assert tools.inventory(tmp_path) == {}


def test_reject_broken_templates_and_uncompiled_source(tmp_path):
    with ZipFile(tmp_path / 'empty.zip', 'w') as z:
        z.writestr('fixture.txt', b'none')
    with pytest.raises(ValueError, match='模板'):
        platform_export.repack(tmp_path / 'empty.zip', tmp_path / 'none', tmp_path, 'pc', check)
    write(tmp_path / 'game/file.rpy')
    with pytest.raises(ValueError, match='字节码'):
        list(platform_export.files(tmp_path / 'game', True))
    with ZipFile(tmp_path / 'mac.zip', 'w') as z:
        z.writestr('Demo.app/Contents/Resources/autorun/game/script.rpyc', b'none')
    with pytest.raises(ValueError, match='macOS'):
        platform_export.repack(tmp_path / 'mac.zip', tmp_path / 'none', tmp_path, 'mac', check)

@pytest.mark.parametrize('suffix', ['zip', 'tar.gz'])
def test_tool_install_reports_verified_bytes_and_extraction(tmp_path, monkeypatch, suffix):
    import tarfile
    buf = io.BytesIO()
    data = b'a' * (2 << 20)
    if suffix == 'zip':
        archive = zipped({'kit/bin': data, 'kit/file': b'file'})
    else:
        with tarfile.open(fileobj=buf, mode='w:gz') as tar:
            entry = tarfile.TarInfo('kit/bin')
            entry.size = len(data)
            tar.addfile(entry, io.BytesIO(data))
        archive = buf.getvalue()
    events = []
    monkeypatch.setattr(tools, 'urlopen', lambda *a, **kw: io.BytesIO(archive))
    tools.install('https://example.invalid/kit.' + suffix, hashlib.sha256(archive).hexdigest(),
                  tmp_path / 'tool', check, label='JDK',
                  stages=lambda name, phase: lambda v, text: events.append((phase, v, text)))
    assert (tmp_path / 'tool/bin').read_bytes() == data
    assert events[0][2].startswith('正在校验 JDK... (0/')
    assert any(phase == 'verify' and value == 1 for phase, value, _ in events)
    assert events[-1][0:2] == ('unpack', 1)
    assert events[-1][2].startswith('正在解压 JDK... (')
    if suffix == 'zip':
        assert any(0 < v < 1 for phase, v, _ in events if phase == 'verify')
        assert any(0 < v < 1 for phase, v, _ in events if phase == 'unpack')
