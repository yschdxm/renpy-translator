import copy
import json
from types import SimpleNamespace

import pytest

from database import ProjectDatabase
from services.name_advice import analyze, apply_advice, collect, estimate_advice_tokens
from services.name_discovery import process as process_discovery
from services.name_policy import build_role_report


def _db(tmp_path, name='advice.db'):
    db = ProjectDatabase(str(tmp_path / name))
    db.connect()
    return db


def _seed_rich_project(db):
    db.insert_characters([
        dict(variable='all', display_name='All', cn_name='众人'),
        dict(variable='j1', display_name='Jack', cn_name='杰克'),
        dict(variable='j2', display_name='Jack', cn_name='杰克'),
        dict(variable='er', display_name='Erik', cn_name='埃里克', is_dynamic=True),
        dict(variable='erg', display_name='Erik', cn_name='埃里克', is_dynamic=True),
        dict(variable='a', display_name='Alice', cn_name='爱丽丝', aliases=['Ali']),
    ])
    db.save_character_name_sources([
        dict(variable='er', def_file='erik.rpy', def_line=1, name_source_var='Erik_name',
             candidates=['???', 'Erik'], has_hidden_state=True, has_player_input=False),
        dict(variable='erg', def_file='erik2.rpy', def_line=1, name_source_var='Erik_name',
             candidates=['???', 'Erik'], has_hidden_state=True, has_player_input=False),
    ])
    db.insert_dialogues([
        dict(file_path='a.rpy', line_number=1, label='s', character='all', original_text='All is well.'),
        dict(file_path='a.rpy', line_number=2, label='s', character='j1', original_text='I met Jack.'),
        dict(file_path='b.rpy', line_number=1, label='s', character='er', original_text='Erik arrived.'),
        dict(file_path='b.rpy', line_number=2, label='s', character='a', original_text='Alice met John Smith.'),
        dict(file_path='b.rpy', line_number=3, label='s', character='a', original_text='Alice saw John Smith today.'),
    ])


def _rows(db):
    return list(db.review_index(True, True).values())


class _Model:
    def __init__(self, answers):
        self.answers = answers
        self.calls = []

    def analyze_text(self, prompt, **kwargs):
        self.calls.append((prompt, kwargs))
        records = json.loads(prompt.splitlines()[-1])
        return json.dumps([self.answers(record) for record in records], ensure_ascii=False)


class _Job:
    def __init__(self, error_on=None):
        self.calls = 0
        self.error_on = error_on

    def check_cancelled(self):
        self.calls += 1
        if self.error_on == self.calls:
            raise RuntimeError('cancelled')


def _answer(record, action=None, confidence='high', reason='依据上下文', **extra):
    if action is None:
        action = record['allowed_actions'][0]
    answer = {'key': record['key'], 'action': action, 'confidence': confidence, 'reason': reason}
    if action == 'set_policy':
        answer['mode'] = extra.pop('mode', 'speaker_only')
    if action == 'add_alias':
        answer['character_id'] = extra.pop('character_id', record['candidates'][0]['id'])
    answer.update(extra)
    return answer


def _analysis_for(item, action, *, confidence='high', **extra):
    def answer(record):
        assert record['key'] == item['key']
        return _answer(record, action, confidence, **extra)
    return analyze(_Model(answer), [item], _Job())[0]


def test_discovery_shortlist_includes_late_name_and_matches_prompt(tmp_path):
    from services.name_advice import _model_json
    db = _db(tmp_path)
    try:
        _seed_rich_project(db)
        db.insert_characters([dict(display_name=f'Other{i}') for i in range(30)] +
                             [dict(display_name='Johnny')])
        item = next(i for i in collect(db, 'discovery', _rows(db)) if i['word'] == 'John Smith')
        assert len(item['candidates']) == 20
        assert item['candidates'][0]['display_name'] == 'Johnny'
        assert json.loads(_model_json(item))['candidates'] == item['candidates']
    finally:
        db.close()


