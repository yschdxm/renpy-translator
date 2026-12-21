"""Manual decisions tied to specific mentions in a review row.

The caller owns commits, rollbacks, connection locking and template updates.
Use the flat classify row, with unrendered `original` and `raw` strings.
Coordinates are Python code-point offsets with an exclusive end. Occurrence
numbers are 1-based literal matches in the entire text, including protected
regions, as in the template API.
"""

from collections.abc import Mapping
from contextlib import contextmanager
from difflib import SequenceMatcher
from itertools import islice
import json
import re

from .name_matching.analyzer import (
    check_target_span_boundary,
    get_allowed_suffixes_for_occurrence,
)
from .name_matching.unicode_text import (
    RESERVED_RE,
    check_word_boundaries,
    grapheme_boundaries,
    overlaps_any,
    scan_protected_spans,
)


_ROW_CONTEXT = ('file', 'label', 'tl_language', 'tl_identifier', 'tl_seq')
_ROLE_DECISIONS = frozenset({'bind', 'omitted', 'pronoun'})
_DECISIONS = _ROLE_DECISIONS | {'ordinary', 'deferred'}
# Bound the cost of diffing very large UI strings with repeated characters.
_MAX_DIFF_PRODUCT = 1_000_000


def install(conn):
    """Install the tables idempotently without committing the caller's work."""
    # A detached stream keeps its audit events, but no longer owns a row ID.
    conn.execute("""
        CREATE TABLE IF NOT EXISTS name_decision_rows (
            stream_id INTEGER PRIMARY KEY,
            kind TEXT NOT NULL,
            row_id INTEGER,
            current_snapshot TEXT,
            UNIQUE (kind, row_id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS name_decision_history (
            event_id INTEGER PRIMARY KEY,
            stream_id INTEGER NOT NULL REFERENCES name_decision_rows(stream_id),
            recorded_row_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
            before_snapshot TEXT,
            after_snapshot TEXT
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_name_decision_history_stream
        ON name_decision_history (stream_id, event_id)
    """)


@contextmanager
def _write(conn):
    # Releasing an outermost savepoint would commit. Open a transaction first
    # so a review write can share the transaction with its generated templates.
    opened = not conn.in_transaction
    if opened:
        conn.execute('BEGIN IMMEDIATE')
    conn.execute('SAVEPOINT name_decisions_write')
    try:
        yield
    except BaseException:
        conn.execute('ROLLBACK TO name_decisions_write')
        conn.execute('RELEASE name_decisions_write')
        if opened:
            conn.execute('ROLLBACK')
        raise
    else:
        conn.execute('RELEASE name_decisions_write')


def _record(kind, row_id, snapshot):
    if snapshot is None:
        return None
    return dict(json.loads(snapshot), kind=kind, id=row_id)


def load(conn, kind, ids=None):
    """Return current records keyed by row ID. Omit cleared and detached rows."""
    sql = """
        SELECT row_id, current_snapshot FROM name_decision_rows
        WHERE kind = ? AND row_id IS NOT NULL AND current_snapshot IS NOT NULL
    """
    if ids is None:
        return {row_id: _record(kind, row_id, raw) for row_id, raw in conn.execute(sql, (kind,))}
    result = {}
    ids = iter(dict.fromkeys(ids))
    while batch := list(islice(ids, 500)):
        placeholders = ','.join('?' for _ in batch)
        for row_id, raw in conn.execute(sql + f' AND row_id IN ({placeholders})', (kind, *batch)):
            result[row_id] = _record(kind, row_id, raw)
    return result


def _row_snapshot(row):
    raw = row.get('raw') or ''
    translated = row.get('is_translated')
    return {
        'original': row['original'],
        'raw': raw,
        'is_translated': bool(raw.strip()) and (translated is None or bool(translated)),
        **{key: row.get(key) or (0 if key == 'tl_seq' else '') for key in _ROW_CONTEXT},
    }


class _TextSpans:
    def __init__(self, text):
        self.text = text
        self.protected = scan_protected_spans(text)
        self.bounds = grapheme_boundaries(text)
        self.matches = {}

    def occurrences(self, value):
        if value not in self.matches:
            self.matches[value] = [match.span() for match in re.finditer(re.escape(value), self.text)]
        return self.matches[value]

    def valid(self, start, end):
        return (
            0 <= start < end <= len(self.text)
            and start in self.bounds and end in self.bounds
            and not overlaps_any(start, end, self.protected)
        )

    def numbered_span(self, value, number):
        if not isinstance(value, str) or not value.strip() or type(number) is not int or number < 1:
            raise ValueError('片段或出现序号无效')
        spans = self.occurrences(value)
        if number > len(spans) or not self.valid(*spans[number - 1]):
            raise ValueError('片段不存在或与保护区、字素边界冲突')
        return spans[number - 1]


