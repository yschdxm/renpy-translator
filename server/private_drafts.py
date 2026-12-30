"""Separate from projects, application history and diagnostics. Never holds an open
connection across a workspace request or a data-root move.
"""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from .errors import ApiError


def _connect(root):
    path = Path(root) / 'data' / 'drafts.db'
    db = sqlite3.connect(path, timeout=10)
    try:
        db.execute("""CREATE TABLE IF NOT EXISTS snapshots (
            owner TEXT NOT NULL, project TEXT NOT NULL, generation INTEGER NOT NULL,
            language TEXT NOT NULL, resource TEXT NOT NULL, revision INTEGER NOT NULL,
            payload TEXT, dirty INTEGER NOT NULL,
            PRIMARY KEY (owner, project, generation, language, resource)
        ) WITHOUT ROWID""")
        return db
    except BaseException:
        db.close()
        raise


def access(state, request, save):
    """Run in db_call so a language switch cannot interleave the check and write."""
    project = state.workspace_id
    language = (state.db.get_meta('tl_target_language') or 'chinese') if project else ''
    key = (sha256(request.profile.encode()).hexdigest(), project, state.generation, language)
    with closing(_connect(state.root)) as db:
        if not save:
            rows = db.execute("""SELECT resource, revision, payload, dirty FROM snapshots
                WHERE owner=? AND project=? AND generation=? AND language=?""", key)
            return dict(language=language, records={
                name: dict(revision=rev, value=json.loads(body) if body else None, dirty=bool(dirty))
                for name, rev, body, dirty in rows})
        if language != request.language:
            raise ApiError(409, 'SCOPE_CHANGED', '项目已变化，请打开原项目并核对范围')
        key += (request.resource,)
        # A clear keeps a revision tombstone. Delayed updates must not resurrect a draft.
        payload = json.dumps(request.value, ensure_ascii=False, sort_keys=True, separators=(',', ':')) \
            if request.value is not None else None
        with db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("""SELECT revision, payload, dirty FROM snapshots
                WHERE owner=? AND project=? AND generation=? AND language=? AND resource=?""",
                key).fetchone()
            revision = current[0] if current else 0
            if current == (request.revision + 1, payload, request.dirty):
                return dict(revision=revision)
            if revision != request.revision:
                raise ApiError(409, 'DRAFT_CONFLICT', '保存版本已变化，已保留原草稿，请先对照差异再保存。')
            db.execute("INSERT OR REPLACE INTO snapshots VALUES(?,?,?,?,?,?,?,?)",
                       (*key, revision + 1, payload, request.dirty))
            return dict(revision=revision + 1)


def check_retention(root, project_id, confirmed):
    """Bind an explicit decision to the exact outstanding revisions, never the text."""
    if not (Path(root) / 'data' / 'drafts.db').exists():
        return
    with closing(_connect(root)) as db:
        rows = db.execute("""SELECT owner, generation, language, resource, revision
            FROM snapshots WHERE project=? AND dirty=1
            ORDER BY owner, generation, language, resource""", (project_id,)).fetchall()
    if rows:
        stamp = sha256(json.dumps([project_id, rows]).encode()).hexdigest()
        if confirmed != stamp:
            raise ApiError(409, 'DRAFTS_PRESENT', '项目有未提交的草稿。删除项目并保留草稿？', stamp)


def archive(root, profile):
    """Only this profile's recovery data, including retired identities and layers."""
    with closing(_connect(root)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("""SELECT project AS project_id, generation, language, resource,
            revision, payload FROM snapshots WHERE owner=? AND dirty=1
            ORDER BY project, generation, language, resource""", (sha256(profile.encode()).hexdigest(),))
        result = []
        for row in rows:
            item = dict(row)
            item['value'] = json.loads(item.pop('payload'))
            result.append(item)
        return {'records': result}
