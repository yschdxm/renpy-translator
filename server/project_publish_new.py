"""创建和 ZIP 导入的目录预留、取消裁决与发布回执。"""
import json
import logging
import os
import re
import shutil
from pathlib import Path
from types import SimpleNamespace

from .jobs.registry import Job, JobCancelled, JobRecoveryRequired
from .project_catalog import ProjectCatalog, read_identity
from .project_publication import _stamp, _verify

_log = logging.getLogger('renpy_translator.projects')


class NewProject:
    """只有成功回执才能解除创建中状态。取消只处理本任务预留的目录。"""

    def __init__(self, catalog: ProjectCatalog, name: str, job: Job):
        self.catalog, self.db, self.name, self.job = catalog, catalog.db, name, job
        if not re.fullmatch('[0-9a-f]{12}', job.id) or not catalog.manager.valid_directory(name):
            raise JobRecoveryRequired('项目发布记录无效')
        self.path = catalog.manager.project_dir(name)

    def reserve(self, staged: Path | None = None) -> None:
        """建项独占新目录，导入绑定已复制完成的暂存目录。"""
        if staged is None:
            self.path.mkdir()
        directory_id = _stamp(staged or self.path)
        with self.db._lock, self.db._conn as conn:
            conn.execute("INSERT INTO project_additions(job_id,name,directory_id,phase) "
                         "VALUES(?,?,?,'preparing')", (self.job.id, self.name, directory_id))
        self.job.guard_cancellation(self.cancel)

    def cancel(self) -> bool:
        """正式发布之后拒绝迟到的取消。"""
        with self.db._lock, self.db._conn as conn:
            return bool(conn.execute("UPDATE project_additions SET phase='cancelling' "
                                     "WHERE job_id=? AND phase='preparing'", (self.job.id,)).rowcount)

    def commit(self, result: dict, staged: Path | None = None) -> None:
        """导入先记回执内容再改名，正式建项只需一次状态转换。"""
        source = staged or self.path
        identity, generation = read_identity(source / 'project.db')
        _verify(source, (identity, generation))
        self.job.check_cancelled()
        if staged is None:
            # 建项终态与重启回执使用同一发布身份，不能按任务名称重新推断。
            result.update(project_id=identity, generation=generation)
        with self.db._lock, self.db._conn as conn:
            if not conn.execute("UPDATE project_additions SET phase='publishing',result=?,"
                                "project_id=?,generation=? WHERE job_id=? AND directory_id=? AND phase='preparing'",
                                (json.dumps(result), identity, generation, self.job.id, _stamp(source))).rowcount:
                if self._phase(conn) == 'cancelling':
                    raise JobCancelled()
                raise JobRecoveryRequired('项目发布目录已变化')
        if staged is not None:
            if self.path.exists():
                raise JobRecoveryRequired('项目目录已被占用')
            staged.rename(self.path)
        self.finish()

    def _phase(self, conn) -> str:
        return conn.execute('SELECT phase FROM project_additions WHERE job_id=?',
                            (self.job.id,)).fetchone()[0]

    def finish(self, *, restart: bool = False) -> None:
        """发布时中断按磁盘身份补登记，创建中断仅隔离，禁止误删同名目录。"""
        with self.db._lock:
            row = self.db._conn.execute('SELECT * FROM project_additions WHERE job_id=?',
                                        (self.job.id,)).fetchone()
        if not row:
            return
        phase = row['phase']
        if phase not in ('committed', 'cancelled'):
            actual = _stamp(self.path)
            if actual and actual != row['directory_id']:
                raise JobRecoveryRequired('项目发布目录冲突，请人工核对')
            if actual and phase == 'publishing':
                pair = row['project_id'], row['generation']
                _verify(self.path, pair)
                with self.db._lock, self.db._conn as conn:
                    if not conn.execute("UPDATE projects SET status='active' WHERE project_id=? "
                                        "AND generation=? AND name=? AND status='creating'",
                                        (*pair, self.name)).rowcount:
                        conn.execute('INSERT INTO projects(project_id,generation,name,directory) VALUES(?,?,?,?)',
                                     (*pair, self.name, os.path.normcase(self.name)))
                    conn.execute("UPDATE project_additions SET phase='committed' WHERE job_id=?", (self.job.id,))
                phase = 'committed'
            else:
                if actual:
                    if restart:
                        parent = self.path.parent / '.unfinished@'
                        parent.mkdir(exist_ok=True)
                        _stamp(parent)
                        dest = parent / self.job.id
                        if _stamp(dest):
                            raise JobRecoveryRequired('未完成项目隔离目录冲突')
                        self.path.rename(dest)
                    else:
                        shutil.rmtree(self.path)
                with self.db._lock, self.db._conn as conn:
                    conn.execute("UPDATE projects SET status='deleted' WHERE name=? AND status='creating'",
                                 (self.name,))
                    if phase == 'cancelling':
                        conn.execute("UPDATE project_additions SET phase='cancelled' WHERE job_id=?",
                                     (self.job.id,))
        if phase == 'committed':
            self.job.committed_result = json.loads(row['result'])
        if restart and phase in ('committed', 'cancelling', 'cancelled'):
            record = self.db.get_job(self.job.id)
            if record and record['status'] in ('running', 'waiting_input', 'interrupted'):
                fields = dict(status='cancelled')
                owner = None
                if phase == 'committed':
                    fields = dict(status='succeeded', progress=1., result=self.job.committed_result)
                    owner = dict(owner_kind='project', project=self.name,
                                 project_id=row['project_id'], generation=row['generation'])
                self.db.update_job(self.job.id, published_owner=owner, **fields)
                self.db.add_event(self.job.id, 'status', fields)
        if restart or phase not in ('committed', 'cancelling'):
            with self.db._lock, self.db._conn as conn:
                conn.execute('DELETE FROM project_additions WHERE job_id=?', (self.job.id,))


def recover_additions(catalog: ProjectCatalog) -> None:
    """在枚举项目之前处理上次进程的目录预留记录。"""
    with catalog.db._lock:
        rows = catalog.db._conn.execute('SELECT job_id,name FROM project_additions').fetchall()
    for row in rows:
        try:
            NewProject(catalog, row['name'], SimpleNamespace(id=row['job_id'])).finish(restart=True)
        except Exception as exc:
            _log.error('项目发布 %s 待人工核对 %s', row['job_id'], type(exc).__name__)
