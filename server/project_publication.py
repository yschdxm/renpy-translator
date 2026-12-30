"""在独立副本执行更新，仅短暂切换正式项目的库、游戏树和 macOS 壳。"""
import json
import logging
import re
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

from db.snapshot import clone_sqlite_readonly
from project_manager import ProjectManager

from .jobs.registry import Job, JobCancelled, JobRecoveryRequired
from .project_catalog import ProjectCatalog, read_identity

_log = logging.getLogger('renpy_translator.projects')
_PARTS = ('game', 'app-shell', 'project.db')
_SCHEMA = """
CREATE TABLE IF NOT EXISTS project_updates (
    job_id TEXT PRIMARY KEY, name TEXT NOT NULL, project_id TEXT NOT NULL,
    generation INTEGER NOT NULL, phase TEXT NOT NULL, staging_id TEXT NOT NULL DEFAULT '',
    manifest TEXT NOT NULL DEFAULT '{}', result TEXT NOT NULL DEFAULT '{}'
)
"""


def _stamp(path: Path) -> str:
    if path.is_symlink() or path.is_junction():
        raise JobRecoveryRequired('项目目录异常，请核对后再试')
    try:
        stat = path.stat()
    except FileNotFoundError:
        return ''
    if not stat.st_ino:
        raise JobRecoveryRequired('无法核对项目文件')
    return f'{stat.st_dev}:{stat.st_ino}'


def _version(folder: Path) -> tuple:
    result = []
    for file in (folder / 'project.db', folder / 'project.db-wal'):
        if _stamp(file) and (info := file.stat()).st_size:
            result.append((info.st_ino, info.st_size, info.st_mtime_ns))
    return tuple(result)


def _verify(folder: Path, expected: tuple[str, int]) -> None:
    path = folder / 'project.db'
    if not _stamp(path) or read_identity(path) != expected:
        raise JobRecoveryRequired('项目身份或版本已变化，请核对项目')
    with closing(sqlite3.connect(path.as_uri() + '?mode=rw', uri=True, timeout=0)) as conn:
        if conn.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
            raise JobRecoveryRequired('项目数据库校验失败')
        if conn.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()[0]:
            raise JobRecoveryRequired('项目数据库仍在使用')