def test_collect_workspace_matrix_json_safe_and_preserves_raw_evidence(tmp_path):
    db = _db(tmp_path)
    try:
        _seed_rich_project(db)
        rows = _rows(db)
        before = copy.deepcopy(rows)
        results = {workspace: collect(db, workspace, iter(rows))
                   for workspace in ('project', 'role', 'discovery', 'occurrence')}
        assert rows == before
        for workspace, items in results.items():
            json.dumps(items, ensure_ascii=False)
            assert len({item['id'] for item in items}) == len(items)
            assert all(item['id'] == item['key'] for item in items)
            assert all(item['evidence'] for item in items)

        assert {item['kind'] for item in results['project']} == {'role', 'discovery'}
        assert {item['kind'] for item in results['occurrence']} == {'role', 'discovery'}
        assert {item['kind'] for item in results['role']} == {'role'}
        assert {item['kind'] for item in results['discovery']} == {'discovery'}
        project_types = {item['task_type'] for item in results['project']}
        assert {'speaker_policy', 'duplicate_names', 'shared_dynamic_spelling', 'unknown_name'} <= project_types

        speaker = next(item for item in results['role'] if item['task_type'] == 'speaker_policy')
        assert speaker['allowed_actions'] == ['set_policy']
        assert speaker['evidence']['rows']
        raw = speaker['evidence']['rows'][0]
        assert any(raw is source for source in rows) is False  # isolated deep copy
        assert raw['original'] == 'All is well.'
        assert raw['raw'] == next(row for row in rows if row['original'] == 'All is well.')['raw']

        discovery = next(item for item in results['discovery'] if item['word'] == 'John Smith')
        assert discovery['count'] == 2 and discovery['row_count'] == 2
        assert discovery['candidates'] and discovery['candidates'][0]['id']
        assert len(discovery['evidence']['rows']) == 2
        assert {row['original'] for row in discovery['evidence']['rows']} == {
            'Alice met John Smith.', 'Alice saw John Smith today.',
        }
    finally:
        db.close()


def test_collect_rejects_invalid_workspace_and_excludes_handled_or_known_names(tmp_path):
    db = _db(tmp_path)
    try:
        _seed_rich_project(db)
        with pytest.raises(ValueError):
            collect(db, 'PROJECT', _rows(db))
        with pytest.raises(ValueError):
            collect(db, 'unknown', _rows(db))

        db.dismiss_discovery_word('Noise')
        process_discovery(db, 'Handled', 'dismiss')
        rows = _rows(db)
        synthetic = next(row for row in rows if row['original'] == 'Alice met John Smith.')
        extra = copy.deepcopy(synthetic)
        extra.update(key='dialogue-999', id=999, original='Alice and Ali and Noise and Handled and JOHN SMITH.')
        extra['discovery_refs'] = ['Alice', 'Ali', 'Noise', 'Handled', 'JOHN SMITH', 'john smith']
        scoped = rows + [extra]
        items = collect(db, 'discovery', scoped)
        by_norm = {item['norm']: item for item in items}
        assert 'alice' not in by_norm and 'ali' not in by_norm
        assert 'noise' not in by_norm and 'handled' not in by_norm
        smith = by_norm['john smith']
        assert smith['word'] in {'John Smith', 'JOHN SMITH', 'john smith'}
        assert set(smith['variants']) == {'John Smith', 'JOHN SMITH', 'john smith'}
        assert smith['row_count'] == 3
        # Evidence is bounded on large aggregates, while counts stay exact.
        assert len(smith['evidence']['rows']) <= 8
    finally:
        db.close()


