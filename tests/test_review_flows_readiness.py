"""Real-world flow tests for src/services/name_readiness.py (rule inference, recovery, concurrency)."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
import sqlite3
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from database import ProjectDatabase
from services.name_readiness import (
    CHARACTERS_COMPONENT_VERSION,
    LANGUAGE_COMPONENT_VERSION,
    ANALYSIS_COMPONENT_VERSION,
    NamePreparationCoordinator,
    _build_language_config_from_profiles,
    _infer_ruleset_plan,
    _merge_projected_characters,
    _scan_source_inventory,
    check_name_readiness_fast,
    ensure_name_data,
)


def _write_rpy(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


class TestSourceInventoryAndRulesetInference:
    def test_scan_source_inventory_skips_tl_and_tests_and_handles_cancel(self, tmp_path):
        game = tmp_path / 'game'
        _write_rpy(game / 'script.rpy', 'define a = Character("Alice")\n')
        _write_rpy(game / 'tl' / 'chinese' / 'script.rpy', 'translate chinese start:\n    "Hi"\n')
        _write_rpy(game / 'unit_test' / 'sample.rpy', 'label t:\n    "x"\n')
        _write_rpy(game / 'integration_test' / 'sample.rpy', 'label t:\n    "x"\n')
        inv = _scan_source_inventory(game, force_verify=True)
        assert inv['exists'] is True
        assert inv['file_count'] == 1
        assert inv['entries'][0][0] == 'script.rpy'

        ev = threading.Event()
        ev.set()
        with pytest.raises(InterruptedError):
            _scan_source_inventory(game, cancel=ev)

    def test_scan_source_inventory_records_unreadable_file(self, tmp_path):
        game = tmp_path / 'game'
        target = game / 'broken.rpy'
        _write_rpy(target, 'define a = Character("Alice")\n')
        real_open = open

        def _fail_open(path, *args, **kwargs):
            if str(path).endswith('broken.rpy'):
                raise OSError('permission denied')
            return real_open(path, *args, **kwargs)

        with patch('builtins.open', side_effect=_fail_open):
            inv = _scan_source_inventory(game, force_verify=True)
        assert len(inv['failed_files']) == 1
        assert inv['failed_files'][0]['file'] == 'broken.rpy'
        assert inv['entries'][0][1] == -1

    def test_infer_ruleset_plan_preserves_explicit_user_and_legacy_unknown(self):
        # Explicit user origin is respected without upgrade
        p_user = _infer_ruleset_plan({'ruleset': 'v2', 'ruleset_origin': 'user', 'revision': 2, 'ruleset_revision': 3}, [])
        assert p_user['target_ruleset'] == 'v2' and p_user['target_origin'] == 'user' and not p_user['upgraded']

        # Unknown legacy origin warns and preserves current ruleset
        p_unk = _infer_ruleset_plan({'ruleset': 'v2', 'ruleset_origin': 'legacy_unknown', 'revision': 2, 'ruleset_revision': 1}, [])
        assert p_unk['target_ruleset'] == 'v2' and p_unk['issues'][0]['code'] == 'ruleset_legacy_unknown'

        # Default origin with legacy ruleset locks to user
        p_def_leg = _infer_ruleset_plan({'ruleset': 'legacy', 'ruleset_origin': 'default', 'revision': 1, 'ruleset_revision': 1}, [])
        assert p_def_leg['target_ruleset'] == 'legacy' and p_def_leg['target_origin'] == 'user' and p_def_leg['origin_changed']

        # Default origin with v3 is a no-op
        p_def_v3 = _infer_ruleset_plan({'ruleset': 'v3', 'ruleset_origin': 'default', 'revision': 1, 'ruleset_revision': 1}, [])
        assert p_def_v3['target_ruleset'] == 'v3' and not p_def_v3['upgraded'] and not p_def_v3['origin_changed']

        # Invalid ruleset falls back to v3
        p_bad = _infer_ruleset_plan({'ruleset': 'v99', 'ruleset_origin': 'default', 'revision': 1, 'ruleset_revision': 1}, [])
        assert p_bad['target_ruleset'] == 'v3'

        # Empty origin with legacy locks to user
        p_emp_leg = _infer_ruleset_plan({'ruleset': 'legacy', 'ruleset_origin': '', 'revision': 1, 'ruleset_revision': 1}, [])
        assert p_emp_leg['target_origin'] == 'user' and p_emp_leg['origin_changed']

    def test_infer_ruleset_plan_handles_corrupt_and_same_value_history(self):
        # Corrupt JSON / non-dict / invalid snapshot ruleset -> legacy_unknown for v2
        hist_corrupt = [
            {'id': 1, 'revision': 2, 'summary': '', 'before_snapshot': '{bad', 'after_snapshot': '{}'},
            {'id': 2, 'revision': 3, 'summary': '', 'before_snapshot': '[]', 'after_snapshot': '{}'},
            {'id': 3, 'revision': 5, 'summary': '', 'before_snapshot': '{"ruleset":"v9"}', 'after_snapshot': '{"ruleset":"v9"}'},
        ]
        plan = _infer_ruleset_plan({'ruleset': 'v2', 'ruleset_origin': '', 'revision': 4, 'ruleset_revision': 1}, hist_corrupt)
        assert plan['target_origin'] == 'legacy_unknown'
        assert plan['target_ruleset'] == 'v2'

        # Same-value explicit selection recorded in summary locks user on v2
        hist_same = [{
            'id': 1,
            'revision': 2,
            'summary': '切换规则版本为 v2',
            'before_snapshot': json.dumps({'ruleset': 'v2'}),
            'after_snapshot': json.dumps({'ruleset': 'v2'}),
        }]
        plan_same = _infer_ruleset_plan({'ruleset': 'v2', 'ruleset_origin': '', 'revision': 2, 'ruleset_revision': 1}, hist_same)
        assert plan_same['target_origin'] == 'user'
        assert plan_same['target_ruleset'] == 'v2'

        # v3 with history showing explicit switch locks to user
        hist_v3 = [{
            'id': 1,
            'revision': 2,
            'summary': '切换规则版本为 v3',
            'before_snapshot': json.dumps({'ruleset': 'v2'}),
            'after_snapshot': json.dumps({'ruleset': 'v3'}),
        }]
        plan_v3 = _infer_ruleset_plan({'ruleset': 'v3', 'ruleset_origin': '', 'revision': 2, 'ruleset_revision': 1}, hist_v3)
        assert plan_v3['target_origin'] == 'user'

    def test_build_language_config_covers_all_scopes_and_und_overrides(self):
        profiles = [
            {'scope_type': 'project', 'scope_key': '', 'mode': 'auto', 'detected_lang': 'en', 'override_lang': ''},
            {'scope_type': 'bucket', 'scope_key': 'ui', 'mode': 'locked', 'detected_lang': '', 'override_lang': 'ja'},
            {'scope_type': 'bucket', 'scope_key': 'engine_ui', 'mode': 'und', 'detected_lang': 'en', 'override_lang': ''},
            {'scope_type': 'file', 'scope_key': 'a.rpy', 'mode': 'und', 'detected_lang': 'en', 'override_lang': ''},
            {'scope_type': 'file', 'scope_key': 'b.rpy', 'mode': 'locked', 'detected_lang': '', 'override_lang': 'fr'},
            {'scope_type': 'file', 'scope_key': 'c.rpy', 'mode': 'auto', 'detected_lang': 'de', 'override_lang': ''},
            {'scope_type': 'scene', 'scope_key': 's1', 'mode': 'und', 'detected_lang': '', 'override_lang': ''},
            {'scope_type': 'scene', 'scope_key': 's2', 'mode': 'locked', 'detected_lang': '', 'override_lang': 'es'},
            {'scope_type': 'scene', 'scope_key': 's3', 'mode': 'auto', 'detected_lang': 'it', 'override_lang': ''},
            {'scope_type': 'row', 'scope_key': 'dialogue-1', 'mode': 'und', 'detected_lang': '', 'override_lang': ''},
            {'scope_type': 'row', 'scope_key': 'dialogue-2', 'mode': 'locked', 'detected_lang': '', 'override_lang': 'ko'},
        ]
        cfg = _build_language_config_from_profiles(profiles)
        assert cfg.project_language == 'en'
        assert cfg.ui_language == 'ja'
        assert cfg.engine_ui_language == 'und'
        assert cfg.file_overrides == {'a.rpy': 'und', 'b.rpy': 'fr'}
        assert cfg.auto_file_profiles == {'c.rpy': 'de'}
        assert cfg.scene_overrides == {'s1': 'und', 's2': 'es'}
        assert cfg.auto_scene_profiles == {'s3': 'it'}
        assert cfg.row_overrides == {'dialogue-1': 'und', 'dialogue-2': 'ko'}

    def test_merge_projected_characters_replace_stale_clears_removed_source(self):
        chars = [{'id': 1, 'variable': 'old_var', 'dynamic_source_var': 'pname', 'name_candidates': ['X']}]
        merged = _merge_projected_characters(chars, [], existing_sources={'old_var': {'variable': 'old_var'}}, replace_stale=True)
        assert merged[0]['dynamic_source_var'] == ''
        assert merged[0]['parse_completeness'] == 'missing'


class TestEnsureNameDataFlows:
    def test_fast_path_noop_verified_invalid_trigger_and_precancel(self, tmp_path):
        db_path = tmp_path / 'proj' / 'project.db'
        game = tmp_path / 'proj' / 'game'
        _write_rpy(game / 'script.rpy', 'define a = Character("Alice")\n')
        db = ProjectDatabase(str(db_path))
        try:
            db.insert_characters([dict(variable='a', display_name='Alice', cn_name='安娜')])
            db.insert_dialogues([dict(file_path='game/script.rpy', line_number=1, label='start',
                                      original_text='Alice walked down the quiet harbor road yesterday.')])

            ev = threading.Event()
            ev.set()
            with pytest.raises(InterruptedError):
                ensure_name_data(db, trigger='bogus', game_work_dir=game, cancel=ev)

            # First run owns_db=True via path
            r1 = ensure_name_data(db_path, trigger='bogus', game_work_dir=game)
            assert r1['state'] == 'ready' and r1['generation'] == 1

            # Second run hits fast_path
            r2 = ensure_name_data(db, trigger='open', game_work_dir=game)
            assert r2['stats'].get('fast_path') is True and r2['generation'] == 1

            # Force verify with no changes hits noop_verified
            r3 = ensure_name_data(db, trigger='rescan', game_work_dir=game, force_verify=True)
            assert r3['stats'].get('noop_verified') is True and r3['generation'] == 1

            fast = check_name_readiness_fast(db, game_work_dir=game)
            assert fast['needs_prepare'] is False
        finally:
            db.close()

    def test_missing_source_preserves_existing_and_triggers_partial_retry(self, tmp_path):
        db_path = tmp_path / 'proj' / 'project.db'
        game = tmp_path / 'proj' / 'game'
        db = ProjectDatabase(str(db_path))
        try:
            db.insert_characters([dict(variable='mc', display_name='[name]', cn_name='', is_dynamic=True)])
            db.insert_dialogues([dict(file_path='game/script.rpy', line_number=1, original_text='Hello friend.')])
            res = ensure_name_data(db, trigger='open', game_work_dir=game)
            assert res['state'] == 'partial'
            assert any(i['code'] == 'source_dir_missing' for i in res['issues'])
            fast = check_name_readiness_fast(db, game_work_dir=game)
            assert 'retry_incomplete_scan' in fast['reasons']
        finally:
            db.close()

    def test_language_detect_failure_marks_partial_without_crashing(self, tmp_path):
        db_path = tmp_path / 'proj' / 'project.db'
        game = tmp_path / 'proj' / 'game'
        _write_rpy(game / 'script.rpy', 'define a = Character("Alice")\n')
        db = ProjectDatabase(str(db_path))
        try:
            db.insert_dialogues([dict(file_path='game/script.rpy', line_number=1, original_text='Alice smiled.')])
            with patch('services.name_readiness.plan_language_profile_updates', side_effect=RuntimeError('detector boom')):
                res = ensure_name_data(db, trigger='open', game_work_dir=game)
            assert res['state'] == 'partial'
            assert any(i['code'] == 'language_detect_failed' for i in res['issues'])
        finally:
            db.close()

    def test_concurrent_source_change_retries_and_defers(self, tmp_path):
        db_path = tmp_path / 'proj' / 'project.db'
        game = tmp_path / 'proj' / 'game'
        script = game / 'script.rpy'
        _write_rpy(script, 'define a = Character("Alice")\n')
        db = ProjectDatabase(str(db_path))
        try:
            db.insert_dialogues([dict(file_path='game/script.rpy', line_number=1, original_text='Alice said hello.')])
            counter = {'n': 0}

            def _mutate():
                counter['n'] += 1
                _write_rpy(script, f'define a = Character("Alice{counter["n"]}")\n')

            res = ensure_name_data(db, trigger='rescan', game_work_dir=game, force_verify=True, inject_before_commit=_mutate)
            assert res['state'] == 'deferred'
            assert res['issues'][0]['code'] == 'source_changed'
        finally:
            db.close()

    def test_exception_records_failed_status_in_db(self, tmp_path):
        db_path = tmp_path / 'proj' / 'project.db'
        game = tmp_path / 'proj' / 'game'
        _write_rpy(game / 'script.rpy', 'define a = Character("Alice")\n')
        db = ProjectDatabase(str(db_path))
        try:
            db.insert_dialogues([dict(file_path='game/script.rpy', line_number=1, original_text='Alice said hello.')])
            with pytest.raises(RuntimeError, match='commit boom'):
                ensure_name_data(db, trigger='open', game_work_dir=game,
                                 inject_before_commit=lambda: (_ for _ in ()).throw(RuntimeError('commit boom')))
            st = db.get_name_data_state()
            assert st['status'] == 'failed'
            assert 'commit boom' in st['last_error']
        finally:
            db.close()

    def test_in_memory_db_readiness(self):
        db = ProjectDatabase(':memory:')
        try:
            db.insert_dialogues([dict(file_path='game/s.rpy', line_number=1, original_text='Hello world from memory.')])
            res = ensure_name_data(db, trigger='open')
            assert res['state'] == 'ready' and res['generation'] == 1
        finally:
            db.close()


class TestCoordinatorLifecycle:
    def test_mutation_reservation_subscriber_release_cancel_and_shutdown(self, tmp_path):
        db_path = tmp_path / 'proj' / 'project.db'
        game = tmp_path / 'proj' / 'game'
        _write_rpy(game / 'script.rpy', 'define a = Character("Alice")\n')
        db = ProjectDatabase(str(db_path))
        db.insert_dialogues([dict(file_path='game/script.rpy', line_number=1, original_text='Alice smiled.')])
        db.close()

        coord = NamePreparationCoordinator(max_workers=2)
        try:
            # Missing active task helpers return False/None cleanly
            assert coord.get_active(db_path) is None
            assert coord.release_subscriber(db_path, 'ui') is False
            assert coord.cancel_project(db_path) is False
            assert coord.drain_project(db_path) is True
            assert coord.drain_all() is True

            # Reserve mutation blocks request & double reservation
            key = coord.reserve_mutation(db_path)
            with pytest.raises(RuntimeError):
                coord.reserve_mutation(db_path)
            with pytest.raises(RuntimeError):
                coord.request(db_path, game_work_dir=game)
            coord.release_mutation(key)

            # Global mutation lock
            gkey = coord.reserve_mutation(None)
            assert gkey is None
            with pytest.raises(RuntimeError):
                coord.request(db_path, game_work_dir=game)
            coord.release_mutation(None)

            # Real async wait + refresh_review trigger
            req = coord.request(db_path, game_work_dir=game, trigger='before_use')
            res = asyncio.run(coord.wait_project_async(db_path, future=req['future'], timeout=15))
            assert res['state'] == 'ready'
            assert asyncio.run(coord.wait_project_async(db_path, timeout=5)) is None
            assert asyncio.run(coord.drain_project_async(db_path, timeout=5)) is True
            assert asyncio.run(coord.drain_all_async(timeout=5)) is True
        finally:
            coord.shutdown()

        # After shutdown new requests are rejected
        with pytest.raises(RuntimeError):
            coord.request(db_path, game_work_dir=game)
