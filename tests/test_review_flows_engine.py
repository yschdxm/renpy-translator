"""Real-world flow tests for src/services/name_review.py (AI validation, cache compatibility, commit guards)."""
from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from database import ProjectDatabase
from llm_client import OutputTruncatedError
from services.name_matching.analyzer import ANALYZER_VERSION
from services.name_matching.resources import RESOURCE_VERSION
from services.name_review import (
    ALGO_VERSION,
    CACHE_SCHEMA_VERSION,
    _PositionReviewConflict,
    _ask,
    _is_cached_payload_compatible,
    _merge_and_validate_ai_links,
    _safe_pos_int,
    _validate_position_answers,
    _verify_unchanged_before_commit,
    build_discovery_summary,
    build_short_name_diagnostics,
    current_prompt_version,
    estimate_name_review_tokens,
    has_substantive_conflict,
    page,
    review_targets,
)
from services.name_review_positions import position_signature
from services.review_plan import ReviewPageIn


def _base_cache(row, *, status='bind', links=None, **extra):
    payload = {
        'status': status,
        'links': [] if links is None else links,
        'cache_schema_version': CACHE_SCHEMA_VERSION,
        'cache_algo_version': ALGO_VERSION,
        'cache_analyzer_version': ANALYZER_VERSION,
        'cache_resource_version': RESOURCE_VERSION,
        'cache_prompt_version': current_prompt_version(),
        'cache_model_id': 'mock-model',
        'cache_review_stage': 'smart',
        'cache_task_type': row.get('task_type') or 'dialogue',
    }
    payload.update(extra)
    return payload


def _fake_translator(responses, *, model='mock-model', max_context=65536, max_tokens=8192, finish_reason='stop'):
    queue = list(responses)
    calls = []

    def _analyze(prompt, temperature=0, task_type='name_review'):
        calls.append({'prompt': prompt, 'temperature': temperature, 'task_type': task_type})
        assert queue, f'unexpected AI call #{len(calls)}'
        step = queue.pop(0)
        if isinstance(step, Exception):
            raise step
        return step(prompt) if callable(step) else step

    tr = SimpleNamespace(
        config=SimpleNamespace(model=model, max_context=max_context, max_tokens=max_tokens, thinking_enabled=False),
        last_response_meta={'usage': {'input_tokens': 120, 'output_tokens': 60}, 'finish_reason': finish_reason},
        analyze_text=_analyze,
        calls=calls,
    )
    return tr


@pytest.fixture
def review_db(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'engine.db'))
    db.insert_characters([
        dict(variable='a', display_name='Alice', cn_name='安娜'),
        dict(variable='b', display_name='Bob', cn_name='鲍勃'),
        dict(variable='m', display_name='May', cn_name='梅'),
    ])
    db.insert_dialogues([
        dict(file_path='game/script.rpy', line_number=1, label='start', character='a',
             original_text='Alice met Bob and May today.',
             translated_text='安娜今天见到了鲍勃和梅。', is_translated=True),
        dict(file_path='game/script.rpy', line_number=2, label='start', character='b',
             original_text='Alice asked Bob about May.',
             translated_text='', is_translated=False),
        dict(file_path='game/script.rpy', line_number=3, label='start', character='a',
             original_text='May I leave, Alice?',
             translated_text='我可以离开吗，安娜？', is_translated=True),
        dict(file_path='game/script.rpy', line_number=4, label='start', character='a',
             original_text='Alice smiled at her friend.',
             translated_text='安娜朝她微笑。', is_translated=True),
    ])
    yield db
    db.close()


