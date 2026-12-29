"""从活动项目库读取已提交快照，包括尚未合并到主文件的 WAL。"""
from contextlib import closing
from pathlib import Path
import sqlite3
from urllib.parse import quote


def open_readonly_sqlite(db_path: str | Path) -> sqlite3.Connection:
    """以严格只读 URI 打开 SQLite，避免触发 WAL 写入或 schema 迁移。"""
    p = Path(db_path).resolve()
    uri = f"file:{quote(p.as_posix(), safe='/:')}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def clone_sqlite_readonly(src_db: str | Path, dst_db: str | Path, progress=None) -> Path:
    dst_path = Path(dst_db)
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(open_readonly_sqlite(src_db)) as source:
        with closing(sqlite3.connect(dst_path)) as dest:
            if progress is None:
                source.backup(dest)
            else:
                source.backup(dest, pages=256, progress=lambda _, left, total: progress(total - left, total))
    return dst_path
