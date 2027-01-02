"""Transaction-local proof of a manual edit. Never copy the edit or its HTTP credentials."""
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import sqlite3

from .snapshot import open_readonly_sqlite
from .text_revisions import TextConflict


@dataclass(frozen=True)
class ManualReceipt:
    """Immutable callback captured before dispatch to the database worker."""

    project_id: str
    generation: int
    stamp: str

    def __call__(self, conn: sqlite3.Connection) -> None:
        """Call after the guarded update and before commit. Failures roll back both writes."""
        if not conn.in_transaction or not self._matches(conn):
            raise TextConflict()
        conn.execute('CREATE TABLE IF NOT EXISTS manual_receipts(stamp TEXT PRIMARY KEY) WITHOUT ROWID')
        conn.execute('INSERT INTO manual_receipts VALUES(?)', (self.stamp,))

    def _matches(self, conn: sqlite3.Connection) -> bool:
        meta = dict(conn.execute("""SELECT key,value FROM project_meta
            WHERE key IN ('translation_project_id','workspace_generation')"""))
        return (meta.get('translation_project_id') == self.project_id
                and meta.get('workspace_generation') == str(self.generation))

    def committed(self, path: Path) -> bool:
        """Read committed WAL state without migrating or writing to the project."""
        with closing(open_readonly_sqlite(path)) as conn:
            return bool(self._matches(conn) and conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='manual_receipts'").fetchone()
                and conn.execute('SELECT 1 FROM manual_receipts WHERE stamp=?', (self.stamp,)).fetchone())


def discard_receipts(path: Path, project_id: str, generation: int, stamps: list[str]) -> bool:
    """按当前项目身份批量回收已对账的指定凭据。不建库，不碰正文，身份不符返回 False。"""
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=rw', uri=True, timeout=0)) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        if not ManualReceipt(project_id, generation, '')._matches(conn):
            return False
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' "
                        "AND tbl_name='manual_receipts' COLLATE NOCASE").fetchone():
            return False
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='manual_receipts'").fetchone():
            conn.executemany('DELETE FROM manual_receipts WHERE stamp=?', ((stamp,) for stamp in stamps))
        return True
