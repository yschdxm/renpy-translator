"""Durable editor handoffs. Only the in-memory source holds the private view.

The application DB records ownership, not a copy of the draft or a session cookie.
A lost commit response can be recovered with the destination's private proof.
"""
import asyncio
from contextlib import contextmanager
from hashlib import sha256
import secrets
import sqlite3
import time
import uuid
import re

from pydantic import BaseModel, Field, model_validator

from .errors import ApiError


class Destination(BaseModel):
    target: str = Field(pattern=r'^[a-f0-9]{32}$')
    view: str = Field(default='', max_length=2_000_000)

    @model_validator(mode='before')
    @classmethod
    def _require_valid_target(cls, data):
        # Malformed targeted offers must not match the legacy view-only union arm.
        if isinstance(data, dict) and 'target' in data:
            value = data['target']
            if not isinstance(value, str) or not re.fullmatch('[a-f0-9]{32}', value):
                raise ApiError(400, 'BAD_TRANSFER', '移交已失效')
        return data


class Abort(BaseModel):
    transfer_id: str = Field(pattern=r'^[a-f0-9]{32}$')


class Proof(BaseModel):
    proof: str = Field(pattern=r'^[a-f0-9]{64}$')


class Ticket(Proof):
    target: str = Field(pattern=r'^[a-f0-9]{32}$')
    token: str = Field(min_length=32, max_length=100)


def _stale():
    return ApiError(409, 'STALE_TRANSFER', '移交已失效')


def _digest(value):
    return sha256(value.encode()).hexdigest()


class _Journal:
    """Use AppDatabase's lock and one transaction for both ownership records."""

    def __init__(self, db):
        self.db = db

    @contextmanager
    def _transaction(self):
        conn = self.db._conn
        try:
            with self.db._lock, conn:
                conn.execute('BEGIN IMMEDIATE')
                conn.execute("""CREATE TABLE IF NOT EXISTS workspace_tabs (
                    tab_id TEXT PRIMARY KEY, name TEXT NOT NULL, project_id TEXT NOT NULL,
                    generation INTEGER NOT NULL, owner_sid TEXT UNIQUE NOT NULL,
                    owner_epoch INTEGER NOT NULL, instance TEXT NOT NULL)""")
                conn.execute("""CREATE TABLE IF NOT EXISTS transfers (
                    id TEXT PRIMARY KEY, tab_id TEXT NOT NULL, source_sid TEXT NOT NULL,
                    source_epoch INTEGER NOT NULL, target TEXT NOT NULL, remote INTEGER NOT NULL,
                    expires REAL NOT NULL, status TEXT NOT NULL, proof_hash TEXT NOT NULL DEFAULT '',
                    result_epoch INTEGER, FOREIGN KEY(tab_id) REFERENCES workspace_tabs(tab_id))""")
                yield conn
        except sqlite3.Error as exc:
            raise ApiError(503, 'TRANSFER_STORAGE', '移交记录保存失败，请重试') from exc

    def prepare(self, key, source, info, target, remote, expires, instance):
        with self._transaction() as conn:
            conn.execute("""INSERT INTO workspace_tabs VALUES(?,?,?,?,?,1,?)
                            ON CONFLICT(owner_sid) DO NOTHING""",
                         (uuid.uuid4().hex, info['name'], info['project_id'], info['generation'],
                          source, instance))
            conn.execute("""UPDATE transfers SET status='aborted'
                            WHERE source_sid=? AND status IN ('prepared','claimed')""", (source,))
            conn.execute("""INSERT INTO transfers
                (id,tab_id,source_sid,source_epoch,target,remote,expires,status)
                SELECT ?,tab_id,owner_sid,owner_epoch,?,?,?,'prepared'
                FROM workspace_tabs WHERE owner_sid=?""", (key, target, remote, expires, source))

    def get(self, key, remote):
        with self._transaction() as conn:
            row = conn.execute("""SELECT t.*, w.name, w.project_id, w.generation,
                       w.owner_sid, w.owner_epoch, w.instance FROM transfers t
                       JOIN workspace_tabs w USING(tab_id) WHERE t.id=? AND t.remote=?""",
                               (key, remote)).fetchone()
            if not row:
                raise _stale()
            return dict(row)

    def abort(self, key):
        with self._transaction() as conn:
            if not conn.execute("""UPDATE transfers SET status='aborted'
                    WHERE id=? AND status IN ('prepared','claimed')""", (key,)).rowcount:
                raise _stale()

    def claim(self, key, proof):
        with self._transaction() as conn:
            if not conn.execute("""UPDATE transfers SET status='claimed', proof_hash=?
                    WHERE id=? AND status='prepared' AND expires>?""",
                                (_digest(proof), key, time.time())).rowcount:
                raise _stale()

    def publish(self, row, sid, instance, recover=False):
        with self._transaction() as conn:
            epoch = row['owner_epoch'] + 1
            if not conn.execute("""UPDATE workspace_tabs SET owner_sid=?, owner_epoch=?, instance=?
                    WHERE tab_id=? AND owner_sid=? AND owner_epoch=?""",
                                (sid, epoch, instance, row['tab_id'], row['owner_sid'],
                                 row['owner_epoch'])).rowcount:
                raise _stale()
            if not conn.execute("""UPDATE transfers SET status='committed', result_epoch=?
                    WHERE id=? AND status=? AND (? OR expires>?)""",
                                (epoch, row['id'], row['status'], recover, time.time())).rowcount:
                raise _stale()
            return epoch