def test_collect_occurrence_filters_unmatched_role_suggestions_and_model_view_has_no_examples(tmp_path):
    db = _db(tmp_path)
    try:
        _seed_rich_project(db)
        # An isolated address stays ambiguous, unlike a sentence-initial subject pronoun.
        db.insert_characters([dict(variable='you', display_name='You', cn_name='你')])
        db.insert_dialogues([dict(file_path='c.rpy', line_number=1, label='s',
                                  character='you', original_text='You, over there!')])
        all_rows = _rows(db)
        report = build_role_report(db)
        assert {'All', 'You'} <= {s['display_name'] for s in report['speaker_suggestions']}

        # The scoped occurrence rows only contain All evidence, so You must not
        # be sent to the model merely because the project report mentions it.
        scoped = [r for r in all_rows if r['original'] == 'All is well.']
        occurrence = collect(db, 'occurrence', scoped)
        speaker_names = {i['display_name'] for i in occurrence if i['task_type'] == 'speaker_policy'}
        assert speaker_names == {'All'}
        assert all(i['evidence'].get('row_count', 0) > 0 for i in occurrence if i['kind'] == 'role')

        # Whitelisted role metadata and only matched raw rows enter the prompt;
        # report-level sample arrays / all-character example sentences do not.
        all_item = next(i for i in occurrence if i['task_type'] == 'speaker_policy')
        model = _Model(lambda record: _answer(record, 'set_policy', mode='speaker_only'))
        analyze(model, [all_item], _Job())
        prompt = model.calls[0][0]
        assert 'All is well.' in prompt
        assert 'You, over there!' not in prompt
        assert 'spoken_samples' not in prompt and '"samples"' not in prompt
        sent = json.loads(prompt.splitlines()[-1])[0]
        assert len(sent['evidence_rows']) == 1
        assert sent['evidence_rows'][0]['original'] == 'All is well.'
    finally:
        db.close()


def test_analyze_uses_real_model_kwargs_batches_and_preserves_evidence(tmp_path):
    db = _db(tmp_path)
    try:
        _seed_rich_project(db)
        items = collect(db, 'project', _rows(db))
        snapshot = copy.deepcopy(items)
        model = _Model(lambda record: _answer(record, confidence='medium'))
        job = _Job()
        result = analyze(model, items, job)
        assert items == snapshot
        assert [item['key'] for item in result] == [item['key'] for item in items]
        assert len(model.calls) >= 1
        assert job.calls == 2 * len(model.calls)
        assert all(kwargs == {'temperature': 0, 'task_type': 'name_advice'}
                   for _, kwargs in model.calls)
        for original, output in zip(items, result):
            assert output['evidence'] == original['evidence']
            assert output['reason'] == '依据上下文'
            assert output['confidence'] == 'medium' and output['applicable'] is True
            assert isinstance(output['payload'], dict) and output['payload']
        alias_item = next(item for item in items if item['kind'] == 'discovery')
        alias_out = _analysis_for(alias_item, 'add_alias', character_id=alias_item['candidates'][0]['id'])
        assert alias_out['payload'] == {
            'character_id': alias_item['candidates'][0]['id'],
            'surface_form': alias_item['word'],
            'lang': alias_item['source_lang'],
            'form_type': 'alias', 'auto_link': True,
        }
    finally:
        db.close()


def test_analyze_empty_cancellation_and_invalid_items(tmp_path):
    db = _db(tmp_path)
    try:
        _seed_rich_project(db)
        item = next(i for i in collect(db, 'project', _rows(db)) if i['kind'] == 'role')
    finally:
        db.close()
    model = _Model(lambda record: _answer(record))
    assert analyze(model, [], _Job()) == []
    assert model.calls == []

    job = _Job(error_on=1)
    with pytest.raises(RuntimeError, match='cancelled'):
        analyze(model, [item], job)
    assert job.calls == 1 and model.calls == []
    with pytest.raises(ValueError):
        analyze(model, [{'key': 'x'}], _Job())


def test_analyze_batches_large_input_and_stops_on_cancel_between_batches(tmp_path):
    db = _db(tmp_path)
    try:
        _seed_rich_project(db)
        base = next(i for i in collect(db, 'discovery', _rows(db)) if i['kind'] == 'discovery')
    finally:
        db.close()
    items = []
    for index in range(13):
        item = copy.deepcopy(base)
        item['id'] = item['key'] = f"discovery:item-{index}"
        items.append(item)
    model = _Model(lambda record: _answer(record, 'dismiss'))
    result = analyze(model, items, _Job())
    assert len(result) == 13 and len(model.calls) == 2
    cancelled_model = _Model(lambda record: _answer(record, 'dismiss'))
    with pytest.raises(RuntimeError, match='cancelled'):
        analyze(cancelled_model, items, _Job(error_on=3))  # first batch ok; second pre-call stops
    assert len(cancelled_model.calls) == 1


