import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from database import ProjectDatabase
from services.name_auto_apply import apply_verified, capture_action, undo_batch
from services.name_discovery import process as process_discovery_name
from services.name_policy import apply_policy_changes, preview_policy_changes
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


def _job():
    return Mock()


def _link(cid, source, target):
    return dict(id=cid, source=source, source_n=1, target=target, target_n=1)


def _cache(db, targets, answers):
    result = review_targets(
        db, _translator(answers), targets, _job(), mode='smart', return_failures=True,
    )
    assert result['failed'] == 0


@pytest.fixture
def db(tmp_path):
    project = ProjectDatabase(str(tmp_path / 'auto.db'))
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
    yield project
    project.close()


def _target(db, key):
    return db.review_index(True, True)[key]


def _state(db, row_id):
    return tuple(db._conn.execute(
        'SELECT name_reviewed,original_template,translated_template '
        'FROM dialogues WHERE id=?', (row_id,),
    ).fetchone())


def test_apply_high_confidence_and_undo_survives_reconnect(db):
    targets = [_target(db, f'dialogue-{index}') for index in range(1, 5)]
    _cache(db, targets, {
        'dialogue-1': dict(status='bind', confidence='high', links=[
            _link(1, 'Alice', '爱丽丝'), _link(2, 'May', '梅'),
        ]),
        'dialogue-2': dict(status='ordinary', confidence='high', links=[]),
        'dialogue-3': dict(status='omit', confidence='high', links=[]),
        'dialogue-4': dict(status='bind', confidence='high', links=[
            _link(2, 'May', '梅'),
        ]),
    })
    before = [_state(db, index) for index in range(1, 5)]

    assert apply_verified(db, targets, lambda: None, 'batch-high') == dict(
        applied=4, skipped_apply=0,
    )
    rows = [_state(db, index) for index in range(1, 5)]
    assert [row[0] for row in rows] == [1, -1, -1, 1]
    assert '@@RTN1@@' in rows[0][1]
    assert '@@RTN2@@' in rows[0][2]
    assert rows[3][2] == '@@RTN2@@等待。'

    path = db.db_path
    db.close()
    reopened = ProjectDatabase(str(path))
    try:
        assert undo_batch(reopened, 'batch-high') == dict(restored=4, conflicts=0)
        restored = [_state(reopened, index) for index in range(1, 5)]
        assert restored == before
        assert all(not reopened.name_decision_history('dialogue', i) for i in range(1, 5))
        assert undo_batch(reopened, 'batch-high') == dict(restored=0, conflicts=0)
    finally:
        reopened.close()


def test_low_confidence_manual_stale_and_guard_are_never_applied(db):
    targets = [_target(db, f'dialogue-{index}') for index in range(1, 5)]
    _cache(db, targets, {
        'dialogue-1': dict(status='ordinary', confidence='high', links=[]),
        'dialogue-2': dict(status='ordinary', confidence='low', links=[]),
        'dialogue-3': dict(status='ordinary', confidence='high', links=[]),
        'dialogue-4': dict(status='bind', confidence='high', links=[
            _link(2, 'May', '梅'),
        ]),
    })

    denied = Mock()
    denied.assert_not_called()

    def guard():
        raise RuntimeError('scope changed')

    with pytest.raises(RuntimeError, match='scope changed'):
        apply_verified(db, targets[:1], guard, 'batch-guard')
    assert _state(db, 1)[0] == 0

    # Manual ignore after caching, and a literal edit after caching, both win.
    db.apply_reviews([dict(
        key=targets[2]['key'], fingerprint=targets[2]['fingerprint'], ignore=True,
    )], True, True)
    db.update_dialogue(4, '已经被用户修改')

    assert apply_verified(db, targets, lambda: None, 'batch-filtered') == dict(
        applied=1, skipped_apply=3,
    )
    assert _state(db, 1)[0] == 1
    assert _state(db, 2)[0] == 0
    assert _state(db, 3)[0] == -1
    assert _state(db, 4)[0] == 0


