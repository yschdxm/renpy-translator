import sqlite3
from contextlib import closing

import pytest

from db import ProjectDatabase


LEGACY_COLUMNS = """
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    variable TEXT DEFAULT '',
    display_name TEXT NOT NULL {unique},
    cn_name TEXT DEFAULT '',
    lines_count INTEGER DEFAULT 0,
    profile_json TEXT DEFAULT '',
    is_placeholder INTEGER DEFAULT 0,
    created_at TEXT DEFAULT ''
"""
MANUAL = (45, 'a', 'Synthetic name', '人工译名', 3, '{"manual":true}', 0, '2025-01-01')


def create_table(conn, table, *, unique=False, insert=True, extra=False):
    columns = LEGACY_COLUMNS.format(unique='UNIQUE' if unique else '')
    if extra:
        columns += ", keep_original INTEGER NOT NULL DEFAULT 0, aliases TEXT DEFAULT '[]'"
    conn.execute(f'CREATE TABLE {table} ({columns})')
    if insert:
        row = MANUAL + (1, '["Manual alias"]') if extra else MANUAL
        values = ', '.join('?' for _ in row)
        conn.execute(f'INSERT INTO {table} VALUES ({values})', row)


def assert_reopens(db, *, extra=False):
    for _ in range(2):
        db.connect()
        try:
            conn = db._conn
            row = conn.execute('SELECT * FROM characters WHERE id=45').fetchone()
            assert tuple(row)[:8] == MANUAL
            if extra:
                assert (row['keep_original'], row['aliases']) == (1, '["Manual alias"]')
            assert conn.execute('SELECT count(*) FROM characters').fetchone()[0] == 1
            assert not conn.execute('PRAGMA table_info(characters_mig)').fetchall()
            assert conn.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        finally:
            db.close()


def test_rename_failure_rolls_back_and_closes_connection(tmp_path, monkeypatch):
    path = tmp_path / 'upgrade.db'
    connect = sqlite3.connect
    with closing(connect(path)) as conn, conn:
        create_table(conn, 'characters', unique=True, extra=True)
        conn.execute("INSERT INTO characters(id, display_name) VALUES (60, 'Deleted')")
        conn.execute("DELETE FROM characters WHERE id=60")

    opened = []

    def connect_with_fault(*args, **kwargs):
        conn = connect(*args, **kwargs)
        opened.append(conn)

        def deny_rename(action, database, table, *_):
            if action == sqlite3.SQLITE_ALTER_TABLE and table == 'characters_mig':
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        conn.set_authorizer(deny_rename)
        return conn

    db = ProjectDatabase(path)
    try:
        with monkeypatch.context() as patch:
            patch.setattr(sqlite3, 'connect', connect_with_fault)
            with pytest.raises(sqlite3.DatabaseError, match='not authorized'):
                db.connect()
        with closing(connect(path)) as conn:
            assert conn.execute('SELECT * FROM characters').fetchone() == (
                *MANUAL, 1, '["Manual alias"]'
            )
            assert not conn.execute('PRAGMA table_info(characters_mig)').fetchall()
        assert not db.connected
        with pytest.raises(sqlite3.ProgrammingError, match='closed database'):
            opened[0].execute('SELECT 1')
    finally:
        db.close()
    assert_reopens(db, extra=True)
    db.connect()
    try:
        with db._conn:
            new = db._conn.execute(
                'INSERT INTO characters(variable, display_name) VALUES (?, ?)',
                ('b', MANUAL[2]),
            )
            assert new.lastrowid == 61
    finally:
        db.close()


@pytest.mark.parametrize(('main', 'staging_has_data'), [
    ('missing', True), ('empty', True), ('legacy', True), ('legacy', False),
])
def test_recovers_staging_table_without_losing_manual_data(tmp_path, main, staging_has_data):
    path = tmp_path / 'interrupted.db'
    with closing(sqlite3.connect(path)) as conn, conn:
        if main != 'missing':
            create_table(conn, 'characters', unique=main == 'legacy',
                         insert=main == 'legacy', extra=main == 'legacy')
        create_table(conn, 'characters_mig', insert=staging_has_data)
    assert_reopens(ProjectDatabase(path), extra=main == 'legacy')


def test_conflicting_tables_are_preserved_and_open_fails(tmp_path):
    path = tmp_path / 'conflict.db'
    with closing(sqlite3.connect(path)) as conn, conn:
        create_table(conn, 'characters')
        create_table(conn, 'characters_mig')
        conn.execute("UPDATE characters SET cn_name='New manual name'")

    db = ProjectDatabase(path)
    for _ in range(2):
        try:
            with pytest.raises(sqlite3.DatabaseError, match='characters_mig'):
                db.connect()
            assert not db.connected
        finally:
            db.close()
        with closing(sqlite3.connect(path)) as conn:
            assert conn.execute('SELECT cn_name FROM characters').fetchone() == ('New manual name',)
            assert conn.execute('SELECT * FROM characters_mig').fetchone() == MANUAL
