"""完整原游戏归档。目录来自应用设置，项目只能持有内容 ID，不能指定归档路径。"""
import hashlib
import json
import os
import shutil
import sqlite3
import stat
import tempfile
import threading
import zipfile
from contextlib import closing
from datetime import datetime
from pathlib import Path

from services.game_pipeline import find_app_root, resolve_game_root
from services.transfer_progress import ByteProgress, subprogress, transfer_stage

_lock = threading.RLock()
_KEY = 'original_archives'


def folder(state, custom):
    return Path(custom) / 'rt-originals' if custom else state.root / 'backups' / 'originals'


def catalog(state):
    return json.loads(state.app_db.get_setting(_KEY, '{}'))


def _save(state, rows):
    state.app_db.set_setting(_KEY, json.dumps(rows, ensure_ascii=False))


def _path(state, row):
    base = folder(state, row['directory'])
    if base.is_symlink() or base.is_junction():
        raise ValueError('备份目录不能为符号链接或目录联接')
    return base / (row['id'] + '.zip')


def _source(source, target):
    root = resolve_game_root(Path(source).resolve())
    if not (root / 'game').is_dir():
        raise ValueError('请选择含 game 子目录的原游戏目录')
    root = find_app_root(root) or root
    if target.resolve().is_relative_to(root):
        raise ValueError('备份目录不能位于原游戏内')
    return root


def _entries(root):
    def fail(error):
        raise error
    for base, dirs, files in os.walk(root, onerror=fail):
        dirs.sort()
        for name in [*dirs, *sorted(files)]:
            path = Path(base) / name
            if path.is_symlink() or path.is_junction():
                raise ValueError(f'无法完整备份含链接的目录：{path}')
            if not path.is_dir() and not path.is_file():
                raise ValueError(f'无法备份非常规文件：{path}')
            yield path


def estimate(source, target):
    root = _source(source, target)
    return sum(p.stat().st_size for p in _entries(root) if p.is_file())


def _byte_progress(job, label, total, start, end):
    """按实际处理字节映射到任务阶段。持久化频率由 Job.emit_progress 限制。"""
    done = 0

    def advance(size):
        nonlocal done
        done += size
        fraction = min(done / total, 1) if total else 1
        job.emit_progress(start + fraction * (end - start), transfer_stage(label, min(done, total), total))

    advance(0)
    return advance


def _digest(path, job, label, start, end):
    advance = _byte_progress(job, label, path.stat().st_size, start, end)
    sha = hashlib.sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            job.check_cancelled()
            sha.update(chunk)
            advance(len(chunk))
    return sha.hexdigest()


def archive(state, source, name, custom, job, version='', android=False, selected=None,
            *, start=0.01, end=0.05):
    """固定顺序、时间和顶层目录，同内容的输入共享一个 ZIP。进度区间按父任务传入。"""
    target = folder(state, custom)
    root = Path(source).resolve() if android else _source(source, target)
    if root.is_relative_to(state.project_manager.projects_dir.resolve()):
        raise ValueError('请使用原始游戏，不要备份项目工作副本')
    if custom and not Path(custom).is_dir():
        raise ValueError('备份位置不可用，请检查磁盘或修改偏好')
    target.mkdir(parents=True, exist_ok=True)
    if target.is_symlink() or target.is_junction():
        raise ValueError('备份目录不能为符号链接或目录联接')
    prefix = root.name if root.name.endswith('.app') else 'original'
    if android:
        prefix = 'android-originals'
    digest_start = start + (end - start) * .6
    digest_end = start + (end - start) * .85
    job.emit_progress(start, '正在备份原始游戏...')
    with tempfile.NamedTemporaryFile(dir=target, delete=False, suffix='.part') as tmp:
        partial = Path(tmp.name)
    try:
        written = files = 0
        with zipfile.ZipFile(partial, 'w') as z:
            parts = sorted(selected, key=lambda p: p.name) if selected else None
            total = count = 0
            for path in parts or _entries(root):
                job.check_cancelled()
                if path.is_file() and not path.is_symlink():
                    total += path.stat().st_size
                    count += 1
                    if count == 1 or count % 256 == 0:
                        job.emit_progress(start, transfer_stage('正在统计原游戏文件', total))
            meter = ByteProgress(subprogress(job.emit_progress, start, digest_start), '正在备份原始游戏', total)
            for path in parts or _entries(root):
                job.check_cancelled()
                if selected and (path.is_symlink() or not path.is_file()):
                    raise ValueError('原游戏文件已变化，请重新选择')
                rel = path.name if selected else path.relative_to(root).as_posix()
                info = zipfile.ZipInfo.from_file(path, prefix + '/' + rel,
                                                 strict_timestamps=False)
                info.date_time = (1980, 1, 1, 0, 0, 0)
                if info.is_dir():
                    z.writestr(info, b'')
                    continue
                before = path.stat()
                with path.open('rb') as src, z.open(info, 'w', force_zip64=True) as dst:
                    while data := src.read(1024 * 1024):
                        job.check_cancelled()
                        dst.write(data)
                        written += len(data)
                        meter.advance(len(data))
                after = path.stat()
                if before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns:
                    raise ValueError('备份期间有文件发生变化，请关闭游戏并重试')
                files += 1
        if files != count or written != total:
            raise ValueError('备份期间有文件发生变化，请关闭游戏并重试')
        meter.finish()
        job.emit_progress(digest_start, f'已归档 {files} 个文件，共 {written} 字节')
        key = _digest(partial, job, '正在计算原游戏备份校验值', digest_start, digest_end)
        row = dict(id=key, directory=custom, name=name, version=version or root.name,
                   size=partial.stat().st_size, created=datetime.now().isoformat(timespec='seconds'),
                   verified=None)
        with _lock:
            rows = catalog(state)
            old = rows.get(key)
            if old and _path(state, old).is_file():
                if _digest(_path(state, old), job, '正在校验已有备份', digest_end, end) == key:
                    old['verified'] = True
                    _save(state, rows)
                    job.emit_log('原游戏内容相同，复用已有备份')
                    return key
                raise ValueError('同内容的旧备份损坏，请在游戏备份页清理后重试')
            dest = _path(state, row)
            if dest.exists():
                raise ValueError('目标文件已存在且未登记，请检查备份目录')
            job.check_cancelled()
            partial.rename(dest)
            rows[key] = row
            try:
                _save(state, rows)
            except Exception:
                dest.unlink(missing_ok=True)
                raise
        job.emit_progress(end, '已保存原游戏备份')
        return key
    finally:
        partial.unlink(missing_ok=True)


