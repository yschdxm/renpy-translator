"""旧版按原文 casefold 保存的键仍归原操作所有。"""
import json
import sqlite3
import unicodedata

import pytest

from database import ProjectDatabase
from services.name_discovery import history, process, processed_names, restore, undo
from services.name_snapshot import read_summary, save_scan
from services.review_plan import ReviewPageIn


NFC = 'José'
NFD = unicodedata.normalize('NFD', NFC)


@pytest.fixture
def db(tmp_path):
    project = ProjectDatabase(tmp_path / 'discovery.db')
    project.connect()
    try:
        yield project
    finally:
        project.close()


def _legacy(db, kind='dismiss', word=NFD):
    key = word.casefold()
    snapshot = ''
    if kind == 'to-glossary':
        db.add_glossary_term(word, '', source='discovery', user_confirmed=False)
        snapshot = json.dumps(dict(db._conn.execute('SELECT * FROM glossary').fetchone()))
    with db.exclusive_transaction() as conn:
        conn.execute("INSERT INTO name_discovery_dismissed VALUES (?, ?, 'es', 'old')", (key, word))
        return conn.execute(
            "INSERT INTO name_discovery_actions(norm_word,word,kind,updated_at,snapshot) "
            "VALUES (?, ?, ?, 'old', ?)", (key, word, kind, snapshot),
        ).lastrowid


def test_old_dismiss_is_searchable_and_reused_after_reopen(db):
    aid = _legacy(db)
    db.insert_dialogues([dict(original_text='met ' + w) for w in (NFC, NFD)])
    assert save_scan(db)['discovery_words'] == 0
    db.close()
    db.review_index(True, True)
    assert [r['id'] for r in processed_names(db, ReviewPageIn(search=NFC.upper()))] == [aid]
    assert process(db, NFC, 'dismiss')['action']['id'] == aid
    assert len(history(db)) == len(db.get_dismissed_discovery_words()) == 1
    assert history(db)[0]['norm_word'] == NFD.casefold()
    undo(db, aid)
    assert not history(db) and not db.get_dismissed_discovery_words()
    assert read_summary(db)['discovery_rows'] == 2


@pytest.mark.parametrize('kind', ['add', 'to-glossary'])
def test_old_dismiss_blocks_other_actions(db, kind):
    aid = _legacy(db)
    with pytest.raises(ValueError):
        process(db, NFC, kind)
    assert [a['id'] for a in history(db)] == [aid]
    assert not db.get_glossary_rows() and not db.get_characters()


@pytest.mark.parametrize('via_repo', [False, True])
def test_restore_old_key_keeps_term_and_unrelated_decisions(db, via_repo):
    _legacy(db, 'to-glossary')
    other = process(db, 'Jose', 'dismiss')['action']['id']
    assert (db.restore_discovery_word(NFC) if via_repo else restore(db, NFC))
    assert [a['id'] for a in history(db)] == [other]
    assert [r['word'] for r in db.get_dismissed_discovery_words()] == ['Jose']
    assert [r['en_term'] for r in db.get_glossary_rows()] == [NFD]


@pytest.mark.parametrize('edited', [False, True])
def test_retry_old_glossary_action_preserves_ownership(db, edited):
    aid = _legacy(db, 'to-glossary')
    if edited:
        db.add_glossary_term(NFD, '人工译名')
    result = process(db, NFC, 'to-glossary')
    assert not result['created'] and result['action']['id'] == aid
    assert result['candidate'] is not edited
    assert undo(db, aid)['kept'] is edited
    assert [r['cn_term'] for r in db.get_glossary_rows()] == (['人工译名'] if edited else [])


def test_existing_manual_term_never_owned_by_discovery(db):
    db.add_glossary_term(NFD, '人工译名')
    before = db.get_glossary_rows()
    action = process(db, NFC.upper(), 'to-glossary')['action']
    assert not action['created'] and db.get_glossary_rows() == before
    undo(db, action['id'])
    assert db.get_glossary_rows() == before


def test_new_keys_and_legacy_only_restore(db):
    assert db.dismiss_discovery_word(NFD, source_lang='es')
    assert db.get_dismissed_discovery_words()[0]['norm_word'] == NFC.casefold()
    assert db.restore_discovery_word(NFC)
    with db.exclusive_transaction() as conn:
        conn.execute("INSERT INTO name_discovery_dismissed VALUES (?, ?, 'es', 'old')",
                     (NFD.casefold(), NFD))
    assert db.dismiss_discovery_word(NFC)
    assert len(db.get_dismissed_discovery_words()) == 1
    assert restore(db, NFC)
    assert not db.get_dismissed_discovery_words()
    assert process(db, NFD, 'dismiss')['action']['norm_word'] == NFC.casefold()
    assert restore(db, NFD)


def test_duplicate_legacy_keys_keep_independent_undo_ids(db):
    owned = _legacy(db, 'to-glossary')
    other = _legacy(db, 'dismiss', NFC)
    with pytest.raises(ValueError):
        process(db, NFC, 'dismiss')
    assert db.dismiss_discovery_word(NFC)
    assert restore(db, NFC)
    assert [a['id'] for a in history(db)] == [owned]
    with pytest.raises(ValueError):
        undo(db, other)
    undo(db, owned)
    assert not db.get_glossary_rows() and not db.get_dismissed_discovery_words()


def test_retry_does_not_recreate_manually_deleted_term(db):
    aid = _legacy(db, 'to-glossary')
    with db.exclusive_transaction() as conn:
        conn.execute('DELETE FROM glossary WHERE en_term=?', (NFD,))
    result = process(db, NFC, 'to-glossary')
    assert result['action']['id'] == aid and not result['candidate']
    assert not db.get_glossary_rows()
    undo(db, aid)
    assert not history(db)


def test_undo_cannot_take_over_a_later_dismissal(db):
    aid = _legacy(db, 'to-glossary')
    with db.exclusive_transaction() as conn:
        conn.execute("UPDATE name_discovery_dismissed SET updated_at='later' WHERE norm_word=?",
                     (NFD.casefold(),))
    with pytest.raises(ValueError, match='忽略状态已改变'):
        undo(db, aid)
    db.close()
    assert db.get_dismissed_discovery_words()[0]['updated_at'] == 'later'
    assert [a['id'] for a in history(db)] == [aid]
    assert [r['en_term'] for r in db.get_glossary_rows()] == [NFD]


def test_old_character_spelling_prevents_duplicate(db):
    db.insert_characters([dict(display_name=NFD)])
    with pytest.raises(ValueError, match='同名角色'):
        process(db, NFC, 'add')
    assert [c['display_name'] for c in db.get_characters()] == [NFD]
    assert not history(db)


def test_restore_failure_rolls_back_both_records(db):
    aid = _legacy(db)
    db._conn.execute("""CREATE TEMP TRIGGER fail_restore BEFORE DELETE ON name_discovery_actions
                        BEGIN SELECT RAISE(ABORT, 'blocked'); END""")
    with pytest.raises(sqlite3.IntegrityError, match='blocked'):
        restore(db, NFC)
    db.close()
    assert db.get_dismissed_discovery_words()[0]['word'] == NFD
    assert [a['id'] for a in history(db)] == [aid]
