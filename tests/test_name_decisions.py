import sqlite3
from types import SimpleNamespace

import pytest

from services import name_decisions as decisions


@pytest.fixture
def conn():
    connection = sqlite3.connect(':memory:')
    try:
        connection.row_factory = sqlite3.Row
        connection.execute('PRAGMA foreign_keys = ON')
        decisions.install(connection)
        decisions.install(connection)
        yield connection
    finally:
        connection.close()


def row(**overrides):
    return dict(
        dict(kind='dialogue', id=7, original='Alice and May.', raw='爱丽丝和梅。',
             file='script.rpy', tl_language='chinese'),
        **overrides,
    )


def position(**overrides):
    return dict(
        dict(occurrence_id='alice', source='Alice', source_n=1, start=0, end=5, candidates=[1],
             decision='bind', id=1, target='爱丽丝', target_n=1, origin='manual', reason='已核对'),
        **overrides,
    )


def test_current_state_filters_transient_positions_and_audits_reset(conn):
    line = row()
    saved = position(override=True, evidence='ai')
    transient = [position(origin='rule'), position(origin='ai'), position(decision='pending')]
    event = decisions.save(conn, line, [saved, *transient])
    record = decisions.load(conn, 'dialogue')[7]
    assert record['positions'] == [dict(saved, excluded=False)]
    assert record['file'] == 'script.rpy'
    assert record['raw'] == '爱丽丝和梅。'
    assert decisions.load(conn, 'dialogue', []) == {}
    assert decisions.load(conn, 'dialogue', range(1, 1_201)) == {7: record}
    assert decisions.load(conn, 'ui', [7]) == {}
    assert decisions.save(conn, line, [saved]) is None
    assert decisions.save(conn, line, transient) is None
    assert decisions.load(conn, 'dialogue')[7] == record

    reset_event = decisions.save(conn, line, [])
    assert decisions.load(conn, 'dialogue') == {}
    reset, first = decisions.history(conn, 'dialogue', 7)
    assert (reset['event_id'], reset['action'], reset['before'], reset['after']) == (
        reset_event, 'clear', record, None,
    )
    assert (first['event_id'], first['action'], first['before'], first['after']) == (
        event, 'save', None, record,
    )


def test_repository_rollback_includes_business_data_and_audit(conn):
    conn.execute('CREATE TABLE other_write (value TEXT)')
    conn.execute("INSERT INTO other_write VALUES ('test')")
    decisions.install(conn)
    decisions.save(conn, row(), [position()])
    conn.rollback()
    assert conn.execute('SELECT * FROM other_write').fetchall() == []
    assert decisions.history(conn, 'dialogue', 7) == []

    decisions.save(conn, row(), [position()])
    conn.rollback()
    assert decisions.load(conn, 'dialogue') == {}


def test_history_failure_rolls_back_only_the_review_write(conn):
    decisions.save(conn, row(), [position()])
    conn.commit()
    conn.execute("""
        CREATE TRIGGER reject_history BEFORE INSERT ON name_decision_history
        BEGIN
            SELECT RAISE(ABORT, 'history write rejected');
        END
    """)
    conn.execute('CREATE TABLE other_write (value TEXT)')
    conn.execute("INSERT INTO other_write VALUES ('test')")
    with pytest.raises(sqlite3.IntegrityError, match='history write rejected'):
        decisions.save(conn, row(), [position(reason='not committed')])
    assert conn.in_transaction
    assert conn.execute('SELECT value FROM other_write').fetchone()[0] == 'test'
    assert decisions.load(conn, 'dialogue')[7]['positions'][0]['reason'] == '已核对'
    assert len(decisions.history(conn, 'dialogue', 7)) == 1


def test_save_without_custom_row_factory():
    with sqlite3.connect(':memory:') as conn:
        decisions.install(conn)
        event = decisions.save(conn, row(), [position()])
        assert decisions.load(conn, 'dialogue')[7]['id'] == 7
        assert decisions.history(conn, 'dialogue', 7)[0]['event_id'] == event


def test_migrate_prefix_and_keep_manual_id_on_candidate_change(conn):
    line = row()
    decisions.save(conn, line, [position()])
    record = decisions.load(conn, 'dialogue')[7]
    updated = row(original='Yesterday, Alice and May.', unresolved_spans=[
        dict(start=11, end=16, effective_candidates=['2']),
    ])
    [current] = decisions.reconcile(record, updated, {'1': 'Alice', '2': 'Other'})
    assert (current['start'], current['end'], current['decision'], current['id']) == (11, 16, 'bind', 1)
    assert current['candidates'] == [2]
    assert current['occurrence_id'] == 'alice'
    assert decisions.load(conn, 'dialogue')[7] == record