class UpdatePublication:
    """每次更新只拥有自己任务号下的同卷暂存目录，回执写入前禁止清理原件。"""

    def __init__(self, catalog: ProjectCatalog, name: str, job: Job):
        self.catalog, self.db, self.job = catalog, catalog.db, job
        self.name = name
        manager = catalog.manager
        if not re.fullmatch('[0-9a-f]{12}', job.id) or not manager.valid_directory(name):
            raise JobRecoveryRequired('项目更新记录无效')
        self.live = manager.project_dir(name)
        self.root = manager.projects_dir / '.updating@' / job.id
        self.old = self.root / 'old'
        self.new = self.root / 'new' / name
        for folder in (self.root.parent, self.root, self.old, self.new.parent, self.new):
            _stamp(folder)

    def _row(self) -> sqlite3.Row | None:
        with self.db._lock:
            return self.db._conn.execute('SELECT * FROM project_updates WHERE job_id=?',
                                         (self.job.id,)).fetchone()

    def prepare(self) -> ProjectManager:
        """先预留代次，再从含 WAL 的在线库建快照。任何失败均不发布部分副本。"""
        identity, generation = self.catalog.check(self.name)
        if self.root.exists():
            raise JobRecoveryRequired('项目暂存目录冲突')
        with self.db._lock, self.db._conn as conn:
            conn.execute(_SCHEMA)
            conn.execute("INSERT INTO project_updates(job_id,name,project_id,generation,phase) "
                         "VALUES(?,?,?,?,'preparing')", (self.job.id, self.name, identity, generation + 1))
        self.job.guard_cancellation(self.cancel)
        self.root.mkdir(parents=True)
        with self.db._lock, self.db._conn as conn:
            conn.execute('UPDATE project_updates SET staging_id=? WHERE job_id=?',
                         (_stamp(self.root), self.job.id))
        self.old.mkdir()
        self.source_version = _version(self.live)
        partial = self.root / 'backup.part'
        clone_sqlite_readonly(self.live / 'project.db', partial, lambda *_: self.job.check_cancelled())
        self.job.check_cancelled()
        if read_identity(partial) != (identity, generation):
            raise JobRecoveryRequired('项目备份校验失败')
        backup = self.root / 'backup.db'
        partial.rename(backup)
        clone_sqlite_readonly(backup, self.new / 'project.db', lambda *_: self.job.check_cancelled())
        return ProjectManager(str(self.new.parent), published_projects_dir=self.live.parent)

    def cancel(self) -> bool:
        """与进入提交竞争同一行，只有准备阶段可以取消。"""
        with self.db._lock, self.db._conn as conn:
            return bool(conn.execute("UPDATE project_updates SET phase='cancelling' "
                                     "WHERE job_id=? AND phase='preparing'", (self.job.id,)).rowcount)

    def begin_commit(self, result: dict) -> None:
        """校验新旧两份库，记录各组件的文件标识并进入不可取消阶段。"""
        self.job.check_cancelled()
        row = self._row()
        expected = row['project_id'], row['generation']
        _verify(self.new, expected)
        if not (self.new / 'game').is_dir() or self.source_version != _version(self.live):
            raise JobRecoveryRequired('更新期间项目内容已变化，未替换项目')
        _verify(self.live, (expected[0], expected[1] - 1))
        if any((self.live / ('project.db' + suffix)).exists() for suffix in ('-wal', '-shm', '-journal')):
            raise JobRecoveryRequired('项目数据库仍在使用')
        manifest = {part: [_stamp(self.live / part), _stamp(self.new / part)] for part in _PARTS}
        # 任务归属是更新前的代次，报告必须指向已核验的新版。
        result.update(project_id=expected[0], generation=expected[1])
        with self.db._lock, self.db._conn as conn:
            if not conn.execute("UPDATE project_updates SET phase='publishing',manifest=?,result=? "
                                "WHERE job_id=? AND phase='preparing'",
                                (json.dumps(manifest), json.dumps(result), self.job.id)).rowcount:
                raise JobCancelled()
            if not conn.execute("UPDATE projects SET status='publishing' WHERE project_id=? "
                                "AND generation=? AND status='active'",
                                (expected[0], expected[1] - 1)).rowcount:
                raise JobRecoveryRequired('项目目录已变化')

    def switch(self) -> None:
        """旧件先移入隔离目录。项目中无关的文件始终留在原位。"""
        manifest = json.loads(self._row()['manifest'])
        for part in _PARTS:
            old, new = manifest[part]
            live = self.live / part
            if _stamp(live) != old or _stamp(self.new / part) != new or _stamp(self.old / part):
                raise JobRecoveryRequired('项目文件已变化')
            if old:
                live.rename(self.old / part)
            if new:
                (self.new / part).rename(live)

    def confirm(self) -> None:
        """重开成功后在应用库一次确认代次与回执。"""
        row = self._row()
        identity, generation = row['project_id'], row['generation']
        try:
            _verify(self.live, (identity, generation))
        except Exception as exc:
            # 新版已在正式路径，验证失败时不能猜测哪份库可信，也不能销毁任一份。
            with self.db._lock, self.db._conn as conn:
                conn.execute("UPDATE project_updates SET phase='review' WHERE job_id=?", (self.job.id,))
            raise JobRecoveryRequired('更新后无法重开项目，已保留两个版本，请人工核对') from exc
        with self.db._lock, self.db._conn as conn:
            if not conn.execute("UPDATE projects SET generation=?,status='active' "
                                "WHERE project_id=? AND generation=? AND status='publishing'",
                                (generation, identity, generation - 1)).rowcount:
                raise JobRecoveryRequired('项目发布结果待核对')
            conn.execute("UPDATE project_updates SET phase='committed' WHERE job_id=?", (self.job.id,))
        self.job.committed_result = json.loads(row['result'])

    def _restore(self, row: sqlite3.Row) -> None:
        manifest = json.loads(row['manifest'])
        # 原库曾离开正式路径，回滚后也必须撤销旧写权。先持久化判断以支持恢复中再次退出。
        switched = row['phase'] == 'restoring' or bool(_stamp(self.old / 'project.db'))
        if switched:
            with self.db._lock, self.db._conn as conn:
                conn.execute("UPDATE project_updates SET phase='restoring' WHERE job_id=?", (self.job.id,))
        for part in reversed(_PARTS):
            old, new = manifest[part]
            original, live, staged = self.old / part, self.live / part, self.new / part
            current = _stamp(live)
            if current == old and not _stamp(original):
                continue
            if _stamp(original) != old or (current and (current != new or _stamp(staged))):
                raise JobRecoveryRequired('项目恢复冲突，已保留两个版本')
            if current:
                live.rename(staged)
            if old:
                original.rename(live)
        generation = row['generation'] + (1 if switched else -1)
        path = self.live / 'project.db'
        if switched:
            with closing(sqlite3.connect(path.as_uri() + '?mode=rw', uri=True)) as conn, conn:
                conn.execute("UPDATE project_meta SET value=? WHERE key='workspace_generation'", (str(generation),))
        _verify(self.live, (row['project_id'], generation))
        with self.db._lock, self.db._conn as conn:
            conn.execute("UPDATE projects SET status='active',generation=? WHERE project_id=?",
                         (generation, row['project_id']))
            conn.execute("UPDATE project_updates SET phase='aborted' WHERE job_id=?", (self.job.id,))

    def _archive(self) -> None:
        backup = self.root / 'backup.db'
        if not backup.exists():
            return
        folder = self.live / 'backups'
        _stamp(folder)
        folder.mkdir(exist_ok=True)
        dest = folder / f'project-{self.job.id}.db'
        if _stamp(dest):
            raise JobRecoveryRequired('备份目录冲突')
        backup.rename(dest)
        archives = sorted(folder.glob('project-*.db'), key=lambda f: f.stat().st_mtime_ns)
        for file in archives[:-3]:
            if re.fullmatch(r'project-(?:[0-9a-f]{12}|\d{8}-\d{6})\.db', file.name):
                file.unlink(missing_ok=True)

    def finish(self, *, restart: bool = False) -> None:
        """只依持久阶段决定还原或清理。已提交的任务可在重启时补写成功终态。"""
        row = self._row()
        if not row:
            return
        phase = row['phase']
        if phase == 'review':
            _log.error('项目更新 %s 重开失败，等待人工核对', self.job.id)
            return
        staging_id = _stamp(self.root)
        if staging_id and staging_id != row['staging_id']:
            raise JobRecoveryRequired('项目暂存目录已更换，请人工核对')
        if phase in ('publishing', 'restoring'):
            self._restore(row)
        if phase == 'committed':
            self.job.committed_result = json.loads(row['result'])
        if restart and phase in ('committed', 'cancelling'):
            job = self.db.get_job(self.job.id)
            if job and job['status'] in ('running', 'waiting_input', 'interrupted'):
                fields = (dict(status='succeeded', result=self.job.committed_result, progress=1.)
                          if phase == 'committed' else dict(status='cancelled'))
                self.db.update_job(self.job.id, **fields)
                self.db.add_event(self.job.id, 'status', fields)
        try:
            if phase == 'committed' and (self.root / 'backup.db').exists():
                if self.catalog.check(self.name) != (row['project_id'], row['generation']):
                    raise JobRecoveryRequired('备份所属项目已变化')
                self._archive()
            if _stamp(self.root):
                shutil.rmtree(self.root)
            if restart or phase not in ('committed', 'cancelling'):
                with self.db._lock, self.db._conn as conn:
                    conn.execute('DELETE FROM project_updates WHERE job_id=?', (self.job.id,))
        except (OSError, JobRecoveryRequired):
            _log.warning('项目更新 %s 暂存目录待清理', self.job.id)


def recover_updates(catalog: ProjectCatalog) -> None:
    """启动时核对中断的更新，冲突项目保持不可写。"""
    with catalog.db._lock, catalog.db._conn as conn:
        conn.execute(_SCHEMA)
        rows = conn.execute('SELECT job_id,name FROM project_updates').fetchall()
    for row in rows:
        try:
            UpdatePublication(catalog, row['name'], SimpleNamespace(id=row['job_id'])).finish(restart=True)
        except Exception as exc:
            _log.error('项目更新 %s 恢复待核对 %s', row['job_id'], type(exc).__name__)
