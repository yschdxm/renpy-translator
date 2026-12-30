"""Run official RAPT on a neutral project in a disposable SDK, then sign separately."""
import hashlib
from functools import partial
import json
import os
from pathlib import Path
import platform
import re
import secrets
import shutil
import sys
import tempfile
import time
from zipfile import ZipFile

from . import android_tools as tools
from .resource_locks import exclusive
from .android_manifest import manifest
from .platform_export import files, launcher, make_stub, run_command
from .transfer_progress import ByteProgress, subprogress, timed_check, transfer_stage

SINGLE_LIMIT = 2_000_000_000
_GRADLE_STAGE = '正在运行 RAPT 和 Gradle...'
# 每个文件独立计量，下载只占当前平台包的对应阶段。
# 起始、下载结束、校验结束、安装结束。Lint 只校验，无需解压。
_TOOL_RANGES = {
    'RAPT': (.02, .13, .135, .15), 'JDK': (.15, .28, .285, .30),
    'Android SDK Platform': (.30, .38, .385, .40), 'Android SDK Build-Tools': (.40, .49, .495, .51),
    'intellij-core.pom': (.55, .559, .56, .56), 'intellij-core.jar': (.56, .605, .61, .61),
    'kotlin-compiler.pom': (.61, .619, .62, .62), 'kotlin-compiler.jar': (.62, .665, .67, .67),
}


def _gradle_check(home, check, emit):
    """利用启动器已有的轮询读取受管 Gradle 下载文件，不转发命令输出或访问下载地址。"""
    def snapshot():
        files = {}
        for label, pattern in [('Gradle', 'wrapper/dists/*/*/*.zip.part'),
                               ('Gradle Maven', '.tmp/gradle_download*bin')]:
            try:
                for path in home.glob(pattern):
                    try:
                        files[path] = (label, path.stat().st_size)
                    except OSError:
                        continue  # 下载结束时文件会被移走。
            except OSError:
                continue
        return files

    previous = snapshot()
    active = set()
    counts = {}
    started = time.monotonic()
    last_second = 0

    def poll():
        nonlocal previous, last_second
        check()
        current = snapshot()
        was_active = bool(active)
        active.intersection_update(current)
        for path, (label, size) in current.items():
            old = previous.get(path)
            if old and old[1] == size:
                continue
            active.add(path)
            # 只累计本次观测到的新增字节，忽略启动前残留的文件。
            delta = size - old[1] if old and size >= old[1] else size
            counts[label] = counts.get(label, 0) + delta
        previous = current
        elapsed = int(time.monotonic() - started)
        value = .82 if 'Gradle Maven' in counts else .77 if counts else .75
        if active:
            label = 'Gradle Maven' if any(current[p][0] == 'Gradle Maven' for p in active) else 'Gradle'
            emit(value, transfer_stage(f'正在下载 {label}', counts[label]))
        elif was_active:
            emit(value, _GRADLE_STAGE)
        elif elapsed > last_second:
            emit(value, f'{_GRADLE_STAGE} ({elapsed} s)')
        last_second = elapsed

    return poll


def identity(options):
    label = options.get('identity') or 'default'
    if not re.fullmatch('[a-zA-Z0-9_-]{1,48}', label):
        raise ValueError('签名 ID 仅支持英文、数字、下划线和短横线')
    game = options['project_id'] + '\0' + options['locale']
    token = hashlib.sha256(game.encode()).hexdigest()[:24]
    package = options.get('package') or 'org.renpytranslated.g' + token
    if not re.fullmatch(r'[a-zA-Z]\w*(?:\.[a-zA-Z]\w*)+', package, re.ASCII) or len(package) > 150:
        raise ValueError('Android 包名无效')
    return package, token + '-' + label


def package_version(root, package, previous):
    """All keys for the same application share one persistent version high-water mark."""
    path = root / 'data' / 'android-versions' / hashlib.sha256(package.encode()).hexdigest()
    with exclusive(path):
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        high = int(path.read_text('ascii')) if path.exists() else 0
        code = max(int(time.time()), high + 1, previous + 1)
        if code > 2100000000:
            raise ValueError('Android 版本号超出范围')
        staged = path.with_suffix('.tmp')
        staged.write_text(str(code), encoding='ascii')
        staged.replace(path)
        return code


