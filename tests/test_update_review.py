"""版本复核须保护人工绑定，并保留旧库中仅存于待复核建议的译文。"""
import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from db import ProjectDatabase
from db.snapshot import clone_sqlite_readonly
from server.app import create_app
from services.name_review import scan
from services.project_update import merge_translations
from services.tl_layer_isolation import (
    apply_layer_archive, apply_layer_restore, preview_layer_archive, preview_layer_restore,
)


def _review(kind='dialogue', target=1):
    return dict(target_kind=kind, target_id=target, new_original='Hi Alice!',
                old_original='Hi Alice?', old_translation='旧称呼', ratio=0.89)


@pytest.mark.parametrize('kind', ['dialogue', 'ui'])
def test_apply_rejects_new_manual_binding_with_same_visible_text(tmp_path, kind):
    app = create_app(root=tmp_path)
    with TestClient(app) as client, closing(app.state.app_state.project_manager.create_project('bind', '')) as db:
        insert, read = ((db.insert_dialogues, db.get_all_dialogues) if kind == 'dialogue'
                        else (db.insert_ui_texts, db.get_all_ui_texts))
        insert([dict(original_text='Hi Alice!', translated_text='你好爱丽丝', is_translated=True)])
        before = read()
        db.save_update_review([_review(kind)])
        db.insert_characters([dict(variable='a', display_name='Alice', cn_name='爱丽丝')])
        db.apply_reviews(scan(db, True, True), True, True)
        assert read() == before
        review = client.get('/api/projects/bind/update-report').json()['review'][0]
        assert 'expected_binding' not in review
        path = f"/api/projects/bind/update-review/{review['id']}"
        assert client.post(path, json={'action': 'dismiss'}).status_code == 409
        token = review.pop('review_token')
        response = client.post(path, json={'action': 'apply', 'review_token': token})
        assert response.status_code == 409
        assert response.json()['error']['code'] == 'STALE_PREVIEW'
        assert db.get_update_review() == [review]
        db.update_character_cn_name('Alice', '艾莉丝', 'a')
        assert read()[0]['translated_text'] == '你好艾莉丝'
        assert client.post(path, json={'action': 'dismiss', 'review_token': token}).status_code == 409
        fresh = client.get('/api/projects/bind/update-report').json()['review'][0]
        assert client.post(path, json={'action': 'dismiss', 'review_token': fresh['review_token']}).status_code == 200


def _legacy_copy(tmp_path):
    old = tmp_path / 'old.db'
    with closing(sqlite3.connect(old)) as conn:
        conn.executescript("""
            CREATE TABLE update_review (
                id INTEGER PRIMARY KEY AUTOINCREMENT, target_kind TEXT, target_id INTEGER,
                new_original TEXT, old_original TEXT, old_translation TEXT, ratio REAL, status TEXT);
            INSERT INTO update_review VALUES
                (1,'dialogue',1,'Hi Alice!','Hi Alice?','旧人工',0.89,'pending'),
                (2,'ui',1,'Menu!','Menu?','旧菜单',0.89,'pending'),
                (3,'ui',2,'Start','Starts','已应用',0.96,'applied'),
                (4,'ui',3,'Quit','Quits','已忽略',0.89,'dismissed');
        """)
    return clone_sqlite_readonly(old, tmp_path / 'copy.db')


def test_legacy_pending_survives_reopen_and_next_update_once(tmp_path):
    with closing(ProjectDatabase(_legacy_copy(tmp_path))) as db:
        db.connect()
        saved = db.get_obsolete(for_update=True)
        assert [(r['kind'], r['original_text'], r['translated_text']) for r in saved] == [
            ('dialogue', 'Hi Alice?', '旧人工'), ('ui', 'Menu?', '旧菜单')]
        assert all(not r['tl_language'] and not r['tl_unit_key'] for r in saved)
        db.insert_dialogues([dict(original_text='Hi Alice!')])
        db.insert_ui_texts([dict(original_text='Menu!', translated_text='人工', is_translated=True)])
        db.close()
        assert db.get_obsolete(for_update=True) == saved
        assert db.resolve_update_review(2, apply=True) == 'stale'
        assert db.get_all_ui_texts()[0]['translated_text'] == '人工'
        merged = merge_translations(db.get_all_dialogues(), db.get_all_ui_texts(),
                                    dict(dialogues=[dict(original_text='Hi Alice!')],
                                         ui_texts=[dict(original_text='Menu!')]), archived=saved)
        db.replace_updated_content(merged, None, 'chinese')
        db.close()
        assert not db.get_update_review()
        assert db.get_obsolete(for_update=True) == saved