def test_estimate_advice_tokens_reuses_actual_batches(tmp_path):
    assert estimate_advice_tokens([]) == {'input': 0, 'output': 0, 'requests': 0}
    db = _db(tmp_path)
    try:
        _seed_rich_project(db)
        seed = collect(db, 'discovery', _rows(db))[0]
    finally:
        db.close()
    items = []
    for index in range(13):
        item = copy.deepcopy(seed)
        item['id'] = item['key'] = f"discovery:estimate-{index}"
        items.append(item)
    estimate = estimate_advice_tokens(items)
    assert set(estimate) == {'input', 'output', 'requests'}
    assert estimate['requests'] == 2
    assert all(type(estimate[key]) is int and estimate[key] > 0 for key in ('input', 'output'))
    calls = []
    model = _Model(lambda record: _answer(record, 'dismiss'))
    analyze(model, items, _Job())
    assert len(model.calls) == estimate['requests']


def test_analyze_low_confidence_is_only_a_suggestion(tmp_path):
    db = _db(tmp_path)
    try:
        _seed_rich_project(db)
        items = collect(db, 'project', _rows(db))
        item = next(i for i in items if i['task_type'] == 'speaker_policy')
    finally:
        db.close()
    low = _analysis_for(item, 'set_policy', confidence='low', mode='review')
    assert low['action'] == 'set_policy' and low['payload']['mode'] == 'review'
    assert low['applicable'] is False and low['confidence'] == 'low'
    medium = _analysis_for(item, 'set_policy', confidence='medium', mode='proper')
    assert medium['applicable'] is True


@pytest.mark.parametrize('response', [
    '', '```json\n[]\n```', '{}', 'null', 'not json',
])
def test_analyze_rejects_non_array_or_non_json(response, tmp_path):
    db = _db(tmp_path)
    try:
        _seed_rich_project(db)
        item = collect(db, 'discovery', _rows(db))[0]
    finally:
        db.close()
    translator = SimpleNamespace(analyze_text=lambda *a, **k: response)
    with pytest.raises(ValueError):
        analyze(translator, [item], _Job())


@pytest.mark.parametrize('mutate', [
    lambda a: [],
    lambda a: a + [dict(a[0])],
    lambda a: a + [{**a[0], 'key': 'unknown'}],
    lambda a: [{**a[0], 'action': 'to_glossary'}],
    lambda a: [{**a[0], 'confidence': 'certain'}],
    lambda a: [{**a[0], 'reason': '   '}],
    lambda a: [{**a[0], 'extra': 1}],
    lambda a: [{**a[0], 'character_id': True}],
    lambda a: [{**a[0], 'character_id': 999999}],
    lambda a: [{**a[0], 'action': 'add_character'}],
])
def test_analyze_strict_schema_and_alias_candidate_validation(mutate, tmp_path):
    db = _db(tmp_path)
    try:
        _seed_rich_project(db)
        item = collect(db, 'discovery', _rows(db))[0]
    finally:
        db.close()

    def responder(prompt, **kwargs):
        records = json.loads(prompt.splitlines()[-1])
        answer = _answer(records[0], 'add_alias', character_id=records[0]['candidates'][0]['id'])
        return json.dumps(mutate([answer]))

    with pytest.raises(ValueError):
        analyze(SimpleNamespace(analyze_text=responder), [item], _Job())


def test_analyze_rejects_duplicate_json_fields(tmp_path):
    db = _db(tmp_path)
    try:
        _seed_rich_project(db)
        item = collect(db, 'discovery', _rows(db))[0]
    finally:
        db.close()
    bad = ('[{"key":"%s","key":"%s","action":"dismiss","confidence":"high","reason":"x"}]'
           % (item['key'], item['key']))
    with pytest.raises(ValueError, match='重复字段'):
        analyze(SimpleNamespace(analyze_text=lambda *a, **k: bad), [item], _Job())


