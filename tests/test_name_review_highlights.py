import asyncio
from types import SimpleNamespace
import pytest

from database import ProjectDatabase
from server.api.names import DiscoveryIn, ReviewPageIn, review_discovery
from services.name_review import build_discovery_summary, page, scan
from services.name_review_positions import (
    enrich_positions_for_display,
    normalize_unknown_spans,
    resolve_target_span,
    serialize_discovery_spans,
)


@pytest.fixture
def db(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'highlights.db'))
    db.insert_characters([
        dict(display_name='Alice', cn_name='爱丽丝'),
        dict(display_name='May', cn_name='梅'),
    ])
    yield db
    db.close()


def test_rule_row_page_preserves_positions_and_does_not_mutate_cache(db):
    db.insert_dialogues([
        dict(original_text='😀 Hi Alice and Alice!', translated_text='😀 你好爱丽丝和爱丽丝！', is_translated=True),
    ])
    # 插入已有译文时数据库会自动生成整句模板；清掉它才能得到尚未确认的规则行。
    with db._conn:
        db._conn.execute("UPDATE dialogues SET original_template='', translated_template=''")
    req = ReviewPageIn(tab='ready', pending=True, deep=True)
    res = page(db, req)
    assert res['total'] == 1
    row = res['rows'][0]
    assert row['confidence'] == 'rule'
    assert len(row['positions']) == 2
    assert all(not k.startswith('_') for k in row)

    p1, p2 = row['positions']
    assert row['original'][p1['start']:p1['end']] == 'Alice'
    assert row['original'][p2['start']:p2['end']] == 'Alice'
    assert (p1['source_n'], p2['source_n']) == (1, 2)
    assert row['raw'][p1['target_start']:p1['target_end']] == '爱丽丝'
    assert row['raw'][p2['target_start']:p2['target_end']] == '爱丽丝'
    assert p1['target_start'] < p2['target_start']
    assert (p1['rendered_target_start'], p1['rendered_target_end']) == (p1['target_start'], p1['target_end'])
    assert (p2['rendered_target_start'], p2['rendered_target_end']) == (p2['target_start'], p2['target_end'])

    # Mutating returned positions must not pollute cached review_index rows.
    p1['decision'] = 'ordinary'
    p1['candidates'].append(999)
    cached = db.review_index(True, True)[row['key']]
    assert cached['positions'][0]['decision'] == 'bind'
    assert 999 not in cached['positions'][0]['candidates']


def test_repeated_may_with_emoji_and_keep_original_rendered_spans(db):
    # Repeated May with emoji prefix and case variant
    orig = '🌟 May told May that she may go.'
    raw = '🌟 梅告诉梅她可以去。'
    db.insert_dialogues([
        dict(original_text=orig, translated_text=raw, is_translated=True),
    ])
    rows = scan(db, include_pending=True, deep=True)
    row = rows[0]
    pos_by_n = {(p['source'], p['source_n']): p for p in row['positions']}
    assert ('May', 1) in pos_by_n and ('May', 2) in pos_by_n
    # Code-point indices after emoji 🌟 (length 1 in Python)
    assert orig[pos_by_n[('May', 1)]['start']:pos_by_n[('May', 1)]['end']] == 'May'
    assert orig[pos_by_n[('May', 2)]['start']:pos_by_n[('May', 2)]['end']] == 'May'
    assert pos_by_n[('May', 1)]['start'] == 2
    assert pos_by_n[('May', 2)]['start'] == 11

    # Confirm both May occurrences (different targets) and ordinary for lowercase may if present
    submitted = []
    for p in row['positions']:
        if p['source'] == 'May' and p['source_n'] == 1:
            submitted.append(dict(p, decision='bind', id=2, target='梅', target_n=1))
        elif p['source'] == 'May' and p['source_n'] == 2:
            submitted.append(dict(p, decision='bind', id=2, target='梅', target_n=2))
        else:
            submitted.append(dict(p, decision='ordinary', id=0, target='', target_n=1))
    db.apply_reviews([dict(key=row['key'], fingerprint=row['fingerprint'], positions=submitted)], True, True)

    # Toggle keep_original so `before` renders "🌟 May告诉May她可以去。" while `raw` remains "🌟 梅告诉梅她可以去。"
    db.keep_original_names(True, False)
    res = page(db, ReviewPageIn(tab='done', pending=True, deep=True))
    done_row = res['rows'][0]
    assert done_row['before'] == '🌟 May告诉May她可以去。'
    assert done_row['raw'] == raw
    bound_mays = [p for p in done_row['positions'] if p['decision'] == 'bind']
    assert len(bound_mays) == 2
    m1, m2 = bound_mays
    assert done_row['raw'][m1['target_start']:m1['target_end']] == '梅'
    assert done_row['raw'][m2['target_start']:m2['target_end']] == '梅'
    assert m1['target_start'] < m2['target_start']
    assert done_row['before'][m1['rendered_target_start']:m1['rendered_target_end']] == 'May'
    assert done_row['before'][m2['rendered_target_start']:m2['rendered_target_end']] == 'May'
    assert m1['rendered_target_start'] == 2
    assert m2['rendered_target_start'] == 7