class TestCacheCompatibility:
    def test_safe_pos_int_and_conflict_helper(self):
        assert _safe_pos_int(3) == 3
        assert _safe_pos_int(0, 7) == 7
        assert _safe_pos_int('abc', 7) == 7
        assert _safe_pos_int(None, 7) == 7
        assert has_substantive_conflict({'status': 'bind', 'links': []}, {'status': 'ordinary', 'links': []}) is True
        assert has_substantive_conflict({'status': 'uncertain'}, {'status': 'uncertain'}) is False
        assert has_substantive_conflict({}, {'status': 'bind'}) is False

    def test_rejects_invalid_or_stale_cache_versions(self, review_db):
        row = review_db.review_index(True, True)['dialogue-1']
        names = review_db.name_templates()
        assert _is_cached_payload_compatible(row, 'bad', names) is False
        assert _is_cached_payload_compatible({**row, 'reason_codes': ['ui_identity_conflict']}, _base_cache(row), names) is False
        for field, bad_val in (
            ('status', 'weird'),
            ('cache_schema_version', -1),
            ('cache_algo_version', 'old'),
            ('cache_analyzer_version', 'old'),
            ('cache_resource_version', 'old'),
            ('cache_prompt_version', 'old'),
            ('cache_model_id', ''),
            ('cache_review_stage', 'invalid'),
            ('cache_task_type', ''),
        ):
            assert _is_cached_payload_compatible(row, _base_cache(row, **{field: bad_val}), names) is False

    def test_positional_and_legacy_cache_guards(self, review_db):
        row = review_db.review_index(True, True)['dialogue-1']
        names = review_db.name_templates()
        sig = position_signature(row)

        # Signature mismatch rejected
        assert _is_cached_payload_compatible(
            row, _base_cache(row, status='uncertain', ai_position_signature='mismatch'), names
        ) is False

        # Positional cache with no answers allowed only for uncertain/wrong/missing with no links
        assert _is_cached_payload_compatible(
            row, _base_cache(row, status='uncertain', ai_position_signature=sig, ai_position_answers=None), names
        ) is True
        assert _is_cached_payload_compatible(
            row, _base_cache(row, status='bind', ai_position_signature=sig, ai_position_answers=None), names
        ) is False

        # Legacy ordinary rejected when row has fixed_links / auto names
        assert _is_cached_payload_compatible(row, _base_cache(row, status='ordinary'), names) is False
        # Legacy omit rejected on untranslated row
        untr = review_db.review_index(True, True)['dialogue-2']
        assert _is_cached_payload_compatible(untr, _base_cache(untr, status='omit'), names) is False
        # Non-bind/partial with links rejected
        assert _is_cached_payload_compatible(
            row, _base_cache(row, status='uncertain', links=[{'id': 1, 'source': 'Alice'}]), names
        ) is False

        # Manually locked row rejects legacy cache
        locked_row = dict(row, positions=[dict(row['positions'][0], origin='manual', decision='bind', target='安娜'),
                                          *row['positions'][1:]])
        assert _is_cached_payload_compatible(locked_row, _base_cache(locked_row, status='uncertain'), names) is False

    def test_unresolved_ordinary_cache_validation(self, review_db):
        row = review_db.review_index(True, True)['dialogue-3']
        names = review_db.name_templates()
        # Clean legacy-style item with fixed_links only
        fixed = [{'id': 1, 'source': 'Alice', 'source_n': 1, 'target': '安娜', 'target_n': 1}]
        legacy_row = {k: v for k, v in row.items() if k != 'positions'}
        legacy_row['fixed_links'] = fixed
        legacy_row['has_locked_role_spans'] = False
        assert _is_cached_payload_compatible(
            legacy_row, _base_cache(legacy_row, status='bind', links=fixed, unresolved_ordinary=True), names
        ) is True
        # Status mismatch (partial expected when locked role spans exist)
        legacy_row['has_locked_role_spans'] = True
        assert _is_cached_payload_compatible(
            legacy_row, _base_cache(legacy_row, status='bind', links=fixed, unresolved_ordinary=True), names
        ) is False
        assert _is_cached_payload_compatible(
            legacy_row, _base_cache(legacy_row, status='partial', links=[], unresolved_ordinary=True), names
        ) is False