def test_apply_set_policy_and_refuses_existing_manual_policy(tmp_path):
    db = _db(tmp_path)
    try:
        _seed_rich_project(db)
        item = next(i for i in collect(db, 'role', _rows(db)) if i['task_type'] == 'speaker_policy')
        advice = _analysis_for(item, 'set_policy', confidence='high', mode='speaker_only')
        result = apply_advice(db, advice)
        assert result['ok'] and result['applied'] is True
        row = next(r for r in db.get_name_mention_policies() if r['character_id'] == item['character_id'])
        assert row['mode'] == 'speaker_only'
        revision = db.get_name_policy_meta()['revision']
        with pytest.raises(ValueError, match='策略记录'):
            apply_advice(db, advice)
        assert db.get_name_policy_meta()['revision'] == revision
    finally:
        db.close()


def _duplicate_item(db):
    items = collect(db, 'role', _rows(db))
    return next(i for i in items if i['task_type'] == 'duplicate_names' and i.get('can_group'))


def test_apply_identity_group_is_idempotent_and_does_not_overwrite_distinct(tmp_path):
    db = _db(tmp_path, 'identity.db')
    try:
        _seed_rich_project(db)
        item = _duplicate_item(db)
        group = _analysis_for(item, 'set_identity_group')
        assert group['payload']['op'] == 'set_identity_group'
        result = apply_advice(db, group)
        assert result['applied'] is True
        assert set(db.validated_name_policies()['active_groups'][group['payload']['primary_id']]) == set(item['member_ids'])
        revision = db.get_name_policy_meta()['revision']
        repeated = apply_advice(db, group)
        assert repeated['applied'] is False
        assert db.get_name_policy_meta()['revision'] == revision
    finally:
        db.close()

    db2 = _db(tmp_path, 'identity_conflict.db')
    try:
        _seed_rich_project(db2)
        item = _duplicate_item(db2)
        manual = _analysis_for(item, 'mark_distinct')
        assert apply_advice(db2, manual)['applied'] is True
        distinct_before = copy.deepcopy(db2.get_name_identity_distinct())
        stale_group = _analysis_for(item, 'set_identity_group')
        with pytest.raises(ValueError, match='人工决定'):
            apply_advice(db2, stale_group)
        assert db2.get_name_identity_distinct() == distinct_before
        assert db2.get_name_identity_members() == []
        repeat = apply_advice(db2, manual)
        assert repeat['applied'] is False
    finally:
        db2.close()


def test_apply_shared_dynamic_spelling_and_preserve_existing_surface(tmp_path):
    db = _db(tmp_path, 'dynamic.db')
    try:
        _seed_rich_project(db)
        item = next(i for i in collect(db, 'role', _rows(db))
                    if i['task_type'] == 'shared_dynamic_spelling')
        advice = _analysis_for(item, 'set_shared_dynamic_spelling')
        result = apply_advice(db, advice)
        assert result['applied'] is True
        forms = [sf for sf in db.get_name_surface_forms() if sf['form_type'] == 'shared_dynamic_spelling']
        assert len(forms) == 1 and forms[0]['surface_form'] == 'Erik' and forms[0]['auto_link'] == 1
        revision = db.get_name_policy_meta()['revision']
        assert apply_advice(db, advice)['applied'] is False
        assert db.get_name_policy_meta()['revision'] == revision
    finally:
        db.close()

    db2 = _db(tmp_path, 'dynamic_conflict.db')
    try:
        _seed_rich_project(db2)
        item = next(i for i in collect(db2, 'role', _rows(db2))
                    if i['task_type'] == 'shared_dynamic_spelling')
        advice = _analysis_for(item, 'set_shared_dynamic_spelling')
        other_id = next(cid for cid in item['member_ids'] if cid != item['primary_id'])
        db2.set_name_surface_form(other_id, 'Erik', form_type='shared_dynamic_spelling',
                                  confirmed_source='manual', auto_link=True)
        before = copy.deepcopy(db2.get_name_surface_forms())
        with pytest.raises(ValueError, match='人工决定'):
            apply_advice(db2, advice)
        assert db2.get_name_surface_forms() == before
    finally:
        db2.close()