def _candidate_ids(values):
    return sorted({value for value in map(int, values or ()) if value > 0})


def _normalise_positions(snapshot, positions):
    source_spans = _TextSpans(snapshot['original'])
    target_spans = _TextSpans(snapshot['raw'])
    if RESERVED_RE.search(source_spans.text) or RESERVED_RE.search(target_spans.text):
        raise ValueError('文本与内部标记冲突')
    result = []
    seen_ids = set()
    target_owners = {}
    for item in positions:
        occurrence_id = item.get('occurrence_id')
        if not isinstance(occurrence_id, str) or not occurrence_id.strip() or occurrence_id in seen_ids:
            raise ValueError('出现位置 ID 缺失或重复')
        seen_ids.add(occurrence_id)
        decision = item['decision']
        if decision not in _DECISIONS:
            raise ValueError('未知的人名审查决定')
        evidence = item.get('evidence', 'manual')
        if evidence not in ('rule', 'ai', 'manual'):
            raise ValueError('未知的人名审查证据来源')
        override = item.get('override', False)
        if type(override) is not bool:
            raise ValueError('人工覆盖标记必须为布尔值')
        source, source_n = item.get('source'), item.get('source_n')
        start, end = source_spans.numbered_span(source, source_n)
        if (start, end) != (item.get('start'), item.get('end')):
            raise ValueError('原文范围与出现序号不一致')
        role_id = item.get('id', 0) if decision in _ROLE_DECISIONS else 0
        if decision in _ROLE_DECISIONS and (type(role_id) is not int or role_id < 1):
            raise ValueError('请指定有效的角色 ID')

        target, target_n = '', 1
        if decision in {'bind', 'pronoun'} and item.get('target'):
            target, target_n = item['target'], item.get('target_n', 1)
            if not snapshot['is_translated']:
                raise ValueError('未翻译的行不能指定译文片段')
            span = target_spans.numbered_span(target, target_n)
            if not check_target_span_boundary(
                target_spans.text, *span, protected_spans=target_spans.protected,
                grapheme_bounds=target_spans.bounds, allow_single_han=True,
            ):
                raise ValueError('译文片段与词界冲突')
            owner = (role_id, decision)
            if target_owners.setdefault(span, owner) != owner:
                raise ValueError('同一译文范围不能对应不同角色或对应方式')
        if decision in {'omitted', 'pronoun'} and not snapshot['is_translated']:
            raise ValueError('未翻译的行不能确认省略或代词替代')
        result.append(dict(
            occurrence_id=occurrence_id, source=source, source_n=source_n, start=start, end=end,
            candidates=_candidate_ids(item.get('candidates')), decision=decision, id=role_id,
            target=target, target_n=target_n, excluded=bool(item.get('excluded')),
            origin='manual', reason=str(item.get('reason') or ''), override=override, evidence=evidence,
        ))
    result.sort(key=lambda p: (p['start'], p['end']))
    if any(a['end'] > b['start'] for a, b in zip(result, result[1:])):
        raise ValueError('原文人名范围重叠')
    target_ranges = sorted(target_owners)
    if any(a[1] > b[0] for a, b in zip(target_ranges, target_ranges[1:])):
        raise ValueError('译文片段范围重叠')
    return result


def _encoded(snapshot, positions):
    return json.dumps(dict(snapshot, positions=positions), ensure_ascii=False, separators=(',', ':'))


def _stream(conn, kind, row_id):
    return conn.execute("""
        SELECT stream_id, current_snapshot FROM name_decision_rows WHERE kind = ? AND row_id = ?
    """, (kind, row_id)).fetchone()


def _append(conn, stream_id, row_id, action, before, after):
    conn.execute("""
        UPDATE name_decision_rows SET current_snapshot = ? WHERE stream_id = ?
    """, (after, stream_id))
    return conn.execute("""
        INSERT INTO name_decision_history
        (stream_id, recorded_row_id, action, before_snapshot, after_snapshot) VALUES (?, ?, ?, ?, ?)
    """, (stream_id, row_id, action, before, after)).lastrowid


