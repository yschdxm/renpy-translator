"""A pending request must never gain rows or adopt a different project on retry."""
import pytest

from llm_client import FatalAPIError
from server.errors import ApiError
from server.jobs.scope import capture, remaining
from services.project_creation import _auto_detect_and_save_language_profiles as detect


def test_only_original_rows_may_be_admitted(sample_project):
    db = sample_project
    db.set_meta_many({'translation_project_id': 'first', 'workspace_generation': '3'})
    scope = capture(db, 'sample', 'dialogue', [db.get_dialogue(1), db.get_dialogue(2)])
    scope.check_batch((2,))
    for invalid in [(), (1, 3), (1, 1)]:
        with pytest.raises(FatalAPIError):
            scope.check_batch(invalid)
    for field, value in [('translation_project_id', 'other'), ('workspace_generation', '4')]:
        original = db.get_meta(field)
        db.set_meta(field, value)
        with pytest.raises(FatalAPIError):
            scope.check_batch((1,))
        db.set_meta(field, original)
    db.update_dialogue(1, '已人工确认')
    with pytest.raises(FatalAPIError):
        scope.check_batch((1, 2))
    scope.check_batch((2,))
    assert db.get_dialogue(1)['translated_text'] == '已人工确认'


def test_placeholder_is_excluded_from_name_scope(sample_project):
    rows = [dict(id=1, display_name='unknown', is_placeholder=True),
            dict(id=2, display_name='Alice', variable='a')]
    scope = capture(sample_project, 'sample', 'names', rows, 'both')
    assert set(scope['entries']) == {'2'}
    assert scope['entries']['2'][1] == 'both'


def test_profile_migration_invalidates_old_scope_without_overwriting_manual_choice(sample_project):
    db = sample_project
    db.set_source_language_profile('file', 'old.rpy', detected_lang='en')
    db.set_source_language_profile('project', mode='locked', override_lang='fr')
    prior = capture(db, 'sample', 'ui', [db.get_ui_text(1)])
    assert detect(db)
    with pytest.raises(ApiError):
        remaining(db, 'sample', prior)
    current = db.get_source_language_profiles()
    assert all(row['scope_key'] != 'old.rpy' for row in current)
    project, = (r for r in current if r['scope_type'] == 'project')
    assert (project['mode'], project['override_lang']) == ('locked', 'fr')
    assert detect(db)
    assert db.get_source_language_profiles() == current


def test_failed_language_refresh_keeps_old_scope_and_versions(sample_project, monkeypatch):
    db = sample_project
    db.set_source_language_profile('file', 'old.rpy', detected_lang='en')
    original = db.get_source_language_profiles()
    prior = capture(db, 'sample', 'ui', [db.get_ui_text(1)])
    write = db._write_source_language_profile_conn
    inserted = []

    def fail_after_write(*args, **kwargs):
        write(*args, **kwargs)
        inserted.append(args[1])
        raise OSError('failed after profile write')

    monkeypatch.setattr(db, '_write_source_language_profile_conn', fail_after_write)
    assert detect(db) is None and inserted
    assert db.get_source_language_profiles() == original
    assert capture(db, 'sample', 'ui', [db.get_ui_text(1)]) == prior
