"""Durable intent receipts in the application database. Never store bodies, filenames or permits."""
from contextvars import ContextVar
import hashlib
import json
import sqlite3
import time

from db.operation_receipts import ManualReceipt, discard_receipts
from project_manager import ProjectManager
from .appdb import AppDatabase
from .errors import ApiError

current_operation: ContextVar[str] = ContextVar('http_operation', default='')
manual_receipt: ContextVar[ManualReceipt | None] = ContextVar('manual_receipt', default=None)

# Upload permits expire independently. Keep completed results for 30 days and
# reject ID reuse for 90 days, measured from completion, never from admission.
_KEEP = 30 * 86400
_DEDUP = 90 * 86400

_SCHEMA = """
CREATE TABLE IF NOT EXISTS operations (
    id TEXT PRIMARY KEY, owner TEXT NOT NULL, digest TEXT NOT NULL,
    status TEXT NOT NULL, expires INTEGER NOT NULL, resource TEXT NOT NULL DEFAULT '',
    job_id TEXT, result TEXT, finished_at INTEGER
);
CREATE TABLE IF NOT EXISTS retired_operations (
    id TEXT PRIMARY KEY, until INTEGER NOT NULL
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS operations_by_owner ON operations(owner);
CREATE TABLE IF NOT EXISTS operation_uploads (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS operation_edits (
    id TEXT PRIMARY KEY, project_id TEXT NOT NULL, generation INTEGER NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS active_upload ON operations(resource)
    WHERE resource!='' AND status IN ('ready','receiving','committing');
-- Only the application connection has the request context. External readers and
-- standalone AppDatabase instances must not depend on a persistent Python UDF.
CREATE TEMP TRIGGER IF NOT EXISTS operation_job AFTER INSERT ON main.jobs
WHEN request_operation()!='' AND NEW.operation_id IN ('', request_operation())
     AND NEW.kind!='names.prepare'
     AND EXISTS(SELECT 1 FROM operations WHERE id=request_operation() AND status='committing')
BEGIN
    UPDATE jobs SET operation_id=request_operation() WHERE id=NEW.id;
    UPDATE operations SET job_id=NEW.id,status='succeeded' WHERE id=request_operation();
END;
"""


def digest(*parts: object) -> str:
    """Return a stable digest without retaining the JSON input."""
    return hashlib.sha256(json.dumps(parts, separators=(',', ':'), sort_keys=True).encode()).hexdigest()


def conflict() -> ApiError:
    return ApiError(409, 'OPERATION_CONFLICT', '操作编号已用于其他请求')


def forbidden() -> ApiError:
    return ApiError(403, 'OPERATION_FORBIDDEN', '无权访问此操作')


def busy() -> ApiError:
    return ApiError(409, 'OPERATION_PENDING', '请在任务中心核对操作结果，请勿重复提交')


def _init(db: AppDatabase, startup: bool = False) -> None:
    # Relocation replaces the app connection. Reinstall the temporary trigger there.
    if getattr(db, '_operation_ready', False):
        return
    db._conn.create_function('request_operation', 0, current_operation.get)
    db._conn.executescript(_SCHEMA)
    if 'finished_at' not in {row[1] for row in db._conn.execute('PRAGMA table_info(operations)')}:
        db._conn.execute('ALTER TABLE operations ADD COLUMN finished_at INTEGER')
    db._conn.executescript("""
        CREATE INDEX IF NOT EXISTS operations_finished ON operations(finished_at);
        CREATE TEMP TRIGGER IF NOT EXISTS operation_finished AFTER UPDATE OF status ON main.operations
        WHEN NEW.status IN ('succeeded','cancelled','rejected','interrupted','expired')
        BEGIN
            UPDATE operations SET finished_at=CAST(strftime('%s','now') AS INTEGER) WHERE id=NEW.id;
        END;
        -- Legacy receipts have no trustworthy age. Give them a full retention period.
        UPDATE operations SET finished_at=CAST(strftime('%s','now') AS INTEGER) WHERE finished_at IS NULL
            AND status IN ('succeeded','cancelled','rejected','interrupted','expired');
    """)
    if startup:
        db._conn.execute("""UPDATE operations SET status=CASE status
            WHEN 'committing' THEN 'unknown' ELSE 'interrupted' END
            WHERE status IN ('ready','receiving','cancelling','committing')""")
    db._operation_ready = True


