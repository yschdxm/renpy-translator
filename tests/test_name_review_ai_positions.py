import json
from unittest.mock import Mock

import pytest

from database import ProjectDatabase
from server.api.review import Request, plan
from services.name_review import _ask, evaluate_name_review_row, review_targets
from services.name_review_positions import group_review_targets


@pytest.fixture
def project(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'project.db'))
    db.insert_characters([
        dict(display_name='Alice', cn_name='爱丽丝'),
        dict(display_name='Bob', cn_name='鲍勃'),
        dict(display_name='May', cn_name='梅'),
        dict(display_name='Rose', cn_name='萝丝'),
    ])
    db.insert_dialogues([
        dict(original_text='May asked Alice about Bob and Rose.', is_translated=True,
             translated_text='五月，爱丽丝向她问起一件事。'),
    ])
    yield db
    db.close()


def _save_partial(db):
    row = db.review_index(True, True)['dialogue-1']
    decisions = {'May': ('ordinary', ''), 'Alice': ('bind', '爱丽丝'),
                 'Bob': ('omitted', '')}
    positions = [
        dict(p, decision=decisions[p['source']][0], target=decisions[p['source']][1])
        for p in row['positions'] if p['source'] in decisions
    ]
    db.apply_reviews([dict(key=row['key'], fingerprint=row['fingerprint'],
                           positions=positions, partial_save=True)], True, True)
    # get_dialogue 不返回 name_reviewed，直接查底表确认部分保存不会标记为已审查
    reviewed = db._conn.execute('SELECT name_reviewed FROM dialogues WHERE id=?', (1,)).fetchone()[0]
    assert reviewed == 0
    return db.review_index(True, True)['dialogue-1']


def _model_answer(response):
    translator = Mock()

    def analyze(prompt, **kwargs):
        record, = json.loads(prompt.splitlines()[-1])
        return json.dumps([dict(key=record['key'], confidence='high', **response(record))])

    translator.analyze_text.side_effect = analyze
    return translator


def test_manual_decisions_and_ai_pronoun_cache(project):
    row = _save_partial(project)
    req = Request(domain='names', mode='smart', scope='all')

    def answer(record):
        assert {p['source'] for p in record['positions'] if not p['ask']} == {'May', 'Alice', 'Bob'}
        question, = [p for p in record['positions'] if p['ask']]
        assert question['source'] == 'Rose'
        return dict(answers=[dict(occurrence_id=question['occurrence_id'],
                                  decision='pronoun', id=4, target='她')])

    model = _model_answer(answer)
    preview, targets = plan(project, req, model)
    assert preview['count'] == preview['pending_fragments'] == 1
    assert preview['token_estimate']['input'] > preview['token_estimate']['output'] > 0
    model.analyze_text.assert_not_called()
    summary = review_targets(project, model, targets, Mock(), mode='smart')
    assert summary['decided'] == 1
    current = project.review_index(True, True)[row['key']]
    assert [(p['source'], p['decision']) for p in current['ai_position_answers']] == [('Rose', 'pronoun')]
    assert [link['source'] for link in current['links']] == ['Alice']
    assert {p['source']: p['decision'] for p in current['positions'] if p['origin'] == 'manual'} == {
        'May': 'ordinary', 'Alice': 'bind', 'Bob': 'omitted', 'Rose': 'deferred',
    }
    assert plan(project, req, model)[0]['cached'] == 1
    assert evaluate_name_review_row(current, 'one')[0]


@pytest.mark.parametrize('locked', ['Alice', 'Bob', 'May'])
@pytest.mark.parametrize('by_id', [False, True])
def test_reject_edits_to_locked_positions(project, locked, by_id):
    row = _save_partial(project)

    def answer(record):
        p = next(p for p in record['positions'] if p['source'] == locked)
        if by_id:
            return dict(answers=[dict(occurrence_id=p['occurrence_id'], decision='ordinary')])
        return dict(status='bind', ordinary_spans=[dict(source=locked, source_n=p['source_n'])])

    result = _ask(_model_answer(answer), [row], project.name_templates())[row['key']]
    assert result['status'] == 'uncertain'
    assert not result.get('ai_position_answers')


def test_caches_shared_across_occurrence_ids_but_not_across_decisions(project):
    row = _save_partial(project)
    duplicate = dict(row, key='dialogue-2',
                     positions=[dict(p, occurrence_id='duplicate-' + p['occurrence_id'])
                                for p in row['positions']])
    assert len(group_review_targets([row, duplicate])) == 1
    duplicate['positions'][1]['decision'] = 'deferred'
    assert len(group_review_targets([row, duplicate])) == 2


def test_partial_failure_returns_counts_for_shared_api(project):
    row = _save_partial(project)
    translator = Mock()
    translator.analyze_text.return_value = '[]'
    result = review_targets(project, translator, [row], Mock(), mode='one', single=True,
                            return_failures=True)
    assert result['failed'] == 1
    assert result['reviewed'] == result['manual_needed'] == result['skipped_stale'] == 0
    assert result['requests'] == 2
