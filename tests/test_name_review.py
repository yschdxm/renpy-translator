import json
from unittest.mock import Mock
import pytest

from database import ProjectDatabase
from services.name_review import scan, review, build_templates


@pytest.fixture
def db(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'review.db'))
    db.insert_dialogues([dict(original_text=s, translated_text=t, is_translated=bool(t)) for s,t in [
        ('Hi Alice and May', '你好爱丽丝和梅'),
        ('Hello ALICE', '你好艾莉丝'),
        ('Where is Ally?', '小爱在哪'),
        ('Alice and Bob', '爱丽丝和他'),
        ('May I?', ''),
        ('is it here?', '在这吗'),
        ('Hi Alice', '你好爱丽丝'),
    ]])
    db.insert_characters([dict(display_name='Alice', aliases=['Ally'], cn_name='爱丽丝'),
                          dict(display_name='May', cn_name='梅'),
                          dict(display_name='Bob', cn_name='鲍勃')])
    yield db
    db.close()


def link(i, source, target=''):
    return {'id': i, 'source': source, 'target': target, 'source_n': 1, 'target_n': 1}


def test_scope_and_partial(db):
    preview = db.bind_history()
    assert preview['count'] == 1 and preview['skipped'] == 4
    rows = scan(db)
    assert [r['status'] for r in rows] == ['partial','uncertain','uncertain','uncertain','rule']
    assert rows[2]['candidates'] == [1]
    assert len(scan(db, True, True)) == 7
    db.apply_reviews([rows[-1]], False)
    db.keep_original_names(True, False)
    assert db.get_dialogue(7)['translated_text'] == '你好Alice'


def test_ai_round_trip_and_cache(db):
    translator = Mock()
    def answer(prompt, **kwargs):
        rows = json.loads(prompt.splitlines()[-1])
        return json.dumps([dict(key=r['key'], status='bind', confidence='high', reason='两个角色',
                                links=[link(1,'Alice','爱丽丝'), link(2,'May','梅')])
                           if r['key']=='dialogue-1' else
                           dict(key=r['key'], status='omit', confidence='high', reason='省略')
                           for r in rows])
    translator.analyze_text.side_effect = answer
    job = Mock()
    assert review(db, translator,'smart',False,None,job)['reviewed'] == 4
    assert review(db, translator,'smart',False,None,job)['reviewed'] == 0
    assert translator.analyze_text.call_count == 1
    assert translator.analyze_text.call_args.kwargs['task_type'] == 'name_review'
    row = scan(db)[0]
    assert row['status'] == 'bind'
    db.apply_reviews([row],False)
    db.keep_original_names(True, False)
    assert db.get_dialogue(1)['translated_text'] == '你好Alice和May'
    db.check_name_templates()
    db.update_dialogue(2,'艾莉丝，你好')
    assert scan(db)[1]['confidence']=='rule'


def test_review_pending_and_stale(db):
    r = next(r for r in scan(db,True) if r['id']==5)
    db.apply_reviews([{**r,'links':[link(2,'May')]}],True)
    src = db.approved_names('dialogue',[5])[5]
    assert src == '@@RTN2@@ I?'
    db.save_translation_if_unchanged('dialogue',5,'','',source=src,target='@@RTN2@@吗？')
    assert db.get_dialogue(5)['translated_text']=='梅吗？'
    rows = scan(db)
    db.update_dialogue(2,'新译文')
    with pytest.raises(ValueError):
        db.apply_reviews([{**rows[0], 'ignore':True},{**rows[1], 'ignore':True}], False)
    assert scan(db)[0]['status'] == 'partial'


def test_invalid_ai_retries_no_write(db):
    translator = Mock()
    translator.analyze_text.return_value = json.dumps([dict(key='dialogue-1',status='bind',
        confidence='high',links=[link(1,'Alice','模型编造')])])
    with pytest.raises(ValueError, match='未获得有效'):
        review(db, translator,'smart',False,None,Mock())
    # 阶段 1 初审（含无效 JSON 补发）+ 阶段 2 批量精审（含无效 JSON 补发）= 4 次批量调用（不再逐条串行）
    assert translator.analyze_text.call_count <= 4
    assert translator.analyze_text.call_count >= 2
    assert all(call.kwargs['task_type'] == 'name_review'
               for call in translator.analyze_text.call_args_list)
    assert scan(db)[0]['status'] == 'partial'


