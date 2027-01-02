"""项目删除的应用库事务和同卷隔离。路径相对 projects，数据根迁移后仍可恢复。"""
import json
import logging
import os
import re
import shutil
import sqlite3
import stat
from dataclasses import dataclass
from pathlib import Path

from project_manager import ProjectManager

from .appdb import AppDatabase
from .jobs.registry import Job, JobCancelled, JobRecoveryRequired
from .project_catalog import ProjectCatalog, read_identity

_log = logging.getLogger('renpy_translator.projects')
_SCHEMA = """
CREATE TABLE IF NOT EXISTS project_deletions (
    job_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    directory_id TEXT NOT NULL,
    schedule_ids TEXT NOT NULL,
    phase TEXT NOT NULL CHECK (phase IN ('prepared','cancelling','cancelled','committed','cleaned'))
)
"""


def _identity(path: Path) -> str | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISDIR(info.st_mode) or path.is_junction() or not info.st_ino:
        raise JobRecoveryRequired('项目目录异常，请核对后再试')
    return f'{info.st_dev}:{info.st_ino}'


def _schedule_ids(conn: sqlite3.Connection, manager: ProjectManager, source: Path) -> list[str]:
    return [row['id'] for row in conn.execute("SELECT id,project FROM scheduled_tasks WHERE project<>''")
            if manager.project_dir(row['project']) == source]


def _check_pending(conn: sqlite3.Connection, manager: ProjectManager, source: Path) -> None:
    rows = conn.execute("SELECT name FROM project_deletions WHERE phase IN ('prepared','cancelling')")
    if any(manager.project_dir(row['name']) == source for row in rows):
        raise JobRecoveryRequired('项目删除尚未恢复，请重启服务并核对项目目录')


def check_pending_deletion(db: AppDatabase, manager: ProjectManager, name: str) -> None:
    """同名创建、导入或更名前检查未恢复的删除。首次使用时建表，不改计划。"""
    with db._lock, db._conn as conn:
        conn.execute(_SCHEMA)
        _check_pending(conn, manager, manager.project_dir(name))


@dataclass(frozen=True)
class _Deletion:
    db: AppDatabase
    manager: ProjectManager
    job_id: str
    name: str
    directory_id: str

    @property
    def source(self) -> Path:
        path = self.manager.project_dir(self.name)
        if (path.name != self.name or self.name in ('', '.', '..')
                or (path.drive and self.name.endswith('.'))):
            raise JobRecoveryRequired('删除记录的项目名无效')
        return path

    @property
    def staged(self) -> Path:
        # @ 不能出现在项目目录名中。嵌套一层，枚举 projects/*/project.db 不会发现它。
        if not re.fullmatch('[0-9a-f]{12}', self.job_id):
            raise JobRecoveryRequired('删除记录的任务编号无效')
        return self.manager.projects_dir / '.deleting@' / self.job_id

    def prepare(self) -> None:
        self.staged.parent.mkdir(exist_ok=True)
        _identity(self.staged.parent)
        if _identity(self.staged) is not None:
            raise JobRecoveryRequired('项目隔离目录已存在')
        with self.db._lock, self.db._conn as conn:
            conn.execute(_SCHEMA)
            _check_pending(conn, self.manager, self.source)
            ids = _schedule_ids(conn, self.manager, self.source)
            conn.execute("INSERT INTO project_deletions VALUES (?,?,?,?,'prepared')",
                         (self.job_id, self.name, self.directory_id, json.dumps(ids)))

    def try_cancel(self) -> bool:
        with self.db._lock, self.db._conn as conn:
            return conn.execute(
                "UPDATE project_deletions SET phase='cancelling' WHERE job_id=? AND phase='prepared'",
                (self.job_id,)).rowcount == 1

    def commit(self) -> int:
        # 首条 UPDATE 取得写锁。计划在暂存期间可能改变，按当前关联重算，不覆盖已改绑计划。
        marker = read_identity(self.staged / 'project.db') if self.manager.catalog else None
        with self.db._lock, self.db._conn as conn:
            if not conn.execute(
                    "UPDATE project_deletions SET phase='committed' WHERE job_id=? AND phase='prepared'",
                    (self.job_id,)).rowcount:
                raise JobCancelled()
            if marker and not conn.execute(
                    "UPDATE projects SET status='deleted' WHERE directory=? AND project_id=? "
                    "AND generation=? AND status='active'", (os.path.normcase(self.name), *marker)).rowcount:
                raise JobRecoveryRequired('项目身份已变化，未删除项目')
            ids = _schedule_ids(conn, self.manager, self.source)
            message = f'已与项目「{self.name}」解除关联，需重新创建计划'
            conn.executemany("UPDATE scheduled_tasks SET enabled=0,project='',last_status=? WHERE id=?",
                             ((message, tid) for tid in ids))
            conn.execute('UPDATE project_deletions SET schedule_ids=? WHERE job_id=?',
                         (json.dumps(ids), self.job_id))
        return len(ids)

    def restore(self) -> None:
        _identity(self.staged.parent)
        staged = _identity(self.staged)
        if staged is not None:
            if staged != self.directory_id or _identity(self.source) is not None:
                raise JobRecoveryRequired('项目目录冲突，已保留两个目录，请人工核对')
            self.staged.rename(self.source)
        if _identity(self.source) != self.directory_id:
            raise JobRecoveryRequired('无法确认原项目目录，已保留删除记录，请人工核对')
        with self.db._lock, self.db._conn as conn:
            conn.execute("DELETE FROM project_deletions WHERE job_id=? AND phase='prepared'", (self.job_id,))
            conn.execute("UPDATE project_deletions SET phase='cancelled' WHERE job_id=? AND phase='cancelling'",
                         (self.job_id,))

    def cleanup(self) -> bool:
        try:
            _identity(self.staged.parent)
            staged = _identity(self.staged)
            if staged is not None:
                if staged != self.directory_id:
                    raise JobRecoveryRequired('隔离目录已更换')
                shutil.rmtree(self.staged)
            with self.db._lock, self.db._conn as conn:
                conn.execute("UPDATE project_deletions SET phase='cleaned' WHERE job_id=?", (self.job_id,))
            return True
        except Exception as exc:
            _log.warning('项目删除 %s 隔离目录待清理 %s', self.job_id, type(exc).__name__)
            return False

    def committed_count(self) -> int | None:
        """异常后核对事务回执。None 表示可回滚，0 表示已提交且没有关联计划。"""
        with self.db._lock:
            conn = self.db._conn
            row = conn.execute('SELECT phase,schedule_ids FROM project_deletions WHERE job_id=?',
                               (self.job_id,)).fetchone()
            if not row or conn.in_transaction:
                raise JobRecoveryRequired('无法确认项目删除事务')
            if row['phase'] in ('prepared', 'cancelling'):
                return None
            if row['phase'] != 'committed':
                raise JobRecoveryRequired('项目删除阶段异常')
            return len(json.loads(row['schedule_ids']))