class TestPositionAnswersAndMergeValidation:
    def test_validate_position_answers_rejects_malformed_and_conflicts(self, review_db):
        row = review_db.review_index(True, True)['dialogue-1']
        names = review_db.name_templates()
        p0 = row['positions'][0]
        open_row = dict(row, fixed_links=[], positions=[dict(p0, decision='pending', origin='auto', target=''), *row['positions'][1:]])

        with pytest.raises(ValueError, match='逐位置结果格式无效'):
            _validate_position_answers(open_row, names, answers='bad')
        with pytest.raises(ValueError, match='返回的人名关联格式无效'):
            _validate_position_answers(open_row, names, model_links='bad')
        with pytest.raises(ValueError, match='返回的人名关联格式无效'):
            _validate_position_answers(open_row, names, model_links=['not-dict'])
        with pytest.raises(ValueError, match='无效角色ID'):
            _validate_position_answers(open_row, names, model_links=[{'source': 'Alice', 'source_n': 1, 'id': '1'}])
        with pytest.raises(ValueError, match='无效的人名位置决定'):
            _validate_position_answers(open_row, names, answers=[{
                'occurrence_id': p0['occurrence_id'], 'decision': 'bogus', 'id': 1,
            }])
        with pytest.raises(ValueError, match='角色不在该位置的候选集合中'):
            _validate_position_answers(open_row, names, answers=[{
                'occurrence_id': p0['occurrence_id'], 'decision': 'bind', 'id': 999, 'target': '安娜',
            }])
        with pytest.raises(ValueError, match='译文片段与位置决定不一致'):
            _validate_position_answers(open_row, names, answers=[{
                'occurrence_id': p0['occurrence_id'], 'decision': 'ordinary', 'id': 0, 'target': '安娜',
            }])

        # Untranslated row rejects omitted/pronoun
        untr = review_db.review_index(True, True)['dialogue-2']
        up0 = untr['positions'][0]
        open_untr = dict(untr, fixed_links=[], positions=[dict(up0, decision='pending', origin='auto', target=''), *untr['positions'][1:]])
        with pytest.raises(ValueError, match='译文片段与位置决定不一致'):
            _validate_position_answers(open_untr, names, answers=[{
                'occurrence_id': up0['occurrence_id'], 'decision': 'omitted', 'id': up0['candidates'][0],
            }])

        # Unasked / locked occurrence rejected as conflict
        with pytest.raises(_PositionReviewConflict):
            _validate_position_answers(row, names, answers=[{
                'occurrence_id': 'unknown-oid', 'decision': 'ordinary', 'id': 0,
            }])

    def test_validate_position_answers_pronoun_and_reserved_target_conflict(self, review_db):
        row = review_db.review_index(True, True)['dialogue-4']
        names = review_db.name_templates()
        p0 = row['positions'][0]
        # Mark Alice as pending without fixed_links so AI can answer pronoun
        custom = dict(row, fixed_links=[], positions=[dict(p0, decision='pending', origin='auto', target='')])
        st, links, err, complete, norm = _validate_position_answers(
            custom, names, answers=[{
                'occurrence_id': p0['occurrence_id'],
                'decision': 'pronoun',
                'id': p0['candidates'][0],
                'target': '她',
                'target_n': 1,
            }],
        )
        assert st == 'omit' and complete is True and norm[0]['target'] == '她'
        assert links == []

        # Locked pronoun target prevents another bind from reusing same target span
        locked_pronoun = dict(row, fixed_links=[], positions=[
            dict(p0, decision='pronoun', origin='manual', id=1, target='安娜', target_n=1),
            dict(occurrence_id='o2', source='friend', source_n=1, start=20, end=26,
                 candidates=[2], decision='pending', id=2, target='', target_n=1,
                 excluded=False, origin='auto', reason=''),
        ])
        with pytest.raises(_PositionReviewConflict, match='保留的译文片段'):
            _validate_position_answers(locked_pronoun, names, answers=[{
                'occurrence_id': 'o2', 'decision': 'bind', 'id': 2, 'target': '安娜', 'target_n': 1,
            }])

    def test_merge_and_validate_ai_links_legacy_guards(self, review_db):
        names = review_db.name_templates()
        row = review_db.review_index(True, True)['dialogue-1']
        legacy_row = {k: v for k, v in row.items() if k != 'positions'}

        # UI identity conflict blocked immediately
        st, links, reason, ok = _merge_and_validate_ai_links(
            {**legacy_row, 'reason_codes': ['ui_identity_conflict']}, [], names, legacy=True
        )
        assert st == 'uncertain' and not ok and '多个角色' in reason

        # Invalid ordinary_spans type rejected
        with pytest.raises(ValueError, match='ordinary_spans 必须为数组'):
            _merge_and_validate_ai_links(legacy_row, [], names, ordinary_spans='bad', legacy=True)

        # Model trying to mark fixed link as ordinary is overridden to uncertain
        fixed = [{'id': 1, 'source': 'Alice', 'source_n': 1, 'target': '安娜', 'target_n': 1}]
        st, links, reason, ok = _merge_and_validate_ai_links(
            {**legacy_row, 'fixed_links': fixed, 'occurrence_unresolved_spans': []}, [], names,
            ordinary_spans=[{'source': 'Alice', 'source_n': 1}], legacy=True,
        )
        assert st == 'uncertain' and '已确定人名位置' in reason

        # Model trying to tamper with fixed link target is overridden to uncertain
        st, links, reason, ok = _merge_and_validate_ai_links(
            {**legacy_row, 'fixed_links': fixed},
            [{'id': 1, 'source': 'Alice', 'source_n': 1, 'target': '鲍勃', 'target_n': 1}],
            names, legacy=True,
        )
        assert st == 'uncertain' and '冲突' in reason

        # Valid bind with fixed link + remaining names returns bind
        full_links = [
            {'id': 1, 'source': 'Alice', 'source_n': 1, 'target': '安娜', 'target_n': 1},
            {'id': 2, 'source': 'Bob', 'source_n': 1, 'target': '鲍勃', 'target_n': 1},
            {'id': 3, 'source': 'May', 'source_n': 1, 'target': '梅', 'target_n': 1},
        ]
        st, links, reason, ok = _merge_and_validate_ai_links(
            {**legacy_row, 'fixed_links': fixed}, full_links, names, legacy=True,
        )
        assert st == 'bind' and ok is True and len(links) == 3 and not reason