def signing_key(root, key_id, package, jdk, env, check, previous=0):
    with exclusive(root / 'android-identities' / key_id, check):
        return _signing_key(root, key_id, package, jdk, env, check, previous)


def _signing_key(root, key_id, package, jdk, env, check, previous):
    # Keystore and recovery secret are local only, never in the SDK, project or export.
    store = root / 'android-identities'
    store.mkdir(mode=0o700, exist_ok=True)
    home = store / key_id
    if not home.exists():
        with tempfile.TemporaryDirectory(dir=store) as temp:
            new = Path(temp) / 'identity'
            new.mkdir(mode=0o700)
            password = secrets.token_urlsafe(36)
            secret = new / 'recovery'
            secret.touch(mode=0o600)
            secret.write_text(password, encoding='ascii')
            run_command([jdk / 'bin/keytool', '-genkeypair', '-keystore', new / 'release.p12',
                         '-alias', 'release', '-keyalg', 'RSA', '-keysize', '3072', '-storetype',
                         'PKCS12', '-validity', '10000', '-dname', 'CN=Translated Game'],
                        new, env, check, stdin=((password + '\n') * 2).encode())
            (new / 'package').write_text(package, encoding='ascii')
            new.rename(home)
    if (not (home / 'release.p12').exists() or not (home / 'recovery').exists()
            or (home / 'package').read_text('ascii') != package):
        raise ValueError('签名身份缺失或包名不符，请恢复原身份或更换签名 ID')
    counter = home / 'version'
    code = package_version(root, package, max(previous, int(counter.read_text()) if counter.exists() else 0))
    (home / 'version.tmp').write_text(str(code), encoding='ascii')
    (home / 'version.tmp').replace(counter)
    return home, code


def stage_sdk(sdk, kit, temp, android_sdk, tools_version, check=lambda: None, progress=None):
    local = temp / 'engine'
    local.mkdir()
    skip = shutil.ignore_patterns('*.keystore', '*.jks', '*.p12', 'local.properties',
                                  'bundle.properties', 'saves', 'log.txt')
    components = [(sdk / name, local / name, skip) for name in
                  ('lib', 'renpy', 'launcher', 'sdk-fonts', 'renpy.py', 'renpy.sh', 'renpy.exe')]
    dst = local / 'rapt'
    components.append((kit, dst, shutil.ignore_patterns('*.pyc', '*.pyo', '__pycache__')))
    total = 0
    for src, _, ignore in components:
        if src.is_file():
            total += src.stat().st_size
        for folder, dirs, names in os.walk(src):
            check()
            excluded = ignore(folder, dirs + names)
            dirs[:] = [d for d in dirs if d not in excluded]
            total += sum((Path(folder) / n).stat().st_size for n in names if n not in excluded)
    meter = ByteProgress(progress, '正在准备 RAPT', total)
    copy = partial(meter.copy_file, check=check)
    for src, target, ignore in components:
        if src.is_dir():
            shutil.copytree(src, target, ignore=ignore, copy_function=copy)
        elif src.is_file():
            copy(src, target)
    meter.finish()
    (dst / 'sdk.txt').write_text(str(android_sdk), encoding='utf8')
    (dst / 'prototype/local.properties').write_text(
        'sdk.dir=' + android_sdk.as_posix() + '\n', encoding='utf8')
    (dst / 'prototype/gradlew').chmod(0o755)
    template = dst / 'templates/app-build.gradle'
    gradle = template.read_text('utf8')
    gradle, configs = re.subn(r'(?s)signingConfigs\s*\{.*?\n    \}', '', gradle)
    gradle, refs = re.subn(r'signingConfig\s*=?\s*signingConfigs\.release', '', gradle)
    if configs != 1 or refs != 1:
        raise ValueError('RAPT 签名模板不兼容')
    template.write_text(gradle, encoding='utf8')
    for path in (template, *(dst / 'prototype').glob('*/build.gradle')):
        text = path.read_text('utf8')
        if 'buildToolsVersion' not in text:
            path.write_text(text.replace('android {', 'android {\n    buildToolsVersion "' +
                                         tools_version + '"', 1), encoding='utf8')
    # Swap only the game tree after distribute. The launcher never runs translated code.
    script = dst / 'buildlib/rapt/build.py'
    code = script.read_text('utf8')
    hook = '    private_dir, assets_dir = split_renpy(directory)'
    if code.count(hook) != 1:
        raise ValueError('RAPT 不支持独立资源暂存')
    code = code.replace(hook, hook + '''
    rt_game = os.path.join(assets_dir, "game")
    shutil.rmtree(rt_game)
    shutil.copytree(os.environ["RT_STAGED_GAME"], rt_game)
''')
    script.write_text(code, encoding='utf8')
    return local


