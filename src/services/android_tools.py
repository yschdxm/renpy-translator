"""Provision version-specific Android tools, never write to an external SDK."""
import hashlib
from functools import partial
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import sys
import tarfile
import tempfile
from urllib.request import Request, urlopen
from concurrent.futures import ThreadPoolExecutor, as_completed
from xml.etree import ElementTree
from zipfile import ZipFile

from .resource_locks import exclusive
from .transfer_progress import ByteProgress

GOOGLE = 'https://dl.google.com/android/repository/'


def _fetch(url, limit=16 << 20):
    with urlopen(url, timeout=45) as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError('工具清单超出大小限制')
    return data


def _length(response):
    try:
        size = int(getattr(response, 'headers', {}).get('Content-Length', '0'))
        return size if size > 0 else None
    except (TypeError, ValueError):
        return None


def _verify(path, checksum, check, label, emit):
    digest = hashlib.new({40: 'sha1', 64: 'sha256'}[len(checksum)])
    meter = ByteProgress(emit, f'正在校验 {label}', path.stat().st_size)
    with path.open('rb') as stream:
        while chunk := stream.read(1 << 20):
            check()
            digest.update(chunk)
            meter.advance(len(chunk))
    if digest.hexdigest() != checksum.lower():
        return False
    meter.finish()
    return True


def download(url, target, checksum, check, progress=None, label='', verify=None):
    """回调只在调用线程报告写入字节、总字节（未知为 None），不含地址。"""
    def block(pair):
        offset, last = pair
        for attempt in range(3):
            check()
            req = Request(url, headers={'Range': f'bytes={offset}-{last}'})
            try:
                with urlopen(req, timeout=35) as response:
                    length = last - offset + 1
                    if response.status != 206 or not response.headers.get(
                            'Content-Range', '').startswith(f'bytes {offset}-{last}/'):
                        raise ValueError('服务器未返回请求的区段')
                    blob = response.read(length + 1)
                    if len(blob) != length:
                        raise OSError('下载不完整')
                with target.open('r+b') as fd:
                    fd.seek(offset)
                    fd.write(blob)
                return length
            except OSError:
                if attempt == 2:
                    raise

    check()
    if progress:
        progress(0, None)
    size = None
    if url.startswith(('https://www.renpy.org/', GOOGLE, 'https://dl.google.com/dl/android/maven2/')):
        try:
            with urlopen(Request(url, method='HEAD'), timeout=20) as response:
                if response.headers.get('Accept-Ranges') == 'bytes':
                    size = _length(response)
        except OSError:
            pass
    done = 0
    if size and size > 8 << 20:
        target.touch()
        if progress:
            progress(0, size)
        step = 1 << 20
        with ThreadPoolExecutor(5) as pool:
            # 按实际完成顺序累计，每个已成功写入的分段只计一次。
            futures = [pool.submit(block, (i, min(i + step, size) - 1)) for i in range(0, size, step)]
            for future in as_completed(futures):
                check()
                done += future.result()
                if progress:
                    progress(done, size)
    else:
        with urlopen(url, timeout=90) as src, target.open('wb') as dest:
            size = _length(src) or size
            if progress and size:
                progress(0, size)
            while chunk := src.read(128 << 10):
                check()
                done += dest.write(chunk)
                if progress:
                    progress(done, size if size and done <= size else None)
    check()
    if not _verify(target, checksum, check, label, verify):
        raise ValueError('工具下载校验失败')


def prepare_lint(sdk, root, check, progress=None, stages=None):
    with exclusive(root / 'lint', check):
        return _prepare_lint(sdk, root, check, progress, stages)


def _prepare_lint(sdk, root, check, progress=None, stages=None):
    """Use the official Google Maven artifacts for the two large AGP 8.13.0 lint dependencies."""
    if 'version "8.13.0"' not in (sdk / 'rapt/prototype/build.gradle').read_text('utf8'):
        return
    local = root / 'lint'
    for name, jar, pom in [
        ('intellij-core', '9a6faa6061d0f3d54a64decb61944c1b2c6927f8d325cd298c82c2a8d867ee68',
         '61b004516581715323b4bbb7d74d45ef25bdd55184e875856fd72ece913814a9'),
        ('kotlin-compiler', '552dfaffe295d08504870816c27fc09007e1231fb9b14c1ff9bbf861f9b35990',
         '73e1d5e2129a2c663e98fa0354578ed4dbc4e5ab29d832e4f843ef109e9cae53'),
    ]:
        for ext, checksum in [('pom', pom), ('jar', jar)]:
            path = f'com/android/tools/external/com-intellij/{name}/31.13.0/{name}-31.13.0.{ext}'
            dest = local / path
            label = f'{name}.{ext}'
            if dest.is_file() and _verify(dest, checksum, check, label,
                                          stages(label, 'cache') if stages else None):
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=dest.parent) as stage:
                tmp = Path(stage) / 'download'
                try:
                    download('https://dl.google.com/dl/android/maven2/' + path, tmp, checksum, check,
                             partial(progress, label) if progress else None, label,
                             stages(label, 'verify') if stages else None)
                except OSError:
                    return  # Fall back to Gradle's own cache and configured upstream.
                tmp.replace(dest)
    settings = sdk / 'rapt/templates/settings.gradle'
    text = settings.read_text('utf8')
    repo = "maven { url = uri('" + local.as_uri() + "') }"
    settings.write_text(text.replace('google()', repo + '\n        google()'), encoding='utf8')