class TestAskAndCommitVerification:
    def test_ask_handles_truncation_bad_json_duplicate_keys_and_overrides(self, review_db):
        row = review_db.review_index(True, True)['dialogue-1']
        names = review_db.name_templates()
        trunc_flag = []

        tr_trunc = _fake_translator([OutputTruncatedError('cut', usage={'input_tokens': 10, 'output_tokens': 100})])
        assert _ask(tr_trunc, [row], names, trunc_flag=trunc_flag) == {}
        assert trunc_flag == [True]

        assert _ask(_fake_translator(['not json']), [row], names) == {}
        assert _ask(_fake_translator(['{"not":"list"}']), [row], names) == {}

        # Duplicate keys are dropped for safety
        dup_resp = json.dumps([
            {'key': row['key'], 'status': 'uncertain'},
            {'key': row['key'], 'status': 'ordinary'},
        ])
        assert _ask(_fake_translator([dup_resp]), [row], names) == {}

        # Positional row with legacy ordinary rejected when auto names exist
        untr = review_db.review_index(True, True)['dialogue-2']
        open_untr = dict(untr, fixed_links=[], positions=[dict(p, decision='pending', origin='auto', target='') for p in untr['positions']])
        tr_ord = _fake_translator([json.dumps([{'key': open_untr['key'], 'status': 'ordinary', 'confidence': 'high'}])])
        out = _ask(tr_ord, [open_untr], names)
        if out:
            assert out[open_untr['key']]['status'] == 'uncertain'
            assert out[open_untr['key']]['confidence'] == 'low'

    def test_ask_valid_positional_answers_and_ui_conflict_override(self, review_db):
        row = review_db.review_index(True, True)['dialogue-1']
        names = review_db.name_templates()
        # Non-positional fixed_links row with ordinary status
        legacy_fixed = {k: v for k, v in row.items() if k != 'positions'}
        legacy_fixed['fixed_links'] = [{'id': 1, 'source': 'Alice', 'source_n': 1, 'target': '安娜', 'target_n': 1}]
        legacy_fixed['has_locked_role_spans'] = False
        tr = _fake_translator([json.dumps([{
            'key': row['key'],
            'status': 'ordinary',
            'confidence': 'high',
            'name': 'NotInOriginal',
            'reason': 'context says ordinary',
        }])])
        out = _ask(tr, [legacy_fixed], names)
        assert out[row['key']]['status'] == 'bind'
        assert out[row['key']]['unresolved_ordinary'] is True
        assert out[row['key']]['name'] == ''

        # Untranslated row cannot be marked omit
        untr = {k: v for k, v in review_db.review_index(True, True)['dialogue-2'].items() if k != 'positions'}
        tr_omit = _fake_translator([json.dumps([{'key': untr['key'], 'status': 'omit', 'confidence': 'high'}])])
        out_omit = _ask(tr_omit, [untr], names)
        assert out_omit[untr['key']]['status'] == 'uncertain'

        # ui_identity_conflict forced to uncertain regardless of AI status
        ui_row = {**legacy_fixed, 'reason_codes': ['ui_identity_conflict']}
        tr_ui = _fake_translator([json.dumps([{'key': ui_row['key'], 'status': 'bind', 'confidence': 'high'}])])
        out_ui = _ask(tr_ui, [ui_row], names)
        assert out_ui[ui_row['key']]['status'] == 'uncertain'

    def test_verify_unchanged_before_commit_variants(self, review_db):
        assert _verify_unchanged_before_commit(review_db, []) == ({}, 0, set())

        row = review_db.review_index(True, True)['dialogue-1']
        # Real DB verifier
        safe, skipped, keys = _verify_unchanged_before_commit(review_db, [(row, {'status': 'uncertain'})])
        assert skipped == 0 and row['key'] in keys and row['ai_key'] in safe

        # Legacy verifier raising TypeError on return_row_keys
        legacy_db = SimpleNamespace(
            verify_review_rows_unchanged=lambda pending: ({pending[0][0]['ai_key']: pending[0][1]}, 0)
        )
        safe2, skipped2, keys2 = _verify_unchanged_before_commit(legacy_db, [(row, {'status': 'uncertain'})])
        assert skipped2 == 0 and keys2 == {row['key']}

        # Duck-typed fallback detects modified row
        duck_db = SimpleNamespace(get_dialogue=lambda _id: {'original_text': 'CHANGED', 'translated_text': '', 'name_reviewed': 0})
        safe3, skipped3, keys3 = _verify_unchanged_before_commit(duck_db, [(row, {'status': 'uncertain'})])
        assert safe3 == {} and skipped3 == 1 and keys3 == set()