def test_target_key_scope_and_original_positions_are_checked(db):
    first, second = _target(db, 'dialogue-1'), _target(db, 'dialogue-2')
    _cache(db, [first, second], {
        'dialogue-1': dict(status='ordinary', confidence='high', links=[]),
        'dialogue-2': dict(status='ordinary', confidence='high', links=[]),
    })

    tampered = dict(second)
    tampered['positions'] = [dict(second['positions'][0], decision='bind', id=2)]
    wrong_key = dict(first, key='dialogue-2')
    # Passing only dialogue-1 plus a stale-position copy of dialogue-2 must not
    # touch dialogue-2 even though its valid high-confidence cache exists.
    result = apply_verified(db, [first, tampered, wrong_key, first], lambda: None, 'scoped')
    assert result == dict(applied=1, skipped_apply=3)
    assert _state(db, 1)[0] == 1
    assert _state(db, 2)[0] == 0
    assert undo_batch(db, 'scoped') == dict(restored=1, conflicts=0)
    assert _state(db, 1)[0] == 0
    assert _state(db, 2)[0] == 0


def test_undo_preserves_later_edit_and_restores_unrelated_rows(db):
    targets = [_target(db, 'dialogue-1'), _target(db, 'dialogue-2')]
    _cache(db, targets, {
        'dialogue-1': dict(status='ordinary', confidence='high', links=[]),
        'dialogue-2': dict(status='ordinary', confidence='high', links=[]),
    })
    assert apply_verified(db, targets, None, 'batch-conflict') == dict(
        applied=2, skipped_apply=0,
    )
    db.update_dialogue(1, '后来人工改写')
    edited = _state(db, 1)
    edited_text = db.get_dialogue(1)['translated_text']

    assert undo_batch(db, 'batch-conflict') == dict(restored=1, conflicts=1)
    assert _state(db, 1) == edited
    assert db.get_dialogue(1)['translated_text'] == edited_text
    assert _state(db, 2)[0] == 0
    assert _state(db, 2)[1] == ''
    assert undo_batch(db, 'batch-conflict') == dict(restored=0, conflicts=1)


def test_capture_action_records_existing_character_policy_alias_and_discovery_tx(db):
    operations = [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}]
    with capture_action(db, 'batch-advice', 'advice'):
        db.insert_characters([dict(display_name='Advice', cn_name='建议')])
        db.set_name_surface_form(1, 'Ali', lang='en', form_type='alias')
        assert process_discovery_name(db, 'Mystery', 'add')['created'] is True
        assert process_discovery_name(db, 'Relic', 'to-glossary')['created'] is True
        preview = preview_policy_changes(db, operations)
        assert preview['can_apply'] is True
        apply_policy_changes(db, operations, preview['digest'])

    assert [row['display_name'] for row in db.get_characters()] == [
        'Alice', 'May', 'Advice', 'Mystery',
    ]
    assert any(row['surface_form'] == 'Ali' for row in db.get_name_surface_forms())
    assert [row['norm_word'] for row in db.get_dismissed_discovery_words()] == ['relic']
    assert [row['en_term'] for row in db._conn.execute('SELECT en_term FROM glossary')] == ['Relic']
    assert db._conn.execute('SELECT COUNT(*) FROM name_discovery_actions').fetchone()[0] == 2
    assert db.get_name_policy_meta()['revision'] == 2
    assert db.get_name_mention_policies()

    result = undo_batch(db, 'batch-advice')
    assert result == dict(restored=1, conflicts=0)
    assert [row['display_name'] for row in db.get_characters()] == ['Alice', 'May']
    assert db.get_name_surface_forms() == []
    assert db.get_dismissed_discovery_words() == []
    assert db._conn.execute('SELECT COUNT(*) FROM glossary').fetchone()[0] == 0
    assert db._conn.execute('SELECT COUNT(*) FROM name_discovery_actions').fetchone()[0] == 0
    assert db.get_name_mention_policies() == []
    assert db.get_name_policy_meta()['revision'] == 1
    assert undo_batch(db, 'batch-advice') == dict(restored=0, conflicts=0)