def install(url, checksum, target, check, subdir=None, progress=None, *, label='', stages=None):
    with exclusive(target, check):
        return _install(url, checksum, target, check, subdir, progress, label=label, stages=stages)


def _install(url, checksum, target, check, subdir=None, progress=None, *, label='', stages=None):
    """An incomplete download or extraction must never be treated as an installation."""
    if target.is_dir():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        archive = Path(tmp) / 'download'
        download(url, archive, checksum, check, progress, label, stages(label, 'verify') if stages else None)
        emit = stages(label, 'unpack') if stages else None
        unpacked = Path(tmp) / 'unpacked'
        if url.endswith('.zip'):
            with ZipFile(archive) as z:
                meter = ByteProgress(emit, f'正在解压 {label}', sum(info.file_size for info in z.infolist()))
                for info in z.infolist():
                    check()
                    if stat.S_ISLNK(info.external_attr >> 16):
                        raise ValueError('工具 ZIP 包含链接')
                    p = Path(z.extract(info, unpacked))
                    if info.external_attr >> 16 & 0o111:
                        p.chmod(0o755)
                    meter.advance(info.file_size)
        else:
            # 流式压缩包没有预先可用的展开大小，以读取的压缩字节计量，保留安全过滤。
            meter = ByteProgress(emit, f'正在解压 {label}', archive.stat().st_size)
            with archive.open('rb') as stream, tarfile.open(fileobj=stream) as t:
                def members():
                    for member in t:
                        check()
                        yield member
                        meter.advance(max(0, stream.tell() - meter.done))

                t.extractall(unpacked, members=members(), filter='data')
                meter.advance(meter.total - meter.done)
        if subdir:
            src = unpacked / subdir
        else:
            src, = [p for p in unpacked.iterdir() if p.is_dir() and p.name != '__MACOSX']
        check()
        src.rename(target)
        meter.finish()


def rapt(root, version, check, progress=None, stages=None):
    with exclusive(root / 'rapt' / version, check):
        return _rapt(root, version, check, progress, stages)


def _rapt(root, version, check, progress=None, stages=None):
    if not re.fullmatch(r'[78]\.\d+\.\d+', version):
        raise ValueError('不支持此 Ren’Py 版本')
    target = root / 'rapt' / version
    if not target.exists():
        base = f'https://www.renpy.org/dl/{version}/'
        name = f'renpy-{version}-rapt.zip'
        sums = _fetch(base + 'checksums.txt').decode()
        match = re.search(r'^([0-9a-f]{64})\s+\*?' + re.escape(name) + r'\s*$', sums, re.M)
        if not match:
            raise ValueError('未找到此版本 RAPT 的官方 SHA-256 清单')
        install(base + name, match[1], target, check, 'rapt', progress, label='RAPT', stages=stages)
    return target


def java_home(root, major, check, progress=None, stages=None):
    with exclusive(root / 'jdk' / str(major), check):
        return _java_home(root, major, check, progress, stages)


def _java_home(root, major, check, progress=None, stages=None):
    host = {'win32': 'windows', 'darwin': 'mac', 'linux': 'linux'}[sys.platform]
    arch = 'aarch64' if platform.machine().lower() in ('arm64', 'aarch64') else 'x64'
    target = root / 'jdk' / f'{major}-{host}-{arch}'
    homes = [os.getenv(f'RT_JAVA_{major}_HOME'), os.getenv('JAVA_HOME'),
             'C:/Program Files/Android/Android Studio/jbr',
             '/Applications/Android Studio.app/Contents/jbr/Contents/Home',
             '/opt/android-studio/jbr', target, target / 'Contents/Home']
    for name in homes:
        if not name:
            continue
        release = Path(name) / 'release'
        if not release.is_file():
            continue
        version = re.search(r'JAVA_VERSION="(?:1\.)?(\d+)', release.read_text('utf8'))
        if version and int(version[1]) == major:
            return Path(name)
    if target.exists():
        raise ValueError('受管 JDK 版本不匹配')
    url = f'https://api.adoptium.net/v3/assets/latest/{major}/hotspot?architecture={arch}&image_type=jdk&os={host}'
    rows = json.loads(_fetch(url))
    if not rows:
        raise ValueError('当前主机没有匹配的 JDK')
    pkg = rows[0]['binary']['package']
    if not pkg['link'].startswith('https://') or len(pkg['checksum']) != 64:
        raise ValueError('JDK 清单无效')
    install(pkg['link'], pkg['checksum'], target, check, progress=progress, label='JDK', stages=stages)
    return java_home(root, major, check)


