"""Integration tests at the same commit boundary used by /review/apply."""
import pytest

from database import ProjectDatabase
from services.name_review import group
from services.name_snapshot import save_scan


@pytest.fixture
def db(tmp_path):
    project = ProjectDatabase(str(tmp_path / 'positions.db'))
    project.insert_dialogues([
        dict(original_text=s, translated_text=t, is_translated=bool(t), file_path='game.rpy', line_number=i)
        for i, (s, t) in enumerate([
            ('Alice and Bob', 'Alicia and Bobby'),
            ('Alice and Bob', ''),
            ('May I speak to May and Alice?', 'Can I speak to Maya and Alicia?'),
            ('Alice saw Bob but Bob ignored Alice', 'Alicia saw Bobby but he ignored her'),
            ('Alice told Alice', 'Alicia spoke'),
        ], 1)])
    project.insert_characters([dict(display_name=n, cn_name=t)
                               for n, t in [('Alice', 'Alicia'), ('Bob', 'Bobby'), ('May', 'Maya')]])
    yield project
    project.close()


def read(db, i=1):
    return db.review_index(True, True)[f'dialogue-{i}']


def submit(db, row, **kwargs):
    return db.apply_reviews([dict(key=row['key'], fingerprint=row['fingerprint'], **kwargs)], True, True)


@pytest.mark.parametrize('index', [1, 2])
def test_partial_reopen_then_finish(db, index):
    save_scan(db)
    r = read(db, index)
    with pytest.raises(ValueError, match='Bob'):
        submit(db, r, links=r['links'][:1])
    assert not db.name_decision_history('dialogue', index)
    submit(db, r, links=r['links'][:1], partial_save=True)
    db.close()
    db.connect()
    r = read(db, index)
    assert group(r) == 'check' and r['status'] == 'partial'
    a, b = r['positions']
    assert a['origin'] == 'manual' and a['decision'] == 'bind'
    assert b['decision'] == 'deferred'
    submit(db, r, positions=[a, dict(b, id=2, decision='bind', target='Bobby' if index == 1 else '')])
    assert group(read(db, index)) == 'done'
    events = db.name_decision_history('dialogue', index)
    assert len(events) == 2
    with pytest.raises(ValueError):
        submit(db, read(db, index), restore_event=events[1]['event_id'])
    submit(db, read(db, index), restore_event=events[0]['event_id'])
    assert group(read(db, index)) == 'check'


def test_exceptions_use_server_candidates(db):
    r = read(db)
    a, b = r['positions']
    wrong = dict(a, id=2, candidates=[2])
    with pytest.raises(ValueError, match='覆盖'):
        submit(db, r, positions=[wrong, b])
    submit(db, r, positions=[dict(wrong, override=True), b])
    assert db.get_dialogue(1)['translated_text'] == 'Bobby and Bobby'
    r = read(db, 3)
    aux, may, alice = r['positions']
    assert aux['excluded'] and may['source_n'] == 2
    with pytest.raises(ValueError, match='覆盖'):
        submit(db, r, positions=[dict(aux, excluded=False, decision='bind', id=3, target='Maya'),
                                 dict(may, decision='ordinary'), alice])
    submit(db, r, positions=[aux, dict(may, decision='bind', id=3, target='Maya'), alice])
    assert read(db, 3)['_src_template'] == 'May I speak to @@RTN3@@ and @@RTN1@@?'


def test_pronoun_and_shared_target(db):
    r = read(db, 4)
    positions = [dict(p, decision=decision, target=target)
                 for p, (decision, target) in zip(r['positions'], [
                     ('bind', 'Alicia'), ('bind', 'Bobby'), ('pronoun', 'he'), ('omitted', '')])]
    submit(db, r, positions=positions)
    assert read(db, 4)['_dst_template'] == '@@RTN1@@ saw @@RTN2@@ but he ignored her'
    assert read(db, 4)['_src_template'].count('@@RTN') == 4
    assert read(db, 4)['positions'][2]['target'] == 'he'
    r = read(db, 5)
    submit(db, r, positions=[dict(p, decision='bind', target='Alicia') for p in r['positions']])
    assert read(db, 5)['_dst_template'] == '@@RTN1@@ spoke'
    db.check_name_templates()


def test_new_translation_rechecks_and_remaps_history(db):
    r = read(db)
    submit(db, r, positions=r['positions'])
    db.update_dialogue(1, 'Alicia spoke to Robert')
    assert group(read(db)) == 'check'
    items = db.get_all_dialogues()
    db.snapshot_templates('dialogues', items)
    ids = db.replace_dialogues(items[::-1])
    assert len(db.name_decision_history('dialogue', ids[-1])) == 1
    assert not db.name_decision_history('dialogue', ids[0])
    assert group(read(db, ids[-1])) == 'check'