def save(conn, row, positions):
    """Replace a row's manual decisions. Return the new event ID, or None.

    An empty list clears the record. A nonempty list with no explicit manual
    decisions is a no-op. A reconciled target-only pending entry can be passed
    back to retain its source binding while dropping its old target alignment.
    The override flag and evidence (rule, AI, or manual) remain in the audit
    snapshots even though the accepted decision itself has manual origin.
    """
    snapshot = _row_snapshot(row)
    explicit = []
    source_only = []
    for item in positions:
        if item.get('origin') != 'manual':
            continue
        if item.get('decision') != 'pending':
            explicit.append(item)
        elif item.get('review_scope') == 'target' and item.get('id'):
            source_only.append(item)
    if positions and not (explicit or source_only):
        return None
    kind, row_id = row['kind'], row['id']
    with _write(conn):
        current = _stream(conn, kind, row_id)
        before = current[1] if current is not None else None
        if source_only and before:
            prior = {
                (item['occurrence_id'], item['source'], item['id'])
                for item in json.loads(before)['positions']
                if item['decision'] in _ROLE_DECISIONS
            }
            explicit.extend(
                dict(item, decision='bind', target='', target_n=1) for item in source_only
                if (item['occurrence_id'], item['source'], item['id']) in prior
            )
        if positions and not explicit:
            return None
        after = _encoded(snapshot, _normalise_positions(snapshot, explicit)) if explicit else None
        if after == before:
            return None
        if current is None:
            stream_id = conn.execute("""
                INSERT INTO name_decision_rows (kind, row_id) VALUES (?, ?)
            """, (kind, row_id)).lastrowid
        else:
            stream_id = current[0]
        return _append(conn, stream_id, row_id, 'save' if after else 'clear', before, after)


def history(conn, kind, row_id):
    """Return attached events newest first, with before/after row records."""
    rows = conn.execute("""
        SELECT h.event_id, h.action, h.created_at, h.recorded_row_id,
               h.before_snapshot, h.after_snapshot
        FROM name_decision_rows r JOIN name_decision_history h USING (stream_id)
        WHERE r.kind = ? AND r.row_id = ? ORDER BY h.event_id DESC
    """, (kind, row_id))
    return [
        dict(event_id=event_id, action=action, created_at=created_at, recorded_row_id=recorded_id,
             before=_record(kind, row_id, before), after=_record(kind, row_id, after))
        for event_id, action, created_at, recorded_id, before, after in rows
    ]


def remap(conn, kind, mapping):
    """Reattach streams to the rebuilt rows. Detach every unlisted stream.

    A mapping is one-to-one and covers all matching old rows of this kind,
    including cleared rows whose history is still attached. Call once within
    the same transaction as the row replacement. Swaps and overlapping IDs
    are safe because all old IDs are released before any are assigned.
    """
    if any(type(value) is not int or value < 1 for pair in mapping.items() for value in pair):
        raise ValueError('重映射需要有效的整数行 ID')
    if len(set(mapping.values())) != len(mapping):
        raise ValueError('每个新行只能接收一份位置审查历史')
    with _write(conn):
        rows = conn.execute("""
            SELECT stream_id, row_id FROM name_decision_rows WHERE kind = ? AND row_id IS NOT NULL
        """, (kind,)).fetchall()
        conn.execute("""
            UPDATE name_decision_rows SET row_id = NULL WHERE kind = ? AND row_id IS NOT NULL
        """, (kind,))
        conn.executemany("""
            UPDATE name_decision_rows SET row_id = ? WHERE stream_id = ?
        """, ((mapping[row_id], stream_id) for stream_id, row_id in rows if row_id in mapping))
        conn.executemany("""
            UPDATE name_decision_rows SET current_snapshot = NULL WHERE stream_id = ?
        """, ((stream_id,) for stream_id, row_id in rows if row_id not in mapping))


def _migrate_span(position, old, new, blocks, lang):
    start, end = position['start'], position['end']
    value = position['source']
    old_matches, new_matches = old.occurrences(value), new.occurrences(value)
    # Inserted or deleted duplicates can make even an equal block misleading.
    if len(old_matches) != len(new_matches):
        return None
    for block in blocks:
        if not block.a <= start < end <= block.a + block.size:
            continue
        shift = block.b - block.a
        a, b = start + shift, end + shift
        if (a, b) not in new_matches or not new.valid(a, b):
            return None
        left = max(block.a, start - 24)
        right = min(block.a + block.size, end + 24)
        anchor = old.text[left:right]
        # Search from the next code point to catch even overlapping anchors.
        if (
            old.text.find(anchor) != left or old.text.find(anchor, left + 1) >= 0
            or new.text.find(anchor) != left + shift or new.text.find(anchor, left + shift + 1) >= 0
        ):
            return None
        context = old.text[left:start] + old.text[end:right]
        if not any(ch.isalnum() for ch in context) and block.size != min(len(old.text), len(new.text)):
            return None
        old_neighbors = (old.text[max(0, start - 2):start], old.text[end:end + 2])
        new_neighbors = (new.text[max(0, a - 2):a], new.text[b:b + 2])
        if old_neighbors != new_neighbors:
            valid, _, _ = check_word_boundaries(
                new.text, a, b, protected_spans=new.protected, grapheme_bounds=new.bounds,
                lang=lang, allow_elision_left=True,
                allowed_right_suffixes=get_allowed_suffixes_for_occurrence(value, lang),
            )
            if not valid:
                return None
        return a, b, new_matches.index((a, b)) + 1
    return None