@pytest.mark.parametrize('action,kind', [
    ('add_character', 'add'),
    ('to_glossary', 'to-glossary'),
    ('dismiss', 'dismiss'),
])
def test_apply_discovery_actions_use_name_discovery_and_are_idempotent(tmp_path, action, kind):
    db = _db(tmp_path, f'{action}.db')
    try:
        db.insert_characters([dict(variable='a', display_name='Alice', cn_name='爱丽丝')])
        db.insert_dialogues([dict(file_path='a.rpy', line_number=1, label='s',
                                  character='a', original_text='Alice met John Smith.')])
        item = collect(db, 'discovery', _rows(db))[0]
        advice = _analysis_for(item, action)
        result = apply_advice(db, advice)
        assert result['applied'] is True
        history = db._conn.execute('SELECT kind FROM name_discovery_actions WHERE norm_word=?',
                                   ('john smith',)).fetchone()
        assert history[0] == kind
        if action == 'add_character':
            assert any(c['display_name'] == 'John Smith' for c in db.get_characters())
        elif action == 'to_glossary':
            assert any(r['en_term'] == 'John Smith' for r in db.get_glossary_rows())
        else:
            assert any(r['norm_word'] == 'john smith' for r in db.get_dismissed_discovery_words())
        history_before = [dict(r) for r in db._conn.execute('SELECT * FROM name_discovery_actions')]
        repeated = apply_advice(db, advice)
        assert repeated['applied'] is False
        assert [dict(r) for r in db._conn.execute('SELECT * FROM name_discovery_actions')] == history_before
    finally:
        db.close()


def test_apply_add_alias_uses_surface_forms_and_respects_existing_alias(tmp_path):
    db = _db(tmp_path, 'alias.db')
    try:
        db.insert_characters([dict(variable='a', display_name='Alice', cn_name='爱丽丝')])
        db.insert_dialogues([dict(file_path='a.rpy', line_number=1, label='s',
                                  character='a', original_text='Alice met John Smith.')])
        item = collect(db, 'discovery', _rows(db))[0]
        advice = _analysis_for(item, 'add_alias', character_id=item['candidates'][0]['id'])
        assert apply_advice(db, advice)['applied'] is True
        forms = db.get_name_surface_forms()
        assert len(forms) == 1
        assert forms[0]['surface_form'] == 'John Smith' and forms[0]['form_type'] == 'alias'
        assert forms[0]['confirmed_source'] == 'ai_advice' and forms[0]['auto_link'] == 1
        assert apply_advice(db, advice)['applied'] is False
        assert len(db.get_name_surface_forms()) == 1
    finally:
        db.close()

    db2 = _db(tmp_path, 'alias_conflict.db')
    try:
        db2.insert_characters([dict(variable='a', display_name='Alice', cn_name='爱丽丝')])
        db2.insert_dialogues([dict(file_path='a.rpy', line_number=1, label='s',
                                   character='a', original_text='Alice met John Smith.')])
        item = collect(db2, 'discovery', _rows(db2))[0]
        advice = _analysis_for(item, 'add_alias', character_id=item['candidates'][0]['id'])
        db2.set_name_surface_form(item['candidates'][0]['id'], 'John Smith',
                                  confirmed_source='manual', auto_link=True)
        before = copy.deepcopy(db2.get_name_surface_forms())
        with pytest.raises(ValueError, match='人工决定'):
            apply_advice(db2, advice)
        assert db2.get_name_surface_forms() == before
    finally:
        db2.close()


