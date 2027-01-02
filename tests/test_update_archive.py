"""失效译文只能回到同一明确单元，归档与当前译文必须一起提交。"""
import sqlite3
from contextlib import closing

import pytest

from db import ProjectDatabase
from db.snapshot import clone_sqlite_readonly
from services.project_update import merge_translations


def _row(**changes):
    return dict(tl_language='chinese', tl_unit_key='scene-a', character='a',
                original_text='Same line', translated_text='', is_translated=False) | changes


def _update(db, dialogues, ui=()):
    previous = db.get_all_dialogues(), db.get_all_ui_texts()
    db.snapshot_templates('dialogues', previous[0])
    db.snapshot_templates('ui_texts', previous[1])
    merged = merge_translations(
        *previous,
        dict(dialogues=dialogues, ui_texts=ui), archived=db.get_obsolete(for_update=True))
    db.replace_updated_content(merged, None, 'chinese')
    return merged['stats']


def test_screen_dialogue_uses_ui_identity_after_roundtrip(sample_project):
    db = sample_project
    item = _row(tl_file='screens.rpy', tl_identifier='screen_line', character='alice')
    db.replace_dialogues([])
    db.replace_ui_texts([dict(item, translated_text='菜单提示', is_translated=True)])
    _update(db, [])
    _update(db, [], [item])
    assert db.get_all_ui_texts()[0]['translated_text'] == '菜单提示'
    assert not db.get_obsolete()


@pytest.mark.parametrize('ignore', [True, False])
def test_archive_preserves_name_review_and_history(tmp_path, ignore):
    with closing(ProjectDatabase(str(tmp_path / 'names.db'))) as db:
        item = _row(original_text='Hi Alice')
        db.insert_characters([dict(variable='a', display_name='Alice', cn_name='爱丽丝')])
        db.insert_dialogues([dict(item, translated_text='你好爱丽丝', is_translated=True)])
        row = db.review_index(True, True)['dialogue-1']
        db.apply_reviews([dict(key=row['key'], fingerprint=row['fingerprint'],
                               positions=row['positions'])], True, True)
        if ignore:
            row = db.review_index(True, True)['dialogue-1']
            db.apply_reviews([dict(key=row['key'], fingerprint=row['fingerprint'], ignore=True)], True, True)
        events = db.name_decision_history('dialogue', 1)
        assert events
        _update(db, [])
        assert '_name_binding' not in db.get_obsolete()[0]
        db.close()
        db.connect()
        db.update_character_cn_name('Alice', '艾莉丝')
        _update(db, [item])
        db.close()
        db.connect()
        result = db.get_all_dialogues()[0]
        assert result['translated_text'] == ('你好爱丽丝' if ignore else '你好艾莉丝')
        review = db.review_index(True, True)[f"dialogue-{result['id']}"]
        assert review['status'] == ('ignored' if ignore else 'approved')
        assert [e['event_id'] for e in db.name_decision_history('dialogue', result['id'])] == [
            e['event_id'] for e in events]
        db.update_character_cn_name('Alice', '小爱')
        assert db.get_all_dialogues()[0]['translated_text'] == ('你好爱丽丝' if ignore else '你好小爱')


def test_archive_uses_exact_identity_and_consumes_once(sample_project):
    db = sample_project
    db.replace_dialogues([_row(translated_text='甲', is_translated=True),
                          _row(tl_unit_key='scene-b', translated_text='乙', is_translated=True)])
    db.replace_ui_texts([])
    assert _update(db, [_row(tl_unit_key='scene-b')])['obsolete'] == 1
    assert [r['translated_text'] for r in db.get_obsolete()] == ['甲']
    db.close()
    db.connect()
    stats = _update(db, [_row(tl_unit_key='scene-c'), _row(), _row(tl_unit_key='scene-b')])
    assert [r['translated_text'] for r in db.get_all_dialogues()] == ['', '甲', '乙']
    assert stats['carried'] == 2 and stats['new'] == 1 and stats['obsolete'] == 0
    assert db.get_obsolete() == []
    row = next(r for r in db.get_all_dialogues() if r['tl_unit_key'] == 'scene-a')
    db.update_dialogue(row['id'], '新校对')
    _update(db, [])
    _update(db, [_row()])
    assert db.get_all_dialogues()[0]['translated_text'] == '新校对'
    db.clear_translations('dialogue', [db.get_all_dialogues()[0]['id']])
    _update(db, [])
    _update(db, [_row()])
    assert not db.get_all_dialogues()[0]['translated_text']