def test_merged_target_span_for_repeated_may(db):
    orig = 'May and May arrived.'
    raw = '梅到了。'
    db.insert_dialogues([dict(original_text=orig, translated_text=raw, is_translated=True)])
    row = scan(db, include_pending=True, deep=True)[0]
    submitted = [
        dict(p, decision='bind', id=2, target='梅', target_n=1)
        for p in row['positions']
    ]
    db.apply_reviews([dict(key=row['key'], fingerprint=row['fingerprint'], positions=submitted)], True, True)
    db.keep_original_names(True, False)
    done_row = page(db, ReviewPageIn(tab='done', pending=True, deep=True))['rows'][0]
    assert done_row['before'] == 'May到了。'
    bound = [p for p in done_row['positions'] if p['decision'] == 'bind']
    assert len(bound) == 2
    # Both source occurrences point to the same target span in both raw and before.
    assert bound[0]['target_start'] == bound[1]['target_start'] == 0
    assert bound[0]['target_end'] == bound[1]['target_end'] == 1
    assert bound[0]['rendered_target_start'] == bound[1]['rendered_target_start'] == 0
    assert bound[0]['rendered_target_end'] == bound[1]['rendered_target_end'] == 3


def test_discovery_real_spans_long_sentence_and_dismissed(db):
    prefix = '😀 ' + ('a ' * 110)
    long_text = prefix + 'We met Lord Vance and New Avalon yesterday.'
    db.insert_dialogues([
        dict(original_text=long_text, translated_text='', is_translated=False),
    ])

    rows = scan(db, include_pending=True, deep=True)
    row = rows[0]
    assert row['unknown_spans']
    for sp in row['unknown_spans']:
        assert long_text[sp['start']:sp['end']] == sp['text']
        assert sp['start'] >= len(prefix)

    # build_discovery_summary keeps full original & real spans for long sentences
    summary = build_discovery_summary(rows)
    by_norm = {item['norm']: item for item in summary['items']}
    assert 'lord vance' in by_norm
    sample = by_norm['lord vance']['samples'][0]
    assert sample['original'] == long_text
    assert sample['spans']
    for sp in sample['spans']:
        assert sample['original'][sp['start']:sp['end']] == sp['text']
        assert sp['norm'] == 'lord vance'

    # Test /review/discovery API handler for include_sentences=False and True
    async def _run_sync(fn, *args, **kwargs):
        return fn(*args, **kwargs)

    state = SimpleNamespace(db=db, run_sync=_run_sync)
    res_summary = asyncio.run(review_discovery(DiscoveryIn(pending=True, include_sentences=False), state))
    assert 'sentences' not in res_summary
    item_summary = next(i for i in res_summary['items'] if i['norm'] == 'lord vance')
    assert item_summary['samples'][0]['spans']

    res_full = asyncio.run(review_discovery(DiscoveryIn(pending=True, include_sentences=True), state))
    assert 'sentences' in res_full
    sent = res_full['sentences'][row['key']]
    assert sent['original'] == long_text
    assert any(
        sent['original'][sp['start']:sp['end']] == 'Lord Vance'
        for sp in sent['spans']
    )

    # Dismissing a word removes it from unknown_spans
    db.dismiss_discovery_word('Lord Vance')
    rows_after = scan(db, include_pending=True, deep=True)
    assert all(sp['norm'] != 'lord vance' for sp in rows_after[0]['unknown_spans'])


def test_position_helpers_validation():
    assert resolve_target_span('😀 梅和梅', '梅', 2) == (4, 5)
    assert resolve_target_span('😀 梅和梅', '梅', 3) is None
    spans = normalize_unknown_spans(
        '😀 Hello New Avalon',
        [
            {'start': 8, 'end': 18, 'text': 'New Avalon'},
            {'start': 0, 'end': 99, 'text': 'Bad'},
            {'start': 8, 'end': 18, 'text': 'New Avalon'},
        ],
    )
    assert spans == [{'start': 8, 'end': 18, 'text': 'New Avalon', 'norm': 'new avalon'}]
    assert serialize_discovery_spans('😀 Hello New Avalon', spans, norm='NEW AVALON') == spans
    assert enrich_positions_for_display({'original': 'hi', 'positions': []}) == []


def test_anchor_projection_handles_reordered_shared_adjacent_and_pronoun():
    from types import SimpleNamespace
    from services.name_review_positions import enrich_positions_for_display
    names = SimpleNamespace(values={'1': '她们', '2': '梅'})
    row = dict(original='ABCD', raw='梅艾她', before='梅她们她',
               _dst_template='@@RTN2@@@@RTN1@@她')
    positions = [dict(start=i, end=i+1, id=cid, target=t, target_n=1, decision=decision)
                 for i, (cid,t,decision) in enumerate([
                     (1,'艾','bind'),(2,'梅','bind'),(1,'艾','bind'),(1,'她','pronoun')])]
    out = enrich_positions_for_display(row, positions, names=names)
    assert [p['rendered_target_start'] for p in out] == [1,0,1,3]
    # Inconsistent raw anchors must not borrow a previous mention's token.
    positions[2]['target'] = '她'
    out = enrich_positions_for_display(row, positions, names=names)
    assert all('rendered_target_start' not in p for p in out)