def test_apply_rejects_low_forged_and_stale_advice_without_writes(tmp_path):
    db = _db(tmp_path, 'guards.db')
    try:
        db.insert_characters([dict(variable='a', display_name='Alice', cn_name='爱丽丝')])
        db.insert_dialogues([dict(file_path='a.rpy', line_number=1, label='s',
                                  character='a', original_text='Alice met John Smith.')])
        item = collect(db, 'discovery', _rows(db))[0]
        high = _analysis_for(item, 'add_character')
        low = dict(high, confidence='low', applicable=False)
        with pytest.raises(ValueError, match='低置信'):
            apply_advice(db, low)
        forged = copy.deepcopy(high)
        forged['payload']['word'] = 'Someone Else'
        with pytest.raises(ValueError, match='原始证据'):
            apply_advice(db, forged)
        assert db._conn.execute('SELECT COUNT(*) FROM characters').fetchone()[0] == 1
        assert db._conn.execute('SELECT COUNT(*) FROM name_discovery_actions').fetchone()[0] == 0

        db._conn.execute("UPDATE dialogues SET original_text='Alice left.' WHERE id=1")
        db._conn.commit()
        db.invalidate_name_caches()
        with pytest.raises(ValueError, match='证据文本已变化'):
            apply_advice(db, high)
        assert db._conn.execute('SELECT COUNT(*) FROM name_discovery_actions').fetchone()[0] == 0

        # A manually processed name cannot be overwritten by stale AI advice.
        db._conn.execute("UPDATE dialogues SET original_text='Alice met John Smith.' WHERE id=1")
        db._conn.commit()
        db.invalidate_name_caches()
        fresh_item = collect(db, 'discovery', _rows(db))[0]
        fresh = _analysis_for(fresh_item, 'add_character')
        process_discovery(db, 'John Smith', 'dismiss')
        with pytest.raises(ValueError, match='处理记录'):
            apply_advice(db, fresh)
        assert db._conn.execute('SELECT COUNT(*) FROM characters WHERE display_name=?',
                                ('John Smith',)).fetchone()[0] == 0
        assert db._conn.execute('SELECT kind FROM name_discovery_actions WHERE norm_word=?',
                                ('john smith',)).fetchone()[0] == 'dismiss'
    finally:
        db.close()


def test_duplicate_mode_in_mixed_batch_does_not_change_identity_payload(tmp_path):
    db = _db(tmp_path)
    try:
        _seed_rich_project(db)
        items = collect(db, 'role', _rows(db))
        duplicate = next(i for i in items if i['task_type'] == 'duplicate_names')
        duplicate['key'] = duplicate['id'] = 'role:duplicates:8:8-46'
        policy = next(i for i in items if i['task_type'] == 'speaker_policy')
        def respond(row):
            return _answer(row, 'set_policy' if row['key'] == policy['key'] else 'mark_distinct', mode='review')
        result = analyze(_Model(respond), [duplicate, policy], _Job())
        assert result[0]['payload']['op'] == 'mark_distinct'
        assert 'mode' not in result[0]['payload']
        assert result[1]['payload']['mode'] == 'review'
    finally:
        db.close()


def test_partial_advice_ignores_untrusted_keys_and_keeps_other_batches(tmp_path):
    db = _db(tmp_path)
    try:
        _seed_rich_project(db)
        seed = collect(db, 'discovery', _rows(db))[0]
    finally:
        db.close()
    items = [dict(seed, key=f'discovery:word{i}', id=f'discovery:word{i}') for i in range(13)]
    seen = []
    def respond(prompt, **kwargs):
        records = json.loads(prompt.splitlines()[-1])
        seen.append(records)
        if len(seen) == 2:
            return 'invalid json'
        answers = [_answer(record, 'dismiss') for record in records]
        return json.dumps([*answers[1:], answers[1], {'key': 'extra'}, {'key': []}])
    errors = {}
    valid = analyze(SimpleNamespace(analyze_text=respond), items, _Job(), errors=errors)
    assert len(seen) == 2
    assert {a['key'] for a in valid} == {r['key'] for r in seen[0][2:]}
    assert set(errors) == {r['key'] for r in seen[0][:2] + seen[1]}
