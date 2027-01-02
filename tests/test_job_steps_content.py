"""08–21 的任务回放。只检查进度窗口事件，交互问答有独立载荷。"""
import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from llm_client import RequestCancelledError, StreamInterruptedError
from server.api import embedded, names, review, texts
from server.appdb import AppDatabase
from server.jobs.registry import JobRegistry
from server.tasks import embedded as extraction, names as roles, texts as translation
from services.name_readiness import NamePreparationCoordinator
from tests.test_sdk_flows_embedded import _seed_candidate
from token_budget import SingleItemOverflowError


@pytest.fixture
def rt(tmp_path, sample_project):
    async def call(fn, *args, **kwargs):
        return fn(*args, **kwargs)

    (tmp_path / 'game').mkdir()
    app = AppDatabase(tmp_path / 'app.db')
    try:
        yield SimpleNamespace(
            db=sample_project, current_project='test', db_call=call, run_sync=call,
            project_manager=SimpleNamespace(project_dir=lambda _: tmp_path),
            jobs=JobRegistry(app, None, lambda: 'test'), logger=Mock(), translator=object(),
            translation_service=SimpleNamespace(translator=object(), max_context_tokens=8192))
    finally:
        app.close()


async def replay(rt, task, status='succeeded', answers=()):
    app = rt.jobs.app_db
    ident = task['job_id']
    job = rt.jobs.get(ident)
    answers = iter(answers)
    async with asyncio.timeout(10):
        while not job.done:
            if job._answer_future and not job._answer_future.done():
                assert rt.jobs.answer(ident, job._question_id, next(answers))
            await asyncio.sleep(.005)
    events = app.get_events(ident)
    assert events[-1]['kind'] == 'status' and events[-1]['data']['status'] == status
    logs = '\n'.join(e['data']['text'] for e in events if e['kind'] == 'log')
    for secret in ('PRIVATE', 'Anna', 'Welcome to Harbor', '{b}Start'):
        assert secret not in logs
    return app.get_job(ident)['result'], logs


@pytest.mark.parametrize('content', ['dialogue', 'ui'])
@pytest.mark.parametrize('page', [True, False])
async def test_translate_scope_retry_and_storage(rt, content, page):
    calls = []

    async def plan(items, kind, **kwargs):
        return items[:1]

    async def send(items, kind, stash_on_failure=True):
        calls.append((items[0]['id'], stash_on_failure))
        if stash_on_failure:
            rt.db.add_failed_batch(kind, items, 'PRIVATE')
        else:
            raise ValueError('PRIVATE')
        return {}

    rt.translation_service.plan_next_batch = plan
    rt.translation_service.translate_batch = send
    if page:
        task = await texts.translate_page(content, texts.TranslatePageIn(size=1), rt)
    else:
        task = await texts.translate_selected(content, texts.TranslateSelectedIn(project='test', ids=[1]), rt)
    result, logs = await replay(rt, task)
    assert ('第 1 页' if page else '翻译选中') in logs
    assert '自动重试第 1 批' in logs and '剩余暂存 1 条' in logs
    status = [e['data'] for e in rt.jobs.app_db.get_events(task['job_id']) if e['kind'] == 'progress']
    assert any('正在自动重试... (1/1)' == row['text'] for row in status)
    assert max(row['value'] for row in status[:-1]) < 1
    assert status[-1]['value'] == 1
    assert result == dict(translated=0, total=1, stashed=1)
    assert rt.db.count_failed_items(content) == 1 and calls == [(1, True), (1, False)]


@pytest.mark.parametrize('content', ['dialogue', 'ui'])
async def test_manual_retry_counts_overflow_and_partial_save(rt, content):
    db = rt.db
    db.insert_ui_texts([dict(original_text=f'PRIVATE {i}') for i in range(3)])
    rows = db.get_all_dialogues()[:4] if content == 'dialogue' else db.get_ui_texts_filtered()
    db.add_failed_batch(content, rows)
    calls = []

    async def plan(items, kind, **kwargs):
        if len(items) == 4:
            raise SingleItemOverflowError(items[0]['id'], 90, 10, 'PRIVATE')
        return items[:2]

    async def send(items, kind, **kwargs):
        calls.append(len(items))
        save = db.update_dialogue if kind == 'dialogue' else db.update_ui_text
        save(items[0]['id'], 'PRIVATE')
        exc = StreamInterruptedError('PRIVATE')
        exc.saved_results = {items[0]['id']: 'PRIVATE'}
        raise exc

    rt.translation_service.plan_next_batch = plan
    rt.translation_service.translate_batch = send
    _, logs = await replay(rt, await translation.start_failed_retry(rt, content), 'failed')
    assert '单条超限' in logs and '成功 1/2' in logs and '尚未开始 1 条' in logs
    assert '剩余暂存 3 条' in logs and calls == [2]
    assert db.count_failed_items(content) == 3


