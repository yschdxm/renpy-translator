"""合成索引隔离候选范围，临时项目验证实际建议写入。"""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from database import ProjectDatabase
from server.api.name_dispatch import apply_group
from server.api.review import ai_review
from server.errors import ApiError
from services.name_advice import analyze, apply_advice, collect
from services.name_discovery import history
from services.name_matching.resources import SUPPORTED_40_LANGUAGES
from services.review_plan import Request, plan


@pytest.fixture
def db(tmp_path):
    project = ProjectDatabase(str(tmp_path / 'scope.db'))
    project.connect()
    try:
        yield project
    finally:
        project.close()


def _row(i, lang='en', layer='Chinese', kind='dialogue', refs=('Mira',)):
    return dict(key=f'{kind}-{i}', kind=kind, id=i, source_lang=lang, tl_language=layer,
                original=f'example {i} with Mira and Livia', raw=f'译文 {i}',
                discovery_refs=list(refs))


def _plan(db, **filters):
    items = []
    req = Request(domain='names', workspace='discovery', mode='smart', filters=filters)
    preview, targets = plan(db, req, advice_out=items)
    assert not targets and preview['count'] == preview['advice_count'] == len(items)
    return preview, items


def _model(action='dismiss'):
    def respond(prompt, **kwargs):
        assert kwargs['task_type'] == 'name_advice'
        answers = []
        for record in json.loads(prompt.splitlines()[-1]):
            answer = dict(key=record['key'], action=action, confidence='high', reason='test')
            if action == 'set_policy':
                answer['mode'] = 'speaker_only'
            if action == 'add_alias':
                answer['character_id'] = record['candidates'][0]['id']
            answers.append(answer)
        return json.dumps(answers)

    return Mock(analyze_text=Mock(side_effect=respond))


def test_discovery_intersects_row_filters_before_aggregating_and_searches_names(db, monkeypatch):
    rows = [_row(1, refs=['Mira', 'Livia']), _row(2, lang='es'), _row(3, layer='chinese'),
            _row(4, kind='ui'), _row(5), _row(6, refs=['Livia'])]
    index = {r['key']: r for r in rows}
    monkeypatch.setattr(db, 'review_index', lambda *args: index)
    filters = dict(result_keys=[k for k in index if k != 'dialogue-5'], kind='dialogue',
                   source_lang=' EN ', tl_language=' Chinese ', search=' mIR ')
    preview, items = _plan(db, **filters)
    assert [i['word'] for i in items] == ['Mira']
    assert items[0]['evidence']['row_keys'] == ['dialogue-1']
    assert preview['total'] == items[0]['row_count'] == items[0]['count'] == 1
    model = _model()
    analyze(model, items, Mock())
    sent, = json.loads(model.analyze_text.call_args.args[0].splitlines()[-1])
    assert [r['key'] for r in sent['evidence_rows']] == ['dialogue-1']
    assert index['dialogue-1']['discovery_refs'] == ['Mira', 'Livia']


@pytest.mark.parametrize('filters', [
    {'result_keys': []}, {'result_keys': ['missing']}, {'source_lang': 'fr'},
    {'tl_language': 'chinese'}, {'kind': 'ui'}, {'search': 'example'},
])
def test_empty_discovery_never_falls_back_to_project(db, monkeypatch, filters):
    monkeypatch.setattr(db, 'review_index', lambda *args: {'dialogue-1': _row(1)})
    preview, items = _plan(db, **filters)
    model = _model()
    assert analyze(model, items, Mock()) == []
    model.analyze_text.assert_not_called()
    assert preview['total'] == 0 and 'token_estimate' not in preview


def test_discovery_languages_do_not_share_evidence(db, monkeypatch):
    rows = [_row(i, lang=lang) for i, lang in enumerate(
        (*SUPPORTED_40_LANGUAGES, 'sr-Latn', 'sr-Cyrl', 'es-419', 'und'), 1)]
    monkeypatch.setattr(db, 'review_index', lambda *args: {r['key']: r for r in rows})
    for row in rows:
        _, (item,) = _plan(db, source_lang=row['source_lang'])
        assert item['evidence']['row_keys'] == [row['key']]
        assert item['source_lang'] == row['source_lang']


def test_filtered_discovery_respects_explicit_pending_scope(db):
    db.insert_dialogues([dict(original_text='I met Mira.'),
                         dict(original_text='I met Livia.', translated_text='译文', is_translated=True)])
    _, items = _plan(db, pending=False)
    assert [i['word'] for i in items] == ['Livia']
    assert {i['word'] for i in _plan(db)[1]} == {'Mira', 'Livia'}


@pytest.mark.asyncio
async def test_stale_preview_after_ninth_translation_changes_never_starts_job(db, monkeypatch):
    async def run_sync(fn):
        return fn()

    rows = [_row(i) for i in range(1, 10)]
    monkeypatch.setattr(db, 'review_index', lambda *args: {r['key']: r for r in rows})
    state = SimpleNamespace(db=db, translator=None, jobs=Mock(), run_sync=run_sync)
    req = Request(domain='names', workspace='discovery', mode='smart')
    preview = await ai_review(req, state)
    assert preview['count'] == 1
    req.digest = preview['digest']
    rows[8]['raw'] = '人工译文'
    with pytest.raises(ApiError) as exc:
        await ai_review(req, state)
    assert exc.value.code == 'STALE_SCOPE'
    state.jobs.create.assert_not_called()


