"""Rule-link regressions and a differential check of target spelling matching."""

from random import Random
from time import perf_counter

import pytest

import services.name_review as name_review
from services.name_matching.analyzer import check_target_span_boundary
from services.name_matching.target_spellings import TargetSpellingTrie
from services.name_matching.unicode_text import build_nfc_view, scan_protected_spans
from services.name_review import _reverse_candidates_outside_protected, build_templates, classify, group
from services.name_template import NameTemplates


def _previous_matches(text, spellings):
    """Retain the old sorted scan as an independent oracle."""
    protected = scan_protected_spans(text)
    view = build_nfc_view(text)
    nfc = view.nfc_text
    ordered = sorted(spellings, key=lambda value: (-len(value), value))
    pos = 0
    while pos < len(nfc):
        start = view.nfc_to_orig[pos]
        protected_end = None
        for a, b in protected:
            if a <= start < b:
                protected_end = b
                break
        if protected_end is not None:
            while pos < len(nfc) and view.nfc_to_orig[pos] < protected_end:
                pos += 1
            continue
        for value in ordered:
            if not nfc.startswith(value, pos):
                continue
            end = pos + len(value)
            span = view.map_span(pos, end)
            if span is not None and check_target_span_boundary(
                text, *span, protected_spans=protected, grapheme_bounds=view.orig_grapheme_bounds,
            ):
                yield span[0], span[1], spellings[value]
                pos = end
                break
        else:
            pos += 1


def test_reverse_trie_agrees_with_sorted_scan():
    spellings = {
        '爱丽': ['1'], '爱丽丝': ['2', '3'], '鲍勃': ['4'], '安': ['5'],
        'José': ['6'], 'Jose': ['7'], '阿丽': ['8'], '阿丽[wait]': ['9'],
        'Jean': ['10'], 'Jean-Luc': ['11'], 'राम': ['12'], 'رائد': ['13'],
    }
    trie = TargetSpellingTrie(spellings)
    fragments = [
        '', '她看到爱丽丝和鲍勃', '我很安全。安！', '阿丽[wait]', 'Jean-LucX',
        'Jean-Luc', 'José', 'Jose\u0301', 'Jose', 'josé', '[José [x]]',
        '{color=José}', 'Jean2', 'Jean_Luc', 'राम', 'रामा', 'رائد', '👩\u200d🔬',
    ]
    rng = Random(23)
    inputs = fragments + [
        ''.join(part + rng.choice(['', ', ', '。', ' ']) for part in rng.choices(fragments, k=8))
        for _ in range(250)
    ]
    for text in inputs:
        expected = list(_previous_matches(text, spellings))
        assert list(trie.find(text)) == expected, text
        assert _reverse_candidates_outside_protected(text, trie) == {
            cid for _, _, cids in expected for cid in cids
        }, text

    assert list(trie.find('阿丽[wait]')) == [(0, 2, ['8'])]
    assert _reverse_candidates_outside_protected('爱丽丝', trie) == {'2', '3'}
    assert _reverse_candidates_outside_protected('josé', trie) == set()


def _names():
    return NameTemplates(
        [
            dict(id=1, display_name='Alice', cn_name='爱丽丝'),
            dict(id=2, display_name='Bob', cn_name='鲍勃'),
            dict(id=3, display_name='May', cn_name='梅'),
            dict(id=4, display_name='René', cn_name='René', keep_original=True),
        ],
        policies={'3': 'review'},
        surface_forms=[
            dict(character_id=1, lang='und', surface_form='Ally', form_type='alias', auto_link=True),
        ],
    )


def _row(original, raw):
    return dict(
        id=1, kind='dialogue', original=original, raw=raw, is_translated=bool(raw),
        file='script.rpy', line=1, label='scene', speaker='', src='', dst='', reviewed=0,
    )


@pytest.mark.parametrize('raw', ['你好爱丽丝！', ''])
def test_confirmed_alias_builds_rule_links(raw):
    names = _names()
    row, = classify(names, [_row('Hello Ally!', raw)], {}, False)
    assert row['status'] == 'rule'
    assert group(row) == 'ready'
    link, = row['links']
    assert row['fixed_links'] == row['links']
    assert (link['id'], link['source'], link['start'], link['end']) == (1, 'Ally', 6, 10)
    assert build_templates(row, row['links'], names) == (
        'Hello @@RTN1@@!', '你好@@RTN1@@！' if raw else '',
    )