def recover(db: AppDatabase, manager: ProjectManager | None = None) -> None:
    """At service startup invalidate permits and leave uncertain commits blocked."""
    with db._lock, db._conn:
        _init(db, True)
        if not manager or not manager.catalog:
            return
        edits = db._conn.execute("""SELECT o.id,o.owner,o.digest,e.project_id,e.generation,p.name
            FROM operations o JOIN operation_edits e ON o.id=e.id
            JOIN projects p ON p.project_id=e.project_id AND p.generation=e.generation
            WHERE o.status='unknown' AND p.status='active'""").fetchall()
    for row in edits:
        receipt = ManualReceipt(row['project_id'], row['generation'],
                                digest(row['id'], row['owner'], row['digest']))
        name = row['name']
        if not manager.valid_directory(name) or receipt.project_id in manager.catalog.duplicates:
            continue
        try:
            confirmed = receipt.committed(manager.project_dir(name) / 'project.db')
        except (sqlite3.Error, OSError):
            continue  # Missing or unreadable evidence remains unknown. Never replay.
        if confirmed:
            transition(db, row['id'], 'unknown', 'succeeded', {'ok': True})
    prune(db, manager)


def prune(db: AppDatabase, manager: ProjectManager, *, now: int | None = None) -> None:
    """启动对账后清理已结束回执。now 为 Unix 秒。保留未决操作、可恢复任务及待核费记录。"""
    now = int(time.time()) if now is None else now
    with db._lock, db._conn as conn:
        conn.execute('DELETE FROM retired_operations WHERE until<=?', (now,))
        conn.execute("UPDATE operations SET status='expired' WHERE status='ready' AND expires<=?", (now,))
        if not conn.execute('SELECT 1 FROM operations WHERE finished_at<=?', (now - _KEEP,)).fetchone():
            return
        # An unbound pending charge cannot safely be attributed to a particular
        # synchronous request. Manual edits never send model requests.
        charges = {row[0] for row in conn.execute("""
            SELECT DISTINCT job_id FROM quota_ledger
            WHERE status NOT IN ('released','settled') OR overrun=1""")} if conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='quota_ledger'").fetchone() else {''}
        rows = conn.execute("""
            SELECT o.id,o.owner,o.digest,o.job_id,e.project_id,p.name,p.generation,p.status AS project_status,
                   max(o.finished_at,coalesce(CAST(strftime('%s',j.updated_at,'utc') AS INTEGER),0)) AS ended
            FROM operations o LEFT JOIN operation_edits e ON e.id=o.id
            LEFT JOIN projects p ON p.project_id=e.project_id LEFT JOIN jobs j ON j.id=o.job_id
            WHERE o.finished_at<=? AND o.status IN ('succeeded','cancelled','rejected','interrupted','expired')
              AND (o.job_id IS NULL OR (j.status IN ('succeeded','cancelled')
                   AND CAST(strftime('%s',j.updated_at,'utc') AS INTEGER)<=?
                   AND NOT EXISTS (SELECT 1 FROM job_scopes WHERE job_id=j.id)))""",
            (now - _KEEP, now - _KEEP)).fetchall()
    eligible = []
    groups = {}
    for row in rows:
        identity = row['project_id']
        if not identity and (row['job_id'] or '') in charges:
            continue
        if not identity or row['project_status'] == 'deleted':
            eligible.append(row)
        elif row['project_status'] == 'active':
            groups.setdefault((identity, row['name'], row['generation']), []).append(row)
    # No application lock while touching a project. If interrupted here the
    # application still has the result; deleting the same proof again is safe.
    for (identity, name, generation), group in groups.items():
        if identity in manager.catalog.duplicates or not manager.valid_directory(name):
            continue
        stamps = [digest(r['id'], r['owner'], r['digest']) for r in group]
        try:
            if discard_receipts(manager.project_dir(name) / 'project.db', identity, generation, stamps):
                eligible.extend(group)
        except (sqlite3.Error, OSError):
            continue  # Retry at next startup without dropping the application proof.
    with db._lock, db._conn as conn:
        conn.executemany('INSERT INTO retired_operations VALUES(?,?)',
                         ((r['id'], r['ended'] + _DEDUP) for r in eligible if r['ended'] + _DEDUP > now))
        for table in ('operation_uploads', 'operation_edits', 'operations'):
            conn.executemany(f'DELETE FROM {table} WHERE id=?', ((r['id'],) for r in eligible))