@pytest.mark.parametrize('second_translation', ['', '乙'])
def test_archived_physical_unit_precedes_cross_file_identifier(sample_project, second_translation):
    db = sample_project
    db.replace_ui_texts([])
    first = _row(tl_file='first.rpy', tl_identifier='shared_id')
    second = _row(tl_file='second.rpy', tl_identifier='shared_id', tl_unit_key='scene-b')
    db.replace_dialogues([dict(first, translated_text='甲', is_translated=True)])
    _update(db, [])
    _update(db, [second])
    assert db.get_all_dialogues()[0]['translated_text'] == ''
    if second_translation:
        db.update_dialogue(db.get_all_dialogues()[0]['id'], second_translation)
    _update(db, [first])
    assert db.get_all_dialogues()[0]['translated_text'] == '甲'
    if second_translation:
        _update(db, [second])
        assert db.get_all_dialogues()[0]['translated_text'] == '乙'


@pytest.mark.parametrize('changes', [
    {'tl_language': 'Chinese'}, {'tl_language': ''}, {'character': 'b'},
    {'tl_unit_key': 'another'}, {'original_text': 'Same line!'},
])
def test_archive_never_fuzzy_matches_or_crosses_layers(sample_project, changes):
    db = sample_project
    db.replace_dialogues([_row(translated_text='人工', is_translated=True)])
    db.replace_ui_texts([])
    _update(db, [])
    archived = db.get_obsolete()
    stats = _update(db, [_row(**changes)], [_row()])
    assert stats['new'] == 2 and stats['review'] == stats['edited'] == 0
    assert db.get_obsolete() == archived
    assert not db.get_all_dialogues()[0]['translated_text']
    assert not db.get_all_ui_texts()[0]['translated_text']


def test_legacy_archive_remains_visible_without_guessing_layer(tmp_path):
    old = tmp_path / 'old.db'
    with closing(sqlite3.connect(old)) as conn:
        conn.executescript("""
            CREATE TABLE obsolete_translations (
                id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, file_path TEXT,
                character TEXT, original_text TEXT, translated_text TEXT, created_at TEXT);
            INSERT INTO obsolete_translations VALUES
                (17, 'dialogue', 'script.rpy', 'a', 'Same line', '旧译文', 'before');
        """)
    with closing(ProjectDatabase(clone_sqlite_readonly(old, tmp_path / 'copy.db'))) as db:
        db.connect()
        before = db.get_obsolete()
        assert before[0]['id'] == 17 and before[0]['translated_text'] == '旧译文'
        assert _update(db, [_row()])['obsolete'] == 1
        db.close()
        db.connect()
        assert db.get_obsolete() == before
        assert not db.get_all_dialogues()[0]['translated_text']


def test_archive_failure_rolls_back_restoration_and_replacement(sample_project):
    db = sample_project
    db.replace_dialogues([_row(translated_text='人工', is_translated=True)])
    db.replace_ui_texts([])
    _update(db, [_row(tl_unit_key='other', original_text='Different')])
    db.update_dialogue(db.get_all_dialogues()[0]['id'], '后来校对')
    before = db.get_all_dialogues(), db.get_obsolete()
    with db.exclusive_transaction() as conn:
        conn.execute("""CREATE TRIGGER fail_archive BEFORE INSERT ON obsolete_translations
                        BEGIN SELECT RAISE(ABORT, 'archive failure'); END""")
    with pytest.raises(sqlite3.IntegrityError, match='archive failure'):
        _update(db, [_row()])
    db.close()
    db.connect()
    assert (db.get_all_dialogues(), db.get_obsolete()) == before


def test_pending_suggestion_does_not_discard_old_manual_translation(sample_project):
    db = sample_project
    db.replace_ui_texts([])
    db.replace_dialogues([_row(original_text='abcdefghij', translated_text='人工', is_translated=True)])
    stats = _update(db, [_row(original_text='abcdefghiX', tl_unit_key='changed')])
    assert stats['review'] == 1 and db.get_update_review()[0]['status'] == 'pending'
    assert not db.get_all_dialogues()[0]['translated_text']
    _update(db, [_row(original_text='Other', tl_unit_key='other')])
    db.close()
    _update(db, [_row(original_text='abcdefghij')])
    assert db.get_all_dialogues()[0]['translated_text'] == '人工'