def test_protected_and_overlapping(db):
    r = {'original':'[Alice] Alice', 'raw':'[Alice] 爱丽丝'}
    l = link(1,'Alice','爱丽丝')
    with pytest.raises(ValueError):
        build_templates(r,[l],db.name_templates())
    l['source_n'] = 2
    assert build_templates(r,[l],db.name_templates())[1] == '[Alice] @@RTN1@@'
    with pytest.raises(ValueError):
        build_templates(r,[l,l],db.name_templates())


def test_reviewed_source_survives_update(db):
    rows = scan(db, True)
    may = next(r for r in rows if r['id'] == 5)
    db.apply_reviews([{**may, 'links':[link(2,'May')]}, {**rows[0],'ignore':True}], True)
    items = db.get_all_dialogues()
    db.snapshot_templates('dialogues', items)
    keys = db.replace_dialogues(items)
    db.refresh_name_sources()
    assert db.approved_names('dialogue',keys) == {keys[4]:'@@RTN2@@ I?',keys[0]:''}


def test_stale_approval_after_refresh(db):
    r = next(r for r in scan(db,True) if r['id']==5)
    db.apply_reviews([{**r, 'links':[link(2,'May')]}],True)
    db.insert_characters([dict(display_name='May',is_placeholder=True)])
    assert not db.approved_names('dialogue',[5])
    assert next(r for r in scan(db,True) if r['id']==5)['status']=='uncertain'


def test_reject_whole_sentence_ai_span(db):
    translator = Mock()
    translator.analyze_text.return_value = json.dumps([dict(key='dialogue-2', status='bind',
        confidence='high', links=[link(1,'ALICE','你好艾莉丝')])])
    review(db, translator, 'smart', False, {'dialogue-2'}, Mock())
    r = next(r for r in scan(db) if r['id']==2)
    assert r['status']=='uncertain' and not r['links']


def test_detach_restores_literal(db):
    row = scan(db)[-1]
    db.apply_reviews([row], False)
    db.keep_original_names(True, False)
    row = scan(db)[-1]
    assert row['before'] == '你好Alice'
    db.apply_reviews([{**row,'ignore':True}],False)
    assert db.get_dialogue(7)['translated_text']=='你好爱丽丝'
    assert scan(db)[-1]['status']=='ignored'


def test_paged_review_reuses_index_and_patches_only_touched_rows(db, monkeypatch):
    from services.name_review import page
    from server.api.names import ReviewPageIn
    req = ReviewPageIn(size=1, tab='check', page=2)
    preview = page(db, req)
    assert len(preview['rows']) == 1 and preview['total'] == 4
    assert preview['page'] == 2
    original = db._review_rows
    def sparse(pending, keys=None):
        assert keys is not None and len(keys)==1
        return original(pending, keys)
    monkeypatch.setattr(db, '_review_rows', sparse)
    db.apply_reviews([{**preview['rows'][0], 'ignore': True}], False)
    current = page(db, req)
    assert current['page'] == 2 and current['total'] == 3
    assert current['counts']['done'] == 1
    assert current['rows'][0]['key'] != preview['rows'][0]['key']


def test_all_matching_respects_filter_and_digest(db):
    from services.name_review import page
    from server.api.names import ReviewPageIn
    db.insert_ui_texts([dict(original_text='Alice', translated_text='爱丽丝', is_translated=True)])
    db.insert_ui_texts([dict(original_text='Carol', translated_text='卡罗尔', is_translated=True)])
    req = ReviewPageIn(tab='ready', search='Alice', size=1)
    preview = page(db, req)
    assert preview['total']==1
    db.update_dialogue(7, '小爱')
    with pytest.raises(ValueError):
        db.apply_reviews([], False, query=req, digest=preview['digest'])
    db.insert_characters([dict(display_name='Carol', cn_name='卡罗尔')])
    req.search = 'Carol'
    req.kind = 'ui'
    preview = page(db, req)
    assert db.apply_reviews([], False, query=req, digest=preview['digest'])==1
    assert page(db, req)['counts']['done']==1
    assert db.get_dialogue(7)['translated_text']=='小爱'