def delete_project_files(db: AppDatabase, manager: ProjectManager, name: str, job: Job) -> dict:
    """调用方已排空项目句柄。提交前异常还原目录，提交后仅回收该任务隔离的副本。"""
    source = manager.project_dir(name)
    identity = _identity(source)
    if not identity or not manager.project_exists(name):
        raise FileNotFoundError('项目目录已变化，请刷新项目列表')
    op = _Deletion(db, manager, job.id, name, identity)
    op.prepare()
    try:
        job.guard_cancellation(op.try_cancel)
        job.emit_progress(0, '正在统计项目文件...')
        total = 0
        for path in source.rglob('*'):
            job.check_cancelled()
            total += path.is_file()
        job.check_cancelled()
        job.emit_progress(0.05, '正在隔离项目目录...')
        _identity(op.staged.parent)
        if _identity(source) != identity or _identity(op.staged) is not None:
            raise JobRecoveryRequired('项目目录已变化')
        source.rename(op.staged)
        if _identity(op.staged) != identity or _identity(source) is not None:
            raise JobRecoveryRequired('项目目录已变化')
        job.check_cancelled()
        count = op.commit()
    except Exception:
        # COMMIT 返回异常时也要先读回回执。无法核实时严禁反向移动或清理。
        try:
            count = op.committed_count()
            if count is None:
                op.restore()
        except Exception as exc:
            raise JobRecoveryRequired('删除结果待核对，请重启服务恢复项目') from exc
        if count is None:
            raise

    job.committed_result = {'deleted': name}
    if count:
        job.emit_log(f'已停用并解除关联的定时计划 {count} 项')
    job.emit_progress(0.95, f'正在删除项目文件... (共 {total} 个)')
    if op.cleanup():
        job.emit_progress(1, f'删除完成，共 {total} 个文件')
    else:
        job.emit_progress(1, '删除完成，隔离目录将在重启后继续清理')
    return job.committed_result


def recover_project_deletions(db: AppDatabase, manager: ProjectManager) -> None:
    """启动时在标记中断、打开项目和启动调度前调用。恢复冲突抛错阻止写入，清理失败留待下次。"""
    with db._lock, db._conn as conn:
        conn.execute(_SCHEMA)
        rows = conn.execute('SELECT * FROM project_deletions').fetchall()
    for row in rows:
        ident, name, phase = row['job_id'], row['name'], row['phase']
        op = _Deletion(db, manager, ident, name, row['directory_id'])
        if phase in ('prepared', 'cancelling'):
            op.restore()
            if phase == 'prepared':
                continue  # 交给 mark_interrupted，禁止自动重做。
        committed = phase in ('committed', 'cleaned')
        job = db.get_job(ident)
        if job and job['status'] in ('running', 'interrupted'):
            fields = ({'status': 'succeeded', 'result': {'deleted': name}, 'progress': 1., 'stage': '删除完成'}
                      if committed else {'status': 'cancelled', 'stage': '', 'progress': job['progress']})
            db.update_job(ident, **fields)
            job.update(fields)
        if job and not any(e['kind'] == 'status' for e in db.get_events(ident)):
            keys = ('status', 'result', 'progress', 'stage', 'stage_revision', 'stage_id', 'unit', 'completed', 'total')
            db.add_event(ident, 'status', dict({k: job[k] for k in keys if k in job}, overall=job['progress']))
        if phase != 'committed' or op.cleanup():
            with db._lock, db._conn as conn:
                conn.execute('DELETE FROM project_deletions WHERE job_id=?', (ident,))

    # 必须在还原隔离目录之后、自动打开旧项目和启动定时器之前完成。
    manager.catalog = ProjectCatalog(db, manager)
    from .project_publish_new import recover_additions
    recover_additions(manager.catalog)
    manager.catalog.recover_renames()
    from .project_publication import recover_updates
    recover_updates(manager.catalog)
    manager.catalog.scan()
