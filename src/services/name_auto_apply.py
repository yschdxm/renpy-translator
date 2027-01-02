"""Apply verified high-confidence name suggestions and undo them by batch.

``apply_verified`` deliberately trusts neither the status stored on the supplied
review targets nor a cache entry merely because its key is present.  It rebuilds
the current review view, verifies the target's original evidence and positions,
reads the exact ``ai_key`` cache entry, and delegates the actual write to
``TemplateRepo.apply_reviews``.

Undo records are stored in SQLite and survive reconnect/new ProjectDatabase
instances.  Other project actions can share a batch by wrapping their mutation::

    from services.name_auto_apply import capture_action, undo_batch

    with capture_action(db, batch_id, 'advice'):
        apply_policy_changes(db, operations, digest)

The context installs connection-local SQLite triggers and holds ``db._lock``
for the duration.  Existing methods may still open and commit their own
``db.exclusive_transaction()`` (the lock is re-entrant).  The triggers write
directly into persistent undo-delta tables inside those existing transactions,
so undo capture commits or rolls back atomically with the business change.
Character edits, role policies, aliases and new-name/glossary actions are covered
by the default table set, including source-template updates made to dialogue/UI
rows.  ``undo_batch(db, batch_id)`` restores those changes together with any
auto-applied sentence decisions.
"""

from collections import OrderedDict, defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import uuid


CAPTURE_TABLES = (
    'characters',
    'character_name_sources',
    'name_mention_policy',
    'name_identity_member',
    'name_identity_distinct',
    'name_policy_meta',
    'name_policy_history',
    'name_ruleset_events',
    'name_surface_forms',
    'name_discovery_dismissed',
    'name_discovery_actions',
    'glossary',
    'source_language_profiles',
    'dialogues',
    'ui_texts',
    'name_decision_rows',
    'name_decision_history',
)