def test_history_suggestion_requires_confirmation(tmp_path):
    from services.name_review import page
    from server.api.names import ReviewPageIn
    db = ProjectDatabase(str(tmp_path/'historical.db'))
    db.insert_ui_texts([dict(original_text='Alice',translated_text='爱丽丝',is_translated=True),
                        dict(original_text='Hello Alice',translated_text='你好爱丽丝',is_translated=True)])
    db.insert_characters([dict(display_name='Alice')])
    req = ReviewPageIn(tab='ready',size=1)
    data = page(db,req)
    assert data['total']==2 and data['proposed']=={1:'爱丽丝'}
    assert not db.get_characters()[0]['cn_name']
    with pytest.raises(ValueError):
        db.apply_reviews([{**data['rows'][0], 'proposed':{1:'其他名字'}}], False)
    assert db.apply_reviews([],False,query=req,digest=data['digest'])==2
    assert db.get_characters()[0]['cn_name']=='爱丽丝'
    db.keep_original_names(True,False)
    assert db.get_ui_text(2)['translated_text']=='你好Alice'
    db.close()


def test_initial_capital_is_not_name_evidence(db):
    db.insert_ui_texts([dict(original_text='Before you go.', translated_text='走之前。', is_translated=True)])
    assert not any(r['kind']=='ui' for r in scan(db))
    assert any(r['kind']=='ui' for r in scan(db, deep=True))


def test_undo_ignore_restores_approval_and_preserves_new_edits(db):
    def current():
        return next(r for r in scan(db) if r['id']==7)
    def change(**flags):
        r = current()
        db.apply_reviews([dict(key=r['key'],fingerprint=r['fingerprint'],**flags)],False)
    change(links=current()['links'])
    db.keep_original_names(True,False)
    change(ignore=True)
    db.close()
    db.connect()
    assert current()['status']=='ignored'
    change(undo_ignore=True)
    assert current()['status']=='approved'
    assert db.get_dialogue(7)['translated_text']=='你好Alice'
    change(ignore=True)
    db.update_dialogue(7,'你好小爱')
    change(undo_ignore=True)
    assert current()['status']=='uncertain'
    assert db.get_dialogue(7)['translated_text']=='你好小爱'
    with pytest.raises(ValueError):
        change(undo_ignore=True)


def test_undo_untranslated_ignore_and_legacy(db):
    db.insert_ui_texts([dict(original_text='Hello Alice')])
    def current():
        return next(r for r in scan(db,True) if r['kind']=='ui')
    db.apply_reviews([{**current(),'ignore':True}],True)
    assert db.approved_names('ui',[1])=={1:''}
    db._conn.execute("UPDATE ui_texts SET ignored_binding=''")
    db._conn.commit()
    db.apply_reviews([{**current(),'undo_ignore':True}],True)
    assert current()['status']=='rule'
    assert not db.approved_names('ui',[1])


def test_full_page_separates_smart_and_deep(db):
    from services.name_review import page
    from server.api.names import ReviewPageIn
    data = page(db, ReviewPageIn(deep=True, pending=True))
    assert sum(data['counts'].values()) == 7
    assert data['ai_count'] == 7
    assert data['smart_count'] == 5


def test_processed_highlight_and_batch_undo(db):
    def index():
        return db.review_index(True, True)
    ready = index()['dialogue-7']
    db.apply_reviews([ready,dict(index()['dialogue-2'],ignore=True)],True,True)
    db.keep_original_names(True,False)
    saved = index()['dialogue-7']
    assert saved['status']=='approved'
    assert saved['source_parts'][-1] == {'text':'Alice','marked':True}
    assert saved['target_parts'][-1] == {'text':'Alice','marked':True}
    changes = [dict(key=k,fingerprint=index()[k]['fingerprint'],undo_processed=True)
               for k in ('dialogue-7','dialogue-2')]
    with pytest.raises(ValueError):
        db.apply_reviews([changes[0],dict(changes[1],fingerprint='stale')],True,True)
    assert index()['dialogue-7']['status']=='approved'
    assert db.apply_reviews(changes,True,True)==2
    assert index()['dialogue-7']['status']=='rule'
    assert index()['dialogue-2']['status']=='uncertain'
    assert db.get_dialogue(7)['translated_text']=='你好爱丽丝'


def test_processed_highlight_only_exact_occurrences(db):
    from services.name_review import binding_parts
    names = db.name_templates()
    for text,template,rendered in [('Alice and Alice','Alice and @@RTN1@@',False),
                                    ('爱丽丝和爱丽丝','爱丽丝和@@RTN1@@',True),
                                    ('Where is Ally?', 'Where is @@RTN1@@?',False)]:
        parts = binding_parts(text,template,names,rendered)
        assert ''.join(p['text'] for p in parts)==text
        assert [p['marked'] for p in parts][:2]==[False,True]