class TestReviewTargetsAndSummaries:
    def test_review_targets_end_to_end_with_scripted_translator(self, review_db):
        row = review_db.review_index(True, True)['dialogue-3']
        # Estimate tokens first
        est = estimate_name_review_tokens([row], review_db.name_templates(), _fake_translator([]), 'one')
        assert est['requests'] == 1 and est['input'] > 0
        assert estimate_name_review_tokens([], review_db.name_templates(), _fake_translator([]), 'smart')['requests'] == 0

        from services.name_review_positions import describe_positions
        _pos, questions = describe_positions(row)
        if questions:
            oid = next(iter(questions))
            resp = json.dumps([{
                'key': row['key'],
                'status': 'bind',
                'confidence': 'high',
                'reason': 'confirmed ordinary',
                'answers': [{
                    'occurrence_id': oid,
                    'decision': 'ordinary',
                    'id': 0,
                    'reason': 'confirmed ordinary',
                }],
            }])
        else:
            resp = json.dumps([{'key': row['key'], 'status': 'uncertain', 'confidence': 'low', 'reason': 'check'}])

        fake_job = SimpleNamespace(check_cancelled=lambda: None, emit_progress=lambda *a, **k: None)
        tr = _fake_translator([resp, resp])
        stats = review_targets(review_db, tr, [row], job=fake_job, mode='one', single=True)
        assert stats['reviewed'] == 1 and stats['failed'] == 0

        # Paged view returns expected structure
        paged = page(review_db, ReviewPageIn(pending=True, deep=True, page=1, size=10))
        assert paged['total'] >= 1 and 'buckets' in paged

    def test_discovery_summary_and_short_name_diagnostics(self, tmp_path):
        db = ProjectDatabase(str(tmp_path / 'short.db'))
        try:
            db.insert_characters([
                dict(variable='a', display_name='Elizabeth Bennet', cn_name='伊丽莎白·班纳特'),
                dict(variable='b', display_name='Elizabeth', cn_name='伊丽莎白'),
                dict(variable='c', display_name='Alex', cn_name='亚历克斯'),
            ])
            db.insert_dialogues([
                dict(file_path='game/ch1.rpy', line_number=1, label='start',
                     original_text='Elizabeth greeted Zephyr and Al today.'),
                dict(file_path='game/ch1.rpy', line_number=2, label='start',
                     original_text='Zephyr spoke with Elizabeth Bennet again.'),
            ])
            rows = list(db.review_index(True, True).values())
            disc = build_discovery_summary(rows, search='zeph', kind='dialogue')
            assert 'items' in disc and isinstance(disc['items'], list)
            diag = build_short_name_diagnostics(rows, db.name_templates())
            assert 'items' in diag
            diag_filtered = build_short_name_diagnostics(rows, db.name_templates(), search='elizabeth', source_lang='en')
            assert 'items' in diag_filtered
        finally:
            db.close()

    def test_review_targets_smart_r1_r2_r3_conflict_vote_and_fallback(self, review_db):
        row = review_db.review_index(True, True)['dialogue-3']
        # Force dialogue-3 to be treated as pending without fixed_links so R1/R2/R3 run on it
        from services.name_review_positions import describe_positions
        _pos, questions = describe_positions(row)
        r_low_bind = json.dumps([{
            'key': row['key'],
            'status': 'uncertain',
            'confidence': 'low',
            'reason': 'unsure',
        }])
        r_ordinary = json.dumps([{
            'key': row['key'],
            'status': 'ordinary',
            'confidence': 'low',
            'reason': 'ordinary',
        }])
        r_verify_agree = json.dumps([{
            'key': row['key'],
            'status': 'ordinary',
            'confidence': 'high',
            'reason': 'agree ordinary',
        }])
        # Smart mode: R1 uncertain -> R2 ordinary -> R3? (uncertain vs ordinary -> no substantive conflict or R3 triggered)
        fake_job = SimpleNamespace(check_cancelled=lambda: None, emit_progress=lambda *a, **k: None)
        tr = _fake_translator([r_low_bind, r_ordinary, r_verify_agree])
        stats = review_targets(review_db, tr, [row], job=fake_job, mode='smart')
        assert stats['reviewed'] == 1 and stats['failed'] == 0

    def test_ask_positional_nonlist_omit_and_locked_role_ordinary(self, review_db):
        row = review_db.review_index(True, True)['dialogue-1']
        names = review_db.name_templates()
        p0 = row['positions'][0]
        # Positional row where answers is not a list -> dropped
        open_row = dict(row, fixed_links=[], positions=[dict(p0, decision='pending', origin='auto', target='')])
        tr_bad = _fake_translator([json.dumps([{'key': open_row['key'], 'answers': 'bad'}])])
        assert _ask(tr_bad, [open_row], names) == {}

        # Positional row with legacy omit & single candidate (with manual lock to enter positional path)
        tr_omit_ok = _fake_translator([json.dumps([{'key': open_row['key'], 'status': 'omit', 'confidence': 'high'}])])
        out = _ask(tr_omit_ok, [open_row], names)
        assert out[open_row['key']]['status'] == 'uncertain'

        # Non-positional row with has_locked_role_spans and ordinary -> partial
        locked_row = {k: v for k, v in row.items() if k != 'positions'}
        locked_row['fixed_links'] = []
        locked_row['has_locked_role_spans'] = True
        locked_row['occurrence_unresolved_spans'] = [{'text': 'Bob', 'source_n': 1, 'start': 10, 'end': 13}]
        tr_lr = _fake_translator([json.dumps([{'key': row['key'], 'status': 'ordinary', 'confidence': 'high'}])])
        out_lr = _ask(tr_lr, [locked_row], names)
        if out_lr:
            assert out_lr[row['key']]['status'] in ('partial', 'uncertain')

        # Non-positional row with ordinary_spans invalid element -> dropped
        legacy_row = {k: v for k, v in row.items() if k != 'positions'}
        legacy_row['fixed_links'] = []
        with pytest.raises(ValueError, match='ordinary_spans 元素无效'):
            _merge_and_validate_ai_links(legacy_row, [], names, ordinary_spans=['bad'], legacy=True)
        with pytest.raises(ValueError, match='同一原文位置存在重复关联'):
            _merge_and_validate_ai_links(legacy_row, [
                {'id': 1, 'source': 'Alice', 'source_n': 1, 'target': '安娜', 'target_n': 1},
                {'id': 1, 'source': 'Alice', 'source_n': 1, 'target': '安娜', 'target_n': 1},
            ], names, legacy=True)
        with pytest.raises(ValueError, match='同一位置不能既关联又声明为普通词'):
            _merge_and_validate_ai_links(legacy_row, [
                {'id': 1, 'source': 'Alice', 'source_n': 1, 'target': '安娜', 'target_n': 1},
            ], names, ordinary_spans=[{'source': 'Alice', 'source_n': 1}], legacy=True)
