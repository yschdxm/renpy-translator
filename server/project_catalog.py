"""应用库项目索引。目录相对数据根，身份由项目库和应用库共同确认。"""
import logging
import os
import sqlite3
import threading
import uuid
from contextlib import closing
from datetime import datetime
from pathlib import Path

from db.snapshot import open_readonly_sqlite
from database import ProjectDatabase
from project_manager import ProjectManager

from .appdb import AppDatabase
from .job_history import match_context
from .errors import ApiError

_log = logging.getLogger('renpy_translator.projects')
_SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    project_id TEXT PRIMARY KEY,
    directory TEXT NOT NULL,
    name TEXT NOT NULL,
    generation INTEGER NOT NULL CHECK(generation>0),
    status TEXT NOT NULL DEFAULT 'active'
);
CREATE UNIQUE INDEX IF NOT EXISTS project_directory ON projects(directory) WHERE status!='deleted';
CREATE TABLE IF NOT EXISTS project_additions (
    job_id TEXT PRIMARY KEY, name TEXT NOT NULL, directory_id TEXT NOT NULL,
    phase TEXT NOT NULL, project_id TEXT, generation INTEGER, result TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS project_reservation ON project_additions(name)
    WHERE phase IN ('preparing','publishing');
CREATE TABLE IF NOT EXISTS project_renames (
    project_id TEXT PRIMARY KEY, destination TEXT NOT NULL UNIQUE, pause INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS project_previous_names (
    directory TEXT PRIMARY KEY, generation INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS project_layer_changes (
    project_id TEXT PRIMARY KEY, next_generation INTEGER NOT NULL, receipt TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS project_schedule_targets (
    schedule_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL
);
-- 计划和归属在同一 INSERT 事务内完成，不按名称回填历史记录。
CREATE TRIGGER IF NOT EXISTS bind_project_schedule AFTER INSERT ON scheduled_tasks BEGIN
    INSERT INTO project_schedule_targets
        SELECT NEW.id,project_id FROM projects WHERE name=NEW.project AND status='active';
END;
CREATE TRIGGER IF NOT EXISTS forget_project_schedule AFTER DELETE ON scheduled_tasks BEGIN
    DELETE FROM project_schedule_targets WHERE schedule_id=OLD.id;
END;
CREATE TRIGGER IF NOT EXISTS detach_project_schedule AFTER UPDATE OF project ON scheduled_tasks
WHEN NEW.project='' BEGIN
    DELETE FROM project_schedule_targets WHERE schedule_id=OLD.id;
END;
CREATE TRIGGER IF NOT EXISTS verify_project_schedule BEFORE INSERT ON jobs
WHEN NEW.schedule_id!='' AND NOT EXISTS (
    SELECT 1 FROM project_schedule_targets t JOIN projects p USING(project_id)
    WHERE t.schedule_id=NEW.schedule_id AND p.project_id=NEW.project_id AND p.name=NEW.project
    AND p.generation=NEW.generation AND p.status='active'
) BEGIN SELECT RAISE(ABORT,'schedule project changed'); END;
"""


def read_identity(path: Path) -> tuple[str, int]:
    """只读已提交标记，缺失字段返回空串或零，损坏库拒绝使用。"""
    with closing(open_readonly_sqlite(path)) as conn:
        meta = dict(conn.execute("SELECT key,value FROM project_meta WHERE key IN "
                                 "('translation_project_id','workspace_generation')"))
    return meta.get('translation_project_id', ''), int(meta.get('workspace_generation') or 0)


def _changed() -> ApiError:
    return ApiError(409, 'SCOPE_CHANGED', '项目身份或版本已变化，请刷新项目列表')


def _duplicate() -> ApiError:
    return ApiError(409, 'DUPLICATE_PROJECT', '项目标识重复，请重新导入副本')


class ProjectCatalog:
    """持有借用的应用库和项目管理器。只串行化身份登记，不跨库持有应用写事务。"""

    def __init__(self, db: AppDatabase, manager: ProjectManager):
        self.db, self.manager = db, manager
        self._lock = threading.RLock()
        self._conflicts: dict[str, frozenset[str]] = {}
        self._scan_lock = threading.Lock()
        with db._lock:
            db._conn.executescript(_SCHEMA)

    def next_generation(self, name: str) -> int:
        """已删目录保留代次下限，同名重建使用更高代次。"""
        with self.db._lock:
            return self.db._conn.execute(
                "SELECT coalesce(max(generation),0)+1 FROM (SELECT generation FROM projects "
                "WHERE directory=?1 UNION ALL SELECT generation FROM project_previous_names WHERE directory=?1)",
                (os.path.normcase(name),)).fetchone()[0]

    def resolve(self, value: str, expected: str, *, write: bool) -> tuple[str, str]:
        """支持 ID 路径和带显式 ID 的旧名称路径。失效 ID 不得退回同名目录。"""
        with self.db._lock:
            conn = self.db._conn
            row = conn.execute('SELECT name,status FROM projects WHERE project_id=?', (value,)).fetchone()
            if row:
                if (row['status'] != 'active' or (expected and expected != value)
                        or (row['name'] != value and self.manager.project_exists(value))):
                    raise _changed()
                return row['name'], value
            if write and not expected and conn.execute(
                    "SELECT 1 FROM projects WHERE directory=?1 AND status='deleted' "
                    "UNION ALL SELECT 1 FROM project_previous_names WHERE directory=?1",
                    (os.path.normcase(value),)).fetchone():
                raise _changed()
        return value, expected

    def maintenance_target(self, identity: str, generation: int) -> tuple[str, bool]:
        """按稳定 ID 只读核对代次及磁盘标记，返回目录名和后台占用。失效时拒绝名称回退。"""
        with self.db._lock:
            row = self.db._conn.execute(
                'SELECT name,generation,status FROM projects WHERE project_id=?', (identity,)).fetchone()
        if not row or row['generation'] != generation or row['status'] == 'deleted':
            raise _changed()
        name = row['name']
        if row['status'] != 'active':
            return name, True
        if name != identity and self.manager.project_exists(identity):
            raise _changed()
        try:
            if self.check(name) != (identity, generation):
                raise _changed()
        except ApiError as exc:
            if exc.code == 'PROJECT_BUSY':
                return name, True
            if exc.code == 'PROJECT_NOT_FOUND':
                raise _changed() from exc
            raise
        # 与更新接口一样，全局任务也阻止维护。只查询归属，不加载问题、正文或结果。
        with self.db._lock:
            active = self.db._conn.execute(
                """SELECT 1 FROM jobs WHERE status IN ('running','waiting_input')
                   AND (project='' OR project=? OR project_id=?) LIMIT 1""", (name, identity)).fetchone()
        return name, bool(active)

    def retire(self, name: str) -> None:
        """低层管理器清理未完成的创建后将目录退役。正式删除由删除事务负责。"""
        with self.db._lock, self.db._conn as conn:
            conn.execute("UPDATE projects SET status='deleted' WHERE directory=? AND status='active'",
                         (os.path.normcase(name),))

    def _check(self, name: str, identity: str, generation: int) -> bool:
        key = os.path.normcase(name)
        if generation < 0 or generation >= 2 ** 63 - 2:
            raise _changed()
        if identity in self.duplicates:
            raise _duplicate()
        with self.db._lock:
            rows = self.db._conn.execute(
                "SELECT * FROM projects WHERE project_id=? OR (directory=? AND status!='deleted')",
                (identity, key)).fetchall()
        for row in rows:
            if row['project_id'] == identity and row['directory'] != key:
                raise _duplicate()
            if (row['status'] != 'active' or row['generation'] != generation
                    or row['project_id'] != identity or row['name'] != name):
                raise _changed()
        return bool(rows)

    def check(self, name: str) -> tuple[str, int]:
        """打开库前核对身份。禁止为已登记但丢失标记的项目重新签发 ID。"""
        if not self.manager.project_exists(name):
            raise ApiError(404, 'PROJECT_NOT_FOUND', '项目不存在')
        with self._lock:
            with self.db._lock:
                if self.db._conn.execute("SELECT 1 FROM project_additions WHERE name=? "
                                         "AND phase IN ('preparing','publishing')", (name,)).fetchone():
                    raise ApiError(409, 'PROJECT_BUSY', '项目正在发布')
            try:
                pair = read_identity(self.manager.project_dir(name) / 'project.db')
            except (ValueError, sqlite3.Error, OSError) as exc:
                raise _changed() from exc
            self._check(name, *pair)
            return pair

    def register(self, name: str, db: ProjectDatabase) -> tuple[str, int]:
        """首次迁移分两步提交。项目标记先落盘，中断后按同一 ID 继续建索引。"""
        with self._lock:
            identity = db.get_meta('translation_project_id')
            generation = int(db.get_meta('workspace_generation') or 0)
            if self._check(name, identity, generation):
                match_context(self.db, db, name, identity)
                return identity, generation
            if not identity or not generation:
                identity = identity or uuid.uuid4().hex
                generation = generation or self.next_generation(name)
                db.set_meta_many({'translation_project_id': identity, 'workspace_generation': str(generation)})
            with self.db._lock, self.db._conn as conn:
                conn.execute("INSERT INTO projects(project_id,directory,name,generation,status) "
                             "VALUES(?,?,?,?,CASE WHEN EXISTS(SELECT 1 FROM project_additions "
                             "WHERE name=? AND phase IN ('preparing','cancelling')) "
                             "THEN 'creating' ELSE 'active' END)",
                             (identity, os.path.normcase(name), name, generation, name))
            match_context(self.db, db, name, identity)
            return identity, generation

    def begin_layer_change(self, name: str, identity: str, generation: int) -> tuple[str, int, str]:
        """只在短事务内占用指定项目，层整理期间不占用其他项目的目录锁。"""
        if self.check(name) != (identity, generation):
            raise _changed()
        receipt = uuid.uuid4().hex
        with self.db._lock, self.db._conn as conn:
            if not conn.execute("UPDATE projects SET status='layer_change' WHERE project_id=? "
                                "AND generation=? AND name=? AND status='active'",
                                (identity, generation, name)).rowcount:
                raise _changed()
            conn.execute("INSERT INTO project_layer_changes VALUES (?,?,?)",
                         (identity, generation + 1, receipt))
        return identity, generation, receipt

    def finish_layer_change(self, name: str, change: tuple[str, int, str]) -> int:
        """按已提交的项目库回执确认或撤销预留。任何不确定结果都保持隔离。"""
        identity, previous, receipt = change
        if identity in self.duplicates or not self.manager.project_exists(name):
            raise _changed()
        path = self.manager.project_dir(name) / 'project.db'
        with closing(open_readonly_sqlite(path)) as project:
            meta = dict(project.execute("SELECT key,value FROM project_meta WHERE key IN "
                                        "('translation_project_id','workspace_generation','layer_change_receipt')"))
        generation = previous + int(meta.get('layer_change_receipt') == receipt)
        if (meta.get('translation_project_id') != identity
                or meta.get('workspace_generation') != str(generation)):
            raise _changed()
        with self.db._lock, self.db._conn as conn:
            if not conn.execute("DELETE FROM project_layer_changes WHERE project_id=? "
                                "AND next_generation=? AND receipt=?",
                                (identity, previous + 1, receipt)).rowcount:
                raise _changed()
            if not conn.execute("UPDATE projects SET generation=?,status='active' WHERE project_id=? "
                                "AND name=? AND generation=? AND status='layer_change'",
                                (generation, identity, name, previous)).rowcount:
                raise _changed()
        return generation

    @property
    def duplicates(self) -> frozenset[str]:
        """最近一次完整检查隔离的标识。读取不改变目录。"""
        return frozenset(self._conflicts)

    def conflict_names(self) -> list[str]:
        """只展示冲突目录名，不给它们签发可用于写操作的项目摘要。"""
        return sorted(name for group in self._conflicts.values() for name in group)

    def refresh_duplicates(self) -> list[str]:
        """串行检查磁盘标记，原子替换隔离集合，返回成功读取的目录名。"""
        with self._scan_lock:
            return self._scan_identities()

    def _scan_identities(self) -> list[str]:
        groups: dict[str, set[str]] = {}
        unreadable = set()
        names = []
        for item in self.manager.projects_dir.iterdir():
            try:
                if not self.manager.project_exists(item.name):
                    continue
                identity, _ = read_identity(item / 'project.db')
                if identity:
                    groups.setdefault(identity, set()).add(item.name)
                names.append(item.name)
            except (OSError, ValueError, sqlite3.Error):
                unreadable.add(item.name)
                _log.warning('项目标记读取失败，已跳过该目录')
        # 读取失败不能证明冲突已经解除。原目录移走后也不能把副本当作原项目。
        for identity, previous in self._conflicts.items():
            if pending := previous & unreadable:
                groups.setdefault(identity, set()).update(pending)
        with self._lock, self.db._lock:
            registered = dict(self.db._conn.execute(
                "SELECT project_id,name FROM projects WHERE status='active'"))
            self._conflicts = {
                identity: frozenset(group) for identity, group in groups.items()
                if len(group) > 1 or (identity in registered and registered[identity] not in group)
            }
        return names

    def scan(self) -> None:
        """启动时检查重复标记，再逐库补建旧标记。单个损坏库不影响其他项目。"""
        names = self.refresh_duplicates()
        with self.db._lock:
            pending = self.db._conn.execute(
                "SELECT name,project_id,generation,receipt FROM projects JOIN project_layer_changes "
                "USING(project_id) WHERE status='layer_change'").fetchall()
        for name, identity, previous, receipt in pending:
            try:
                self.finish_layer_change(name, (identity, previous, receipt))
            except (ApiError, ValueError, OSError, sqlite3.Error):
                _log.error('翻译层变更回执不一致，项目已隔离')
        for name in names:
            try:
                identity, generation = self.check(name)
                if identity and generation and self._check(name, identity, generation):
                    continue
                with closing(self.manager.open_project(name)):
                    pass
            except (ApiError, ValueError, OSError, sqlite3.Error):
                _log.warning('项目身份校验失败，已隔离该目录')

    def rename(self, name: str, destination: str, *, pause: bool) -> None:
        """预先登记两端目录，改名后复核身份再同时更新目录与原计划。"""
        identity, generation = self.check(name)
        with self.db._lock, self.db._conn as conn:
            if conn.execute("SELECT 1 FROM projects WHERE directory=? AND status!='deleted'",
                            (os.path.normcase(destination),)).fetchone():
                raise _changed()
            if not conn.execute("UPDATE projects SET status='renaming' WHERE project_id=? "
                                "AND generation=? AND status='active'", (identity, generation)).rowcount:
                raise _changed()
            conn.execute('INSERT INTO project_renames VALUES(?,?,?)', (identity, destination, pause))
        try:
            self.manager.project_dir(name).rename(self.manager.project_dir(destination))
        finally:
            self._finish_rename(identity)

    def recover_renames(self) -> None:
        """启动时按磁盘位置完成中断的改名，两个目录都在时保持隔离。"""
        with self.db._lock:
            rows = self.db._conn.execute('SELECT project_id FROM project_renames').fetchall()
        for row in rows:
            try:
                self._finish_rename(row[0])
            except (ApiError, OSError, sqlite3.Error, ValueError):
                _log.error('项目改名结果待核对，已隔离该项目')

    def _finish_rename(self, identity: str) -> None:
        with self.db._lock:
            row = self.db._conn.execute("SELECT * FROM projects JOIN project_renames USING(project_id) "
                                        "WHERE project_id=? AND status='renaming'", (identity,)).fetchone()
        old, dest = row['name'], row['destination']
        pm = self.manager
        if not pm.valid_directory(old) or not pm.valid_directory(dest):
            raise _changed()
        moved = pm.project_dir(dest).exists()
        name = dest if moved else old
        path = pm.project_dir(name) / 'project.db'
        if moved == pm.project_dir(old).exists() or read_identity(path) != (identity, row['generation']):
            raise _changed()
        if moved:
            with closing(ProjectDatabase(str(path))) as db:
                db.connect()
                db.set_meta_many({'name': name, 'updated_at': datetime.now().isoformat()})
            self.db.rename_usage_project(identity, name)
        with self.db._lock, self.db._conn as conn:
            if moved:
                conn.execute("INSERT INTO project_previous_names VALUES(?,?) ON CONFLICT(directory) "
                             "DO UPDATE SET generation=max(generation,excluded.generation)",
                             (row['directory'], row['generation']))
            conn.execute("UPDATE projects SET name=?,directory=?,status='active' WHERE project_id=?",
                         (name, os.path.normcase(name), identity))
            conn.execute("UPDATE scheduled_tasks SET project=?,enabled=CASE WHEN ? THEN 0 ELSE enabled END "
                         "WHERE project=? AND id IN (SELECT schedule_id FROM project_schedule_targets "
                         "WHERE project_id=?)", (name, row['pause'] or not moved, old, identity))
            conn.execute("UPDATE jobs SET project=? WHERE project_id=?", (name, identity))
            conn.execute('DELETE FROM project_renames WHERE project_id=?', (identity,))

    def schedule_matches(self, task: dict) -> bool:
        """手动执行和自动触发都要复查原计划身份及当前项目代次。"""
        try:
            identity, generation = self.check(task['project'])
        except ApiError:
            return False
        with self.db._lock:
            return bool(self.db._conn.execute(
                "SELECT 1 FROM project_schedule_targets t JOIN projects p USING(project_id) "
                "WHERE t.schedule_id=? AND p.project_id=? AND p.generation=? AND p.status='active'",
                (task['id'], identity, generation)).fetchone())

    def pause_unbound(self) -> None:
        """未知来源的旧计划不允许按名称自动认领。"""
        with self.db._lock, self.db._conn as conn:
            conn.execute("UPDATE scheduled_tasks SET enabled=0,last_status=? WHERE enabled=1 "
                         "AND NOT EXISTS (SELECT 1 FROM project_schedule_targets t "
                         "WHERE t.schedule_id=scheduled_tasks.id)",
                         ('无法确认定时计划的项目身份，请重新创建计划',))