def _coordinator(ws):
    if not hasattr(ws, '_handoff_lock'):
        ws._handoff_lock = asyncio.Lock()
    return ws._handoff_lock


def _clear(tab):
    tab.ticket = tab.view = ''
    tab.pending_until = 0
    tab.handoff_scope = None


def _scope(db):
    return (db.get_meta('translation_project_id'), db.get_meta('workspace_generation'),
            db.get_meta('tl_target_language') or 'chinese', db.get_meta('translation_target_locale'),
            db.get_meta('tl_target_dir'))


async def _record(ws, key, remote):
    journal = _Journal(ws.root.app_db)
    row = await ws.root.run_sync(journal.get, key, remote)
    if row['status'] in ('prepared', 'claimed'):
        tab = ws.sessions.get(row['source_sid'])
        matching = tab and getattr(tab, 'handoff_id', None) == key
        if (not matching or not tab.ticket or row['expires'] <= time.time()
                or tab.pending_until <= time.monotonic() or tab.expires <= time.monotonic()
                or row['instance'] != ws.service_id):
            await ws.root.run_sync(journal.abort, key)
            row['status'] = 'aborted'
            if matching:
                _clear(tab)
    return row


async def prepare(ws, sid: str, remote: bool, view: str, target: str, ttl: int, *, permits) -> dict:
    """Freeze new admissions and pin the view for at most ttl seconds."""
    def uploading():
        # A ready permit bridges registration and multipart admission. Freezing
        # its session would prevent the upload from ever starting.
        return any(permit.sid == sid for permit in permits.values())

    async with _coordinator(ws):
        tab = ws.lookup(sid, remote)
        if tab.ticket or uploading() or (not target and tab.writes):
            raise ApiError(409, 'PROJECT_BUSY', '请等待操作完成')
        key = uuid.uuid4().hex
        tab.handoff_id = key
        tab.ticket = secrets.token_urlsafe(32)
        tab.pending_until = time.monotonic() + ttl
        tab.view = view
    try:
        # Freeze this tab before draining admitted writes. Waiting must not block
        # unrelated tabs from committing or aborting their own handoffs.
        until = time.monotonic() + min(5, ttl)
        while tab.writes:
            if time.monotonic() >= until:
                raise ApiError(409, 'PROJECT_BUSY', '请等待操作完成')
            await asyncio.sleep(.025)
        # A registration admitted before the freeze can finish during the drain.
        if uploading():
            raise ApiError(409, 'PROJECT_BUSY', '请等待操作完成')
        scope = await tab.runtime.db_call(_scope, tab.runtime.db)
        async with _coordinator(ws):
            if ws.lookup(sid, remote) is not tab or tab.handoff_id != key or not tab.ticket:
                raise _stale()
            tab.handoff_scope = scope
            await ws.root.run_sync(_Journal(ws.root.app_db).prepare, key, sid, tab.describe(sid),
                                   target, remote, time.time() + ttl, ws.service_id)
            if not ws.lookup(sid, remote).ticket:
                raise _stale()
            return {'token': tab.ticket, 'transfer_id': key}
    except BaseException:
        if tab.handoff_id == key:
            _clear(tab)
        raise


async def abort(ws, sid: str, remote: bool, body: Abort | None) -> dict:
    """Only the original session may cancel its current transfer."""
    async with _coordinator(ws):
        tab = ws.lookup(sid, remote)
        key = getattr(tab, 'handoff_id', '')
        if body and body.transfer_id != key:
            raise _stale()
        if tab.ticket:
            row = await _record(ws, key, remote)
            if row['target'] and not body:
                raise _stale()
            if row['status'] != 'aborted':
                await ws.root.run_sync(_Journal(ws.root.app_db).abort, key)
            _clear(tab)
        return tab.describe(sid)