def _lookup(db, ident, owner):
    row = db._conn.execute('SELECT * FROM operations LEFT JOIN operation_uploads USING(id) '
                           'WHERE id=?', (ident,)).fetchone()
    if not row or row['owner'] != owner:
        raise forbidden()
    return row


def _public(row):
    info = dict(operation_id=row['id'], status=row['status'], expires_at=row['expires'])
    if row['kind']:
        info.update(kind=row['kind'], created_at=row['created_at'])
    if row['job_id']:
        info.update(job_id=row['job_id'], result={'job_id': row['job_id']})
    elif row['result']:
        info['result'] = json.loads(row['result'])
    if row['status'] == 'ready' and row['expires'] <= time.time():
        info['status'] = 'expired'
    return info


def read(db: AppDatabase, ident: str, owner: str) -> dict:
    """Read a safe receipt for this browser only."""
    with db._lock:
        return _public(_lookup(db, ident, owner))


def upload_reserved(db: AppDatabase, resource: str) -> bool:
    """按目录摘要只读查询未到期许可及在途上传，不核销许可、不披露持有者。"""
    with db._lock:
        return bool(db._conn.execute(
            """SELECT 1 FROM operations WHERE resource=? AND resource!=''
               AND status IN ('ready','receiving','committing')
               AND (status!='ready' OR expires>?) LIMIT 1""", (resource, int(time.time()))).fetchone())


def recent(db: AppDatabase, owner: str, uploads: bool = False) -> list[dict]:
    """Only this browser's receipts. Keep active transfers ahead of completed operations."""
    with db._lock:
        return [_public(row) for row in db._conn.execute(
            """SELECT * FROM operations o LEFT JOIN operation_uploads u USING(id)
               WHERE owner=? AND (?=0 OR u.kind IS NOT NULL)
               ORDER BY (status IN ('receiving','committing','cancelling')
                         OR (status='ready' AND expires>?)) DESC, o.rowid DESC LIMIT 50""",
            (owner, uploads, int(time.time())))]


def begin(db: AppDatabase, ident: str, owner: str, fingerprint: str,
          expires: int = 0, resource: str = '', edit: ManualReceipt | None = None,
          kind: str = '') -> dict | None:
    """Claim a new request atomically. Existing IDs return only safe receipt data."""
    with db._lock, db._conn:
        _init(db)
        db._conn.execute('BEGIN IMMEDIATE')
        if db._conn.execute('SELECT 1 FROM retired_operations WHERE id=?', (ident,)).fetchone():
            raise conflict()
        if expires:
            db._conn.execute("UPDATE operations SET status='expired' WHERE status='ready' AND expires<=?",
                             (int(time.time()),))
        cur = db._conn.execute("""INSERT OR IGNORE INTO operations
            (id,owner,digest,status,expires,resource) VALUES(?,?,?,?,?,?)""",
            (ident, owner, fingerprint, 'ready' if expires else 'committing', expires, resource))
        if cur.rowcount:
            if kind:
                db._conn.execute('INSERT INTO operation_uploads VALUES(?,?,?)',
                                 (ident, kind, int(time.time())))
            if edit:
                db._conn.execute('INSERT INTO operation_edits VALUES(?,?,?)',
                                 (ident, edit.project_id, edit.generation))
            return None
        if resource and not db._conn.execute('SELECT 1 FROM operations WHERE id=?', (ident,)).fetchone():
            raise ApiError(409, 'PROJECT_BUSY', '请等待操作完成')
        old = _lookup(db, ident, owner)
        if old['digest'] != fingerprint:
            raise conflict()
        return _public(old)


def transition(db: AppDatabase, ident: str, expected: str, status: str,
               result: dict | None = None) -> bool:
    """Cancellation and commit compete for the same state in one conditional write."""
    with db._lock, db._conn:
        return bool(db._conn.execute("""UPDATE operations SET status=?,result=?
            WHERE id=? AND status=? AND (status!='ready' OR expires>?)""",
            (status, json.dumps(result) if result else None, ident, expected, int(time.time()))).rowcount)
