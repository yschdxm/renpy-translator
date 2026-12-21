"""Realistic end-to-end tests for name_review_audit and name_auto_apply."""
from __future__ import annotations

import json
import sqlite3
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from database import ProjectDatabase
from services.name_auto_apply import (
    apply_verified,
    capture_action,
    undo_batch,
)
from services.name_review import review_targets
from services.name_review_audit import (
    audit_real_entry,
    audit_snapshot,
    diff_audits,
    load_readonly_snapshot,
    main as audit_main,
)


def _translator(answers):
    translator = Mock()
    translator.config = SimpleNamespace(
        config_name='mock', provider='mock', model='review', thinking='default',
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


def _make_rich_project(tmp_path, name='rich'):
    proj_dir = tmp_path / name
    proj_dir.mkdir(parents=True, exist_ok=True)
    db_path = proj_dir / 'project.db'
    db = ProjectDatabase(str(db_path))
    db.connect()
    db.set_meta('tl_target_language', 'chinese')
    db.insert_characters([
        dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
        dict(variable='b1', display_name='Alex', cn_name='亚历克斯'),
        dict(variable='b2', display_name='Alex', cn_name='亚历克斯2'),
        dict(variable='c', display_name='May', cn_name='梅'),
        dict(variable='d', display_name='man', cn_name='男人'),
    ])
    db.insert_dialogues([
        dict(file_path='game/script.rpy', label='start', line_number=1,
             character='a', original_text='Hello Alice, how are you?',
             translated_text='你好爱丽丝，你好吗？', is_translated=True),
        dict(file_path='game/script.rpy', label='start', line_number=2,
             character='a', original_text='The man walked in.',
             translated_text='那个男人走了进来。', is_translated=True),
        dict(file_path='game/script.rpy', label='start', line_number=3,
             character='a', original_text='Alex smiled warmly.',
             translated_text='亚历克斯温暖地笑了。', is_translated=True),
        dict(file_path='game/script.rpy', label='start', line_number=4,
             character='a', original_text='May I sit here?',
             translated_text='我可以坐这里吗？', is_translated=False),
        dict(file_path='game/script.rpy', label='start', line_number=5,
             character='a', original_text='Zephaniah arrived at dawn.',
             translated_text='泽法尼亚在黎明抵达。', is_translated=True),
    ])
    db.insert_ui_texts([
        dict(file_path='game/screens.rpy', label='', line_number=10,
             original_text='Start Game', translated_text='开始游戏', is_translated=True),
    ])
    # Insert dynamic source metadata including one malformed candidates_json
    db._conn.execute(
        """INSERT OR REPLACE INTO character_name_sources
           (character_id, variable, name_source_var, candidates_json,
            has_hidden_state, has_player_input, def_file, def_line)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (1, 'a', 'alice_name', '{not valid json', 1, 0, 'game/chars.rpy', 12),
    )
    db._conn.commit()
    return db, db_path, proj_dir


# ---------------------------------------------------------------------------
# name_review_audit tests
# ---------------------------------------------------------------------------

def test_load_readonly_snapshot_minimal_and_corrupt_source_json(tmp_path):
    """Minimal DB without optional tables and corrupt character_name_sources JSON both load safely."""
    minimal_db = tmp_path / 'minimal.db'
    conn = sqlite3.connect(str(minimal_db))
    conn.execute(
        """CREATE TABLE characters (
               id INTEGER PRIMARY KEY,
               variable TEXT DEFAULT '',
               display_name TEXT DEFAULT '',
               cn_name TEXT DEFAULT '',
               keep_original INTEGER DEFAULT 0,
               lines_count INTEGER DEFAULT 0,
               profile_json TEXT DEFAULT '{}',
               is_placeholder INTEGER DEFAULT 0,
               created_at TEXT DEFAULT ''
           )"""
    )
    conn.execute(
        """INSERT INTO characters (id, variable, display_name, cn_name, is_placeholder)
           VALUES (1, 'a', 'Alice', '爱丽丝', 0)"""
    )
    conn.execute(
        """CREATE TABLE dialogues (
               id INTEGER PRIMARY KEY,
               file_path TEXT DEFAULT '',
               line_number INTEGER DEFAULT 0,
               label TEXT DEFAULT '',
               character TEXT DEFAULT '',
               original_text TEXT DEFAULT '',
               translated_text TEXT DEFAULT ''
           )"""
    )
    conn.execute(
        """INSERT INTO dialogues (id, file_path, line_number, label, character, original_text, translated_text)
           VALUES (1, 's.rpy', 1, 'start', 'a', 'Hi Alice', '你好爱丽丝')"""
    )
    conn.commit()
    conn.close()

    snap = load_readonly_snapshot(minimal_db)
    assert len(snap['characters']) == 1
    assert len(snap['rows']) == 1
    assert snap['cache'] == {}
    assert snap['policy_rows'] == []
    assert snap['identity_rows'] == []
    assert snap['distinct_rows'] == []
    assert snap['dismissed'] == set()
    assert snap['surface_forms'] == []
    assert snap['lang_profiles'] == []
    assert snap['ruleset'] == 'v2'
    assert snap['policy_revision'] == 1

    # Also verify corrupt candidates_json & decisions loading on full project DB
    db, db_path, _ = _make_rich_project(tmp_path, 'corrupt_src')
    try:
        idx = db.review_index(True, True)
        alice_row = idx['dialogue-1']
        db.apply_reviews([dict(
            key=alice_row['key'],
            fingerprint=alice_row['fingerprint'],
            links=[_link(1, 'Alice', '爱丽丝')],
        )], True, True)
    finally:
        db.close()

    snap2 = load_readonly_snapshot(db_path)
    alice_char = next(c for c in snap2['characters'] if c['variable'] == 'a')
    assert alice_char['dynamic_source_var'] == 'alice_name'
    assert alice_char['name_candidates'] == []
    assert alice_char['has_hidden_state'] is True
    assert alice_char['def_line'] == 12
    decided = [r for r in snap2['rows'] if r.get('_decisions')]
    assert len(decided) >= 1


def test_audit_snapshot_filters_pending_autodetect_and_metrics(tmp_path):
    """audit_snapshot handles include_pending=False, auto_detect_language, probe/dup/discovery/unknown metrics."""
    db, db_path, _ = _make_rich_project(tmp_path, 'metrics')
    db.close()

    snap = load_readonly_snapshot(db_path)
    # include_pending=False excludes untranslated dialogue-4
    only_tr = audit_snapshot(snap, include_pending=False, ruleset='v3')
    assert only_tr['total_rows'] == 5
    all_rows = audit_snapshot(
        snap,
        include_pending=True,
        auto_detect_language=True,
        ruleset='v3',
    )
    assert all_rows['total_rows'] == 6
    assert all_rows['ruleset'] == 'v3'
    assert all_rows['check_A'] >= 0
    assert 'groups' in all_rows
    assert 'by_slice' in all_rows

    # Test with use_cache=False
    cold = audit_snapshot(snap, use_cache=False, ruleset='v2')
    assert cold['use_cache'] is False
    assert cold['classified_rows'] == len(snap['rows'])


def test_audit_snapshot_counts_probe_dup_discovery_and_unknown_items(monkeypatch):
    """Verify A/B/C/D/E and discovery metrics aggregate accurately from classify items."""
    import services.name_review_audit as audit_mod

    fake_snap = {
        'characters': [
            dict(id=1, display_name='Alex', is_placeholder=0),
            dict(id=2, display_name='Alex', is_placeholder=0),
            dict(id=3, display_name='man', is_placeholder=0),
        ],
        'rows': [
            dict(kind='dialogue', id=1, file='a.rpy', line=1, label='', speaker='',
                 original='the man', raw='男人', src='', dst='', reviewed=0, is_translated=1),
            dict(kind='dialogue', id=2, file='a.rpy', line=2, label='', speaker='',
                 original='Alex here', raw='亚历克斯在这', src='', dst='', reviewed=0, is_translated=1),
            dict(kind='dialogue', id=3, file='a.rpy', line=3, label='', speaker='',
                 original='Zeph here', raw='泽夫在这', src='', dst='', reviewed=0, is_translated=1),
        ],
        'cache': {},
        'policy_rows': [],
        'identity_rows': [],
        'distinct_rows': [],
        'surface_forms': [],
        'lang_profiles': [],
        'dismissed': set(),
        'ruleset': 'v3',
        'policy_revision': 1,
    }

    fake_items = [
        dict(key='dialogue-1', kind='dialogue', status='check', confidence='rule',
             hits=['man'], reason_codes=['lower_word'], action_scope='occurrence',
             smart_candidate=False, candidates=[], linked=[], discovery_refs=['Zeph']),
        dict(key='dialogue-2', kind='dialogue', status='check', confidence='rule',
             hits=['Alex'], reason_codes=['dup_name'], action_scope='role',
             smart_candidate=False, candidates=[], linked=[]),
        dict(key='dialogue-3', kind='dialogue', status='unknown', confidence='rule',
             hits=[], reason_codes=['unknown'], action_scope='occurrence',
             smart_candidate=True, candidates=[], linked=[]),
    ]

    monkeypatch.setattr(audit_mod, 'classify', lambda *_a, **_kw: fake_items)
    monkeypatch.setattr(audit_mod, '_suggestions', lambda *_a, **_kw: {})
    monkeypatch.setattr(audit_mod, 'group', lambda item: 'check' if item['status'] == 'check' else 'ready')

    res = audit_mod.audit_snapshot(fake_snap, ruleset='v3', use_saved_policies=False)
    assert res['check_A'] == 2
    assert res['probe_lower_B'] == 1
    assert res['dup_display_C'] == 1
    assert res['smart_candidate_D'] == 1
    assert res['unknown_only_E'] == 1
    assert res['discovery_rows'] == 1
    assert res['discovery_words'] == 1
    assert res['action_scopes'] == {'occurrence': 2, 'role': 1}


def test_diff_audits_detects_changes_additions_removals_and_limit():
    old_res = {
        'items': [
            dict(key='dialogue-1', kind='dialogue', status='check', confidence='rule', smart_candidate=False, reason='old1'),
            dict(key='dialogue-2', kind='dialogue', status='bind', confidence='high', smart_candidate=False, reason='same'),
            dict(key='dialogue-3', kind='dialogue', status='unknown', confidence='low', smart_candidate=True, reason='removed'),
            dict(key='dialogue-4', kind='dialogue', status='check', confidence='rule', smart_candidate=True, reason='old4'),
        ]
    }
    new_res = {
        'items': [
            dict(key='dialogue-1', kind='dialogue', status='bind', confidence='high', smart_candidate=False, reason='new1',
                 reason_codes=['bound'], candidates=['Alice']),
            dict(key='dialogue-2', kind='dialogue', status='bind', confidence='high', smart_candidate=False, reason='same'),
            dict(key='dialogue-4', kind='dialogue', status='ordinary', confidence='high', smart_candidate=False, reason='new4'),
            dict(key='dialogue-5', kind='dialogue', status='check', confidence='rule', smart_candidate=True, reason='added'),
        ]
    }
    for item in old_res['items'] + new_res['items']:
        item.update(linked=False, links=['a'] if item['status'] == 'bind' else [])
    diffs = diff_audits(old_res, new_res)
    keys = [d['key'] for d in diffs]
    assert keys == ['dialogue-1', 'dialogue-3', 'dialogue-4', 'dialogue-5']
    assert diffs[0]['old_status'] == 'check'
    assert diffs[0]['new_status'] == 'bind'
    assert diffs[1]['new_status'] is None
    assert diffs[3]['old_status'] is None

    limited = diff_audits(old_res, new_res, limit=2)
    assert len(limited) == 2


def test_audit_real_entry_with_rescan_twice_leaves_source_readonly(tmp_path):
    """audit_real_entry clones DB into temp dir, runs ensure_name_data twice, never mutates source."""
    db, db_path, proj_dir = _make_rich_project(tmp_path, 'real_entry')
    db.close()

    game_dir = proj_dir / 'game'
    game_dir.mkdir()
    (game_dir / 'script.rpy').write_text(
        'define a = Character("Alice")\nlabel start:\n    a "Hello Alice"\n',
        encoding='utf-8',
    )

    before_bytes = db_path.read_bytes()
    res = audit_real_entry(
        db_path,
        game_dir=game_dir,
        trigger='rescan',
        force_verify=True,
        rescan_twice=True,
    )
    assert db_path.read_bytes() == before_bytes
    assert res['project_label'] == 'real_entry'
    assert res['source_dir_available'] is True
    assert res['prep1'] is not None
    assert res['prep2'] is not None
    assert 'before' in res and 'after' in res
    assert res['before']['total_rows'] == 6


def test_audit_main_cli_modes(tmp_path, monkeypatch, capsys):
    db, db_path, proj_dir = _make_rich_project(tmp_path, 'cli_proj')
    db.close()

    # Table output
    monkeypatch.setattr(sys, 'argv', ['name_review_audit', str(db_path), '--cold', '--ignore-policies'])
    audit_main()
    out = capsys.readouterr().out
    assert 'cli_proj' in out
    assert 'A(check)' in out

    # JSON output with --auto-lang --ruleset v3
    monkeypatch.setattr(
        sys, 'argv',
        ['name_review_audit', str(tmp_path), '--json', '--auto-lang', '--ruleset', 'v3'],
    )
    audit_main()
    data = json.loads(capsys.readouterr().out)
    assert len(data) == 1
    assert data[0]['project'] == 'cli_proj'
    assert data[0]['ruleset'] == 'v3'

    # --real-entry CLI mode
    monkeypatch.setattr(
        sys, 'argv',
        ['name_review_audit', str(db_path), '--real-entry', '--force-verify', '--rescan-twice'],
    )
    audit_main()
    real_data = json.loads(capsys.readouterr().out)
    assert len(real_data) == 1
    assert real_data[0]['prep2'] is not None


# ---------------------------------------------------------------------------
# name_auto_apply tests
# ---------------------------------------------------------------------------

def test_capture_action_validation_and_reopen_guards(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'guards.db'))
    try:
        # Invalid batch ids
        for bad in ('', '   ', None, 123, 'b' * 201):
            with pytest.raises(ValueError):
                with capture_action(db, bad):
                    pass
        # Unsupported table
        with pytest.raises(ValueError, match='不支持捕获数据表'):
            with capture_action(db, 'b1', tables=['not_a_table']):
                pass
        # Auto-connects when db._conn is None
        db.close()
        assert db._conn is None
        with capture_action(db, 'batch-single', 'edit', tables=['characters']) as handle:
            db.insert_characters([dict(variable='x', display_name='Xavier', cn_name='泽维尔')])
        assert handle.recorded == 1

        # Calling capture_action inside an already open transaction
        with db.exclusive_transaction() as tx:
            with capture_action(db, 'batch-intx', 'edit', tables=['characters']) as h2:
                tx.execute(
                    "UPDATE characters SET cn_name='泽维尔改' WHERE variable='x'"
                )
        assert h2.recorded == 1

        # Undo batch-single -> cannot append further changes to an undone batch
        res = undo_batch(db, 'batch-intx')
        assert res['restored'] == 1
        with pytest.raises(ValueError, match='已经撤销'):
            with capture_action(db, 'batch-intx', 'edit'):
                pass

        # Nonexistent batch returns zeros
        assert undo_batch(db, 'does-not-exist') == dict(restored=0, conflicts=0)

        # Undo when db._conn is None auto-connects
        db.close()
        assert undo_batch(db, 'batch-single') == dict(restored=1, conflicts=0)
        assert db._conn.execute("SELECT COUNT(*) FROM characters WHERE variable='x'").fetchone()[0] == 0
    finally:
        db.close()


def test_capture_action_replace_conflict_and_noop_and_partial_undo(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'replace.db'))
    try:
        db.connect()
        db.insert_characters([
            dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='b', display_name='Bob', cn_name='鲍勃'),
        ])
        db._conn.execute(
            "INSERT INTO name_mention_policy (character_id, mode, identity_snapshot) VALUES (1, 'always_name', '{}')"
        )
        db._conn.commit()

        with capture_action(db, 'batch-replace', 'policy', tables=['name_mention_policy', 'characters']):
            # INSERT OR REPLACE triggers BEFORE INSERT conflict capture
            db._conn.execute(
                "INSERT OR REPLACE INTO name_mention_policy (character_id, mode, identity_snapshot) VALUES (1, 'auto', '{}')"
            )
            # Update Bob then revert Bob (no-op net change should be ignored)
            db._conn.execute("UPDATE characters SET cn_name='鲍勃临时' WHERE id=2")
            db._conn.execute("UPDATE characters SET cn_name='鲍勃' WHERE id=2")
            # Also change Alice so we can force a conflict later
            db._conn.execute("UPDATE characters SET cn_name='爱丽丝2' WHERE id=1")
            db._conn.commit()

        # Verify concurrent edit causes conflict and marks batch status 'partial'
        with capture_action(db, 'batch-partial', 'edit', tables=['name_mention_policy']):
            db._conn.execute(
                "INSERT OR REPLACE INTO name_mention_policy (character_id, mode, identity_snapshot) VALUES (1, 'always_name', '{}')"
            )
            db._conn.commit()

        # Delete row manually so undo sees conflict (current != after)
        db._conn.execute("DELETE FROM name_mention_policy WHERE character_id=1")
        db._conn.commit()
        conflict_res = undo_batch(db, 'batch-partial')
        assert conflict_res['conflicts'] == 1
        assert conflict_res['restored'] == 0
        # Batch status becomes 'partial'
        status = db._conn.execute(
            "SELECT status FROM name_auto_apply_batches WHERE batch_id='batch-partial'"
        ).fetchone()[0]
        assert status == 'partial'

        # Re-insert conflicting state and restore batch-replace? Alice is '爱丽丝2' and policy deleted -> conflict
        r2 = undo_batch(db, 'batch-replace')
        assert r2['conflicts'] == 1
        # Alice's edit is preserved
        assert db._conn.execute("SELECT cn_name FROM characters WHERE id=1").fetchone()[0] == '爱丽丝2'
    finally:
        db.close()


def test_undo_batch_blocks_deleting_newly_created_character_still_referenced(tmp_path):
    """If a batch creates a character that is later referenced by a dialogue, undo rolls back and marks conflict."""
    db = ProjectDatabase(str(tmp_path / 'ref.db'))
    try:
        db.connect()
        with capture_action(db, 'batch-new-char', 'discovery', tables=['characters']):
            db.insert_characters([dict(variable='n', display_name='Nora', cn_name='诺拉')])
        cid = db._conn.execute("SELECT id FROM characters WHERE variable='n'").fetchone()[0]

        # Later external edit adds a reference to @@RTN{cid}@@ in a dialogue
        db.insert_dialogues([
            dict(original_text='Hi Nora', translated_text='你好诺拉', is_translated=True)
        ])
        db._conn.execute(
            "UPDATE dialogues SET original_template=?, translated_template=? WHERE id=1",
            (f'Hi @@RTN{cid}@@', f'你好@@RTN{cid}@@'),
        )
        db._conn.commit()

        res = undo_batch(db, 'batch-new-char')
        assert res['conflicts'] == 1
        assert res['restored'] == 0
        # Character Nora must still exist
        assert db._conn.execute("SELECT COUNT(*) FROM characters WHERE id=?", (cid,)).fetchone()[0] == 1
    finally:
        db.close()


def test_apply_verified_edge_cases_and_guard_and_concurrent_error(tmp_path, monkeypatch):
    """Cover empty targets, invalid entries, duplicate keys, missing/corrupt cache, partial & concurrent ValueError."""
    db = ProjectDatabase(str(tmp_path / 'apply_edges.db'))
    try:
        db.insert_characters([
            dict(display_name='Alice', cn_name='爱丽丝'),
            dict(display_name='May', cn_name='梅'),
        ])
        db.insert_dialogues([
            dict(original_text='Hi Alice', translated_text='你好爱丽丝', is_translated=True),
            dict(original_text='May I?', translated_text='我可以吗？', is_translated=True),
            dict(original_text='May waits.', translated_text='梅等待。', is_translated=True),
            dict(original_text='Alice laughs.', translated_text='爱丽丝笑了。', is_translated=True),
        ])

        # Empty targets
        assert apply_verified(db, [], None, 'batch-empty') == dict(applied=0, skipped_apply=0)

        # Guard raises immediately
        def boom():
            raise RuntimeError('cancelled')
        with pytest.raises(RuntimeError, match='cancelled'):
            apply_verified(db, [dict(key='dialogue-1')], boom, 'batch-guard')

        idx = db.review_index(True, True)
        t1, t2, t3, t4 = (idx[f'dialogue-{i}'] for i in range(1, 5))

        # Cache valid high-confidence for t2 (ordinary), corrupt JSON for t3, missing for t4
        review_targets(
            db,
            _translator({
                'dialogue-1': dict(status='bind', confidence='high', links=[_link(1, 'Alice', '爱丽丝')]),
                'dialogue-2': dict(status='ordinary', confidence='high', links=[]),
            }),
            [t1, t2],
            Mock(),
            mode='smart',
            return_failures=True,
        )
        # Corrupt JSON cache entry for t3
        db._conn.execute(
            "INSERT OR REPLACE INTO name_review_cache (fingerprint, result) VALUES (?, ?)",
            (t3['ai_key'], '{bad json'),
        )
        db._conn.commit()

        # Construct mix of invalid/duplicate/stale/policy-mismatch/already-reviewed/non-list targets
        bad_policy = dict(t1, _policy_sig='stale-sig')
        bad_positions = dict(t1, positions='not-a-list')
        bad_pos_sig = dict(t1, positions=[dict(id=999, source='Ghost', source_n=1, target='鬼', target_n=1)])
        targets = [
            'not-a-dict',
            dict(key=123),
            dict(key='dialogue-999'),
            bad_policy,
            bad_positions,
            bad_pos_sig,
            dict(t1),  # valid bind
            dict(t1),  # duplicate key skipped
            dict(t2),  # ordinary -> ignore path
            dict(t3),  # corrupt cache JSON -> skipped
            dict(t4),  # missing cache -> skipped
        ]
        # Verify stale policy_sig, non-list positions, and mismatched position signature are rejected
        assert apply_verified(db, [bad_policy, bad_positions, bad_pos_sig], lambda: None, 'batch-bad') == dict(
            applied=0, skipped_apply=3,
        )

        # Force concurrent ValueError inside apply_reviews once to verify rollback/skip safety
        orig_apply = db.apply_reviews
        monkeypatch.setattr(db, 'apply_reviews', Mock(side_effect=ValueError('concurrent edit')))
        res_err = apply_verified(db, [t1], lambda: None, 'batch-concurrent-err')
        assert res_err == dict(applied=0, skipped_apply=1)

        # Restore real apply_reviews and run mixed batch
        monkeypatch.setattr(db, 'apply_reviews', orig_apply)
        mixed_targets = [
            'not-a-dict',
            dict(key=123),
            dict(key='dialogue-999'),
            dict(t1),  # valid bind
            dict(t1),  # duplicate key skipped
            dict(t2),  # ordinary -> ignore path
            dict(t3),  # corrupt cache JSON -> skipped
            dict(t4),  # missing cache -> skipped
        ]
        res = apply_verified(db, mixed_targets, lambda: None, 'batch-mixed')
        assert res['applied'] == 2
        assert res['skipped_apply'] == len(mixed_targets) - 2

        # Re-applying already reviewed t1/t2 must skip both
        assert apply_verified(db, [t1, t2], lambda: None, 'batch-again') == dict(
            applied=0, skipped_apply=2,
        )
    finally:
        db.close()