def test_repeated_names_use_full_text_ordinal_and_distinct_context(conn):
    line = row(original='May I speak to May in May?', raw='我可以在五月和梅谈谈吗？')
    last = position(
        occurrence_id='month', source='May', start=22, end=25, source_n=3,
        decision='ordinary', id=0, target='', excluded=True,
    )
    person = position(
        occurrence_id='person', source='May', start=15, end=18, source_n=2, id=2, target='梅',
    )
    decisions.save(conn, line, [person, last])
    record = decisions.load(conn, 'dialogue')[7]
    current = decisions.reconcile(record, dict(line, original='Hey! ' + line['original']), {2: 'May'})
    assert [(item['source_n'], item['start'], item['decision']) for item in current] == [
        (2, 20, 'bind'), (3, 27, 'ordinary'),
    ]
    changed = dict(line, original='May! ' + line['original'])
    for item in decisions.reconcile(record, changed, {2: 'May'}):
        assert (item['decision'], item['review_scope'], item['review_reason']) == (
            'pending', 'source', 'source_changed',
        )
        assert (item['start'], item['end'], item['source_n'], item['id']) == (-1, -1, 0, 0)


@pytest.mark.parametrize('new_text', ['Malice and May.', 'XAlice and May.', '[Alice] and May.'])
def test_unsafe_source_migration_requires_recheck(conn, new_text):
    decisions.save(conn, row(), [position()])
    [current] = decisions.reconcile(
        decisions.load(conn, 'dialogue')[7], row(original=new_text), {1: 'Alice'},
    )
    assert current['review_scope'] == 'source'
    assert current['start'] == -1
    assert current['target'] == ''


@pytest.mark.parametrize('change', [
    {'tl_language': 'french'}, {'file': 'other.rpy'}, {'tl_seq': 4}, {'id': 8},
])
def test_row_context_isolation(conn, change):
    decisions.save(conn, row(), [position()])
    [current] = decisions.reconcile(decisions.load(conn, 'dialogue')[7], row(**change), {1: 'Alice'})
    assert current['review_reason'] == 'row_context_changed'
    assert current['id'] == 0


@pytest.mark.parametrize(('decision', 'target'), [
    ('bind', '爱丽丝'), ('omitted', ''), ('pronoun', ''),
])
def test_translation_change_keeps_identity_and_invalidates_alignment(conn, decision, target):
    decisions.save(conn, row(), [position(decision=decision, target=target)])
    latest = row(raw='爱丽丝来了。')
    [current] = decisions.reconcile(decisions.load(conn, 'dialogue')[7], latest, {1: 'Alice'})
    assert current['decision'] == 'pending'
    assert current['previous_decision'] == decision
    assert current['review_scope'] == 'target'
    assert current['id'] == 1
    assert current['target'] == ''
    decisions.save(conn, latest, [current])
    record = decisions.load(conn, 'dialogue')[7]
    assert record['positions'][0]['decision'] == 'bind'
    assert decisions.reconcile(record, latest, {1: 'Alice'})[0]['review_reason'] == 'target_unresolved'


def test_untranslated_source_only_binding_and_translation_status_change(conn):
    untranslated = row(raw='爱丽丝和梅。', is_translated=False)
    decisions.save(conn, untranslated, [position(target='')])
    record = decisions.load(conn, 'dialogue')[7]
    assert decisions.reconcile(record, untranslated, {1: 'Alice'})[0]['decision'] == 'bind'
    [current] = decisions.reconcile(record, row(is_translated=True), {1: 'Alice'})
    assert current['review_scope'] == 'target'


def test_unconfirmed_target_pending_cannot_create_a_source_binding(conn):
    pending = position(decision='pending', review_scope='target', target='')
    assert decisions.save(conn, row(), [pending]) is None
    assert decisions.load(conn, 'dialogue') == {}
    decisions.save(conn, row(), [position()])
    assert decisions.save(conn, row(), [dict(pending, id=2)]) is None
    assert decisions.load(conn, 'dialogue')[7]['positions'][0]['id'] == 1


@pytest.mark.parametrize('names', [
    {}, SimpleNamespace(names={'1': 'Alice', '2': 'Other'}, resolve_id=lambda role_id: '2'),
])
def test_missing_or_merged_identity_cannot_render(conn, names):
    decisions.save(conn, row(), [position(override=True)])
    [current] = decisions.reconcile(decisions.load(conn, 'dialogue')[7], row(), names)
    assert (current['decision'], current['review_scope'], current['id'], current['previous_id']) == (
        'pending', 'identity', 0, 1,
    )
    assert current['start'] == 0
    assert current['target'] == ''


