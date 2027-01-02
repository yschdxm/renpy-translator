import asyncio
from unittest.mock import Mock

import pytest

from database import ProjectDatabase
from server.api.embedded import schedule_local_scan
from server.api.review import Request, ai_review, plan
from server.errors import ApiError


async def run_sync(fn, *args):
    return fn(*args)


def test_names_scope_cache_and_stale_preview(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'p.db'))
    try:
        db.insert_dialogues([dict(original_text=f'Hi Alice {i}', translated_text='你好艾莉丝',
                                  is_translated=True) for i in range(36)])
        db.insert_characters([dict(display_name='Alice', cn_name='爱丽丝')])
        req = Request(domain='names', mode='smart', filters=dict(tab='check', deep=True, pending=True))
        preview, rows = plan(db, req)
        assert preview['count'] == 36
        req.filters['search'] = 'Alice 23'
        assert plan(db, req)[0]['count'] == 1
        req.scope = 'selected'
        req.keys = [rows[0]['key']]
        from services.name_matching.analyzer import ANALYZER_VERSION
        from services.name_matching.resources import RESOURCE_VERSION
        from services.name_review import ALGO_VERSION, CACHE_SCHEMA_VERSION, current_prompt_version
        req.digest = plan(db, req)[0]['digest']
        # Section 6.2.3：旧记录缺少必要语义缓存字段，在 skip_high 与 skip_all 下均不可复用（保留历史）
        db.cache_reviews({rows[0]['ai_key']: dict(status='omit', confidence='high', links=[], reason='省略')})
        assert plan(db, req)[0]['cached'] == 0
        req.cache_policy = 'skip_all'
        assert plan(db, req)[0]['cached'] == 0
        # 完整语义缓存记录：低置信在 skip_high 下不跳过，在 skip_all 下可复用
        full_low = dict(
            status='uncertain', confidence='low', links=[], reason='待核对',
            cache_schema_version=CACHE_SCHEMA_VERSION,
            cache_tier='low',
            cache_algo_version=ALGO_VERSION,
            cache_analyzer_version=ANALYZER_VERSION,
            cache_resource_version=RESOURCE_VERSION,
            cache_prompt_version=current_prompt_version(),
            cache_model_id='unconfigured',
            cache_review_stage='smart',
            cache_task_type=rows[0]['task_type'],
        )
        db.cache_reviews({rows[0]['ai_key']: full_low})
        req.cache_policy = 'skip_high'
        assert plan(db, req)[0]['cached'] == 0
        req.cache_policy = 'skip_all'
        assert plan(db, req)[0]['cached'] == 1
        # 带高置信等级与完整语义版本字段的新记录在默认 skip_high 下可跳过
        req.cache_policy = 'skip_high'
        db.cache_reviews({rows[0]['ai_key']: dict(
            full_low, status='omit', confidence='high', reason='省略', cache_tier='high',
        )})
        assert plan(db, req)[0]['cached'] == 1
        state = Mock(db=db, run_sync=run_sync, translator=None)
        with pytest.raises(ApiError, match='重新预览'):
            asyncio.run(ai_review(req, state))
        state.jobs.create.assert_not_called()
        req.cache_policy = None
        req.skip_cached = False
        assert plan(db, req)[0]['count'] == 1
        req.skip_cached = True
        req.mode = 'one'
        assert plan(db, req)[0]['count'] == 1
    finally:
        db.close()


def test_auto_scan_and_embedded_scope(tmp_path):
    root = tmp_path / 'game' / 'game'
    root.mkdir(parents=True)
    (root / 'a.rpy').write_text('screen demo():\n    text "Hello there"\n'
                                'init python:\n    some_list = ["mystery text here"]\n', encoding='utf8')
    path = str(tmp_path / 'p.db')
    state = Mock(run_sync=run_sync, current_project='other')
    state.project_manager.open_project.side_effect = lambda name: ProjectDatabase(path)
    state.project_manager.project_dir.return_value = tmp_path
    schedule_local_scan(state, 'demo', Mock())
    job = Mock()
    job.cancel_event.is_set.return_value = False
    result = asyncio.run(state.jobs.create.call_args.args[3](job))
    assert result['count'] >= 2
    state.project_manager.open_project.assert_called_once_with('demo')
    db = ProjectDatabase(path)
    try:
        req = Request(domain='embedded', mode='deep', filters=dict(tab='keep', search='Hello'))
        preview, rows = plan(db, req)
        assert preview['count'] == 1
        req.scope = 'all'
        assert plan(db, req)[0]['count'] >= 2
        req.scope = 'selected'
        req.keys = [str(rows[0]['id'])]
        with db._transaction():
            db._conn.execute("UPDATE embedded_candidates SET status='selected' WHERE id=?", (rows[0]['id'],))
        preview, targets = plan(db, req)
        assert preview['manual'] == 1 and not targets
    finally:
        db.close()