async def status(ws, key: str, remote: bool) -> dict:
    """A receipt contains no window identifiers, draft, session or credential."""
    async with _coordinator(ws):
        row = await _record(ws, key, remote)
        return dict(status=row['status'], owner_epoch=row['result_epoch'] or row['source_epoch'])


def _source(ws, row):
    sid = row['source_sid']
    tab = ws.lookup(sid, row['remote'])
    if (not tab.ticket or getattr(tab, 'handoff_id', '') != row['id']
            or row['owner_sid'] != sid or row['owner_epoch'] != row['source_epoch']
            or tab.runtime.workspace_id != row['project_id']
            or tab.runtime.generation != row['generation'] or tab.writes):
        raise _stale()
    return tab


async def preview(ws, remote: bool, token: str, key: str = '', target: str = '', proof: str = '') -> dict:
    """Claim once for a specific destination. Legacy preview never grants write access."""
    async with _coordinator(ws):
        if not key:
            key = _legacy_key(ws, token)
        row = await _record(ws, key, remote)
        if row['status'] != 'prepared' or row['target'] != target:
            raise _stale()
        tab = _source(ws, row)
        if not secrets.compare_digest(tab.ticket.encode(), token.encode()):
            raise _stale()
        if target:
            await ws.root.run_sync(_Journal(ws.root.app_db).claim, key, proof)
        return dict(project_id=row['project_id'], generation=row['generation'], view=tab.view)


def _legacy_key(ws, token):
    for tab in ws.sessions.values():
        if tab.ticket == token:
            return tab.handoff_id
    raise _stale()


async def _commit(ws, remote, key, proof, token, recover):
    async with _coordinator(ws):
        if token:
            key = _legacy_key(ws, token)
        row = await _record(ws, key, remote)
        if token:
            if row['target'] or row['status'] != 'prepared':
                raise _stale()
        elif not row['target'] or not secrets.compare_digest(row['proof_hash'], _digest(proof)):
            raise _stale()
        if recover:
            return await _recover(ws, row)
        if not token and row['status'] != 'claimed':
            raise _stale()
        tab = _source(ws, row)
        rt = tab.runtime
        async with rt.db_lock:
            scope = await rt.run_sync(_scope, rt.db)
            if scope[:2] != (row['project_id'], str(row['generation'])) or scope != tab.handoff_scope:
                raise ApiError(409, 'SCOPE_CHANGED', '项目已变化，请打开原项目并核对范围')
            _source(ws, row)
            old = row['source_sid']
            sid = uuid.uuid4().hex
            # lookup() normally unfreezes expired tickets. Do not allow it to admit
            # a write while the worker is committing a still-valid ticket.
            deadline = tab.pending_until
            tab.pending_until = float('inf')
            tab.writes += 1
            try:
                epoch = await ws.root.run_sync(_Journal(ws.root.app_db).publish,
                                               row, sid, ws.service_id)
            finally:
                tab.writes -= 1
                tab.pending_until = deadline
            del ws.sessions[old]
            rt._prompt_tickets.pop(old, None)
            ws.sessions[sid] = tab
            view = tab.view
            _clear(tab)
            tab.secret = secrets.token_hex(24)
            result = dict(tab.describe(sid), owner_epoch=epoch)
            if token:
                result['view'] = view
            return old, tab, result


async def _recover(ws, row):
    if row['status'] != 'committed' or row['result_epoch'] != row['owner_epoch']:
        raise _stale()
    sid = row['owner_sid']
    epoch = row['owner_epoch']
    if row['instance'] == ws.service_id:
        tab = ws.lookup(sid, row['remote'])
        if tab.ticket:
            raise _stale()
    else:
        # Restart invalidated all old cookies. Reopen only this project generation.
        info = await ws.open(row['name'], row['remote'], row['project_id'], row['generation'])
        sid = info['sid']
        tab = ws.sessions[sid]
        try:
            epoch = await ws.root.run_sync(_Journal(ws.root.app_db).publish, row, sid,
                                           ws.service_id, True)
        except BaseException:
            ws.sessions.pop(sid, None)
            await ws.collect()
            raise
    return '', tab, dict(tab.describe(sid), owner_epoch=epoch)


async def commit(ws, remote: bool, *, key: str = '', proof: str = '', token: str = '',
                 recover: bool = False) -> tuple:
    """Finish publishing both durable and live ownership even on request cancellation."""
    task = asyncio.create_task(_commit(ws, remote, key, proof, token, recover))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
        raise
