"""Run official RAPT on a neutral project in a disposable SDK, then sign separately."""
import hashlib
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
from .android_manifest import manifest
from .platform_export import files, launcher, make_stub, run_command, transfer

SINGLE_LIMIT = 2_000_000_000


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


def signing_key(root, key_id, package, jdk, env, check, previous=0):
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
    code = max(int(time.time()), previous + 1, 1 + (int(counter.read_text()) if counter.exists() else 0))
    if code > 2100000000:
        raise ValueError('Android 版本号超出范围')
    (home / 'version.tmp').write_text(str(code), encoding='ascii')
    (home / 'version.tmp').replace(counter)
    return home, code


def stage_sdk(sdk, kit, temp, android_sdk, tools_version):
    local = temp / 'engine'
    local.mkdir()
    skip = shutil.ignore_patterns('*.keystore', '*.jks', '*.p12', 'local.properties',
                                  'bundle.properties', 'saves', 'log.txt')
    for name in ('lib', 'renpy', 'launcher', 'sdk-fonts', 'renpy.py', 'renpy.sh', 'renpy.exe'):
        src = sdk / name
        if src.is_dir():
            shutil.copytree(src, local / name, ignore=skip)
        elif src.is_file():
            shutil.copy2(src, local / name)
    dst = local / 'rapt'
    shutil.copytree(kit, dst, ignore=shutil.ignore_patterns('*.pyc', '*.pyo', '__pycache__'))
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


def verify_apk(apk, package, code, assets, check):
    with ZipFile(apk, metadata_encoding='utf-8') as z:
        info = manifest(z.read('AndroidManifest.xml'))
        if info['package'] != package or int(info['versionCode']) < code:
            raise ValueError('APK 应用标识或版本不符')
        if not any(n.startswith('lib/') and n.endswith('.so') for n in z.namelist()):
            raise ValueError('APK 缺少原生运行库')
        for src, name in assets:
            entry = 'assets/x-game/' + '/'.join('x-' + p if not p.startswith('.') else p
                                                   for p in name.split('/'))
            if entry not in z.NameToInfo:
                raise ValueError('APK 缺少游戏资源，已停止发布')
            with z.open(entry) as f, src.open('rb') as ref:
                while chunk := f.read(1 << 20):
                    check()
                    if ref.read(len(chunk)) != chunk:
                        raise ValueError('APK 资源校验失败')
                if ref.read(1):
                    raise ValueError('APK 资源不完整')


def android(temp, sdk, version, game, edits, name, dest, root, options, job):
    check = job.check_cancelled
    if sys.platform == 'linux' and platform.machine().lower() in ('aarch64', 'arm64'):
        raise ValueError('当前 Linux ARM64 主机缺少兼容的 AAPT2')
    package, key_id = identity(options)
    root = Path(root).resolve()
    manager = root / 'tools/android'
    job.emit_log(f'检查 Ren’Py {version} 对应的 RAPT、JDK 和 Android SDK')
    kit = tools.rapt(manager, version, check)
    major, api, build_tools = tools.requirements(kit)
    jdk = tools.java_home(manager, major, check)
    android_sdk, build_tools = tools.sdk_home(manager, api, build_tools, options.get('license', False), check)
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
        code = max(int(time.time()), previous + 1)
    else:
        key, code = signing_key(root, key_id, package, jdk, {**os.environ, **env}, check, previous)
        keyfile, password_file, alias = key / 'release.p12', key / 'recovery', 'release'
    job.emit_log(f'译版 {package}，签名 ID {key_id}，请独立保管签名目录')
    local = stage_sdk(sdk, kit, temp, android_sdk, build_tools)
    tools.prepare_lint(local, manager, check)
    stub = make_stub(temp, name)
    config = dict(name=name, icon_name=name, package=package, numeric_version=code,
                  update_keystores=False, permissions=[])
    for filename in ('android.json', '.android.json'):
        (stub / filename).write_text(json.dumps(config), encoding='ascii')
    assets = list(payload(game, edits))
    if not assets:
        raise ValueError('没有可打包的游戏内容')
    offline = options.get('offline') or sum(p.stat().st_size for p, _ in assets) >= SINGLE_LIMIT
    folder = temp / 'payload'
    folder.mkdir()
    if offline:
        from .android_offline import prepare
        volumes, assets = prepare(local, temp, assets, check)
    for src, rel in assets:
        current = folder / rel
        current.parent.mkdir(parents=True, exist_ok=True)
        with src.open('rb') as f, current.open('xb') as out:
            transfer(f, out, check)
    job.emit_log('正在运行 RAPT 和 Gradle，首次构建需下载依赖')
    output = temp / 'result'
    output.mkdir()
    launcher(local, temp, check, ['android_build', stub, '--destination', output], env)
    unsigned, = output.glob('*.apk')
    if unsigned.stat().st_size >= SINGLE_LIMIT:
        if offline:
            raise ValueError('启动 APK 超出容量上限')
        with tempfile.TemporaryDirectory(dir=temp) as sub:
            return android(Path(sub), sdk, version, game, edits, name, dest,
                           root, dict(options, offline=True), job)
    tool = android_sdk / 'build-tools' / build_tools / 'lib/apksigner.jar'
    sign = [jdk / 'bin/java', '-jar', tool]
    run_command([*sign, 'sign', '--ks', keyfile.resolve(), '--ks-key-alias', alias, '--ks-pass', 'stdin',
                 '--out', dest, unsigned], temp, {**os.environ, **env}, check,
                stdin=password_file.read_bytes().rstrip(b'\r\n') + b'\n')
    run_command([*sign, 'verify', dest], temp, {**os.environ, **env}, check)
    verify_apk(dest, package, code, assets, check)
    if offline:
        from .android_offline import bundle
        return bundle(dest, volumes, check)
    return dest
