"""Materialize a desktop distribution or a matching Android set in a fresh directory."""
import json
import re
import shutil
import stat
import tempfile
import unicodedata
import zipfile
from pathlib import Path, PureWindowsPath

from .transfer_progress import ByteProgress, subprogress
from .android_manifest import bundle_paths, manifest
from .android_runtime import MARKER, apk_runtime

MOBILE = {'.apk', '.obb', '.apks', '.xapk'}
PARTS = MOBILE | {'.rpa', '.zip'}
AMBIGUOUS = '检测到多个游戏或平台，请只选择一个发行包及其配套资源'


def safe_path(name):
    parts = name.removesuffix('/').split('/')
    if len(parts) > 80 or any(
            not p or p.endswith((' ', '.')) or re.search(r'[\x00-\x1f\\:*?"<>|]', p)
            or PureWindowsPath(p).is_reserved() for p in parts):
        raise ValueError(f'游戏包路径无效 {name!r}')
    return parts


class Reader:
    def __init__(self, root, check, progress, byte_progress=None, label='正在解压原包'):
        self.label = label
        self.byte_progress = byte_progress
        self.discovered = 0.
        self.root = root
        self.check = check
        self.progress = progress
        self.left = min(128 << 30, shutil.disk_usage(root).free)
        self.count = 500000
        self.names = {}

    def entries(self, z):
        infos = z.infolist()
        self.count -= len(infos)
        self.left -= sum(i.file_size for i in infos)
        if self.count < 0 or self.left < 0:
            raise ValueError('游戏包超出解压限额或磁盘空间不足')
        seen = set()
        for info in infos:
            self.check()
            safe_path(info.orig_filename)
            if (info.filename in seen or info.flag_bits & 1
                    or stat.S_ISLNK(info.external_attr >> 16)):
                raise ValueError('游戏包包含重复、加密或链接文件')
            seen.add(info.filename)
        return infos

    def copy(self, z, info, dest):
        # 发现阶段尚不知道嵌套层数，逐包分配剩余发现区间的一半。
        end = (self.discovered + .2) / 2
        meter = ByteProgress(subprogress(self.byte_progress, self.discovered, end),
                             '正在读取嵌套包', info.file_size)
        with z.open(info) as src:
            self.stream(src, dest, info.file_size, meter)
        meter.finish()
        self.discovered = end

    def stream(self, src, dest, size, meter=None):
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open('xb') as out:
            while chunk := src.read(1 << 20):
                self.check()
                out.write(chunk)
                if meter:
                    meter.advance(len(chunk))
            if out.tell() != size:
                raise ValueError('资源长度不符')

    def write(self, src, size, name, mobile, meter=None):
        dest = self.root.joinpath(*safe_path(name))
        key = unicodedata.normalize('NFC', name).casefold()
        if key in self.names:
            if mobile and name == self.names[key] and dest.stat().st_size == size:
                with dest.open('rb') as old:
                    while chunk := src.read(1 << 20):
                        self.check()
                        if chunk != old.read(len(chunk)):
                            break
                        if meter:
                            meter.advance(len(chunk))
                    else:
                        return
            raise ValueError(f'游戏文件冲突 {name}')
        self.names[key] = name
        self.stream(src, dest, size, meter)
        return dest

    def resources(self, paths, packed, root, progress=None):
        total = sum(p.stat().st_size for p in paths)
        total += sum(i.file_size for infos in packed.values() for i in infos)
        meter = ByteProgress(progress, '正在复制附加资源', total)

        def save(src, name, size):
            dest = root / 'game' / Path(name).with_suffix('.rpa').name
            self.write(src, size, dest.relative_to(self.root).as_posix(), True, meter)

        for path in paths:
            self.check()
            size = path.stat().st_size
            self.left -= size
            if self.left < 0:
                raise ValueError('资源包超出解压限额或磁盘空间不足')
            with path.open('rb') as src:
                save(src, path.name, size)
        # 这些条目已计入外层 ZIP 的解压预算。直接写到目标，避免大型 RPA 占用两份空间。
        for path, infos in packed.items():
            with zipfile.ZipFile(path) as z:
                for info in infos:
                    self.check()
                    with z.open(info) as src:
                        save(src, info.filename, info.file_size)
        meter.finish()

    def unpack(self, path, mobile, infos=None, *, part=0, parts=1):
        def included(info):
            if _metadata(info.filename):
                return False
            return not mobile or info.filename.removeprefix('assets/').startswith(('x-game/', 'game/'))

        # AAPT writes UTF-8 names, sometimes without setting the ZIP UTF-8 flag.
        with zipfile.ZipFile(path, metadata_encoding='utf-8' if mobile else None) as z:
            if infos is None:
                infos = self.entries(z)
            meter = None
            if self.byte_progress:
                total = sum(i.file_size for i in infos if not i.is_dir() and included(i))
                emit = subprogress(self.byte_progress, part / parts, (part + 1) / parts)
                meter = ByteProgress(emit, self.label, total)
            for index, info in enumerate(infos, 1):
                self.check()
                if self.progress:
                    self.progress(index, len(infos))
                name = info.filename
                if not included(info):
                    continue
                if info.is_dir():
                    if not mobile:
                        self.root.joinpath(*safe_path(name)).mkdir(parents=True, exist_ok=True)
                    continue
                if mobile:
                    name = name.removeprefix('assets/')
                    if name.startswith('x-game/'):
                        name = '/'.join(p.removeprefix('x-') for p in name.split('/'))
                with z.open(info) as src:
                    dest = self.write(src, info.file_size, name, mobile, meter)
                if not mobile and info.external_attr >> 16 & 0o111:
                    dest.chmod(0o755)
            if meter:
                meter.finish()

    def container(self, z, temp, infos):
        files = {i.filename: i for i in infos if not i.is_dir()}
        selected = {n for n in files if n.lower().endswith(('.apk', '.obb'))}
        package = ''
        if 'toc.pb' in files:
            selected, package = bundle_paths(_small(z, 'toc.pb'))
        elif 'manifest.json' in files:
            meta = json.loads(_small(z, 'manifest.json'))
            package = meta.get('package_name', '')
            for key in ('split_apks', 'expansions'):
                for entry in meta.get(key, []):
                    selected.add(entry['file'])
        if (not selected or len(selected) > 512 or not selected <= files.keys()
                or any(not n.lower().endswith(('.apk', '.obb', '.rpa')) for n in selected)):
            raise ValueError('安装包缺少清单指定的分包或扩展文件')
        selected = {n for n in selected if not n.lower().endswith('.rpa')}
        paths = []
        for n in sorted(selected):
            dest = temp / n
            self.copy(z, files[n], dest)
            paths.append(dest)
        return paths, package

    def android(self, paths, package):
        splits = {}
        runtimes = set()
        versions = set()
        needs = set()
        for path in paths:
            if path.suffix.lower() == '.obb':
                continue
            with zipfile.ZipFile(path, metadata_encoding='utf-8') as z:
                attrs = manifest(_small(z, 'AndroidManifest.xml'))
                runtime = apk_runtime(z, self.check)
                if runtime:
                    runtimes.add(runtime)
            package = package or attrs['package']
            versions.add((attrs.get('versionCodeMajor', '0'), attrs['versionCode']))
            split = attrs.get('split', '')
            if attrs['package'] != package or len(versions) > 1 or split in splits:
                raise ValueError('APK 包名、版本不匹配或分包重复，请选择同一套安装文件')
            splits[split] = attrs
            needs.update(attrs['requires'])
        if len(runtimes) > 1:
            raise ValueError('APK 分包中的 Ren’Py 运行库版本不一致')
        if runtimes:
            (self.root / MARKER).write_text(runtimes.pop(), encoding='ascii')
        if '' not in splits:
            raise ValueError('请补充主 APK')
        missing = needs - splits.keys() - {'base'}
        if missing or (len(splits) == 1 and splits[''].get('isSplitRequired') in ('true', '1', '4294967295')):
            raise ValueError('请补充资源分包 ' + ', '.join(sorted(missing)))
        for part, path in enumerate(paths):
            if path.suffix.lower() == '.obb':
                if not re.fullmatch(r'(main|patch)\.\d+\.' + re.escape(package) + r'\.obb', path.name):
                    raise ValueError('OBB 文件名与主 APK 不匹配')
                if not zipfile.is_zipfile(path):
                    raise ValueError('暂不支持非 ZIP 格式的 OBB')
            before = len(self.names)
            self.unpack(path, True, part=part, parts=len(paths))
            if path.suffix.lower() == '.obb' and before == len(self.names):
                raise ValueError('OBB 未提供可识别的 Ren’Py 资源')