def payload(game, edits):
    for src, name in files(game, True):
        override = edits / name
        yield override if override.is_file() else src, name


def verify_apk(apk, package, code, assets, check, progress=None):
    check()
    with ZipFile(apk, metadata_encoding='utf-8') as z:
        info = manifest(z.read('AndroidManifest.xml'))
        if info['package'] != package or int(info['versionCode']) < code:
            raise ValueError('APK 应用标识或版本不符')
        if not any(n.startswith('lib/') and n.endswith('.so') for n in z.namelist()):
            raise ValueError('APK 缺少原生运行库')
        entries = []
        for src, name in assets:
            check()
            entry = 'assets/x-game/' + '/'.join('x-' + p if not p.startswith('.') else p
                                                   for p in name.split('/'))
            if entry not in z.NameToInfo:
                raise ValueError('APK 缺少游戏资源，已停止发布')
            entries.append((src, z.getinfo(entry)))
        meter = ByteProgress(progress, '正在校验 APK', sum(entry.file_size for _, entry in entries))
        for src, entry in entries:
            check()
            with z.open(entry) as f, src.open('rb') as ref:
                while chunk := f.read(1 << 20):
                    check()
                    if ref.read(len(chunk)) != chunk:
                        raise ValueError('APK 资源校验失败')
                    meter.advance(len(chunk))
                if ref.read(1):
                    raise ValueError('APK 资源不完整')
        meter.finish()