def sdk_home(root, api, tools, consent, check, progress=None, stages=None):
    android = root / 'sdk'
    host = {'win32': 'windows', 'darwin': 'macosx', 'linux': 'linux'}[sys.platform]
    choices = [os.getenv('ANDROID_HOME'), os.getenv('ANDROID_SDK_ROOT'),
               Path.home() / 'Library/Android/sdk', Path.home() / 'Android/Sdk',
               Path.home() / 'AppData/Local/Android/Sdk']
    source = next((Path(p) for p in choices if p and (Path(p) / 'licenses/android-sdk-license').is_file()), None)
    if source and int(tools.split('.')[0]) >= 35:
        candidates = [p.name for p in (source / 'build-tools').glob('*.0.0')
                      if p.name >= tools and (p / 'lib/apksigner.jar').is_file()]
        if candidates:
            tools = min(candidates)
    repo = None
    for part, item, required in [('platforms', 'android-' + api, 'android.jar'),
                                 ('build-tools', tools, 'lib/apksigner.jar')]:
        label = 'Android SDK Platform' if part == 'platforms' else 'Android SDK Build-Tools'
        dest = android / part / item
        with exclusive(dest, check):
            if (dest / required).is_file():
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            if source and (source / part / item / required).is_file():
                with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
                    staged = Path(tmp) / 'tool'
                    component = source / part / item
                    total = sum(p.stat().st_size for p in component.rglob('*') if p.is_file())
                    meter = ByteProgress(stages(label, 'copy') if stages else None, f'正在复制 {label}', total)
                    shutil.copytree(component, staged, copy_function=partial(meter.copy_file, check=check))
                    check()
                    staged.rename(dest)
                    meter.finish()
                continue
            if not consent:
                raise ValueError('下载 Android SDK 前请阅读并同意 Android SDK 许可协议')
            if repo is None:
                repo = ElementTree.fromstring(_fetch(GOOGLE + 'repository2-1.xml'))
            package = repo.find(f"./remotePackage[@path='{part};{item}']")
            if package is None or package.find('uses-license').get('ref') != 'android-sdk-license':
                raise ValueError('找不到已授权的 Android SDK 组件')
            for entry in package.findall('archives/archive'):
                if entry.findtext('host-os', host) == host:
                    name = entry.findtext('complete/url')
                    if not re.fullmatch(r'[\w.-]+\.zip', name):
                        raise ValueError('Android SDK 下载地址无效')
                    install(GOOGLE + name, entry.findtext('complete/checksum'), dest, check,
                            progress=partial(progress, label) if progress else None, label=label, stages=stages)
                    break
            if not (dest / required).is_file():
                raise ValueError(f'缺少 Android SDK 组件 {part} {item}')
    return android, tools


def inventory(home):
    root = Path(home) / 'tools/android'
    result = {}
    for kit in sorted((root / 'rapt').glob('*')):
        if not kit.is_dir() or not re.fullmatch(r'[78]\.\d+\.\d+', kit.name):
            continue
        try:
            jdk, api, build_tools = requirements(kit)
        except (OSError, ValueError, TypeError):
            continue
        installed = [p.parent.parent.name for p in (root / 'sdk/build-tools').glob('*/lib/apksigner.jar')]
        result[kit.name] = dict(jdk=jdk, api=api, build_tools=sorted(installed),
                                platform=(root / 'sdk/platforms' / ('android-' + api) / 'android.jar').is_file())
    return result


def requirements(kit):
    gradle = (kit / 'prototype/gradle/wrapper/gradle-wrapper.properties').read_text('utf8')
    gradle_version = int(re.search(r'gradle-(\d+)\.', gradle)[1])
    template = (kit / 'templates/app-build.gradle').read_text('utf8')
    api = re.search(r'compileSdk(?:Version)?\D+(\d+)', template)
    if not api or gradle_version not in (6, 7, 8, 9):
        raise ValueError('此版本 RAPT 工具组合尚不支持')
    java = {6: 8, 7: 11, 8: 17, 9: 21}[gradle_version]
    plat = (kit / 'buildlib/rapt/plat.py').read_text('utf8')
    declared = re.search(r'(?m)^jdk_requirement\s*=\s*(\d+)', plat)
    if declared:
        java = int(declared[1])
    tools = {6: '29.0.2', 7: '30.0.3', 8: '34.0.0', 9: '35.0.0'}[gradle_version]
    return java, api[1], tools