def verify(state, key, job, extract=None):
    with _lock:
        rows = catalog(state)
        if key not in rows:
            raise ValueError('找不到原游戏备份')
        row = rows[key]
        path = _path(state, row)
        end = 0.02 if extract is not None else 0.99
        ok = (path.is_file() and not path.is_symlink()
              and _digest(path, job, '正在校验原游戏备份', 0.01, end) == key)
        row['verified'] = ok
        _save(state, rows)
        if not ok:
            raise ValueError('备份缺失或校验失败，请重新提供原游戏')
        if extract is not None:
            # 只还原本工具写出的单根归档。大文件分块取消，保留可执行位。
            extract.mkdir()
            with zipfile.ZipFile(path) as archive_file:
                entries = archive_file.infolist()
                advance = _byte_progress(job, '正在解压原游戏备份',
                                         sum(f.file_size for f in entries), end, 0.04)
                for info in entries:
                    job.check_cancelled()
                    dst = extract / info.filename
                    if not dst.resolve().is_relative_to(extract.resolve()):
                        raise ValueError('备份内路径无效')
                    if info.is_dir():
                        dst.mkdir(parents=True, exist_ok=True)
                        continue
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    with archive_file.open(info) as src, dst.open('xb') as out:
                        while chunk := src.read(1024 * 1024):
                            job.check_cancelled()
                            out.write(chunk)
                            advance(len(chunk))
                    if os.name != 'nt':
                        dst.chmod(stat.S_IMODE(info.external_attr >> 16) & 0o777)
            root, = extract.iterdir()
            return str(root)
        return True


def link(db, key):
    previous = db.get_meta('original_backup')
    try:
        history = json.loads(db.get_meta('original_history') or '[]')
    except ValueError:
        history = []
    if not isinstance(history, list) or not all(isinstance(k, str) for k in history):
        history = []
    if previous and previous != key:
        history.insert(0, previous)
    db.set_meta_many({
        'original_history': json.dumps(list(dict.fromkeys(k for k in history if k != key))),
        'original_backup': key,
    })


def inventory(state, prefs):
    with _lock:
        rows = catalog(state)
    for row in rows.values():
        path = _path(state, row)
        row.update(current=[], history=[], retained=[], folder=str(path.parent),
                   missing=not path.is_file())
        if not row['missing'] and path.stat().st_size != row['size']:
            row['verified'] = False
    # 只读查询，不触发迁移，也不依赖项目名不变。
    unreadable = []
    for db in state.project_manager.projects_dir.glob('*/project.db'):
        try:
            with closing(sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True)) as conn:
                meta = dict(conn.execute("SELECT key,value FROM project_meta WHERE key IN "
                                         "('original_backup','original_history','name')"))
            name = meta.get('name', db.parent.name)
            current = meta.get('original_backup')
            if current in rows:
                rows[current]['current'].append(name)
            history = json.loads(meta.get('original_history') or '[]')
            if not isinstance(history, list):
                raise ValueError()
            retained = 0
            for key in history:
                if key not in rows:
                    continue
                rows[key]['history'].append(name)
                if retained < prefs.history and not rows[key]['missing'] and rows[key]['verified'] is not False:
                    rows[key]['retained'].append(name)
                    retained += 1
        except (sqlite3.Error, ValueError, TypeError, OSError):
            unreadable.append(db.parent.name)
    target = folder(state, prefs.directory)
    try:
        free = shutil.disk_usage(target if target.is_dir() else (prefs.directory or state.root)).free
    except OSError:
        free = None
    return dict(items=list(rows.values()), free=free, folder=str(target), unreadable=unreadable)


def remove(state, keys):
    with _lock:
        rows = catalog(state)
        for key in keys:
            if key not in rows:
                continue
            row = rows[key]
            if row['directory'] and not Path(row['directory']).is_dir():
                raise ValueError('备份磁盘离线，无法删除')
            _path(state, row).unlink(missing_ok=True)
            del rows[key]
            _save(state, rows)