def android(temp, sdk, version, game, edits, name, dest, root, options, job, *, progress=None):
    check = job.check_cancelled
    emit = progress or job.emit_progress

    def report(label, done, total):
        start, end, _, _ = _TOOL_RANGES[label]
        emit(start + (end - start) * (done / total if total else 0),
             transfer_stage(f'正在下载 {label}', done, total))

    def stages(label, phase):
        start, downloaded, verified, installed = _TOOL_RANGES[label]
        span = {'verify': (downloaded, verified), 'unpack': (verified, installed),
                'copy': (start, installed), 'cache': (start, start)}[phase]
        return subprogress(emit, *span)

    if sys.platform == 'linux' and platform.machine().lower() in ('aarch64', 'arm64'):
        raise ValueError('当前 Linux ARM64 主机缺少兼容的 AAPT2')
    package, key_id = identity(options)
    root = Path(root).resolve()
    manager = root / 'tools/android'
    emit(.02, '正在检查 RAPT...')
    kit = tools.rapt(manager, version, check, partial(report, 'RAPT'), stages)
    major, api, build_tools = tools.requirements(kit)
    emit(.15, '正在检查 JDK...')
    jdk = tools.java_home(manager, major, check, partial(report, 'JDK'), stages)
    emit(.30, '正在检查 Android SDK...')
    android_sdk, build_tools = tools.sdk_home(manager, api, build_tools, options.get('license', False),
                                              check, report, stages)
    emit(.51, '正在准备 Android 签名...')
    env = dict(JAVA_HOME=str(jdk), ANDROID_HOME=str(android_sdk), ANDROID_SDK_ROOT=str(android_sdk),
               PATH=str(jdk / 'bin') + os.pathsep + os.environ['PATH'],
               GRADLE_USER_HOME=str(manager / 'gradle' / version),
               ANDROID_USER_HOME=str(manager / 'user'), RT_STAGED_GAME=str(temp / 'payload'))
    previous = options.get('previous_version', 0)
    if options.get('identity') == 'external':
        # Custom keys remain outside the project, job payload and Gradle work tree.
        keyfile = Path(os.environ.get('RT_ANDROID_KEYSTORE', ''))
        password_file = Path(os.environ.get('RT_ANDROID_PASSWORD_FILE', ''))
        alias = os.environ.get('RT_ANDROID_KEY_ALIAS', '')
        if not keyfile.is_file() or not password_file.is_file() or not alias or not options.get('package'):
            raise ValueError('external 需要自定义包名、密钥库、别名和口令文件')
        code = package_version(root, package, previous)
    else:
        signing = timed_check(check, emit, .51, '正在准备 Android 签名')
        key, code = signing_key(root, key_id, package, jdk, {**os.environ, **env}, signing, previous)
        keyfile, password_file, alias = key / 'release.p12', key / 'recovery', 'release'
    job.emit_log('已准备 Android 签名，请独立保管签名目录')
    emit(.53, '正在准备 RAPT...')
    local = stage_sdk(sdk, kit, temp, android_sdk, build_tools, check, subprogress(emit, .53, .55))
    tools.prepare_lint(local, manager, check, report, stages)
    emit(.68, '正在打包 Android...')
    stub = make_stub(temp, name)
    config = dict(name=name, icon_name=name, package=package, numeric_version=code,
                  update_keystores=False, permissions=[])
    for filename in ('android.json', '.android.json'):
        (stub / filename).write_text(json.dumps(config), encoding='ascii')
    assets = list(payload(game, edits))
    if not assets:
        raise ValueError('没有可打包的游戏内容')
    size = sum(p.stat().st_size for p, _ in assets)
    offline = options.get('offline') or size >= SINGLE_LIMIT
    folder = temp / 'payload'
    folder.mkdir()
    if offline:
        from .android_offline import prepare
        volumes, assets = prepare(local, temp, assets, check, ByteProgress(
            subprogress(emit, .68, .74), '正在写入资源分卷', size), locale=options['locale'])
        size = sum(p.stat().st_size for p, _ in assets)
    meter = ByteProgress(subprogress(emit, .74 if offline else .68, .75), '正在复制 Android 资源', size)
    for src, rel in assets:
        check()
        current = folder / rel
        current.parent.mkdir(parents=True, exist_ok=True)
        with src.open('rb') as f, current.open('xb') as out:
            meter.copy(f, out, check)
    meter.finish()
    output = temp / 'result'
    output.mkdir()
    emit(.75, _GRADLE_STAGE)
    poll = _gradle_check(Path(env['GRADLE_USER_HOME']), check, emit)
    launcher(local, temp, poll, ['android_build', stub, '--destination', output], env)
    unsigned, = output.glob('*.apk')
    if unsigned.stat().st_size >= SINGLE_LIMIT:
        if offline:
            raise ValueError('启动 APK 超出容量上限')
        with tempfile.TemporaryDirectory(dir=temp) as sub:
            return android(Path(sub), sdk, version, game, edits, name, dest,
                           root, dict(options, offline=True), job, progress=subprogress(emit, .82, 1.))
    tool = android_sdk / 'build-tools' / build_tools / 'lib/apksigner.jar'
    signing = timed_check(check, emit, .84, '正在签名 APK')
    sign = [jdk / 'bin/java', '-jar', tool]
    run_command([*sign, 'sign', '--ks', keyfile.resolve(), '--ks-key-alias', alias, '--ks-pass', 'stdin',
                 '--out', dest, unsigned], temp, {**os.environ, **env}, signing,
                stdin=password_file.read_bytes().rstrip(b'\r\n') + b'\n')
    verifying = timed_check(check, emit, .87, '正在校验 APK 签名')
    run_command([*sign, 'verify', dest], temp, {**os.environ, **env}, verifying)
    verify_apk(dest, package, code, assets, check, subprogress(emit, .89, .91 if offline else 1.))
    if offline:
        from .android_offline import bundle
        return bundle(dest, volumes, check, subprogress(emit, .91, 1.), locale=options['locale'])
    return dest