def test_capture_deltas_commit_and_rollback_with_business_transaction(db):
    with pytest.raises(RuntimeError, match='abort business write'):
        with capture_action(db, 'batch-rollback', 'advice'):
            with db.exclusive_transaction() as conn:
                conn.execute("UPDATE characters SET cn_name='Changed' WHERE id=1")
                assert conn.execute(
                    'SELECT COUNT(*) FROM name_auto_apply_deltas WHERE batch_id=?',
                    ('batch-rollback',),
                ).fetchone()[0] == 1
                raise RuntimeError('abort business write')

    assert db.get_characters()[0]['cn_name'] == '爱丽丝'
    assert db._conn.execute(
        'SELECT COUNT(*) FROM name_auto_apply_deltas WHERE batch_id=?',
        ('batch-rollback',),
    ).fetchone()[0] == 0
    assert undo_batch(db, 'batch-rollback') == dict(restored=0, conflicts=0)


def test_sentence_apply_and_project_capture_share_one_batch_undo(db):
    target = _target(db, 'dialogue-2')
    _cache(db, [target], {
        'dialogue-2': dict(status='ordinary', confidence='high', links=[]),
    })
    assert apply_verified(db, [target], None, 'mixed-batch') == dict(
        applied=1, skipped_apply=0,
    )
    with capture_action(db, 'mixed-batch', 'advice'):
        db.insert_characters([dict(display_name='Captured', cn_name='捕获')])

    assert _state(db, 2)[0] == -1
    assert [row['display_name'] for row in db.get_characters()] == [
        'Alice', 'May', 'Captured',
    ]
    assert undo_batch(db, 'mixed-batch') == dict(restored=2, conflicts=0)
    assert _state(db, 2)[0] == 0
    assert [row['display_name'] for row in db.get_characters()] == ['Alice', 'May']


def test_capture_handles_replace_updates_and_blocks_conflicting_action(db):
    db.set_name_surface_form(1, 'Ali', lang='en', form_type='alias', custom_cn_name='旧写法')
    db.add_glossary_term('Relic', '旧术语')
    old_alias = db.get_name_surface_forms()
    old_term = db.get_glossary_term('Relic')

    with capture_action(db, 'replace-action', 'advice'):
        db.set_name_surface_form(1, 'Ali', lang='en', form_type='alias',
                                 custom_cn_name='新写法', auto_link=False)
        db.add_glossary_term('Relic', '新术语')
    assert db.get_name_surface_forms()[0]['custom_cn_name'] == '新写法'
    assert db.get_glossary_term('Relic')['cn_term'] == '新术语'

    assert undo_batch(db, 'replace-action') == dict(restored=1, conflicts=0)
    assert db.get_name_surface_forms() == old_alias
    assert db.get_glossary_term('Relic') == old_term

    with capture_action(db, 'replace-conflict', 'advice'):
        db.set_name_surface_form(1, 'Ali', lang='en', form_type='alias',
                                 custom_cn_name='批次内写法', auto_link=False)
    # A later replacement must stay untouched, including the old row captured
    # from the in-batch REPLACE operation.
    db.set_name_surface_form(1, 'Ali', lang='en', form_type='alias',
                             custom_cn_name='后续写法', auto_link=False)
    assert undo_batch(db, 'replace-conflict') == dict(restored=0, conflicts=1)
    forms = db.get_name_surface_forms()
    assert len(forms) == 1 and forms[0]['custom_cn_name'] == '后续写法'


def test_undo_does_not_delete_newly_referenced_character(db):
    with capture_action(db, 'batch-new-person'):
        db.insert_characters([dict(display_name='Eliza', cn_name='伊莱扎')])
    cid = next(c['id'] for c in db.get_characters() if c['display_name'] == 'Eliza')
    db.set_name_surface_form(cid, 'Lizzy', lang='en', form_type='alias')
    assert undo_batch(db, 'batch-new-person') == dict(restored=0, conflicts=1)
    assert any(c['id'] == cid for c in db.get_characters())