def test_batch_conflict_rolls_back_history(db):
    r, bad = read(db), read(db, 2)
    with pytest.raises(ValueError):
        db.apply_reviews([r, dict(key=bad['key'], fingerprint='old', links=bad['links'])], True, True)
    assert not db.name_decision_history('dialogue', 1)
    assert group(read(db)) == 'ready'


def test_layer_metadata_invalidates_saved_index(db):
    db._conn.execute("UPDATE dialogues SET tl_language=CASE WHEN id=2 THEN 'French' ELSE 'chinese' END")
    db._conn.commit()
    db.set_meta('tl_target_language', 'chinese')
    save_scan(db)
    assert 'dialogue-2' not in db.review_index(True, True)
    db.set_meta('tl_target_language', 'French')
    assert list(db.review_index(True, True)) == ['dialogue-2']
    db.close()
    db.connect()
    assert list(db.review_index(True, True)) == ['dialogue-2']


def test_partial_identity_preserved_in_translation_and_refresh(db):
    row = read(db, 2)
    a, b = row['positions']
    submit(db, row, positions=[dict(a, decision='ordinary'), dict(b, decision='deferred')],
           partial_save=True)
    db.refresh_name_sources()
    assert db.approved_names('dialogue', [2]) == {2: ''}
    assert group(read(db, 2)) == 'check'
    # A change to an ordinary/deferred decision may leave both templates unchanged.
    old = read(db, 2)
    submit(db, old, positions=[dict(a, decision='deferred'), dict(b, decision='ordinary')],
           partial_save=True)
    assert db.verify_review_rows_unchanged([(old, {})])[1] == 1


def test_legacy_preserves_original_ids_and_reports_holes(db):
    db._conn.execute("""UPDATE dialogues SET original_template='@@RTN2@@ and Bob',
                       translated_template='@@RTN2@@ and Bobby', name_reviewed=1 WHERE id=1""")
    db._conn.commit()
    r = read(db)
    assert 'legacy_coverage' in r['reason_codes']
    a, b = r['positions']
    assert (a['id'], a['target'], a['origin']) == (2, 'Alicia', 'legacy')
    assert b['decision'] == 'pending'
    assert save_scan(db)['historical_risk'] >= 1
    assert not db.name_decision_history('dialogue', 1)


def test_no_history_autobind_over_partial_decisions(db):
    r = read(db)
    a, b = r['positions']
    submit(db, r, positions=[dict(a, decision='ordinary'), dict(b, decision='deferred')],
           partial_save=True)
    preview = db.bind_history()
    db.bind_history(preview['digest'])
    assert not read(db)['_dst_template']
    assert read(db)['positions'][0]['decision'] == 'ordinary'


def test_save_after_translation_edit_keeps_source_identity(db):
    r = read(db)
    submit(db, r, positions=r['positions'])
    db.update_dialogue(1, 'Alicia and Robert')
    r = read(db)
    a, b = r['positions']
    assert b['review_scope'] == 'target'
    submit(db, r, positions=[dict(a, decision='bind', target='Alicia'), b], partial_save=True)
    fresh = read(db)
    assert fresh['_src_template'] == '@@RTN1@@ and @@RTN2@@'
    assert fresh['_dst_template'] == '@@RTN1@@ and Robert'
    assert fresh['positions'][1]['id'] == 2
    assert fresh['positions'][1]['decision'] == 'pending'


def test_archive_detaches_and_restores_position_stream(db):
    from services.tl_layer_isolation import (
        apply_layer_archive, apply_layer_restore, preview_layer_archive, preview_layer_restore,
    )
    db._conn.execute("UPDATE dialogues SET tl_language=CASE WHEN id=2 THEN 'French' ELSE 'chinese' END")
    db._conn.commit()
    db.set_meta('tl_target_language', 'French')
    row = read(db, 2)
    submit(db, row, links=row['links'][:1], partial_save=True)
    events = db.name_decision_history('dialogue', 2)
    db.set_meta('tl_target_language', 'chinese')
    preview = preview_layer_archive(db)
    assert preview['archive_manual_or_bound'] == 1
    batch = apply_layer_archive(db, preview['digest'])['batch_id']
    assert db.name_decision_history('dialogue', 2) == []
    apply_layer_restore(db, batch, preview_layer_restore(db, batch)['digest'])
    assert db.name_decision_history('dialogue', 2) == events