@pytest.mark.parametrize('key,change', [
    ('dialogue-1', {'source_lang': 'es'}),
    ('dialogue-1', {'tl_language': 'chinese'}),
    ('dialogue-9', {'original': 'another Mira'}),
    ('dialogue-9', {'raw': '人工译文'}),
    ('dialogue-9', {'source_lang': 'es'}),
    ('dialogue-9', {'tl_language': 'chinese'}),
    ('dialogue-9', {'discovery_refs': ['Livia']}),
    ('dialogue-9', None),
])
def test_recheck_every_selected_row_without_sending_extra_text(db, monkeypatch, key, change):
    rows = [_row(i) for i in range(1, 11)]
    index = {r['key']: r for r in rows}
    monkeypatch.setattr(db, 'review_index', lambda *args: index)
    item, = collect(db, 'discovery', rows[:9])
    model = _model()
    advice, = analyze(model, [item], Mock())
    prompt = model.analyze_text.call_args.args[0]
    assert 'example 9' not in prompt and '译文 9' not in prompt
    assert 'rows_digest' not in prompt
    assert len(advice['evidence']['rows']) == 8
    assert len(advice['evidence']['row_keys']) == 9
    assert 'example 9' not in json.dumps(advice, ensure_ascii=False)
    if change is None:
        del index[key]
    else:
        index[key].update(change)
    with pytest.raises(ValueError, match='重新收集'):
        apply_advice(db, json.loads(json.dumps(advice)))
    assert not history(db) and not db.get_dismissed_discovery_words()


@pytest.mark.parametrize('change', ['rows', 'row_keys', 'sample_text'])
def test_inconsistent_saved_evidence_cannot_be_applied(db, monkeypatch, change):
    row = _row(1)
    monkeypatch.setattr(db, 'review_index', lambda *args: {row['key']: row})
    advice, = analyze(_model(), collect(db, 'discovery', [row]), Mock())
    evidence = advice['evidence']
    if change == 'sample_text':
        evidence['rows'][0]['original'] = 'different'
    else:
        evidence[change] = []
    with pytest.raises(ValueError, match='重新收集'):
        apply_advice(db, advice)
    assert not history(db)


def test_batch_rechecks_only_own_word_and_selected_keys(db):
    db.insert_dialogues([dict(original_text=f'I met Mira and Livia today. {i}') for i in range(10)])
    rows = list(db.review_index(True, True).values())
    items = collect(db, 'discovery', rows[:9])
    assert {i['word'] for i in items} == {'Mira', 'Livia'}
    advice = analyze(_model(), items, Mock())
    db._conn.execute("UPDATE dialogues SET original_text='I left.' WHERE id=?", (rows[9]['id'],))
    db._conn.commit()
    db.invalidate_name_caches()
    assert apply_group(db, advice, 'same-row', automatic=False) == ([], 2)
    assert {r['word'] for r in history(db)} == {'Mira', 'Livia'}


def test_batch_skips_only_stale_advice_and_guards_alias(db, monkeypatch):
    db.insert_characters([dict(display_name='Anna')])
    rows = [_row(i) for i in range(1, 10)] + [_row(10, refs=['Livia'])]
    monkeypatch.setattr(db, 'review_index', lambda *args: {r['key']: r for r in rows})
    items = collect(db, 'discovery', rows)
    advice = analyze(_model('add_alias'), items, Mock())
    rows[8]['source_lang'] = 'fr'
    pending, applied = apply_group(db, advice, 'alias', automatic=True)
    assert applied == 1 and [i['word'] for i in pending] == ['Mira']
    assert [r['surface_form'] for r in db.get_name_surface_forms()] == ['Livia']


@pytest.mark.parametrize('size', [1, 9])
def test_legacy_advice_requires_complete_saved_rows(db, monkeypatch, size):
    rows = [_row(i) for i in range(1, size + 1)]
    monkeypatch.setattr(db, 'review_index', lambda *args: {r['key']: r for r in rows})
    advice, = analyze(_model(), collect(db, 'discovery', rows), Mock())
    advice['evidence'].pop('rows_digest', None)
    if size > 8:
        with pytest.raises(ValueError, match='重新收集'):
            apply_advice(db, advice)
        assert not history(db)
    else:
        assert apply_advice(db, advice)['applied']


def test_role_keys_and_neutral_progress(db):
    db.insert_characters([dict(variable='a', display_name='All'), dict(variable='b', display_name='You')])
    db.insert_dialogues([dict(original_text='All is well.'), dict(original_text='You are here.')])
    cid = next(c['id'] for c in db.get_characters() if c['display_name'] == 'All')
    req = Request(domain='names', workspace='role', mode='smart',
                  filters=dict(role_keys=[f'addressing:{cid}'], result_keys=[]))
    items = []
    plan(db, req, advice_out=items)
    assert [i['character_id'] for i in items] == [cid]
    for filters in ({}, {'role_keys': []}):
        empty = []
        plan(db, req.model_copy(update={'filters': filters}), advice_out=empty)
        assert not empty
    job = Mock()
    analyze(_model('set_policy'), items, job)
    assert '正在审查角色与称呼' in job.emit_stage.call_args.args[0]
