"""Exercise the same preview and execution functions as the review API with isolated data."""
from types import SimpleNamespace
from unittest.mock import Mock
import json

import pytest

from database import ProjectDatabase
from server.api.review import Request, plan
from server.api.name_dispatch import dispatch, stamp, pending_items, resolve
from server.api.names import _name_review_guard
from server.errors import ApiError
from services.name_auto_apply import undo_batch


class Model:
    last_response_meta = {}

    def analyze_text(self, prompt, **kwargs):
        rows = json.loads(prompt.splitlines()[-1])
        if kwargs.get('task_type') == 'name_advice':
            return json.dumps([dict(key=r['key'], action='dismiss', confidence='high',
                                    reason='ordinary') for r in rows])
        return json.dumps([dict(key=r['key'], status='ordinary', confidence='high',
                                links=[], reason='verb') for r in rows])


@pytest.fixture
def project(tmp_path):
    db = ProjectDatabase(str(tmp_path/'sample.db'))
    db.insert_characters([dict(display_name='May', cn_name='梅')])
    db.insert_dialogues([dict(file_path=f'{i}.rpy', original_text='May I?',
                              translated_text='可以吗？', is_translated=True) for i in range(128)])
    yield db
    db.close()


def execute(db, req):
    state = SimpleNamespace(db=db)
    advice = []
    model = Model()
    preview, targets = plan(db, req, model, advice_out=advice)
    assert preview['count']
    result = dispatch(state, db, model, req, targets, advice, Mock(),
                      _name_review_guard(state, db, *stamp(db)))
    return state, result


@pytest.mark.parametrize('permission, count', [('suggest', 0), ('balanced', 3), ('auto', 3)])
def test_selected_identical_sentences_do_not_expand(project, permission, count):
    req = Request(domain='names', workspace='occurrence', permission=permission, scope='selected',
                  mode='deep', keys=['dialogue-1','dialogue-21','dialogue-99'])
    _, result = execute(project, req)
    assert result['applied'] == count
    reviewed = {r[0] for r in project._conn.execute('SELECT id FROM dialogues WHERE name_reviewed<>0')}
    assert reviewed == ({1,21,99} if count else set())
    if count:
        assert undo_batch(project, result['batch_id'])['restored'] == count


def test_expired_selection_and_permission_digest(project):
    req = Request(domain='names', workspace='occurrence', scope='selected', mode='deep',
                  keys=['dialogue-1'])
    before = plan(project, req)[0]
    req.permission = 'auto'
    assert plan(project, req)[0]['digest'] != before['digest']
    req.token_budget = 1
    assert execute(project, req)[1]['budget_reached']
    req.keys.append('dialogue-888')
    with pytest.raises(ApiError):
        plan(project, req)


def test_local_discovery_queues_confirmation_and_undo(project):
    project.insert_dialogues([dict(original_text='May saw John Smith today.'),
                              dict(original_text='May asked John Smith.')])
    req = Request(domain='names', workspace='discovery', permission='auto', mode='smart')
    state, result = execute(project, req)
    assert not result['applied'] and result['advice_count'] > 0
    assert not project.get_dismissed_discovery_words()
    first = pending_items(project)[0]
    applied = resolve(state, project, {first['id']}, False)
    assert applied['applied'] == 1
    assert project.get_dismissed_discovery_words()
    assert undo_batch(project, applied['batch_id'])['restored']
    assert not project.get_dismissed_discovery_words()


def test_local_cache_does_not_reclassify_other_identical_rows(tmp_path):
    db = ProjectDatabase(str(tmp_path/'shared.db'))
    try:
        db.insert_characters([dict(display_name='May', cn_name='梅')])
        db.insert_ui_texts([dict(file_path='same.rpy', original_text='May I?',
                                 translated_text='可以吗？', is_translated=True)] * 2)
        before = db.review_index(True, True)
        assert before['ui-1']['ai_key'] == before['ui-2']['ai_key']
        req = Request(domain='names', workspace='occurrence', permission='suggest',
                      mode='deep', scope='selected', keys=['ui-1'])
        execute(db, req)
        after = db.review_index(True, True)
        assert after['ui-1']['confidence'] == 'high'
        assert after['ui-2']['status'] == before['ui-2']['status']
        assert after['ui-2']['confidence'] == before['ui-2']['confidence']
    finally:
        db.close()


def test_global_advice_only_in_project_auto(project):
    from server.api.name_dispatch import advice_overview
    project.insert_dialogues([dict(original_text='May saw John Smith today.'),
                              dict(original_text='May asked John Smith.')])
    req = Request(domain='names', workspace='project', permission='auto', scope='all', mode='smart')
    _, result = execute(project, req)
    assert result['applied'] > 0
    assert project.get_dismissed_discovery_words()
    overview = advice_overview(project)
    assert overview['batches'][0]['batch_id'] == result['batch_id']
    assert undo_batch(project, result['batch_id'])['restored']
    assert not project.get_dismissed_discovery_words()
    assert advice_overview(project)['batches'] == []


def test_advice_and_occurrences_share_job_progress(project):
    project.insert_dialogues([dict(original_text='May saw John Smith today.')])
    req = Request(domain='names', workspace='project', permission='balanced', scope='all', mode='deep')
    state, model, job = SimpleNamespace(db=project), Model(), Mock()
    model.analyze_text = Mock(wraps=model.analyze_text)
    advice = []
    _, targets = plan(project, req, model, advice_out=advice)
    assert advice and targets
    result = dispatch(state, project, model, req, targets, advice, job,
                      _name_review_guard(state, project, *stamp(project)))
    assert result['requests'] == model.analyze_text.call_count >= 2
    values = [c.args[0] for c in job.emit_progress.call_args_list]
    assert values == sorted(values) and 0 < values[0] < values[-1] < 1
    stages = [c.args[0] for c in job.emit_stage.call_args_list]
    assert '第 1/' in stages[0] and any('人名' in stage for stage in stages[1:])


@pytest.mark.parametrize('alias_id, accepted', [
    ('1', True), (1, True), ('May', False), (None, False), (False, False),
    (1.5, False), ('999', False), ([], False),
])
def test_widow_alias_does_not_abort_other_suggestions(project, alias_id, accepted):
    from services.name_advice import collect

    project.insert_dialogues([dict(original_text='I met Martin.')])
    item = collect(project, 'discovery', list(project.review_index(True, True).values()))[0]
    widow = dict(item, key='discovery:widow', id='discovery:widow', norm='widow', word='Widow')
    state = SimpleNamespace(db=project)
    model = Model()
    model.analyze_text = lambda *a, **kw: json.dumps([
        dict(key=widow['key'], action='add_alias', character_id=alias_id, confidence='high', reason='nickname'),
        dict(key=item['key'], action='add_character', confidence='high', reason='new name'),
    ])
    req = Request(domain='names', workspace='discovery', permission='balanced', scope='filtered', mode='smart')
    result = dispatch(state, project, model, req, [], [widow, item], Mock(),
                      _name_review_guard(state, project, *stamp(project)))
    saved = {row['item']['key']: row['item'] for row in pending_items(project)}
    assert item['key'] in saved
    assert result['failed'] == result['manual_needed'] == int(not accepted)
    assert result['advice_count'] == len(saved) == 1 + accepted
    if accepted:
        assert saved[widow['key']]['payload']['character_id'] == 1
    else:
        assert widow['key'] not in saved
        assert 'Widow' in result['advice_errors'][0]