def test_reordered_translation_and_nfc_spans_are_preserved():
    names = _names()
    original = '[Ally] Ally met Bob and Rene\u0301, then Ally left.'
    raw = '[爱丽丝] 鲍勃和爱丽丝遇见了 Rene\u0301，然后爱丽丝走了。'
    row, = classify(names, [_row(original, raw)], {}, False)
    assert row['status'] == 'rule'
    assert [(link['id'], link['source_n'], link['target_n']) for link in row['links']] == [
        (1, 2, 2), (2, 1, 1), (4, 1, 1), (1, 3, 3),
    ]
    for link in row['links']:
        assert original[link['start']:link['end']] == link['source']
        assert raw[link['target_start']:link['target_end']] == link['target']
    assert build_templates(row, row['links'], names) == (
        '[Ally] @@RTN1@@ met @@RTN2@@ and @@RTN4@@, then @@RTN1@@ left.',
        '[爱丽丝] @@RTN2@@和@@RTN1@@遇见了 @@RTN4@@，然后@@RTN1@@走了。',
    )


def test_mixed_row_keeps_confirmed_alias_fixed():
    names = _names()
    row, = classify(names, [_row('Ally spoke to May.', '爱丽丝和梅说话。')], {}, False)
    assert row['status'] == 'partial'
    link, = row['fixed_links']
    assert (link['source'], link['target'], link['target_start'], link['target_end']) == (
        'Ally', '爱丽丝', 0, 3,
    )
    assert [span['text'] for span in row['occurrence_unresolved_spans']] == ['May']


def test_overlapping_target_ordinal_stays_pending():
    names = NameTemplates([
        dict(id=1, display_name='Alice', cn_name='哈哈哈'),
        dict(id=2, display_name='Bob', cn_name='哈哈'),
    ])
    raw = '哈哈哈哈哈'
    assert names.bind('@@RTN1@@@@RTN2@@', raw) == '@@RTN1@@@@RTN2@@'
    row, = classify(names, [_row('Alice and Bob', raw)], {}, False)
    assert row['status'] == 'uncertain'
    assert not row['links']
    assert not row['fixed_links']
    assert [span['text'] for span in row['occurrence_unresolved_spans']] == ['Alice', 'Bob']


def _benchmark():
    """Time 500 synthetic rows with no hits, including one trie construction."""
    texts = ['x' * 66 + f' line {i:08d}' for i in range(500)]
    print('spellings  previous_s  trie_s  speedup')
    for size in (10, 100, 1000):
        spellings = {f'Name{i:05d}': [str(i)] for i in range(size)}
        start = perf_counter()
        previous = [
            {cid for _, _, ids in _previous_matches(text, spellings) for cid in ids}
            for text in texts
        ]
        old_time = perf_counter() - start
        start = perf_counter()
        trie = TargetSpellingTrie(spellings)
        current = [_reverse_candidates_outside_protected(text, trie) for text in texts]
        new_time = perf_counter() - start
        assert previous == current
        print(f'{size:9d}  {old_time:10.4f}  {new_time:6.4f}  {old_time / new_time:6.1f}x')

    spellings = {f'译名{chr(0x4e00 + i)}': [str(i + 1)] for i in range(222)}
    names = NameTemplates([
        dict(id=int(cids[0]), display_name=f'Character{cids[0]}', cn_name=value)
        for value, cids in spellings.items()
    ])
    rows = [
        {
            **_row('Someone spoke.', f'有人站起来说话。[{name}]' + (name if i % 3 == 0 else '')),
            'id': i + 1,
            'line': i + 1,
        }
        for i, name in enumerate(list(spellings) * 5)
    ]
    class PreviousMatcher:
        def find(self, raw):
            return _previous_matches(raw, spellings)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(name_review.ReviewEvidence, '_reverse_trie', lambda self, lang: PreviousMatcher())
        start = perf_counter()
        previous = classify(names, rows, {}, True)
        old_time = perf_counter() - start
    start = perf_counter()
    current = classify(names, rows, {}, True)
    new_time = perf_counter() - start
    assert previous == current
    print(f'classify {len(rows)} rows: {old_time:.4f}s -> {new_time:.4f}s')


if __name__ == '__main__':
    _benchmark()
