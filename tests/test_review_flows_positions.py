"""Real-world flow tests for name_review_positions (spans, locks, token mapping, display highlights)."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from database import ProjectDatabase
from services.name_review_positions import (
    describe_positions,
    enrich_positions_for_display,
    group_review_targets,
    manual_lock,
    normalize_unknown_spans,
    position_input,
    position_signature,
    resolve_target_span,
    serialize_discovery_spans,
    template_token_spans,
    validate_span,
)


def _pos(
    oid: str,
    source: str,
    start: int,
    end: int,
    *,
    source_n: int = 1,
    candidates: list[int] | None = None,
    decision: str = 'pending',
    cid: int = 1,
    target: str = '',
    target_n: int = 1,
    excluded: bool = False,
    origin: str = 'auto',
    reason: str = '',
) -> dict:
    return {
        'occurrence_id': oid,
        'source': source,
        'source_n': source_n,
        'start': start,
        'end': end,
        'candidates': [1] if candidates is None else candidates,
        'decision': decision,
        'id': cid,
        'target': target,
        'target_n': target_n,
        'excluded': excluded,
        'origin': origin,
        'reason': reason,
    }


def _names(names: dict[str, str], values: dict[str, str] | None = None):
    return SimpleNamespace(names=names, values=names if values is None else values)


class TestPositionInputAndDescribe:
    def test_legacy_row_without_positions_returns_none(self):
        row = {'original': 'Alice greeted Bob.'}
        assert position_input(row) is None
        assert describe_positions(row) == (None, {})
        assert position_signature(row) == ''

    def test_non_list_positions_rejected(self):
        with pytest.raises(ValueError, match='无效的人名位置列表'):
            position_input({'original': 'Alice', 'positions': {'bad': True}})

    @pytest.mark.parametrize('mutator', [
        lambda p: p.update(occurrence_id=''),
        lambda p: p.update(decision='unknown'),
        lambda p: p.update(source='  '),
        lambda p: p.update(source_n=0),
        lambda p: p.update(start=True),
        lambda p: p.update(end=99),
        lambda p: p.update(source='Wrong'),
        lambda p: p.update(target='安娜', target_n=0),
        lambda p: p.update(candidates=[0]),
        lambda p: p.update(candidates='1'),
        lambda p: p.update(excluded='no'),
        lambda p: p.update(origin=123),
        lambda p: p.update(reason=None),
    ])
    def test_invalid_position_entry_rejected(self, mutator):
        text = 'Alice waved.'
        p = _pos('o1', 'Alice', 0, 5)
        mutator(p)
        with pytest.raises(ValueError, match='无效或重复的人名位置'):
            position_input({'original': text, 'positions': [p]})

    def test_duplicate_occurrence_id_rejected(self):
        text = 'Alice and Alice'
        p1 = _pos('dup', 'Alice', 0, 5, source_n=1)
        p2 = _pos('dup', 'Alice', 10, 15, source_n=2)
        with pytest.raises(ValueError, match='无效或重复的人名位置'):
            position_input({'original': text, 'positions': [p1, p2]})

    def test_describe_positions_filters_locked_fixed_excluded_and_role_spans(self):
        text = 'Alice saw Alice and Bob near Anna'
        p_locked = _pos('o1', 'Alice', 0, 5, source_n=1, decision='bind', origin='manual', target='安娜')
        p_overlap_locked = _pos('o2', 'Alice', 0, 5, source_n=1, decision='pending')
        p_fixed = _pos('o3', 'Alice', 10, 15, source_n=2, decision='deferred')
        p_excluded = _pos('o4', 'Bob', 20, 23, excluded=True)
        p_role_blocked = _pos('o5', 'Anna', 29, 33, candidates=[2])
        row = {
            'original': text,
            'positions': [p_locked, p_overlap_locked, p_fixed, p_excluded, p_role_blocked],
            'fixed_links': [{'source': 'Alice', 'source_n': 2}],
            'has_locked_role_spans': True,
            'role_unresolved_spans': [{'start': 29, 'end': 33}],
        }
        assert manual_lock(p_locked) is True
        assert manual_lock(p_fixed) is False
        positions, questions = describe_positions(row)
        assert len(positions) == 5
        assert questions == {}

    def test_group_review_targets_matches_same_evidence_different_local_ids(self):
        r1 = {
            'key': 'dialogue-1',
            'ai_key': 'shared-ai',
            'original': 'Alice greeted Bob',
            'positions': [
                _pos('loc-a', 'Alice', 0, 5, candidates=[1]),
                _pos('loc-b', 'Bob', 14, 17, candidates=[2]),
            ],
        }
        r2 = {
            'key': 'dialogue-2',
            'ai_key': 'shared-ai',
            'original': 'Alice greeted Bob',
            'positions': [
                _pos('loc-y', 'Bob', 14, 17, candidates=[2]),
                _pos('loc-x', 'Alice', 0, 5, candidates=[1]),
            ],
        }
        r3 = {
            'key': 'dialogue-3',
            'ai_key': 'shared-ai',
            'original': 'Alice greeted Bob',
            'positions': [
                _pos('loc-z', 'Alice', 0, 5, candidates=[1], decision='ordinary'),
                _pos('loc-w', 'Bob', 14, 17, candidates=[2]),
            ],
        }
        groups = group_review_targets([r1, r2, r3])
        assert len(groups) == 2
        sizes = sorted(len(v) for v in groups.values())
        assert sizes == [1, 2]


class TestSpanAndDiscoveryHelpers:
    def test_validate_span_checks_types_bounds_and_expected(self):
        assert validate_span('你好Alice', 2, 7, 'Alice') is True
        assert validate_span(None, 0, 1) is False
        assert validate_span('Alice', False, 2) is False
        assert validate_span('Alice', 2, 2) is False
        assert validate_span('Alice', -1, 2) is False
        assert validate_span('Alice', 0, 6) is False
        assert validate_span('Alice', 0, 5, 'Bob') is False

    def test_resolve_target_span_code_points_and_edge_cases(self):
        text = '😀 安娜对安娜说'
        assert resolve_target_span(text, '安娜', 1) == (2, 4)
        assert resolve_target_span(text, '安娜', 2) == (5, 7)
        assert resolve_target_span(text, '安娜', 3) is None
        assert resolve_target_span('', '安娜', 1) is None
        assert resolve_target_span(text, '   ', 1) is None
        assert resolve_target_span(text, '安娜', 0) is None
        assert resolve_target_span(text, '安娜', True) is None

    def test_normalize_and_serialize_discovery_spans(self):
        text = 'We visited Harbor and Harbor with Zephyr.'
        raw_spans = [
            'not-a-dict',
            {'start': 11, 'end': 17, 'text': '  '},
            {'start': 11, 'end': 17, 'text': 'Wrong'},
            {'start': 11, 'end': 17, 'text': 'Harbor'},
            {'start': 11, 'end': 17, 'text': 'Harbor'},  # duplicate
            {'start': 22, 'end': 28, 'text': 'Harbor'},
            {'start': 34, 'end': 40, 'text': 'Zephyr'},
        ]
        assert normalize_unknown_spans('', raw_spans) == []
        normed = normalize_unknown_spans(text, raw_spans, dismissed={'zephyr'})
        assert [(s['start'], s['end'], s['norm']) for s in normed] == [
            (11, 17, 'harbor'),
            (22, 28, 'harbor'),
        ]
        filtered = serialize_discovery_spans(text, raw_spans, norm='ZEPHYR')
        assert [(s['start'], s['end'], s['text']) for s in filtered] == [(34, 40, 'Zephyr')]


class TestTemplateTokenAndDisplayEnrichment:
    def test_template_token_spans_edge_cases_and_fallback_matching(self):
        assert template_token_spans('a', 'a', None) == []
        assert template_token_spans('plain text', 'plain text', _names({})) == []
        # Leading literal mismatch
        assert template_token_spans('Bob hi', 'Alice @@RTN1@@', _names({'1': '安娜'})) == []
        # Trailing literal mismatch
        assert template_token_spans('Hi 安娜!', 'Hi @@RTN1@@.', _names({'1': '安娜'})) == []
        # Adjacent tokens without tail when saved name changed cannot infer boundary
        assert template_token_spans('安娜鲍勃', '@@RTN1@@@@RTN2@@', _names({'1': '新安娜', '2': '鲍勃'})) == []
        # Renamed character at middle position uses tail delimiter
        spans = template_token_spans('Hi 阿娜 and 鲍勃!', 'Hi @@RTN1@@ and @@RTN2@@!',
                                     _names({'1': '安娜', '2': '鲍勃'}), rendered=False)
        assert spans == [
            {'id': 1, 'start': 3, 'end': 5, 'text': '阿娜'},
            {'id': 2, 'start': 10, 'end': 12, 'text': '鲍勃'},
        ]
        # Rendered mode uses current values strictly
        assert template_token_spans('Hi 阿娜!', 'Hi @@RTN1@@!', _names({'1': '安娜'}, {'1': '安娜'}), rendered=True) == []
        rendered_spans = template_token_spans('Hi 安娜!', 'Hi @@RTN1@@!', _names({'1': '旧名'}, {'1': '安娜'}), rendered=True)
        assert rendered_spans == [{'id': 1, 'start': 3, 'end': 5, 'text': '安娜'}]

    def test_enrich_positions_for_display_non_mutating_and_rendered_shifts(self):
        assert enrich_positions_for_display({'original': 'hi', 'positions': None}) == []
        # Non-dict item and invalid source span are skipped gracefully
        orig = 'Alice told Bob that Alice cares.'
        raw = '旧安娜告诉鲍勃，她很在乎。'
        before = '新安娜姐告诉鲍勃，她很在乎。'
        dst_tpl = '@@RTN1@@告诉@@RTN2@@，她很在乎。'
        names = _names({'1': '旧安娜', '2': '鲍勃'}, {'1': '新安娜姐', '2': '鲍勃'})
        positions = [
            'ignore-me',
            _pos('bad', 'Ghost', 90, 95, decision='bind', cid=1, target='旧安娜'),
            _pos('o1', 'Alice', 0, 5, source_n=1, decision='bind', cid=1, target='旧安娜'),
            _pos('o2', 'Bob', 11, 14, source_n=1, decision='bind', cid=2, target='鲍勃'),
            _pos('o3', 'Alice', 20, 25, source_n=2, decision='pronoun', cid=1, target='她'),
            _pos('o4', 'Alice', 0, 5, source_n=1, decision='bind', cid=1, target='不存在'),
        ]
        row = {
            'original': orig,
            'raw': raw,
            'before': before,
            '_dst_template': dst_tpl,
            'is_translated': True,
        }
        enriched = enrich_positions_for_display(row, positions, names=names)
        # Original input must not be mutated
        assert 'target_start' not in positions[2]
        by_id = {p['occurrence_id']: p for p in enriched}
        assert by_id['bad'].get('target_start') is None
        assert (by_id['o1']['target_start'], by_id['o1']['target_end']) == (0, 3)
        assert (by_id['o1']['rendered_target_start'], by_id['o1']['rendered_target_end']) == (0, 4)
        assert (by_id['o2']['target_start'], by_id['o2']['target_end']) == (5, 7)
        assert (by_id['o2']['rendered_target_start'], by_id['o2']['rendered_target_end']) == (6, 8)
        # Pronoun shifted by +1 due to 旧安娜(3) -> 新安娜姐(4)
        assert (by_id['o3']['target_start'], by_id['o3']['target_end']) == (8, 9)
        assert (by_id['o3']['rendered_target_start'], by_id['o3']['rendered_target_end']) == (9, 10)
        assert 'target_start' not in by_id['o4']

    def test_enrich_positions_before_equals_raw_and_mismatched_template(self):
        row = {
            'original': 'Alice smiled',
            'raw': '安娜笑了',
            'before': '安娜笑了',
            '_dst_template': '@@RTN1@@笑了',
            'is_translated': True,
            'positions': [_pos('o1', 'Alice', 0, 5, decision='bind', cid=1, target='安娜')],
        }
        out = enrich_positions_for_display(row, names=_names({'1': '安娜'}))
        assert (out[0]['rendered_target_start'], out[0]['rendered_target_end']) == (0, 2)

        # Untranslated clears rendered_target_*
        row_untr = {
            'original': 'Alice smiled',
            'raw': '安娜笑了',
            'before': '',
            'is_translated': False,
            'positions': [{**_pos('o1', 'Alice', 0, 5, decision='bind', cid=1, target='安娜'),
                           'target_start': 0, 'target_end': 2,
                           'rendered_target_start': 0, 'rendered_target_end': 2}],
        }
        out_untr = enrich_positions_for_display(row_untr)
        assert 'target_start' not in out_untr[0]
        assert 'rendered_target_start' not in out_untr[0]

        # Template token count mismatch skips rendered offsets safely
        row_bad = {
            'original': 'Alice smiled',
            'raw': '安娜笑了',
            'before': '安娜小姐笑了',
            '_dst_template': '@@RTN1@@小姐笑了',
            'is_translated': True,
            'positions': [_pos('o1', 'Alice', 0, 5, decision='bind', cid=1, target='安娜'),
                          _pos('o2', 'Alice', 0, 5, decision='bind', cid=2, target='笑了')],
        }
        out_bad = enrich_positions_for_display(row_bad, names=_names({'1': '安娜'}, {'1': '安娜'}))
        assert 'rendered_target_start' not in out_bad[0]

        # Rebuilt template mismatch (extra text drift) skips rendered offsets safely
        row_drift = {
            'original': 'Alice smiled',
            'raw': '安娜微微笑了',
            'before': '安娜小姐笑了',
            '_dst_template': '@@RTN1@@笑了',
            'is_translated': True,
            'positions': [_pos('o1', 'Alice', 0, 5, decision='bind', cid=1, target='安娜')],
        }
        out_drift = enrich_positions_for_display(row_drift, names=_names({'1': '安娜'}, {'1': '安娜小姐'}))
        assert 'rendered_target_start' not in out_drift[0]

        # Pronoun overlapping a bound anchor is not mapped to rendered text
        row_ov = {
            'original': 'Alice smiled',
            'raw': '安娜笑了',
            'before': '安娜小姐笑了',
            '_dst_template': '@@RTN1@@笑了',
            'is_translated': True,
            'positions': [
                _pos('o1', 'Alice', 0, 5, decision='bind', cid=1, target='安娜'),
                _pos('o2', 'Alice', 0, 5, decision='pronoun', cid=1, target='安娜'),
            ],
        }
        out_ov = enrich_positions_for_display(row_ov, names=_names({'1': '安娜'}, {'1': '安娜小姐'}))
        assert 'rendered_target_start' in out_ov[0]
        assert 'rendered_target_start' not in out_ov[1]

    def test_enrich_positions_with_real_sqlite_review_row(self, tmp_path):
        db = ProjectDatabase(str(tmp_path / 'pos_real.db'))
        try:
            db.insert_characters([
                dict(display_name='Alice', cn_name='安娜'),
                dict(display_name='Bob', cn_name='鲍勃'),
            ])
            db.insert_dialogues([
                dict(file_path='game/script.rpy', line_number=1, label='start',
                     original_text='Alice asked Bob, and Alice waited.',
                     translated_text='安娜问了鲍勃，然后她等了一会儿。',
                     is_translated=True),
            ])
            row = db.review_index(True, True)['dialogue-1']
            a, b, a2 = row['positions']
            db.apply_reviews([{
                'key': row['key'],
                'fingerprint': row['fingerprint'],
                'positions': [
                    dict(a, decision='bind', id=1, target='安娜'),
                    dict(b, decision='bind', id=2, target='鲍勃'),
                    dict(a2, decision='pronoun', id=1, target='她'),
                ],
            }], True, True)
            db._conn.execute("UPDATE characters SET cn_name='安娜琳达' WHERE id=1")
            db._conn.commit()
            db.invalidate_name_caches()
            updated = db.review_index(True, True)['dialogue-1']
            names = db.name_templates()
            enriched = enrich_positions_for_display(updated, names=names)
            by_oid = {p['occurrence_id']: p for p in enriched}
            assert updated['before'].startswith('安娜琳达')
            assert (by_oid[a['occurrence_id']]['rendered_target_start'],
                    by_oid[a['occurrence_id']]['rendered_target_end']) == (0, 4)
            # Bob shifts right by 2 code points (安娜 -> 安娜琳达)
            assert (by_oid[b['occurrence_id']]['rendered_target_start'],
                    by_oid[b['occurrence_id']]['rendered_target_end']) == (6, 8)
            assert (by_oid[a2['occurrence_id']]['rendered_target_start'],
                    by_oid[a2['occurrence_id']]['rendered_target_end']) == (11, 12)
        finally:
            db.close()