@pytest.mark.parametrize(('line', 'item'), [
    (row(original='[Alice] Alice'), position(start=1, end=6)),
    (row(original='Alice\u0301'), position()),
    (row(), position(source_n=2)),
    (row(), position(start=1)),
    (row(), position(target='丽丝', target_n=2)),
    (row(raw='Malice'), position(target='alice')),
    (row(), position(decision='bind', id=0)),
    (row(), position(override='true')),
    (row(), position(evidence='unrecognised')),
])
def test_reject_invalid_positions_without_history_write(conn, line, item):
    with pytest.raises(ValueError):
        decisions.save(conn, line, [item])
    assert decisions.history(conn, 'dialogue', 7) == []


def test_shared_target_only_for_same_role_and_alignment(conn):
    line = row(original='Alice met Alice.', raw='爱丽丝见面了。')
    first = position()
    second = position(occurrence_id='second', start=10, end=15, source_n=2)
    decisions.save(conn, line, [second, first])
    assert [p['occurrence_id'] for p in decisions.load(conn, 'dialogue')[7]['positions']] == [
        'alice', 'second',
    ]
    with pytest.raises(ValueError, match='不同角色'):
        decisions.save(conn, line, [first, dict(second, id=2)])
    with pytest.raises(ValueError, match='原文人名范围重叠'):
        decisions.save(conn, line, [first, dict(first, occurrence_id='overlap')])
    assert len(decisions.history(conn, 'dialogue', 7)) == 1


def test_rollback_uses_history_and_validates_text_and_event(conn):
    save_event = decisions.save(conn, row(), [position()])
    reset_event = decisions.save(conn, row(), [])
    with pytest.raises(ValueError, match='历史已变化'):
        decisions.rollback(conn, row(), {1: 'Alice'}, event_id=save_event)
    with pytest.raises(ValueError, match='重新审查'):
        decisions.rollback(conn, row(raw='她来了。'), {1: 'Alice'}, event_id=reset_event)
    undo_event = decisions.rollback(conn, row(original='Hey, Alice and May.'), {1: 'Alice'}, event_id=reset_event)
    records = decisions.history(conn, 'dialogue', 7)
    assert [e['event_id'] for e in records] == [undo_event, reset_event, save_event]
    assert records[0]['action'] == 'rollback'
    assert records[0]['after']['positions'][0]['start'] == 5


def test_remap_handles_swaps_reused_ids_cleared_streams_and_kind_isolation(conn):
    first = decisions.save(conn, row(id=7), [position(reason='seven')])
    second = decisions.save(conn, row(id=8), [position(reason='eight')])
    dropped = decisions.save(conn, row(id=9), [position(reason='nine')])
    decisions.save(conn, row(id=10), [position(reason='ten')])
    cleared = decisions.save(conn, row(id=10), [])
    decisions.save(conn, row(kind='ui', id=7), [position(reason='ui')])
    conn.commit()

    decisions.remap(conn, 'dialogue', {7: 8, 8: 7, 10: 9})
    assert decisions.load(conn, 'dialogue')[7]['positions'][0]['reason'] == 'eight'
    assert decisions.load(conn, 'dialogue')[8]['positions'][0]['reason'] == 'seven'
    assert decisions.load(conn, 'dialogue', [9, 10]) == {}
    assert decisions.history(conn, 'dialogue', 7)[0]['event_id'] == second
    [moved] = decisions.history(conn, 'dialogue', 8)
    assert (moved['event_id'], moved['recorded_row_id'], moved['after']['id']) == (first, 7, 8)
    assert [h['event_id'] for h in decisions.history(conn, 'dialogue', 9)][0] == cleared
    assert all(h['event_id'] != dropped for h in decisions.history(conn, 'dialogue', 9))
    assert decisions.load(conn, 'ui')[7]['positions'][0]['reason'] == 'ui'

    decisions.rollback(conn, row(id=9), {1: 'Alice'}, event_id=cleared)
    assert decisions.load(conn, 'dialogue')[9]['positions'][0]['reason'] == 'ten'
    conn.rollback()
    assert decisions.load(conn, 'dialogue')[9]['positions'][0]['reason'] == 'nine'
    assert decisions.history(conn, 'dialogue', 9)[0]['event_id'] == dropped


def test_remap_without_matches_does_not_reuse_old_history(conn):
    original = decisions.save(conn, row(), [position()])
    with pytest.raises(ValueError, match='每个新行'):
        decisions.remap(conn, 'dialogue', {7: 9, 8: 9})
    assert decisions.history(conn, 'dialogue', 7)[0]['event_id'] == original
    decisions.remap(conn, 'dialogue', {})
    assert decisions.load(conn, 'dialogue') == {}
    assert decisions.history(conn, 'dialogue', 7) == []
    replacement = decisions.save(conn, row(), [position(reason='new logical row')])
    assert [h['event_id'] for h in decisions.history(conn, 'dialogue', 7)] == [replacement]