def test_names_result_categories_and_selection(tmp_path):
    from server.api.names import ReviewPageIn
    from services.name_review import page
    db = ProjectDatabase(str(tmp_path / 'p.db'))
    try:
        db.insert_dialogues([dict(original_text=f'May {n}', translated_text='五月', is_translated=True)
                             for n in range(5)])
        db.insert_characters([dict(display_name='May', cn_name='梅')])
        from services.name_matching.analyzer import ANALYZER_VERSION
        from services.name_matching.resources import RESOURCE_VERSION
        from services.name_review import ALGO_VERSION, CACHE_SCHEMA_VERSION, current_prompt_version
        rows = list(db.review_index(True, True).values())
        db.cache_reviews({
            r['ai_key']: dict(
                status=status, confidence=confidence, links=[], reason='test',
                cache_schema_version=CACHE_SCHEMA_VERSION,
                cache_tier='high' if confidence == 'high' else 'low',
                cache_algo_version=ALGO_VERSION,
                cache_analyzer_version=ANALYZER_VERSION,
                cache_resource_version=RESOURCE_VERSION,
                cache_prompt_version=current_prompt_version(),
                cache_model_id='unconfigured',
                cache_review_stage='deep',
                cache_task_type=r['task_type'],
            )
            for r, (status, confidence) in zip(rows, [
                ('ordinary', 'high'), ('omit', 'high'), ('ordinary', 'low'), ('wrong', 'high'),
            ])
        })
        req = ReviewPageIn(deep=True, pending=True, selection=True, size=1, tab='ignore',
                           result_keys=[r['key'] for r in rows[:4]])
        result = page(db, req)
        assert result['counts']['conflict'] == result['counts']['check'] == 1
        assert result['counts']['ignore'] == 2 and len(result['rows']) == 1
        assert len(result['chosen']) == 2
        assert db.apply_reviews([dict(r,ignore=True) for r in result['chosen']], True,True) == 2
        assert page(db,req)['counts']['done'] == 2
    finally:
        db.close()


def test_embedded_reviews_distinguish_pure_internal_and_mixed(tmp_path, monkeypatch):
    from server.api import embedded
    from embedded_strings import Candidate
    db = ProjectDatabase(str(tmp_path / 'p.db'))
    try:
        rows = db.merge_embedded_candidates([
            Candidate('a.rpy','a.rpy',i,0,3,'"x"',f'text {i}','screen','screen','high')
            for i in range(1,36)],True)
        ids = [r['id'] for r in rows]
        for i,key in enumerate(ids):
            db.update_embedded_ai(key, int(i>1), 'test', ai_danger=i<3, only_nondisplay=i==0)
        page = db.embedded_review('keep', selection=True, result_keys=ids[:-1])
        assert page['counts'] == {'keep':31,'drop':2,'risk':1}
        assert [r['id'] for r in db.embedded_review('drop', result_keys=ids[:-1])['rows']] == ids[:2]
        assert [r['id'] for r in db.embedded_review('risk', result_keys=ids[:-1])['rows']] == [ids[2]]
        assert len(page['rows']) == 30 and page['chosen'] == list(map(str,ids[3:-1]))
        from server.jobs.registry import JobRegistry
        state = Mock(db_call=run_sync, current_project='sample', jobs=JobRegistry(Mock(), None))
        state.jobs.app_db.list_jobs.return_value = []
        monkeypatch.setattr(embedded,'_pipeline',lambda state: Mock(db=db))
        req = embedded.ReviewAction(action='select',tab='keep',ids=ids[3:-1],expected=31,
                                    result_keys=list(map(str,ids[:-1])))
        assert asyncio.run(embedded.review_action(req,state))['updated'] == 31
        assert db.embedded_review('selected')['selected'] == 31
        with pytest.raises(ApiError):
            asyncio.run(embedded.review_action(req,state))
    finally:
        db.close()


def test_undo_mixed_embedded_rebuilds_once_or_rolls_back(tmp_path):
    from embedded_strings import Candidate
    db = ProjectDatabase(str(tmp_path / 'p.db'))
    try:
        rows = db.merge_embedded_candidates([
            Candidate('a.rpy','a.rpy',i,0,3,'"x"',f'text {i}','screen','screen','high')
            for i in range(1,35)],True)
        ids = [r['id'] for r in rows]
        db.set_embedded_status(ids[:32],'marked')
        db.set_embedded_status(ids[32:],'skipped')
        def targets():
            return db.embedded_review('done', all_rows=True)
        assert len(db.embedded_review('done',selection=True,processed='marked')['chosen'])==32
        with pytest.raises(RuntimeError):
            db.undo_embedded(targets,Mock(side_effect=RuntimeError('write failed')))
        assert len(targets())==34
        rebuild = Mock()
        assert db.undo_embedded(targets,rebuild)=={'updated':34,'marked':32}
        assert not targets()
        db.set_embedded_status(ids,'skipped')
        db.undo_embedded(targets,rebuild)
        rebuild.assert_called_once()
    finally:
        db.close()