async def test_manual_retry_skips_edits_and_reports_each_batch(rt):
    rows = rt.db.get_all_dialogues()[:3]
    rt.db.add_failed_batch('dialogue', rows)
    rt.db.update_dialogue(rows[0]['id'], '人工译文')
    sent = []

    async def plan(items, kind, hard_item_cap, **kwargs):
        return items[:hard_item_cap]

    async def send(items, kind, **kwargs):
        ident = items[0]['id']
        sent.append(ident)
        if len(sent) == 2:
            raise RuntimeError('PRIVATE')
        rt.db.update_dialogue(ident, 'PRIVATE')
        return {ident: 'PRIVATE'}

    rt.translation_service.plan_next_batch = plan
    rt.translation_service.translate_batch = send
    task = await translation.start_failed_retry(rt, 'dialogue', chunk_size=1)
    result, logs = await replay(rt, task)
    assert sent == [r['id'] for r in rows[1:]] and result == dict(retried=2, failed=1)
    assert '正在更新失败暂存记录… (' in logs
    assert '第 1 批，成功 1/1' in logs and '第 2 批，成功 0/1' in logs and '剩余暂存 1 条' in logs
    assert rt.db.get_dialogue(rows[0]['id'])['translated_text'] == '人工译文'
    assert rt.db.list_failed_batches('dialogue')[0]['items'][0]['id'] == rows[2]['id']


async def test_hints(rt, tmp_path):
    (tmp_path / 'game' / 'ui.rpy').write_text(
        'screen menu():\n    textbutton _("{b}Start{/b}")\n', encoding='utf-8')
    result, logs = await replay(rt, await translation.start_hints_rebuild(rt))
    assert result['matched'] == 1 and rt.db.get_ui_text(1)['context_hint']
    assert '正在定位字符串上下文… (1/1)' in logs and '正在匹配界面文本出处… (' in logs
    assert '写入' in logs and '未命中 0 条' in logs


async def test_character_refresh(rt, tmp_path):
    game = tmp_path / 'game' / 'game'
    game.mkdir()
    rt.db.insert_characters([dict(variable='old', display_name='Legacy', cn_name='旧译')])
    (game / 'ui.rpy').write_text(
        'define x = Character("PRIVATE")\ndefine mc = Character("[player]")\n', encoding='utf-8')
    # 本次提取 x、mc 和两位对话说话人 a、b。保留的历史角色不计入本次。
    for _ in range(2):
        task = await names.refresh_characters_api(rt)
        result, logs = await replay(rt, task)
        assert '105 条对话' in logs and '1/1' in logs
        assert result['extracted'] == 4 and '完成: 4 个角色' in logs
        assert {k: result[k] for k in ('total', 'translated', 'untranslated')} == rt.db.get_char_dict_count()
        assert result['total'] != result['extracted']
        assert rt.db.get_character_by_name('Legacy')['cn_name'] == '旧译'


async def test_name_preparation_snapshot(rt):
    coord = NamePreparationCoordinator()
    try:
        task = coord.request(rt.db.db_path, trigger='refresh_review', jobs=rt.jobs)
        _, logs = await replay(rt, task)
        from services.name_snapshot import read_summary
        summary = read_summary(rt.db)
        assert f"审查列表 {summary['row_count']} 条" in logs
        assert f"冲突 {summary['conflict']} 条" in logs
    finally:
        coord.shutdown()


@pytest.mark.parametrize('mode', ['name', 'analyze', 'both'])
async def test_names_report_actual_actions_and_partial_completion(rt, monkeypatch, mode):
    rt.db.insert_characters([dict(display_name='PRIVATE', variable='x')])

    async def run(service, *, mode, todo):
        for i, row in enumerate(todo):
            service.on_progress(i, len(todo), row['display_name'])
            service.on_stage('正在统计项目台词词频')
        return dict(completed=len(todo) - 1, total=len(todo))

    monkeypatch.setattr('services.name_translation.NameTranslationService.translate_all', run)
    _, logs = await replay(rt, await roles.start_names_all(rt, mode), 'failed')
    total = 1 if mode == 'name' else 2
    assert f'角色 1/{total}' in logs and '统计项目台词词频' in logs
    assert f'完成 {total-1}/{total}' in logs and '未完成 1' in logs
    if mode == 'both':
        assert '仅分析 1' in logs and '翻译并分析 1' in logs


