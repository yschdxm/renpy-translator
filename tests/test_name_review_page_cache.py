from hashlib import sha256

from server.api.names import ReviewPageIn
from services import name_review


def ready_row(row_id, proposed, *, kind='dialogue', batch_key=''):
    return dict(
        key=f'{kind}-{row_id}', fingerprint=f'row-{row_id}', kind=kind,
        batch_key=batch_key, links=[{'id': 1}], proposed=proposed,
        linked=False, status='rule', confidence='rule',
    )


class ReviewDatabase:
    def __init__(self, *rows):
        self._review_index = {row['key']: row for row in rows}

    def review_index(self, pending, deep, rescan):
        return self._review_index


def test_ready_summary_reused_across_pages_tabs_and_selection(monkeypatch):
    first = ready_row(1, {1: '爱丽丝', 2: '贝尔'}, batch_key='first-link')
    second = ready_row(2, {1: '艾丽丝'}, kind='ui')
    db = ReviewDatabase(first, second)
    request = ReviewPageIn(tab='ready', size=1)
    calls = []
    original = name_review.batch_digest

    def count_digest(rows, **kwargs):
        calls.append(len(rows))
        return original(rows, **kwargs)

    monkeypatch.setattr(name_review, 'batch_digest', count_digest)

    assert name_review.page(db, request, batch=True) == [first, second]
    assert name_review.page(db, request, review_scope=True) == [first, second]
    assert not calls

    page1 = name_review.page(db, request)
    expected_digest = sha256((
        first['fingerprint'] + first['batch_key'] + second['fingerprint']
        + name_review.fingerprint([second['links'], second['proposed']])
    ).encode()).hexdigest()
    assert page1['digest'] == expected_digest
    assert page1['proposed'] == {1: '艾丽丝', 2: '贝尔'}
    assert page1['rows'] == [first]
    assert page1['chosen'] == []
    page1['proposed'][1] = '调用方修改'

    assert name_review.page(db, request.model_copy(update={'tab': 'check'}))['digest'] == ''
    page2 = name_review.page(db, request.model_copy(update={'page': 2, 'selection': True}))
    assert page2['digest'] == expected_digest
    assert page2['proposed'] == {1: '艾丽丝', 2: '贝尔'}
    assert page2['rows'] == [second]
    assert page2['chosen'] == [
        {key: row[key] for key in ('key', 'fingerprint', 'links', 'proposed', 'linked', 'status')}
        for row in [first, second]
    ]
    assert calls == [2]


def test_ready_summary_respects_filters_explicit_keys_and_index_replacement():
    first = ready_row(1, {1: '爱丽丝'})
    second = ready_row(2, {1: '艾丽丝'}, kind='ui')
    db = ReviewDatabase(first, second)
    request = ReviewPageIn(tab='ready')
    initial = name_review.page(db, request)

    by_kind = name_review.page(db, request.model_copy(update={'kind': 'dialogue'}))
    by_key = name_review.page(db, request.model_copy(update={'result_keys': [first['key']]}))
    assert by_kind == by_key
    assert by_key['proposed'] == first['proposed']
    assert by_key['digest'] != initial['digest']
    empty = name_review.page(db, request.model_copy(update={'result_keys': []}))
    assert empty['total'] == 0
    assert empty['proposed'] == {}
    assert empty['digest'] == sha256().hexdigest()
    assert name_review.page(db, request) == initial

    replacement = {**first, 'fingerprint': 'updated-row', 'proposed': {1: '小爱'}}
    db._review_index = {replacement['key']: replacement}
    updated = name_review.page(db, request)
    assert updated['digest'] != initial['digest']
    assert updated['proposed'] == {1: '小爱'}
    assert updated['selectable_total'] == 1