def _small(z, name):
    if name not in z.namelist() or z.getinfo(name).file_size > 4 << 20:
        raise ValueError(f'缺少或无法读取 {name}')
    return z.read(name)


def _metadata(name):
    return ('__MACOSX' in name.split('/') or name.rsplit('/', 1)[-1].startswith('._')
            or name.endswith('/.DS_Store'))


class Discovery:
    """先检查目录和清单，再把唯一的发行包写到工作目录。所有层共享 Reader 限额。"""

    def __init__(self, reader, temp):
        self.reader = reader
        self.temp = temp
        self.desktop = []
        self.archive_only = []
        self.mobile = []
        self.resources = []
        self.packed = {}
        self.package = None
        self.archives = 0

    def add(self, path, depth=0):
        self.reader.check()
        ext = path.suffix.lower()
        if ext == '.rpa':
            self.resources.append(path)
        elif ext in ('.apk', '.obb'):
            self.mobile.append(path)
        elif ext in ('.zip', '.apks', '.xapk'):
            self.archives += 1
            if depth > 4 or self.archives > 128:
                raise ValueError('压缩包嵌套层数或数量超限，请解开外层后重试')
            staging = self.temp / str(self.archives)
            with zipfile.ZipFile(path) as z:
                infos = self.reader.entries(z)
                names = set(z.namelist())
                if 'AndroidManifest.xml' in names:
                    self.mobile.append(path)
                elif (ext in ('.apks', '.xapk') or 'toc.pb' in names or
                      ('manifest.json' in names and any(n.lower().endswith('.apk') for n in names))):
                    if self.package is not None:
                        raise ValueError(AMBIGUOUS)
                    paths, self.package = self.reader.container(z, staging, infos)
                    self.packed[path] = [i for i in infos if i.filename.lower().endswith('.rpa')
                                         and not _metadata(i.filename)]
                    for part in paths:
                        self.add(part, depth + 1)
                else:
                    self.scan(path, z, infos, staging, depth)
        else:
            raise ValueError('请提供游戏 ZIP、APK、XAPK、APKS 或配套 OBB、RPA')

    def scan(self, path, z, infos, staging, depth):
        roots = set()
        archives = set()
        runtimes = set()
        parts = []
        for info in infos:
            self.reader.check()
            name = info.filename
            if info.is_dir() or _metadata(name):
                continue
            suffix = Path(name).suffix.lower()
            if '/renpy/' in '/' + name:
                runtimes.add(('/' + name).partition('/renpy/')[0].lstrip('/'))
            if suffix in ('.exe', '.sh'):
                runtimes.add(name.rpartition('/')[0])
            prefix, marker, _ = ('/' + name).rpartition('/game/')
            if marker and suffix in ('.rpy', '.rpyc', '.rpym', '.rpymc', '.rpa'):
                root = prefix.lstrip('/')
                if suffix == '.rpa':
                    archives.add(root)
                else:
                    roots.add(root)
            if suffix in PARTS:
                parts.append(info)

        # Android 资源扩展包也常放在 game/ 下，单有 RPA 不能据此判为 PC。
        roots.update(root for root in archives
                     if root in runtimes or root.endswith('.app/Contents/Resources/autorun'))
        if len(roots) > 1:
            raise ValueError(AMBIGUOUS)
        root = next(iter(roots), None)
        ignored = set()
        for index, info in enumerate(parts):
            name = info.filename
            # 游戏自身的资源、运行库和应用壳内的 ZIP 不是第二份发行包。
            if root is not None:
                prefix = root + '/' if root else ''
                if name.startswith(tuple(prefix + d for d in ('game/', 'renpy/', 'lib/'))):
                    continue
                if root.endswith('.app/Contents/Resources/autorun') and name.startswith(
                        root.removesuffix('Resources/autorun')):
                    continue
            if name.lower().endswith('.rpa'):
                self.packed.setdefault(path, []).append(info)
                if root is None and '/game/' in '/' + name:
                    continue
            else:
                dest = staging / str(index) / Path(name).name
                self.reader.copy(z, info, dest)
                self.add(dest, depth + 1)
            ignored.add(info)
        if root is not None or archives:
            kept = [info for info in infos if info not in ignored]
            if root is not None:
                self.desktop.append((path, kept, root))
            else:
                self.archive_only.append((path, kept, archives))

    def extract(self):
        if len(self.desktop) > 1 or (self.desktop and self.mobile):
            raise ValueError(AMBIGUOUS)
        if self.archive_only and not self.desktop and not self.mobile:
            if len(self.archive_only) != 1 or len(self.archive_only[0][2]) != 1:
                raise ValueError(AMBIGUOUS)
            path, infos, roots = self.archive_only[0]
            self.desktop.append((path, infos, next(iter(roots))))
            self.packed[path] = [i for i in self.packed[path] if '/game/' not in '/' + i.filename]
        emit = self.reader.byte_progress
        split = .8 if self.resources or any(self.packed.values()) else 1.
        self.reader.byte_progress = subprogress(emit, self.reader.discovered, split)
        if self.desktop:
            path, infos, prefix = self.desktop[0]
            self.reader.unpack(path, False, infos)
            root = self.reader.root / prefix
        else:
            if not self.mobile:
                raise ValueError('未发现 Ren’Py 游戏，请提供含 game 脚本或归档的 PC、Mac 发行包或主 APK')
            if len(self.mobile) > 512:
                raise ValueError('安装分包数量超限')
            self.reader.android(self.mobile, self.package or '')
            root = self.reader.root
        if split < 1.:
            self.reader.resources(self.resources, self.packed, root, subprogress(emit, split, 1.))
        if self.mobile and not any(n.endswith(('.rpy', '.rpyc', '.rpa')) for n in self.reader.names):
            raise ValueError('未发现 Ren’Py 脚本或资源归档，请补充资源 APK、OBB 或 RPA')
        return root


def extract_game_zip(zip_path, extract_dir, progress_cb=None, check=lambda: None, *, source_info=None,
                     byte_progress=None, label='正在解压原包'):
    paths = list(map(Path, zip_path)) if isinstance(zip_path, (list, tuple)) else [Path(zip_path)]
    root = Path(extract_dir)
    root.mkdir()
    reader = Reader(root, check, progress_cb, byte_progress, label)
    with tempfile.TemporaryDirectory(dir=root.parent) as temp:
        source = Discovery(reader, Path(temp))
        for path in paths:
            source.add(path)
        game = source.extract()
        if source_info is not None:
            source_info['android'] = bool(source.mobile)
        return str(game)