def _pending(position, scope, reason):
    result = dict(
        position, decision='pending', target='', target_n=1,
        review_scope=scope, review_reason=reason, previous_decision=position['decision'],
    )
    if scope != 'target':
        result.update(id=0, previous_id=position['id'])
    if scope == 'source':
        result.update(start=-1, end=-1, source_n=0, candidates=[])
    return result


def reconcile(record, row, names):
    """Return stored manual positions against the current row, without writes.

    Pending entries have review_scope (source, identity, or target) and a
    machine-readable review_reason. A target-only issue preserves the role ID.
    A source issue has no usable coordinates and must not produce a link.
    Names accepts NameTemplates or a mapping keyed by current role ID.
    """
    if not record:
        return []
    snapshot = _row_snapshot(row)
    if (
        (record['kind'], record['id']) != (row['kind'], row['id'])
        or any(record[key] != snapshot[key] for key in _ROW_CONTEXT)
    ):
        return [_pending(item, 'source', 'row_context_changed') for item in record['positions']]
    old_text, new_text = record['original'], snapshot['original']
    source_changed = old_text != new_text
    target_changed = (
        record['raw'] != snapshot['raw'] or record['is_translated'] != snapshot['is_translated']
    )
    if source_changed:
        old, new = _TextSpans(old_text), _TextSpans(new_text)
        blocks = ()
        if len(old_text) * len(new_text) <= _MAX_DIFF_PRODUCT and not RESERVED_RE.search(new_text):
            blocks = SequenceMatcher(None, old_text, new_text, autojunk=False).get_matching_blocks()
    known = names if isinstance(names, Mapping) else names.names
    resolve_id = getattr(names, 'resolve_id', str)

    def exists(role_id):
        return role_id in known or str(role_id) in known

    current_candidates = {}
    for field in ('positions', 'unresolved_spans', 'excluded_spans'):
        for span in row.get(field) or ():
            candidates = span.get('effective_candidates', span.get('candidates'))
            if candidates is not None:
                current_candidates[span.get('start'), span.get('end')] = candidates

    result = []
    for saved in record['positions']:
        position = dict(saved)
        if source_changed:
            mapped = _migrate_span(saved, old, new, blocks, row.get('source_lang') or 'und')
            if mapped is None:
                result.append(_pending(position, 'source', 'source_changed'))
                continue
            position['start'], position['end'], position['source_n'] = mapped
        span = position['start'], position['end']
        position['candidates'] = [
            role_id for role_id in _candidate_ids(current_candidates.get(span, position['candidates']))
            if exists(role_id)
        ]
        role_id = position['id']
        if role_id and (not exists(role_id) or str(resolve_id(role_id)) != str(role_id)):
            position = _pending(position, 'identity', 'identity_changed')
        elif role_id and target_changed and (
            position['target'] or position['decision'] in {'omitted', 'pronoun'} or snapshot['is_translated']
        ):
            position = _pending(position, 'target', 'target_changed')
        elif position['decision'] == 'bind' and not position['target'] and snapshot['is_translated']:
            position = _pending(position, 'target', 'target_unresolved')
        result.append(position)
    return result


def rollback(conn, row, names, *, event_id=None):
    """Undo the latest event and append a rollback event. Return its ID.

    Pass event_id to protect against stale UI requests. Old decisions that no
    longer reconcile cannot be reinstated. A target-only unresolved binding
    that was saved without a target can still be restored as source-only.
    """
    kind, row_id = row['kind'], row['id']
    with _write(conn):
        current = _stream(conn, kind, row_id)
        if current is None:
            raise ValueError('找不到可撤销的位置审查历史')
        stream_id, before = current
        latest = conn.execute("""
            SELECT event_id, before_snapshot FROM name_decision_history
            WHERE stream_id = ? ORDER BY event_id DESC LIMIT 1
        """, (stream_id,)).fetchone()
        if latest is None or (event_id is not None and event_id != latest[0]):
            raise ValueError('位置审查历史已变化，请刷新后再撤销')
        previous = _record(kind, row_id, latest[1])
        after = None
        if previous:
            positions = reconcile(previous, row, names)
            restored = []
            for position in positions:
                if position['decision'] == 'pending':
                    if position['review_reason'] != 'target_unresolved':
                        raise ValueError('原文、译文或角色已变更，请重新审查此位置')
                    position = dict(position, decision='bind')
                restored.append(position)
            snapshot = _row_snapshot(row)
            after = _encoded(snapshot, _normalise_positions(snapshot, restored))
        return _append(conn, stream_id, row_id, 'rollback', before, after)