@pytest.mark.parametrize('mode', ['legacy', 'smart', 'deep', 'one', 'budget'])
async def test_name_review_batches_and_budget(rt, monkeypatch, mode):
    def run(db, model, targets, job, *args, **kwargs):
        if mode == 'one':
            assert kwargs['single'] and len(targets) == 1
            job.emit_progress(1., '单条精审... (1/1)')
            return dict(reviewed=1, decided=1, manual_needed=0, skipped_stale=0, failed=0, requests=1)
        job.emit_stage('人名初审... (0/2)')
        if mode == 'budget':
            model.analyze_text('PRIVATE')
        job.emit_progress(.2, '人名初审... (1/2)')
        job.emit_progress(.21, '人名初审... (2/2)')
        return dict(reviewed=1, decided=0, manual_needed=1, skipped_stale=1,
                    failed=0, requests=2)

    monkeypatch.setattr('services.name_review.review_targets', run)
    if mode == 'legacy':
        task = await names.review_start(names.ReviewIn(keys=[]), rt)
    else:
        mock_preview(rt, monkeypatch, [dict(key=f'PRIVATE{i}') for i in range(1 if mode == 'one' else 2)])
        req = review.Request(domain='names', digest='ok', mode='deep' if mode == 'budget' else mode,
                             token_budget=int(mode == 'budget'))
        task = await review.ai_review(req, rt)
    result, logs = await replay(rt, task)
    if mode == 'budget':
        assert '预算' in logs and result['requests'] == 0
        assert result['sent'] == 0 and '预计送审 2 项' in logs
        assert '实际送审 0 项' in logs
    elif mode == 'one':
        assert result['sent'] == 1
        assert '单条精审… (1/1)' in logs and '已判定 1 条' in logs and result['decided'] == 1
    else:
        assert '人名初审… (2/2)' in logs and '第 2 批' in logs
        assert '待人工 1' in logs and '过期跳过 1' in logs


def mock_preview(rt, monkeypatch, targets):
    from server.api.name_dispatch import stamp
    generation, revision, language = stamp(rt.db)
    preview = dict(digest='ok', manual=3, cached=2, count=len(targets), cache_policy='skip_high',
                   generation=generation, policy_revision=revision, target_language=language)
    monkeypatch.setattr(review, 'plan', lambda *a, **kw: (preview, targets))


async def test_undo_name_conflict(rt):
    from services.name_auto_apply import capture_action
    batch = 'a' * 32
    with capture_action(rt.db, batch, 'advice'):
        rt.db.set_name_surface_form(1, 'Alias', lang='en', form_type='alias', custom_cn_name='PRIVATE')
    with capture_action(rt.db, batch, 'advice'):
        rt.db.add_glossary_term('Harbor', 'PRIVATE')
    rt.db.set_name_surface_form(1, 'Alias', lang='en', form_type='alias', custom_cn_name='手工修订')
    result, logs = await replay(rt, await review.undo_auto_review(review.UndoRequest(batch_id=batch), rt))
    assert result == dict(restored=1, conflicts=1) and '恢复 1' in logs and '冲突 1' in logs
    assert rt.db.get_glossary_term('Harbor')['cn_term'] == '港口'
    assert rt.db.get_name_surface_forms()[0]['custom_cn_name'] == '手工修订'


@pytest.fixture
def candidate(rt, tmp_path):
    root = tmp_path / 'game'
    raw = '"PRIVATE"'
    (root / 'ui.rpy').write_text(f'label start:\n    $ a = {raw}\n', encoding='utf-8')
    ident, obj = _seed_candidate(rt.db, root, 'ui.rpy', 2, raw)
    return dict(id=ident, candidate=obj, ai_keep=-1, ai_reason='PRIVATE', status='pending')