_CAPTURE_TABLE_SET = frozenset(CAPTURE_TABLES)
_REVIEW_CAPTURE_TABLES = (
    'dialogues', 'ui_texts', 'characters',
    'name_decision_rows', 'name_decision_history',
)


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _batch_id(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('批次编号不能为空')
    value = value.strip()
    if len(value) > 200:
        raise ValueError('批次编号过长')
    return value


def _q(name):
    return '"' + str(name).replace('"', '""') + '"'


def _sql_text(value):
    return "'" + str(value).replace("'", "''") + "'"


def install_undo_tables(conn):
    """Install durable batch-undo tables without committing caller work."""
    for sql in (
        """CREATE TABLE IF NOT EXISTS name_auto_apply_batches (
               batch_id TEXT PRIMARY KEY,
               kind TEXT NOT NULL DEFAULT '',
               created_at TEXT NOT NULL DEFAULT '',
               status TEXT NOT NULL DEFAULT 'applied',
               restored_count INTEGER NOT NULL DEFAULT 0,
               conflict_count INTEGER NOT NULL DEFAULT 0,
               updated_at TEXT NOT NULL DEFAULT ''
           )""",
        """CREATE TABLE IF NOT EXISTS name_auto_apply_captures (
               capture_token TEXT PRIMARY KEY,
               batch_id TEXT NOT NULL,
               kind TEXT NOT NULL DEFAULT '',
               strategy TEXT NOT NULL DEFAULT 'row',
               created_at TEXT NOT NULL DEFAULT ''
           )""",
        """CREATE TABLE IF NOT EXISTS name_auto_apply_deltas (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               capture_token TEXT NOT NULL,
               batch_id TEXT NOT NULL,
               group_key TEXT,
               table_name TEXT NOT NULL,
               old_row TEXT,
               new_row TEXT
           )""",
        """CREATE INDEX IF NOT EXISTS idx_name_auto_apply_deltas_batch
               ON name_auto_apply_deltas(batch_id, id)""",
        """CREATE INDEX IF NOT EXISTS idx_name_auto_apply_deltas_capture
               ON name_auto_apply_deltas(capture_token, id)""",
        """CREATE TABLE IF NOT EXISTS name_auto_apply_group_results (
               capture_token TEXT NOT NULL,
               group_key TEXT NOT NULL,
               status TEXT NOT NULL DEFAULT 'applied',
               conflict_reason TEXT NOT NULL DEFAULT '',
               restored_at TEXT NOT NULL DEFAULT '',
               PRIMARY KEY (capture_token, group_key)
           )""",
    ):
        conn.execute(sql)


def _table_columns(conn, table):
    if table not in _CAPTURE_TABLE_SET:
        raise ValueError(f'不支持捕获数据表：{table}')
    rows = conn.execute(f'PRAGMA main.table_info({_q(table)})').fetchall()
    if not rows:
        return [], []
    columns = [row[1] for row in rows]
    ordered = sorted(rows, key=lambda item: item[5])
    keys = [item[1] for item in ordered if item[5] > 0]
    return columns, keys


def _row_identity(row, keys):
    return {key: row[key] for key in keys}


def _unique_key_sets(conn, table, primary_keys):
    """Return primary/unique key column sets that INSERT OR REPLACE may remove."""
    groups = [tuple(primary_keys)] if primary_keys else []
    for index in conn.execute(f'PRAGMA main.index_list({_q(table)})').fetchall():
        if not index[2]:
            continue
        info = conn.execute(f'PRAGMA main.index_info({_q(index[1])})').fetchall()
        columns = tuple(row[2] for row in sorted(info, key=lambda item: item[0]) if row[2])
        if columns and columns not in groups:
            groups.append(columns)
    return groups


def _identity_token(identity):
    return json.dumps(identity, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def _select_row(conn, table, identity):
    keys = list(identity)
    if not keys:
        raise ValueError(f'撤销记录缺少数据表主键：{table}')
    where = ' AND '.join(f'{_q(key)}=?' for key in keys)
    return conn.execute(
        f'SELECT * FROM {_q(table)} WHERE {where} LIMIT 1',
        tuple(identity[key] for key in keys),
    ).fetchone()


def _dsnapshot(conn, table, identity):
    row = _select_row(conn, table, identity)
    return dict(row) if row is not None else None


def _json_expression(prefix, columns):
    parts = []
    for column in columns:
        parts.append(f'{_sql_text(column)},{prefix}.{_q(column)}')
    return f"json_object({','.join(parts)})"


def _review_group_expression(table, prefix):
    if table == 'dialogues':
        return f"'dialogue:' || CAST({prefix}.id AS TEXT)"
    if table == 'ui_texts':
        return f"'ui:' || CAST({prefix}.id AS TEXT)"
    if table == 'characters':
        return f"'character:' || CAST({prefix}.id AS TEXT)"
    if table == 'name_decision_rows':
        return f"COALESCE({prefix}.kind,'') || ':' || COALESCE(CAST({prefix}.row_id AS TEXT),'')"
    if table == 'name_decision_history':
        return (
            f"COALESCE((SELECT kind || ':' || CAST(row_id AS TEXT) "
            f"FROM name_decision_rows WHERE stream_id={prefix}.stream_id), "
            f"'history:' || CAST({prefix}.stream_id AS TEXT) || ':' || "
            f"CAST({prefix}.recorded_row_id AS TEXT))"
        )
    return 'NULL'


def _drop_capture_triggers(conn, tables, token):
    for table in tables:
        for suffix in ('b', 'i', 'u', 'd'):
            conn.execute(f'DROP TRIGGER IF EXISTS {_q(f"name_undo_{token}_{table}_{suffix}")}')


class CaptureHandle:
    """Small handle yielded by :func:`capture_action` for optional inspection."""

    def __init__(self, db, batch_id, kind, token):
        self.db = db
        self.batch_id = batch_id
        self.kind = kind
        self.token = token
        self.recorded = 0


@contextmanager
def capture_action(db, batch_id, kind='advice', *, tables=None, _as_review=False):
    """Capture row changes made inside this block under one durable undo batch.

    The lock is re-entrant, so existing project methods that open their own
    ``exclusive_transaction`` can be called normally inside the block.  Pass a
    table iterable only when narrowing capture; the default covers character,
    policy, alias, discovery/glossary and template-bearing text tables.
    """
    batch_id = _batch_id(batch_id)
    kind = str(kind or 'advice')
    selected = CAPTURE_TABLES if tables is None else tables
    if isinstance(selected, str):
        selected = (selected,)
    selected = tuple(dict.fromkeys(selected))
    for table in selected:
        if table not in _CAPTURE_TABLE_SET:
            raise ValueError(f'不支持捕获数据表：{table}')

    token = uuid.uuid4().hex[:20]
    strategy = 'review' if _as_review else 'row'
    handle = CaptureHandle(db, batch_id, kind, token)
    active_tables = []

    with db._lock:
        if db._conn is None:
            db.connect()
        conn = db._conn
        install_undo_tables(conn)
        existing = conn.execute(
            'SELECT status FROM name_auto_apply_batches WHERE batch_id=?', (batch_id,)
        ).fetchone()
        if existing is not None and existing[0] != 'applied':
            raise ValueError('该批次已经撤销，不能继续追加改动')
        was_in_transaction = conn.in_transaction

        try:
            for table in selected:
                columns, keys = _table_columns(conn, table)
                if not columns:
                    continue
                active_tables.append(table)
                old_expr = _json_expression('OLD', columns)
                new_expr = _json_expression('NEW', columns)
                old_group = (_review_group_expression(table, 'OLD')
                             if strategy == 'review' else _sql_text('action'))
                new_group = (_review_group_expression(table, 'NEW')
                             if strategy == 'review' else _sql_text('action'))
                insert_prefix = (
                    'INSERT INTO name_auto_apply_deltas '
                    '(capture_token,batch_id,group_key,table_name,old_row,new_row) VALUES '
                    f'({_sql_text(token)},{_sql_text(batch_id)},'
                )
                insert_suffix = f',{_sql_text(table)},{{old}},{{new}});'
                if strategy != 'review':
                    # REPLACE removes conflicting rows without firing DELETE
                    # triggers unless recursive triggers are enabled.  Log any
                    # conflicting rows in BEFORE INSERT while they still exist.
                    conflict_groups = []
                    for group_keys in _unique_key_sets(conn, table, keys):
                        comparisons = [
                            f'{_q(table)}.{_q(column)}=NEW.{_q(column)}'
                            for column in group_keys
                        ]
                        conflict_groups.append('(' + ' AND '.join(comparisons) + ')')
                    if conflict_groups:
                        conflict = ' OR '.join(conflict_groups)
                        old_from_table = _json_expression(_q(table), columns)
                        conn.execute(
                            f'CREATE TEMP TRIGGER {_q(f"name_undo_{token}_{table}_b")} '
                            f'BEFORE INSERT ON {_q(table)} '
                            f'WHEN EXISTS(SELECT 1 FROM {_q(table)} WHERE {conflict}) BEGIN '
                            'INSERT INTO name_auto_apply_deltas '
                            '(capture_token,batch_id,group_key,table_name,old_row,new_row) '
                            f'SELECT {_sql_text(token)},{_sql_text(batch_id)},'
                            f'{_sql_text("action")},{_sql_text(table)},{old_from_table},NULL '
                            f'FROM {_q(table)} WHERE {conflict}; END'
                        )
                conn.execute(
                    f'CREATE TEMP TRIGGER {_q(f"name_undo_{token}_{table}_i")} '
                    f'AFTER INSERT ON {_q(table)} BEGIN '
                    + insert_prefix + new_group + insert_suffix.format(old='NULL', new=new_expr)
                    + ' END'
                )
                conn.execute(
                    f'CREATE TEMP TRIGGER {_q(f"name_undo_{token}_{table}_u")} '
                    f'AFTER UPDATE ON {_q(table)} BEGIN '
                    + insert_prefix + new_group + insert_suffix.format(old=old_expr, new=new_expr)
                    + ' END'
                )
                conn.execute(
                    f'CREATE TEMP TRIGGER {_q(f"name_undo_{token}_{table}_d")} '
                    f'AFTER DELETE ON {_q(table)} BEGIN '
                    + insert_prefix + old_group + insert_suffix.format(old=old_expr, new='NULL')
                    + ' END'
                )

            now = _now()
            conn.execute(
                'INSERT OR IGNORE INTO name_auto_apply_batches '
                '(batch_id,kind,created_at,status,updated_at) VALUES (?,?,?,?,?)',
                (batch_id, kind, now, 'applied', now),
            )
            conn.execute(
                'INSERT INTO name_auto_apply_captures '
                '(capture_token,batch_id,kind,strategy,created_at) VALUES (?,?,?,?,?)',
                (token, batch_id, kind, strategy, now),
            )
            if not was_in_transaction:
                # Commit capture metadata before an inner method opens its own
                # transaction.  Trigger deltas themselves join that transaction.
                conn.commit()
            yield handle
        finally:
            try:
                handle.recorded = int(conn.execute(
                    'SELECT COUNT(*) FROM name_auto_apply_deltas WHERE capture_token=?',
                    (token,),
                ).fetchone()[0])
            finally:
                _drop_capture_triggers(conn, active_tables, token)


def _collect_changes(conn, batch_id):
    """Coalesce persisted trigger deltas into net row changes for one batch."""
    rows = conn.execute(
        'SELECT id,capture_token,group_key,table_name,old_row,new_row '
        'FROM name_auto_apply_deltas WHERE batch_id=? ORDER BY id',
        (batch_id,),
    ).fetchall()
    by_row = OrderedDict()
    schemas = {}

    def schema(table):
        if table not in schemas:
            schemas[table] = _table_columns(conn, table)
        return schemas[table]

    def touch(delta_id, token, group_key, table, old, new):
        columns, keys = schema(table)
        old_id = _row_identity(old, keys) if old is not None else None
        new_id = _row_identity(new, keys) if new is not None else None
        if old is not None and new is not None and old_id != new_id:
            # A primary-key update is an old-row removal followed by a new-row insert.
            touch(delta_id, token, group_key, table, old, None)
            touch(delta_id, token, group_key, table, None, new)
            return
        identity = new_id if new_id is not None else old_id
        lookup = (token, table, _identity_token(identity))
        entry = by_row.get(lookup)
        if entry is None:
            by_row[lookup] = dict(
                token=token, group_key=group_key, table=table, identity=identity,
                columns=columns, keys=keys, before=old, after=new, order=delta_id,
            )
        else:
            entry['after'] = new
            entry['order'] = delta_id
            if group_key is not None:
                entry['group_key'] = group_key

    for delta_id, token, group_key, table, old_raw, new_raw in rows:
        old = json.loads(old_raw) if old_raw is not None else None
        new = json.loads(new_raw) if new_raw is not None else None
        touch(delta_id, token, group_key, table, old, new)

    result = []
    for entry in by_row.values():
        before, after = entry['before'], entry['after']
        if before == after:
            continue
        columns = entry['columns']
        if before is None or after is None:
            changed = list(columns)
        else:
            changed = [column for column in columns if before.get(column) != after.get(column)]
        if not changed:
            continue
        if entry['group_key'] is None:
            entry['group_key'] = f"{entry['table']}:{_identity_token(entry['identity'])}"
        entry['changed_columns'] = changed
        result.append(entry)
    return result


def _restore_item(conn, item):
    table = item['table']
    if table not in _CAPTURE_TABLE_SET:
        raise ValueError(f'撤销记录包含不支持的数据表：{table}')
    _columns, keys = _table_columns(conn, table)
    before, after = item['before'], item['after']
    identity = item['identity']

    if before is None:
        where = ' AND '.join(f'{_q(key)}=?' for key in keys)
        conn.execute(
            f'DELETE FROM {_q(table)} WHERE {where}',
            tuple(identity[key] for key in keys),
        )
        return
    if after is None:
        cols = item['columns']
        conn.execute(
            f'INSERT INTO {_q(table)} ({",".join(_q(c) for c in cols)}) '
            f'VALUES ({",".join("?" for _ in cols)})',
            tuple(before[c] for c in cols),
        )
        return
    changed = [column for column in item['changed_columns']
               if column in before and column in after]
    if not changed:
        return
    where = ' AND '.join(f'{_q(key)}=?' for key in keys)
    sets = ','.join(f'{_q(column)}=?' for column in changed)
    conn.execute(
        f'UPDATE {_q(table)} SET {sets} WHERE {where}',
        (*[before[column] for column in changed],
         *[identity[key] for key in keys]),
    )


def _still_referenced(conn, cid):
    """Check new references *after* removing the batch's own references in a savepoint."""
    marker = f'@@RTN{cid}@@'
    for table in ('dialogues', 'ui_texts'):
        if conn.execute(f"""SELECT 1 FROM {table} WHERE instr(original_template,?)
                OR instr(translated_template,?) OR instr(ignored_binding,?) LIMIT 1""",
                        (marker, marker, marker)).fetchone():
            return True
    for table in ('name_mention_policy', 'name_surface_forms', 'character_name_sources'):
        if conn.execute(f'SELECT 1 FROM {table} WHERE character_id=? LIMIT 1', (cid,)).fetchone():
            return True
    return any(conn.execute(sql, args).fetchone() for sql, args in (
        ('SELECT 1 FROM name_identity_member WHERE character_id=? OR primary_id=? LIMIT 1', (cid, cid)),
        ("SELECT 1 FROM name_decision_rows d, json_each(d.current_snapshot, '$.positions') p "
         "WHERE json_extract(p.value, '$.id')=? LIMIT 1", (cid,)),
        ('SELECT 1 FROM tl_layer_archive WHERE instr(row_json,?) OR instr(refs_json,?) LIMIT 1',
         (marker, marker)),
    ))


def undo_batch(db, batch_id, progress=None):
    """Restore one persisted batch while preserving later edits as conflicts.

    A logical change is restored only when every captured row in that change
    still equals its recorded after-state.  Conflicts leave all components of
    that logical change untouched; unrelated changes in the same batch restore.
    """
    batch_id = _batch_id(batch_id)
    with db._lock:
        if db._conn is None:
            db.connect()
        conn = db._conn
        install_undo_tables(conn)
        batch = conn.execute(
            'SELECT status,restored_count,conflict_count FROM name_auto_apply_batches '
            'WHERE batch_id=?', (batch_id,)
        ).fetchone()
        if batch is None:
            return dict(restored=0, conflicts=0)
        if batch[0] == 'undone':
            return dict(restored=0, conflicts=int(batch[2] or 0))

        changes = _collect_changes(conn, batch_id)
        grouped = defaultdict(list)
        for item in changes:
            grouped[(item['token'], item['group_key'])].append(item)
        for items in grouped.values():
            items.sort(key=lambda item: item['order'])

        restored = 0
        conflicts = 0
        with db.exclusive_transaction() as tx:
            from services.transfer_progress import tracked
            groups = sorted(grouped.items(), key=lambda pair: max(item['order'] for item in pair[1]), reverse=True)
            for (token, group_key), items in tracked(groups, progress, '正在核对撤销分组'):
                previous = tx.execute(
                    'SELECT status FROM name_auto_apply_group_results '
                    'WHERE capture_token=? AND group_key=?', (token, group_key),
                ).fetchone()
                if previous is not None and previous[0] == 'restored':
                    continue
                blocked = None
                for item in items:
                    table = item['table']
                    if table not in _CAPTURE_TABLE_SET:
                        blocked = '撤销记录的数据表不受支持'
                        break
                    current = _dsnapshot(tx, table, item['identity'])
                    if current != item['after']:
                        blocked = '后续已修改，保留当前内容'
                        break
                if not blocked:
                    created = [item['after']['id'] for item in items
                               if item['table'] == 'characters' and item['before'] is None]
                    tx.execute('SAVEPOINT undo_group')
                    for item in reversed(items):
                        _restore_item(tx, item)
                    if any(_still_referenced(tx, cid) for cid in created):
                        blocked = '新增角色已有其他引用，保留角色和对应的变更'
                        tx.execute('ROLLBACK TO undo_group')
                    tx.execute('RELEASE undo_group')
                if blocked:
                    conflicts += 1
                    tx.execute(
                        'INSERT INTO name_auto_apply_group_results '
                        '(capture_token,group_key,status,conflict_reason) VALUES (?,?,?,?) '
                        'ON CONFLICT(capture_token,group_key) DO UPDATE SET '
                        'status=excluded.status,conflict_reason=excluded.conflict_reason',
                        (token, group_key, 'conflict', blocked),
                    )
                    continue
                tx.execute(
                    'INSERT INTO name_auto_apply_group_results '
                    '(capture_token,group_key,status,conflict_reason,restored_at) '
                    'VALUES (?,?,?,?,?) '
                    'ON CONFLICT(capture_token,group_key) DO UPDATE SET '
                    'status=excluded.status,conflict_reason=excluded.conflict_reason,'
                    'restored_at=excluded.restored_at',
                    (token, group_key, 'restored', '', _now()),
                )
                restored += 1

            result_counts = dict(tx.execute(
                'SELECT status,COUNT(*) FROM name_auto_apply_group_results r '
                'JOIN name_auto_apply_captures c USING(capture_token) '
                'WHERE c.batch_id=? GROUP BY status', (batch_id,),
            ).fetchall())
            total_groups = len(grouped)
            restored_groups = result_counts.get('restored', 0)
            status = 'undone' if restored_groups >= total_groups else 'partial'
            tx.execute(
                'UPDATE name_auto_apply_batches SET status=?,restored_count=?,conflict_count=?,updated_at=? '
                'WHERE batch_id=?',
                (status, restored, conflicts, _now(), batch_id),
            )

    invalidate = getattr(db, 'invalidate_name_caches', None)
    if callable(invalidate):
        invalidate()
    return dict(restored=restored, conflicts=conflicts)


def _actionable_payload(payload, current, names):
    from services.name_review import (
        _compute_cache_tier, _is_cached_payload_compatible,
        current_prompt_version, is_cache_reusable,
    )
    if not isinstance(payload, dict):
        return False
    status = payload.get('status')
    if status not in ('bind', 'ordinary', 'omit', 'partial'):
        return False
    if status == 'partial' and not payload.get('occurrence_resolved'):
        return False
    if payload.get('confidence') != 'high' or payload.get('cache_tier') != 'high':
        return False
    if _compute_cache_tier(payload) != 'high':
        return False
    if not is_cache_reusable(
        payload,
        policy='skip_all',
        mode='smart',
        prompt_ver=current_prompt_version(),
        expected_task_type=current.get('task_type', ''),
    ):
        return False
    return _is_cached_payload_compatible(current, payload, names)


def _review_change(cur, payload, names):
    from services.name_review import canonical_links
    from services.name_positions import prepare, present_suggestions

    if payload.get('status') in ('ordinary', 'omit'):
        # These high-confidence results are the review UI's "safe to ignore"
        # recommendations.  apply_reviews records them through its ignore
        # path (name_reviewed=-1 + ignored_binding backup), which undo restores.
        return dict(key=cur['key'], fingerprint=cur['fingerprint'], ignore=True)

    draft = dict(cur)
    draft['positions'] = [dict(position) for position in (cur.get('positions') or [])]
    present_suggestions(draft)
    change = dict(key=cur['key'], fingerprint=cur['fingerprint'])
    if draft['positions']:
        change['positions'] = draft['positions']
        if payload.get('status') == 'partial':
            change['partial_save'] = True
    elif payload.get('status') == 'bind' and draft.get('links'):
        change['links'] = canonical_links(draft['links'])
    else:
        return None
    try:
        prepare(cur, change, names)
    except ValueError:
        return None
    return change


def apply_verified(db, targets, guard, batch_id, progress=None):
    """Apply only freshly re-verified high-confidence cache results."""
    batch_id = _batch_id(batch_id)
    targets = list(targets or ())
    if not targets:
        return dict(applied=0, skipped_apply=0)
    if guard is not None:
        guard()

    groups = OrderedDict()
    for target in targets:
        if not isinstance(target, dict) or not isinstance(target.get('key'), str):
            continue
        pending = bool(target.get('_include_pending', True))
        groups.setdefault(pending, []).append(target)

    applied = 0
    from services.transfer_progress import subprogress, tracked
    checked = 0
    for pending, group_targets in groups.items():
        with db._lock:
            if guard is not None:
                guard()
            if db._conn is None:
                db.connect()
            index = db.review_index(pending, True)
            names = db.name_templates()
            changes = []
            seen = set()
            emit = subprogress(progress, checked / len(targets), (checked + len(group_targets)) / len(targets))
            checked += len(group_targets)
            for target in tracked(group_targets, emit, '正在核验人名关联'):
                key = target['key']
                if key in seen:
                    continue
                seen.add(key)
                current = index.get(key)
                if not isinstance(current, dict):
                    continue
                if (current.get('key') != key
                        or not target.get('fingerprint')
                        or current.get('fingerprint') != target.get('fingerprint')
                        or not target.get('ai_key')
                        or current.get('ai_key') != target.get('ai_key')):
                    continue
                if ('_policy_sig' in target and target.get('_policy_sig')
                        and target.get('_policy_sig') != current.get('_policy_sig')):
                    continue
                if (not isinstance(target.get('positions'), list)
                        or not isinstance(current.get('positions'), list)):
                    continue
                table = 'dialogues' if current.get('kind') == 'dialogue' else 'ui_texts'
                raw_state = db._conn.execute(
                    f'SELECT name_reviewed FROM {table} WHERE id=?', (current['id'],),
                ).fetchone()
                if raw_state is None or int(raw_state[0] or 0) != 0:
                    continue
                try:
                    from services.name_review_positions import manual_lock, position_signature
                    if position_signature(target) != position_signature(current):
                        continue
                    if any(manual_lock(position) for position in current.get('positions') or ()):
                        continue
                except (KeyError, TypeError, ValueError):
                    continue
                cached = db._conn.execute(
                    'SELECT result FROM name_review_cache WHERE fingerprint=?',
                    (f"{current['ai_key']}:{key}" if target.get('_scope_cache') else current['ai_key'],),
                ).fetchone()
                if cached is None:
                    continue
                try:
                    payload = json.loads(cached[0])
                except (TypeError, ValueError):
                    continue
                if not _actionable_payload(payload, current, names):
                    continue
                change = _review_change(current, payload, names)
                if change is not None:
                    changes.append(change)

            if not changes:
                continue
            if guard is not None:
                guard()
            n_applied = 0
            with capture_action(
                db, batch_id, 'review',
                tables=_REVIEW_CAPTURE_TABLES, _as_review=True,
            ):
                try:
                    n_applied = int(db.apply_reviews(changes, pending, True) or 0)
                except ValueError:
                    # A concurrent change invalidated the fresh index.  The
                    # transaction rolled back, so leave these targets for the
                    # caller's next review/apply pass instead of forcing them.
                    n_applied = 0
            applied += n_applied

    return dict(applied=applied, skipped_apply=len(targets) - applied)


__all__ = [
    'apply_verified', 'undo_batch', 'capture_action', 'install_undo_tables',
    'CAPTURE_TABLES',
]
