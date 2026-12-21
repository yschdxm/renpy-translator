import sqlite3
from contextlib import closing

from db.snapshot import clone_sqlite_readonly


def test_snapshot_preserves_recent_commit_without_inflight_changes(tmp_path):
    live = tmp_path / 'sample #百分号%.db'
    with closing(sqlite3.connect(live)) as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('PRAGMA wal_autocheckpoint=0')
        db.execute('CREATE TABLE ui (text TEXT)')
        db.execute('INSERT INTO ui VALUES ("saved")')
        db.commit()
        db.execute('INSERT INTO ui VALUES ("pending")')
        restored = clone_sqlite_readonly(live, tmp_path / 'restored.db')
        with closing(sqlite3.connect(restored)) as snapshot:
            assert snapshot.execute('SELECT * FROM ui').fetchall() == [('saved',)]
            assert snapshot.execute('PRAGMA integrity_check').fetchone() == ('ok',)