async def test_embedded_apply_and_undo(rt, candidate):
    ident = candidate['id']
    rt.db.set_embedded_status([ident], 'selected')
    apply = embedded.ReviewAction(action='apply', tab='selected', expected=1)
    result, logs = await replay(rt, await embedded.review_action(apply, rt))
    assert result['tabled'] == 1 and rt.db.get_embedded_candidate(ident)['status'] == 'marked'
    undo = embedded.ReviewAction(action='undo', tab='done', ids=[ident], expected=1)
    result, undo_logs = await replay(rt, await embedded.review_action(undo, rt))
    assert result['marked'] == 1 and rt.db.get_embedded_candidate(ident)['status'] == 'pending'
    assert '位置' in logs and '入表 1' in logs and '新增' in logs
    assert '正在核对内嵌文本… (1/1)' in logs
    assert '正在写入内嵌翻译表… (1/1)' in logs
    assert '正在扫描翻译模板… (' in undo_logs
    assert '撤销 1' in undo_logs and '重建' in undo_logs


@pytest.mark.parametrize('action', ['scan', 'screen', 'refine', 'recheck', 'smart', 'one', 'deep'])
async def test_embedded_review_modes(rt, candidate, monkeypatch, action):
    pipe = extraction._pipeline(rt)

    async def scan(**kwargs):
        return [candidate]

    async def process(rows, on_progress, **kwargs):
        if action in ('scan', 'screen', 'smart'):
            on_progress('规则分流', 1, 1)
            kwargs['on_saved'](1, 1)
        else:
            on_progress('精审·双跑', 0, 2)
            on_progress('精审·双跑', 1, 2)
        rows[0]['ai_keep'] = 1
        if action == 'deep':
            rows[0].update(ai_keep=-1, ai_reason='精审失败 PRIVATE')

    monkeypatch.setattr(embedded, '_pipeline', lambda _: pipe)
    pipe.scan_and_merge = scan
    pipe.refine_rows = pipe.screen_undecided = pipe.recheck_grayzone = process
    pipe.saved_row = lambda _: candidate
    if action in ('smart', 'deep', 'one'):
        mock_preview(rt, monkeypatch, [candidate])
        task = await review.ai_review(review.Request(mode=action, digest='ok', domain='embedded'), rt)
    else:
        task = await embedded.review_action(
            embedded.ReviewAction(action=action, expected=1, tab='check'), rt)
    _, logs = await replay(rt, task, 'failed' if action == 'deep' else 'succeeded')
    if action in ('scan', 'screen', 'smart'):
        assert '规则分流' in logs and '保存判定… (1/1)' in logs
    else:
        assert '精审·双跑' in logs and '（批）… (1/2)' in logs and '第 0/' not in logs
    assert ('失败 1' if action == 'deep' else '已判定 1') in logs
    if action in ('smart', 'deep', 'one'):
        assert '人工跳过 3' in logs and '复用 2' in logs


@pytest.mark.parametrize('action', ['empty', 'cancel', 'confirm'])
async def test_extraction_dialogue_loop(rt, candidate, monkeypatch, action):
    pipe = extraction._pipeline(rt)

    async def scan(on_stage=None):
        if on_stage:
            on_stage(1, '正在扫描内嵌插值文本…')
        return [] if action == 'empty' else [candidate]

    async def screen(rows, on_saved=None, **kwargs):
        if on_saved:
            on_saved(1, 1)

    async def refine(rows, **kwargs):
        rows[0]['ai_keep'] = 1

    monkeypatch.setattr(extraction, '_pipeline', lambda _: pipe)
    pipe.scan_and_merge = scan
    pipe.screen_undecided = screen
    pipe.refine_rows = pipe.recheck_grayzone = refine
    answers = [dict(action='refine_all'), dict(action='recheck'), dict(action=action, chosen_ids=[])]
    task = await extraction.start_embedded_scan(rt, skip_ai_prescreen=True)
    result, logs = await replay(rt, task, 'cancelled' if action == 'cancel' else 'succeeded', answers)
    assert '插值文本' in logs
    if action == 'empty':
        assert '候选 0 条' in logs and '等待确认' not in logs
        return
    assert logs.count('等待确认') == 3 and '保存判定… (1/1)' in logs
    assert '灰区复核' in logs and '已判定 1' in logs
    if action == 'confirm':
        assert '跳过 1' in logs and result['skipped'] == 1
    else:
        assert '取消' in logs and rt.db.get_embedded_candidate(candidate['id'])['status'] == 'pending'


