"""Production-realistic flow tests for name_auto_apply capture, undo, and verified apply."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from database import ProjectDatabase
from services.name_auto_apply import (
    _actionable_payload,
    _batch_id,
    _review_change,
    _select_row,
    _table_columns,
    apply_verified,
    capture_action,
    install_undo_tables,
    undo_batch,
)
from services.name_review import review_targets


def _translator(answers):
    translator = Mock()
    translator.config = SimpleNamespace(
        config_name='test', provider='mock', model='review', thinking='default',
    )
    translator.last_response_meta = {}

    def analyze(prompt, **_kwargs):
        rows = json.loads(prompt.splitlines()[-1])
        return json.dumps([
            dict(key=row['key'], **answers[row['key']])
            for row in rows if row['key'] in answers
        ])

    translator.analyze_text.side_effect = analyze
    return translator


def _link(cid, source, target):
    return dict(id=cid, source=source, source_n=1, target=target, target_n=1)


def _cache(db, targets, answers):
    result = review_targets(
        db, _translator(answers), targets, Mock(), mode='smart', return_failures=True,
    )
    assert result['failed'] == 0


def _target(db, key):
    return db.review_index(True, True)[key]


def _state(db, row_id, table='dialogues'):
    return tuple(db._conn.execute(
        f'SELECT name_reviewed,original_template,translated_template FROM {table} WHERE id=?',
        (row_id,),
    ).fetchone())


@pytest.fixture
def db(tmp_path):
    project = ProjectDatabase(str(tmp_path / 'policy_auto.db'))
    project.insert_characters([
        dict(display_name='Alice', cn_name='爱丽丝'),
        dict(display_name='May', cn_name='梅'),
    ])
    project.insert_dialogues([
        dict(original_text='Hi Alice and May', translated_text='你好爱丽丝和梅', is_translated=True),
        dict(original_text='May I?', translated_text='梅吗？', is_translated=True),
        dict(original_text='May smiled.', translated_text='她笑了。', is_translated=True),
        dict(original_text='May waits.', translated_text='梅等待。', is_translated=True),
    ])
    project.insert_ui_texts([
        dict(original_text='Alice Profile', translated_text='爱丽丝资料', is_translated=True),
    ])
    yield project
    project.close()


def test_batch_id_and_table_validation_guards(db):
    with pytest.raises(ValueError, match='批次编号不能为空'):
        apply_verified(db, [], None, '   ')
    with pytest.raises(ValueError, match='批次编号过长'):
        undo_batch(db, 'b' * 201)
    assert apply_verified(db, [], None, 'empty-ok') == dict(applied=0, skipped_apply=0)

    with pytest.raises(ValueError, match='不支持捕获数据表'):
        with capture_action(db, 'bad-table', tables='not_allowed'):
            pass
    with pytest.raises(ValueError, match='不支持捕获数据表'):
        _table_columns(db._conn, 'sqlite_master')
    with pytest.raises(ValueError, match='缺少数据表主键'):
        _select_row(db._conn, 'characters', {})

    # Single-table iterable parameter is accepted when it is in CAPTURE_TABLES.
    with capture_action(db, 'single-table-list', tables=['glossary']) as handle:
        db.add_glossary_term('Guild', '公会')
    assert handle.recorded == 1
    assert undo_batch(db, 'single-table-list') == dict(restored=1, conflicts=0)
    assert db.get_glossary_term('Guild') is None

    # Appending to an already-undone batch must be rejected.
    with pytest.raises(ValueError, match='已经撤销'):
        with capture_action(db, 'single-table-list'):
            pass


def test_capture_action_single_table_string(db):
    with capture_action(db, 'single-table-str-repro', tables='glossary') as handle:
        db.add_glossary_term('ReproTerm', '复现术语')
    assert handle.recorded == 1
    assert undo_batch(db, 'single-table-str-repro') == dict(restored=1, conflicts=0)
    assert db.get_glossary_term('ReproTerm') is None


def test_lazy_connect_on_capture_and_undo(tmp_path):
    project = ProjectDatabase(str(tmp_path / 'lazy.db'))
    project.connect()
    project.insert_characters([dict(display_name='Vera', cn_name='薇拉')])
    project.close()

    # Re-instantiate without calling connect() first.
    lazy_capture = ProjectDatabase(str(tmp_path / 'lazy.db'))
    try:
        assert lazy_capture._conn is None
        with capture_action(lazy_capture, 'lazy-batch'):
            lazy_capture.add_glossary_term('Compass', '罗盘')
        assert lazy_capture.get_glossary_term('Compass')['cn_term'] == '罗盘'
    finally:
        lazy_capture.close()

    lazy_undo = ProjectDatabase(str(tmp_path / 'lazy.db'))
    try:
        assert lazy_undo._conn is None
        assert undo_batch(lazy_undo, 'lazy-batch') == dict(restored=1, conflicts=0)
        assert lazy_undo.get_glossary_term('Compass') is None
    finally:
        lazy_undo.close()


def test_capture_ignores_net_noop_and_handles_missing_group_key_and_pk_change(db):
    # Insert then delete the same row inside one capture -> net no-op.
    with capture_action(db, 'net-noop', tables=['glossary']) as handle:
        db.add_glossary_term('Temp', '临时')
        db._conn.execute("DELETE FROM glossary WHERE en_term='Temp'")
        db._conn.commit()
    assert handle.recorded >= 2
    assert undo_batch(db, 'net-noop') == dict(restored=0, conflicts=0)

    # Synthetic delta with NULL group_key and a primary-key change (old_id != new_id).
    with capture_action(db, 'pk-change', tables=['glossary']):
        db.add_glossary_term('OldKey', '旧键')
    with db.exclusive_transaction() as tx:
        old_row = dict(tx.execute("SELECT * FROM glossary WHERE en_term='OldKey'").fetchone())
        tx.execute("UPDATE glossary SET en_term='NewKey' WHERE en_term='OldKey'")
        new_row = dict(tx.execute("SELECT * FROM glossary WHERE en_term='NewKey'").fetchone())
        tx.execute(
            'INSERT INTO name_auto_apply_deltas '
            '(capture_token,batch_id,group_key,table_name,old_row,new_row) '
            'VALUES (?,?,NULL,?,?,?)',
            ('manual-tok', 'pk-change', 'glossary',
             json.dumps(old_row, ensure_ascii=False),
             json.dumps(new_row, ensure_ascii=False)),
        )
    # Undo restores both the synthetic PK move and the original insert.
    result = undo_batch(db, 'pk-change')
    assert result['conflicts'] == 0
    assert result['restored'] >= 1
    assert db.get_glossary_term('OldKey') is None
    assert db.get_glossary_term('NewKey') is None


def test_partial_undo_skips_already_restored_group_on_retry(db):
    targets = [_target(db, 'dialogue-2'), _target(db, 'dialogue-3')]
    _cache(db, targets, {
        'dialogue-2': dict(status='ordinary', confidence='high', links=[]),
        'dialogue-3': dict(status='omit', confidence='high', links=[]),
    })
    assert apply_verified(db, targets, None, 'partial-batch') == dict(applied=2, skipped_apply=0)
    # Edit dialogue-2 so undo becomes partial (dialogue-3 restored, dialogue-2 conflicted).
    db.update_dialogue(2, '人工改写保留')
    assert undo_batch(db, 'partial-batch') == dict(restored=1, conflicts=1)
    assert _state(db, 3)[0] == 0
    # Conflicted row keeps its ignored state (-1) and edited translation.
    assert _state(db, 2)[0] == -1

    # Retrying undo skips already-restored dialogue-3 and keeps dialogue-2 as conflict.
    assert undo_batch(db, 'partial-batch') == dict(restored=0, conflicts=1)


def test_undo_blocks_unsupported_table_delta_safely(db):
    install_undo_tables(db._conn)
    with db.exclusive_transaction() as tx:
        tx.execute(
            'INSERT INTO name_auto_apply_batches (batch_id,kind,created_at,status,updated_at) '
            "VALUES ('bad-delta','advice','2026-01-01T00:00:00+00:00','applied','2026-01-01T00:00:00+00:00')"
        )
        tx.execute(
            'INSERT INTO name_auto_apply_captures (capture_token,batch_id,kind,strategy,created_at) '
            "VALUES ('tok-bad','bad-delta','advice','row','2026-01-01T00:00:00+00:00')"
        )
        tx.execute(
            'INSERT INTO name_auto_apply_deltas '
            '(capture_token,batch_id,group_key,table_name,old_row,new_row) '
            "VALUES ('tok-bad','bad-delta','g1','sqlite_master',NULL,'{\"name\":\"x\"}')"
        )
    with pytest.raises(ValueError, match='不支持捕获数据表'):
        undo_batch(db, 'bad-delta')


def test_undo_protects_new_character_referenced_by_dialogue_template(db):
    with capture_action(db, 'new-char-ref'):
        db.insert_characters([dict(display_name='Nora', cn_name='诺拉')])
    cid = next(c['id'] for c in db.get_characters() if c['display_name'] == 'Nora')
    db._conn.execute(
        'UPDATE dialogues SET original_template=? WHERE id=1',
        (f'Hi @@RTN{cid}@@',),
    )
    db._conn.commit()
    assert undo_batch(db, 'new-char-ref') == dict(restored=0, conflicts=1)
    assert any(c['id'] == cid for c in db.get_characters())


def test_apply_verified_ui_text_and_undo_review_groups(db):
    ui_target = _target(db, 'ui-1')
    _cache(db, [ui_target], {
        'ui-1': dict(status='bind', confidence='high', links=[
            _link(1, 'Alice', '爱丽丝'),
        ]),
    })
    assert apply_verified(db, [ui_target], None, 'ui-batch') == dict(applied=1, skipped_apply=0)
    assert '@@RTN1@@' in _state(db, 1, table='ui_texts')[2]
    assert undo_batch(db, 'ui-batch') == dict(restored=1, conflicts=0)
    assert _state(db, 1, table='ui_texts')[0] == 0


def test_apply_verified_filters_malformed_policy_sig_and_manual_lock(db):
    t1 = _target(db, 'dialogue-1')
    t2 = _target(db, 'dialogue-2')
    t4 = _target(db, 'dialogue-4')
    _cache(db, [t1, t2, t4], {
        'dialogue-1': dict(status='bind', confidence='high', links=[
            _link(1, 'Alice', '爱丽丝'), _link(2, 'May', '梅'),
        ]),
        'dialogue-2': dict(status='ordinary', confidence='high', links=[]),
        'dialogue-4': dict(status='bind', confidence='high', links=[
            _link(2, 'May', '梅'),
        ]),
    })

    bad_policy = dict(t2, _policy_sig='stale-sig')
    bad_positions = dict(t4, positions='not-a-list')
    result = apply_verified(
        db,
        ['not-a-dict', {'key': 123}, bad_policy, bad_positions, t1],
        None,
        'filter-batch',
    )
    assert result == dict(applied=1, skipped_apply=4)
    assert _state(db, 1)[0] == 1
    assert _state(db, 2)[0] == 0
    assert _state(db, 4)[0] == 0

    # Corrupt cache JSON on dialogue-2 must be skipped safely.
    db._conn.execute(
        'UPDATE name_review_cache SET result=? WHERE fingerprint=?',
        ('{not-json', t2['ai_key']),
    )
    db._conn.commit()
    assert apply_verified(db, [t2], None, 'corrupt-cache') == dict(applied=0, skipped_apply=1)

    # Scoped cache lookup uses "<ai_key>:<key>".
    scoped_target = dict(t4, _scope_cache=True)
    raw_cache = db._conn.execute(
        'SELECT result FROM name_review_cache WHERE fingerprint=?', (t4['ai_key'],),
    ).fetchone()[0]
    db._conn.execute(
        'INSERT OR REPLACE INTO name_review_cache (fingerprint,result) VALUES (?,?)',
        (f"{t4['ai_key']}:{t4['key']}", raw_cache),
    )
    db._conn.commit()
    assert apply_verified(db, [scoped_target], None, 'scoped-cache') == dict(applied=1, skipped_apply=0)
    assert _state(db, 4)[0] == 1


def test_actionable_payload_and_review_change_reject_unsafe_cases(db):
    cur = _target(db, 'dialogue-1')
    names = db.name_templates()
    assert _actionable_payload('not-dict', cur, names) is False
    assert _actionable_payload({'status': 'unknown'}, cur, names) is False
    assert _actionable_payload({'status': 'partial', 'occurrence_resolved': False}, cur, names) is False
    assert _actionable_payload({'status': 'bind', 'confidence': 'medium', 'cache_tier': 'high'}, cur, names) is False
    assert _actionable_payload({'status': 'bind', 'confidence': 'high', 'cache_tier': 'low'}, cur, names) is False

    # Bind with neither positions nor links returns None instead of empty write.
    empty_cur = dict(cur, positions=[], links=[])
    assert _review_change(empty_cur, {'status': 'bind'}, names) is None

    # Partial status propagates partial_save flag when positions exist.
    partial_cur = dict(cur)
    partial_cur['positions'] = [dict(p) for p in cur['positions']]
    res = _review_change(partial_cur, {'status': 'partial'}, names)
    assert res is None or res.get('partial_save') is True

    # Invalid change raising ValueError inside prepare() returns None.
    broken_cur = dict(cur, positions=[dict(start=-1, end=-1, decision='bind', id=999)])
    assert _review_change(broken_cur, {'status': 'bind'}, names) is None


def test_apply_verified_handles_concurrent_value_error_in_apply_reviews(db, monkeypatch):
    t2 = _target(db, 'dialogue-2')
    _cache(db, [t2], {
        'dialogue-2': dict(status='ordinary', confidence='high', links=[]),
    })

    def fail_apply(*_args, **_kwargs):
        raise ValueError('index invalidated concurrently')

    monkeypatch.setattr(db, 'apply_reviews', fail_apply)
    assert apply_verified(db, [t2], None, 'concurrent-err') == dict(applied=0, skipped_apply=1)
    assert _state(db, 2)[0] == 0