@pytest.mark.parametrize('original,changed', [
    ('abcdefghij', 'jihgfedcba'),
    ('Please walk to the old wooden bridge.', 'Please walk to the new stone bridge.'),
])
def test_quick_ratio_is_only_an_upper_bound(sample_project, original, changed):
    db = sample_project
    db.replace_ui_texts([])
    db.replace_dialogues([_row(original_text=original, translated_text='人工', is_translated=True)])
    stats = _update(db, [_row(original_text=changed, tl_unit_key='changed')])
    assert stats['review'] == 0 and stats['obsolete'] == 1


@pytest.mark.parametrize('duplicate_source', [True, False])
def test_ambiguous_archived_identity_is_never_guessed(sample_project, duplicate_source):
    db = sample_project
    db.replace_ui_texts([])
    db.replace_dialogues([])
    db.save_obsolete([dict(_row(translated_text=text), kind='dialogue')
                      for text in (['甲', '乙'] if duplicate_source else ['甲'])])
    before = db.get_obsolete()
    _update(db, [_row()] if duplicate_source else [_row(), _row()])
    assert not any(row['translated_text'] for row in db.get_all_dialogues())
    assert db.get_obsolete() == before


def test_review_transaction_keeps_manual_text_on_failure(sample_project):
    db = sample_project
    db.replace_dialogues([_row(translated_text='随包译文', is_translated=True)])
    target = db.get_all_dialogues()[0]
    db.save_update_review([dict(target_kind='dialogue', target_id=target['id'],
                                new_original=target['original_text'], old_translation='建议')])
    review = db.get_update_review()[0]
    assert 'expected_translation' not in review
    with db.exclusive_transaction() as conn:
        conn.execute("""CREATE TRIGGER fail_status BEFORE UPDATE OF status ON update_review
                        BEGIN SELECT RAISE(ABORT, 'status failure'); END""")
    with pytest.raises(sqlite3.IntegrityError, match='status failure'):
        db.resolve_update_review(review['id'], apply=True)
    db.close()
    assert db.get_all_dialogues() == [target]
    assert db.get_update_review() == [review]
    with db.exclusive_transaction() as conn:
        conn.execute('DROP TRIGGER fail_status')
    db.set_meta('tl_target_language', 'Chinese')
    assert db.resolve_update_review(review['id'], apply=True) == 'stale'
    assert db.get_all_dialogues() == [target]
    db.set_meta('tl_target_language', 'chinese')
    assert db.resolve_update_review(review['id'], apply=True) == 'ok'
    assert db.get_all_dialogues()[0]['translated_text'] == '建议'
    assert db.resolve_update_review(review['id'], apply=True) == 'stale'


@pytest.mark.parametrize('archive', ['layers', 'obsolete'])
def test_archived_foreign_layer_still_blocks_unlocated_translations(sample_project, archive):
    from services.game_export import GameExporter
    from services.text_import import read_translated_pairs
    from services.tl_layer_isolation import apply_layer_archive, preview_layer_archive

    db = sample_project
    db.replace_dialogues([_row(translated_text='保留', is_translated=True),
                          _row(tl_language='Chinese', tl_unit_key='other', translated_text='异层', is_translated=True),
                          _row(tl_language='', tl_unit_key='', original_text='Legacy',
                               translated_text='未知', is_translated=True)])
    db.replace_ui_texts([])
    before = read_translated_pairs(db, ['dialogue'])
    assert before['dialogue'] == [('Same line', '保留')]
    if archive == 'layers':
        apply_layer_archive(db, preview_layer_archive(db)['digest'])
    else:
        rows = db.get_all_dialogues()
        db.save_obsolete([dict(rows[1], kind='dialogue')])
        db.replace_dialogues([rows[0], rows[2]])
    assert 'Legacy' not in GameExporter(None, db, None).build_translation_dict()
    assert read_translated_pairs(db, ['dialogue']) == before
    legacy = next(row for row in db.get_all_dialogues() if row['original_text'] == 'Legacy')
    db.save_update_review([dict(target_kind='dialogue', target_id=legacy['id'], new_original='Legacy',
                                old_original='Legacy!', old_translation='建议')])
    assert db.resolve_update_review(db.get_update_review()[0]['id'], apply=True) == 'stale'
    assert db.get_dialogue(legacy['id'])['translated_text'] == '未知'