def test_failed_migration_retries_without_partial_archive(tmp_path):
    path = _legacy_copy(tmp_path)
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript("""
            CREATE TABLE obsolete_translations (
                id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, file_path TEXT, character TEXT,
                original_text TEXT, translated_text TEXT, created_at TEXT);
            CREATE TRIGGER fail_second BEFORE INSERT ON obsolete_translations WHEN NEW.kind='ui'
            BEGIN SELECT RAISE(ABORT, 'migration failure'); END;
        """)
    with closing(ProjectDatabase(path)) as db:
        with pytest.raises(sqlite3.IntegrityError, match='migration failure'):
            db.connect()
        with closing(sqlite3.connect(path)) as conn:
            assert conn.execute('SELECT COUNT(*) FROM obsolete_translations').fetchone()[0] == 0
            assert 'expected_translation' not in {r[1] for r in conn.execute('PRAGMA table_info(update_review)')}
            conn.execute('DROP TRIGGER fail_second')
        assert [r['translated_text'] for r in db.get_obsolete()] == ['旧人工', '旧菜单']


@pytest.mark.parametrize('ignore', [False, True])
def test_legacy_empty_translation_respects_manual_decision(tmp_path, ignore):
    with closing(ProjectDatabase(_legacy_copy(tmp_path))) as db:
        db.insert_dialogues([dict(original_text='Hi Alice!')])
        if ignore:
            db.insert_characters([dict(variable='a', display_name='Alice', cn_name='爱丽丝')])
            row = scan(db, True, True)[0]
            db.apply_reviews([dict(row, ignore=True)], True, True)
        assert db.resolve_update_review(1, apply=True) == ('stale' if ignore else 'ok')
        assert db.get_dialogue(1)['translated_text'] == ('' if ignore else '旧人工')


def test_new_pending_already_archived_is_not_migrated(tmp_path):
    with closing(ProjectDatabase(tmp_path / 'new.db')) as db:
        old = dict(id=1, original_text='Hi Alice?', translated_text='旧人工', is_translated=True,
                   tl_language='chinese', tl_unit_key='old')
        new = dict(original_text='Hi Alice!', tl_language='chinese', tl_unit_key='new')
        db.replace_updated_content(merge_translations([old], [], dict(dialogues=[new])), None, 'chinese')
        assert len(db.get_update_review('pending')) == 1
        saved = db.get_obsolete(for_update=True)
        assert len(saved) == 1 and saved[0]['tl_unit_key'] == 'old'
        db.close()
        assert db.get_obsolete(for_update=True) == saved


def test_layer_restore_keeps_original_review_snapshot(tmp_path):
    with closing(ProjectDatabase(tmp_path / 'layers.db')) as db:
        db.set_meta('tl_target_language', 'chinese')
        db.insert_characters([dict(variable='a', display_name='Alice', cn_name='爱丽丝')])
        db.insert_dialogues([dict(original_text='Hi Alice!', tl_language=lang,
                                  translated_text='你好爱丽丝', is_translated=True)
                             for lang in ('chinese', 'Chinese')])
        db.save_update_review([_review(target=2)])
        assert db._conn.execute('SELECT expected_binding FROM update_review').fetchone()[0]
        batch = apply_layer_archive(db, preview_layer_archive(db)['digest'])['batch_id']
        apply_layer_restore(db, batch, preview_layer_restore(db, batch)['digest'])
        db.set_meta('tl_target_language', 'Chinese')
        assert db.resolve_update_review(1, apply=True) == 'ok'


def test_pending_in_legacy_layer_is_archived_once_on_restore(tmp_path, monkeypatch):
    from services import tl_layer_isolation as layers

    collect = layers._collect_row_refs

    def legacy_refs(conn, kind, rid):
        refs = collect(conn, kind, rid)
        for review in refs['update_review']:
            review.pop('expected_translation')
            review.pop('expected_binding')
        return refs

    with closing(ProjectDatabase(tmp_path / 'legacy-layer.db')) as db:
        db.set_meta('tl_target_language', 'chinese')
        db.insert_dialogues([dict(original_text='Hi Alice!', tl_language=lang)
                             for lang in ('chinese', 'Chinese')])
        db.save_update_review([_review(target=2)])
        for legacy in (True, False):
            with monkeypatch.context() as patch:
                if legacy:
                    patch.setattr(layers, '_collect_row_refs', legacy_refs)
                batch = apply_layer_archive(db, preview_layer_archive(db)['digest'])['batch_id']
            apply_layer_restore(db, batch, preview_layer_restore(db, batch)['digest'])
            assert [r['translated_text'] for r in db.get_obsolete()] == ['旧称呼']
        db.set_meta('tl_target_language', 'Chinese')
        assert db.resolve_update_review(1, apply=True) == 'ok'