@pytest.mark.parametrize('state,label', [('partial', '部分就绪'), ('deferred', '已延后')])
async def test_preparation_without_review_does_not_claim_a_scan(rt, monkeypatch, state, label):
    def prepare(*args, **kwargs):
        return dict(state=state, issues=[{'message': 'PRIVATE'}], template_diffs_applied=2)

    monkeypatch.setattr('services.name_readiness.ensure_name_data', prepare)
    coord = NamePreparationCoordinator()
    try:
        task = coord.request(rt.db.db_path, trigger='open', jobs=rt.jobs)
        result, logs = await replay(rt, task)
        assert result['state'] == state and label in logs
        assert '更新模板 2' in logs and '发现问题 1' in logs
        assert label in rt.jobs.app_db.get_job(task['job_id'])['stage']
        events = rt.jobs.app_db.get_events(task['job_id'])
        assert label in events[-1]['data']['stage']
        assert any(e['kind'] == 'log' and e['data']['category'] == 'partial'
                   and label in e['data']['text'] for e in events)
        assert '关联扫描完成' not in logs
    finally:
        coord.shutdown()


@pytest.mark.parametrize('stop', ['main', 'retry', 'none'])
async def test_dialogue_batch_results_and_interruptions(rt, stop):
    rt.db.insert_dialogues([dict(original_text=f'PRIVATE {i}', character='PRIVATE') for i in range(3)])
    calls = []

    async def plan(items, kind, **kwargs):
        return items[:2]

    async def send(items, kind, stash_on_failure=True):
        calls.append(stash_on_failure)
        if stash_on_failure and stop == 'retry':
            rt.db.add_failed_batch(kind, items)
            return {}
        saved = items if stop == 'none' else items[:1]
        for row in saved:
            rt.db.update_dialogue(row['id'], 'PRIVATE')
        results = {row['id']: 'PRIVATE' for row in saved}
        if stop == 'none':
            return results
        if stash_on_failure:
            rt.db.add_failed_batch(kind, items[1:])
        exc = StreamInterruptedError('PRIVATE')
        exc.saved_results = results
        raise exc

    rt.translation_service.plan_next_batch = plan
    rt.translation_service.translate_batch = send
    task = await translation.start_translate_all(rt, 'dialogue', translation.TranslateAllIn(character='PRIVATE'))
    result, logs = await replay(rt, task, 'succeeded' if stop == 'none' else 'failed')
    if stop == 'none':
        assert calls == [True, True] and result['translated'] == 3
        assert '成功 2/2' in logs and '成功 1/1' in logs and '剩余暂存 0 条' in logs
    else:
        assert calls == ([True] if stop == 'main' else [True, True, False])
        assert '成功 1/2' in logs and '请求中断' in logs
        expected = 1 if stop == 'main' else 2
        assert f'剩余暂存 {expected} 条' in logs and rt.db.count_failed_items('dialogue') == expected


async def test_cancel_keeps_saved_count_out_of_failure_list(rt):
    async def plan(items, kind, **kwargs):
        return items

    async def send(items, kind, **kwargs):
        row = items[0]
        rt.db.update_dialogue(row['id'], 'PRIVATE')
        exc = RequestCancelledError('PRIVATE')
        exc.saved_results = {row['id']: 'PRIVATE'}
        raise exc

    rt.translation_service.plan_next_batch = plan
    rt.translation_service.translate_batch = send
    task = await texts.translate_selected('dialogue', texts.TranslateSelectedIn(project='test', ids=[1, 2]), rt)
    _, logs = await replay(rt, task, 'cancelled')
    assert '本批已保存 1/2' in logs and '自动重试' not in logs
    assert rt.db.get_dialogue(1)['translated_text'] == 'PRIVATE' and not rt.db.count_failed_items('dialogue')


def test_metered_review_counts_only_sent_keys(monkeypatch):
    from server.api import name_dispatch as dispatch

    monkeypatch.setattr(dispatch, 'count_tokens', lambda _: 2)
    vendor = Mock(last_response_meta={'usage': {'total_tokens': 4}})
    model = dispatch.MeteredModel(vendor, 10, lambda: None)
    for keys in [('a', 'b'), ('b', 'c')]:
        model.analyze_review_batch(keys, 'prompt', task_type='name_review')
    with pytest.raises(dispatch.BudgetReached):
        model.analyze_review_batch(['d'], 'prompt', task_type='name_review')
    assert model.requests == vendor.analyze_text.call_count == 2
    assert model.sent == {('name_review', key) for key in 'abc'}
    vendor.analyze_text.assert_called_with('prompt', task_type='name_review')
