"""TranslationService 调度层与 server/tasks/texts.py 任务流测试。

覆盖：
- src/translation_service.py
- server/tasks/texts.py
"""
import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from database import ProjectDatabase
from llm_client import (
    ContextLengthError, FatalAPIError, OutputTruncatedError,
    RequestCancelledError, RetryExhaustedError, StreamInterruptedError,
)
from logger import TranslationLogger
from server.errors import ApiError
from server.tasks import texts as text_tasks
from token_budget import BatchRuntimeTracker, SingleItemOverflowError
from translate_options import TranslateOptions
from translation_service import TranslationService
from translator import AITranslator, BatchSplitRequired, TranslationConfig


class FakeJob:
    def __init__(self, job_id='job-1', cancelled=False):
        self.id = job_id
        self._cancelled = cancelled
        self.logs = []
        self.progress = []
        self.completed = []
        self.registry = SimpleNamespace(
            app_db=SimpleNamespace(record_completed=lambda jid, ids: self.completed.extend(ids))
        )

    def check_cancelled(self):
        if self._cancelled:
            raise RequestCancelledError('cancelled')

    def emit_log(self, msg):
        self.logs.append(msg)

    def emit_progress(self, frac, msg):
        self.progress.append((frac, msg))


class FakeJobs:
    def __init__(self, fail_create=None):
        self.created = []
        self.fail_create = fail_create

    def create(self, kind, label, payload, body, exclusive=False):
        if self.fail_create:
            raise self.fail_create
        job = FakeJob(f'job-{len(self.created) + 1}')
        self.created.append((kind, label, payload, body, exclusive, job))
        return job


@pytest.fixture
def project_db(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'svc.db'))
    db.connect()
    db.set_meta('tl_target_language', 'chinese')
    db.set_meta('style_guide', '保持自然口语。')
    db.insert_characters([
        dict(variable='a', display_name='Anna', cn_name='安娜'),
        dict(variable='b', display_name='Bob', cn_name=''),  # 未译人名，触发 prerequisite warning
    ])
    db.save_profile('a', {'说话风格': '爽朗', '翻译建议': '多用短句', '背景': '船员' * 120})
    db.add_glossary_term('Harbor', '港口', source='manual')
    db.insert_dialogues([
        dict(file_path='game/ch1.rpy', label='start', line_number=i,
             character='a' if i % 2 else 'b',
             original_text=f'Hello Harbor #{i}.')
        for i in range(1, 7)
    ])
    db.insert_ui_texts([
        dict(file_path='game/ui.rpy', label='', line_number=1, original_text='Save Game'),
        dict(file_path='game/ui.rpy', label='', line_number=2, original_text='Load Game'),
    ])
    yield db
    db.close()


@pytest.fixture
def svc_bundle(project_db, tmp_path):
    tr = AITranslator(TranslationConfig(
        api_base='http://127.0.0.1:9/v1',
        api_key='offline-test-key', model='mock-model', max_context=8192, max_tokens=2048))
    logger = TranslationLogger(root=tmp_path / 'logs')
    svc = TranslationService(tr, project_db, logger, max_concurrent=2,
                             max_context_k=8, max_tokens=2048, batch_lines=4)
    yield svc, tr, project_db, logger
    svc.close()


def test_service_config_properties_context_count_and_closed(svc_bundle):
    svc, tr, db, logger = svc_bundle
    assert svc.max_context_k == 8
    svc.max_context_k = 16
    assert svc.max_context_tokens == 16 * 1024
    svc.set_model_config(max_context_k=4, max_tokens=512, batch_lines=2)
    assert svc.max_context_tokens == 4096
    assert svc.max_tokens == 512
    assert svc.batch_lines == 2
    assert svc.is_running is False

    # _calc_context_count
    assert svc._calc_context_count(requested_lines=0) == 0
    assert svc._calc_context_count('glossary', 'profile', requested_lines=3) >= 0

    # profiles formatting priority & advice_only
    full = svc._format_character_profiles(['a', 'missing'], db.get_profile)
    assert '说话风格' in full and '翻译建议' in full
    assert full.index('说话风格') < full.index('背景')
    advice = svc._format_character_profiles(['a'], db.get_profile, only_keys=('翻译建议',))
    assert '翻译建议' in advice and '背景' not in advice

    # close 后调用 _check_open 必须抛出 FatalAPIError(503)
    svc.close()
    with pytest.raises(FatalAPIError) as ei:
        svc._check_open()
    assert ei.value.status_code == 503


def test_service_default_context_from_translator_config(project_db, tmp_path):
    tr = AITranslator(TranslationConfig(
        api_base='http://127.0.0.1:9/v1', api_key='offline-test-key', max_context=6000))
    logger = TranslationLogger(root=tmp_path / 'logs')
    svc = TranslationService(tr, project_db, logger)
    try:
        assert svc.max_context_tokens == 6000
    finally:
        svc.close()


async def test_service_prepare_batches_config_provider_2_and_3_tuple(svc_bundle):
    svc, tr, db, _ = svc_bundle
    rows = db.get_dialogues_filtered('all', '', '')
    svc.config_provider = lambda: (12000, 1024)
    batches = await svc.prepare_batches(rows, 'dialogue')
    assert svc.max_context_tokens == 12000
    assert svc.max_tokens == 1024
    assert sum(len(b) for b in batches) == len(rows)

    svc.config_provider = lambda: (10, 512, 2)
    batches = await svc.prepare_batches(rows, 'dialogue')
    assert svc.max_context_tokens == 10 * 1024
    assert svc.batch_lines == 2
    assert all(len(b) <= 2 for b in batches)

    await svc.stop()
    assert svc._cancel_event.is_set()


def test_service_filter_extracted_terms_excludes_ui_conflicts(svc_bundle):
    svc, _, db, _ = svc_bundle
    orig_tpl = db.name_templates

    class ConflictTpl:
        ui_conflict_spellings_cf = {'menu'}

        def ui_speaker_conflict_ids(self, text):
            if text.strip().casefold() == 'badge':
                return ({'1'}, {'2'})
            return (set(), set())

    db.name_templates = lambda: ConflictTpl()
    kept = svc._filter_extracted_terms([
        {'en_term': 'Menu', 'cn_term': '菜单'},
        {'en_term': 'Badge', 'cn_term': '徽章'},
        {'en_term': 'Harbor', 'cn_term': '港口'},
    ])
    assert kept == [{'en_term': 'Harbor', 'cn_term': '港口'}]
    db.name_templates = orig_tpl


async def test_service_translate_batch_empty_mixed_ui_and_cache_log(svc_bundle):
    svc, tr, db, _ = svc_bundle
    assert await svc.translate_batch([], 'dialogue') == {}

    # 混合 UI 冲突批会自动拆分分别调用 translate_batch
    orig_tpl = db.name_templates

    class MixedTpl:
        def __getattr__(self, name):
            return getattr(orig_tpl(), name)

        def ui_speaker_conflict_ids(self, text):
            if text == 'Save Game':
                return ({'1'}, {'2'})
            return (set(), set())

        def prepare(self, items, names_text, approved, content_type='ui'):
            return items, names_text

    db.name_templates = lambda: MixedTpl()
    seen_batches = []

    def fake_tb(items, **kw):
        seen_batches.append([it['original_text'] for it in items])
        tr.cache_hit_total += 10
        tr.cache_prompt_total += 20
        return ({i: f'译文-{it["original_text"]}' for i, it in enumerate(items)}, [], {}, {})

    tr.translate_batch = fake_tb
    ui_rows = db.get_ui_texts_filtered('all', '')
    res = await svc.translate_batch(ui_rows, 'ui')
    db.name_templates = orig_tpl
    assert len(seen_batches) == 2
    assert len(res) == 2
    assert db.get_ui_text(ui_rows[0]['id'])['translated_text'] == '译文-Save Game'


async def test_service_translate_batch_cancel_fatal_stream_retry_and_split(svc_bundle):
    svc, tr, db, _ = svc_bundle
    rows = db.get_dialogues_filtered('all', '', '')[:4]

    # 1. RequestCancelledError 带 salvaged -> 保存已译，其余不记失败
    def raise_cancel(items, **kw):
        raise RequestCancelledError('stop', salvaged={0: '取消前译文'})
    tr.translate_batch = raise_cancel
    with pytest.raises(RequestCancelledError) as ei:
        await svc.translate_batch(rows[:2], 'dialogue')
    assert ei.value.saved_results == {rows[0]['id']: '取消前译文'}
    assert db.get_dialogue(rows[0]['id'])['translated_text'] == '取消前译文'
    assert db.list_failed_batches('dialogue') == []

    # 2. FatalAPIError 带 salvaged -> 保存已译并上抛
    def raise_fatal(items, **kw):
        exc = FatalAPIError(401, 'unauthorized')
        exc.salvaged = {0: '致命前译文'}
        raise exc
    tr.translate_batch = raise_fatal
    with pytest.raises(FatalAPIError):
        await svc.translate_batch(rows[1:3], 'dialogue')
    assert db.get_dialogue(rows[1]['id'])['translated_text'] == '致命前译文'

    # 3. StreamInterruptedError / RetryExhaustedError -> 保存已译并仅暂存剩余
    def raise_retry(items, **kw):
        raise RetryExhaustedError('max', attempts=3, salvaged={0: '耗尽前译文'})
    tr.translate_batch = raise_retry
    with pytest.raises(RetryExhaustedError) as ei:
        await svc.translate_batch(rows[2:4], 'dialogue')
    assert ei.value.saved_results == {rows[2]['id']: '耗尽前译文'}
    failed = db.list_failed_batches('dialogue')
    assert len(failed) == 1
    assert [it['id'] for it in failed[0]['items']] == [rows[3]['id']]
    db.delete_failed_batch(failed[0]['id'])

    # 4. BatchSplitRequired -> 二分拆批，首子批中断时仅暂存未执行的后续子批
    calls = []
    def split_then_interrupt(items, **kw):
        calls.append(len(items))
        if len(items) == 4:
            raise BatchSplitRequired('too big', salvaged={0: '已抢救0'})
        raise StreamInterruptedError('drop', phase='stream')
    tr.translate_batch = split_then_interrupt
    with pytest.raises(StreamInterruptedError):
        await svc.translate_batch(rows, 'dialogue')
    failed = db.list_failed_batches('dialogue')
    assert any(it['id'] == rows[3]['id'] for rec in failed for it in rec['items'])
    for rec in failed:
        db.delete_failed_batch(rec['id'])

    # 5. BatchSplitRequired 预算耗尽 & 单条无法拆批 -> stash_on_failure=True 返回 salvaged, False 抛出 RuntimeError
    # 先用已有译文的 rows[0] 验证 save_translation_if_unchanged 不会覆盖旧译文
    def always_split(items, **kw):
        exc = ContextLengthError(400, 'ctx overflow')
        exc.salvaged = {0: '救回'}
        raise exc
    tr.translate_batch = always_split
    out = await svc.translate_batch(rows[:2], 'dialogue', _attempt_budget=[1], stash_on_failure=True)
    assert out == {rows[0]['id']: '取消前译文'}
    # 再对未译条目 rows[3:5] 验证 salvaged 能正常落库
    out2 = await svc.translate_batch(rows[3:5], 'dialogue', _attempt_budget=[1], stash_on_failure=True)
    assert out2 == {rows[3]['id']: '救回'}
    tr.translate_batch = lambda *a, **kw: (_ for _ in ()).throw(ContextLengthError(400, 'ctx overflow'))
    with pytest.raises(RuntimeError, match='单条或拆批耗尽'):
        await svc.translate_batch(rows[:1], 'dialogue', _attempt_budget=[1], stash_on_failure=False)

    # 6. 普通异常：shutdown 消息转 FatalAPIError；普通异常按 stash_on_failure 分流
    tr.translate_batch = lambda items, **kw: (_ for _ in ()).throw(RuntimeError('cannot schedule new futures'))
    with pytest.raises(FatalAPIError) as ei:
        await svc.translate_batch(rows[:1], 'dialogue')
    assert ei.value.status_code == 503

    tr.translate_batch = lambda items, **kw: (_ for _ in ()).throw(RuntimeError('unexpected'))
    assert await svc.translate_batch(rows[:1], 'dialogue', stash_on_failure=True) == {}
    with pytest.raises(RuntimeError, match='批次翻译失败'):
        await svc.translate_batch(rows[:1], 'dialogue', stash_on_failure=False)


async def test_service_translate_single_all_types_and_errors(svc_bundle):
    svc, tr, db, _ = svc_bundle
    # name
    db.add_glossary_term('Quick Slot', '快捷栏', term_type='ui')
    db.add_glossary_term('Avalon', '阿瓦隆')
    sent = []
    tr.translate_name = lambda text, **kw: sent.append(kw['glossary_text']) or '鲍勃'
    assert await svc.translate_single(1, 'name', 'Bob') is True
    assert 'Avalon → 阿瓦隆' in sent[0] and 'Quick Slot → 快捷栏' in sent[0]
    assert 'Save Slot → 存档位' not in sent[0]
    chars = {c['display_name']: c['cn_name'] for c in db.get_characters()}
    assert chars['Bob'] == '鲍勃'

    # ui with context hint & term extract
    ui = db.get_ui_texts_filtered('all', '')[0]
    tr.translate_ui = lambda text, **kw: ('保存游戏', [{'en_term': 'Save Game', 'cn_term': '保存游戏'}])
    assert await svc.translate_single(ui['id'], 'ui', ui['original_text']) is True
    assert db.get_ui_text(ui['id'])['translated_text'] == '保存游戏'

    # dialogue with profile & empty return
    dlg = db.get_dialogues_filtered('all', '', '')[0]
    tr.translate_text = lambda **kw: ('你好，港口！', [])
    assert await svc.translate_single(dlg['id'], 'dialogue', dlg['original_text'], character='a') is True
    assert db.get_dialogue(dlg['id'])['translated_text'] == '你好，港口！'

    tr.translate_text = lambda **kw: ('', [])
    assert await svc.translate_single(dlg['id'], 'dialogue', dlg['original_text'], character='a') is False

    # FatalAPIError propagates; generic exception returns False
    tr.translate_text = lambda **kw: (_ for _ in ()).throw(FatalAPIError(401, 'bad key'))
    with pytest.raises(FatalAPIError):
        await svc.translate_single(dlg['id'], 'dialogue', dlg['original_text'])

    tr.translate_text = lambda **kw: (_ for _ in ()).throw(RuntimeError('oops'))
    assert await svc.translate_single(dlg['id'], 'dialogue', dlg['original_text']) is False

    # 未知 content_type 兜底返回 ''
    assert svc._translate_one_sync('hi', 'unknown') == ''


def _make_runtime(db, svc, tmp_path, jobs=None):
    async def db_call(fn, *args, **kwargs):
        return fn(*args, **kwargs)

    return SimpleNamespace(
        db=db,
        current_project='demo',
        translation_service=svc,
        translator=svc.translator,
        logger=svc.logger,
        jobs=jobs or FakeJobs(),
        project_manager=SimpleNamespace(project_dir=lambda name: tmp_path),
        db_call=db_call,
        run_sync=db_call,
    )


async def test_tasks_service_and_freeze_errors(project_db, tmp_path):
    # 无 translation_service -> 409
    rt = SimpleNamespace(translation_service=None)
    with pytest.raises(ApiError) as ei:
        text_tasks._service(rt)
    assert ei.value.code == 'NO_TRANSLATOR'

    # build_frozen_translator 抛 ApiError 原样上抛，抛普通异常转 500
    rt2 = _make_runtime(project_db, Mock(translator=Mock()), tmp_path)
    rt2.build_frozen_translator = lambda: (_ for _ in ()).throw(ApiError(409, 'BUSY', 'busy'))
    with pytest.raises(ApiError) as ei:
        text_tasks._freeze_job_context(rt2)
    assert ei.value.code == 'BUSY'

    rt2.build_frozen_translator = lambda: (_ for _ in ()).throw(RuntimeError('boom'))
    with pytest.raises(ApiError) as ei:
        text_tasks._freeze_job_context(rt2)
    assert ei.value.code == 'MODEL_FREEZE_FAILED'

    # 正常冻结返回独立 service (owns_svc=True)
    frozen_tr = AITranslator(TranslationConfig(
        api_base='http://127.0.0.1:9/v1', api_key='offline-test-key', max_context=4096, max_tokens=512))
    rt2.build_frozen_translator = lambda: (frozen_tr, frozen_tr.config)
    fsvc, opts, owns = text_tasks._freeze_job_context(rt2)
    assert owns is True
    fsvc.close()


async def test_tasks_start_translate_all_labels_and_create_failure(svc_bundle, tmp_path):
    svc, tr, db, _ = svc_bundle
    jobs = FakeJobs()
    rt = _make_runtime(db, svc, tmp_path, jobs=jobs)

    # dialogue 角色范围
    res = await text_tasks.start_translate_all(rt, 'dialogue', text_tasks.TranslateAllIn(character='a'))
    assert res['job_id'] == 'job-1'
    assert '角色台词（a' in jobs.created[-1][1]

    # dialogue 筛选/搜索范围
    res = await text_tasks.start_translate_all(rt, 'dialogue', text_tasks.TranslateAllIn(filter_mode='untranslated', search='Harbor'))
    assert '当前筛选' in jobs.created[-1][1]

    # ui 全量范围
    res = await text_tasks.start_translate_all(rt, 'ui', text_tasks.TranslateAllIn())
    assert '全部翻译（字符串' in jobs.created[-1][1]

    # jobs.create 失败时必须 discard body
    rt.jobs = FakeJobs(fail_create=RuntimeError('queue full'))
    with pytest.raises(RuntimeError, match='queue full'):
        await text_tasks.start_text_rows(rt, 'ui', db.get_ui_texts_filtered('all', ''), 'lbl', page=1)

    # 没有待译内容返回 job_id=None
    for r in db.get_ui_texts_filtered('all', ''):
        db.update_ui_text(r['id'], '已译')
    assert await text_tasks.start_translate_all(rt, 'ui') == {'job_id': None, 'message': '没有待翻译的内容'}


async def test_tasks_make_translate_job_dynamic_overflow_and_retry(svc_bundle, tmp_path):
    svc, tr, db, _ = svc_bundle
    rows = db.get_dialogues_filtered('all', '', '')
    jobs = FakeJobs()
    rt = _make_runtime(db, svc, tmp_path, jobs=jobs)

    # 1. 首条单条超限被隔离暂存，其余继续翻译并成功完成（含收尾自动重试）
    orig_plan = svc.plan_next_batch
    first = True

    async def plan_overflow_once(rem, ct, **kw):
        nonlocal first
        if first and rem and rem[0]['id'] == rows[0]['id']:
            first = False
            raise SingleItemOverflowError(rem[0]['id'], 9999, 1000, '单条超限测试')
        return rem[:2]

    svc.plan_next_batch = plan_overflow_once
    tr.translate_batch = lambda items, **kw: ({i: f'译-{it["id"]}' for i, it in enumerate(items)}, [], {}, {})

    await text_tasks.start_text_rows(rt, 'dialogue', rows, '全部翻译')
    job = jobs.created[-1][5]
    body = jobs.created[-1][3]
    result = await body(job)
    svc.plan_next_batch = orig_plan
    assert result['translated'] == len(rows)
    assert result['stashed'] == 0
    assert any('未翻译' in log for log in job.logs)
    assert any('重试全部成功' in log for log in job.logs)


async def test_tasks_make_translate_job_circuit_breaker_and_stream_interrupt(svc_bundle, tmp_path):
    svc, tr, db, _ = svc_bundle
    rows = db.get_dialogues_filtered('all', '', '')
    rt = _make_runtime(db, svc, tmp_path)

    # 连续 5 批全空触发熔断
    async def one_each(rem, ct, **kw):
        return rem[:1]
    svc.plan_next_batch = one_each
    tr.translate_batch = lambda items, **kw: ({}, [], {0: '空'}, {})
    body = text_tasks._make_translate_job(rt, 'dialogue', rows)
    with pytest.raises(FatalAPIError) as ei:
        await body(FakeJob())
    assert ei.value.status_code == 503

    # 流中断时保留已校验结果并报错提示未开始数量
    async def two_each(rem, ct, **kw):
        return rem[:2]
    svc.plan_next_batch = two_each
    tr.translate_batch = lambda items, **kw: (_ for _ in ()).throw(
        StreamInterruptedError('timeout', salvaged={0: '已保存0'}))
    body = text_tasks._make_translate_job(rt, 'dialogue', rows)
    job = FakeJob()
    with pytest.raises(RuntimeError, match='尚未开始'):
        await body(job)
    assert db.get_dialogue(rows[0]['id'])['translated_text'] == '已保存0'
    assert rows[0]['id'] in job.completed


async def test_tasks_start_failed_retry_flows(svc_bundle, tmp_path):
    svc, tr, db, _ = svc_bundle
    rows = db.get_dialogues_filtered('all', '', '')
    jobs = FakeJobs()
    rt = _make_runtime(db, svc, tmp_path, jobs=jobs)

    # 空暂存
    assert await text_tasks.start_failed_retry(rt, 'dialogue') == {
        'job_id': None, 'message': '没有待核验的失败条目'}

    # 暂存 3 条，首条超限、后两条中第 1 条成功第 2 条流中断 -> 成功删除、中断保留
    db.add_failed_batch('dialogue', rows[:3], '初始失败')
    first = True

    async def plan_fn(rem, ct, **kw):
        nonlocal first
        if first:
            first = False
            raise SingleItemOverflowError(rem[0]['id'], 9999, 500, 'too long')
        return rem[:2]

    svc.plan_next_batch = plan_fn
    tr.translate_batch = lambda items, **kw: (_ for _ in ()).throw(
        RetryExhaustedError('max', attempts=3, salvaged={0: '重试救回'}))

    await text_tasks.start_failed_retry(rt, 'dialogue', chunk_size=100)
    body = jobs.created[-1][3]
    job = jobs.created[-1][5]
    with pytest.raises(RuntimeError, match='网络重试预算已耗尽'):
        await body(job)
    left = [it['id'] for rec in db.list_failed_batches('dialogue') for it in rec['items']]
    assert rows[1]['id'] not in left
    assert rows[0]['id'] in left and rows[2]['id'] in left


async def test_tasks_start_hints_rebuild(svc_bundle, tmp_path):
    svc, _, db, _ = svc_bundle
    game_dir = tmp_path / 'game'
    game_dir.mkdir(exist_ok=True)
    (game_dir / 'ui.rpy').write_text('screen main_menu():\n    textbutton _("Save Game")\n', encoding='utf-8')
    jobs = FakeJobs()
    rt = _make_runtime(db, svc, tmp_path, jobs=jobs)
    await text_tasks.start_hints_rebuild(rt)
    res = await jobs.created[-1][3](jobs.created[-1][5])
    assert res['total'] == 2
    assert res['matched'] >= 0


async def test_tasks_wrapup_retry_still_failing_interrupt_and_error(svc_bundle, tmp_path):
    svc, tr, db, _ = svc_bundle
    rows = db.get_dialogues_filtered('all', '', '')
    rt = _make_runtime(db, svc, tmp_path)

    # 主循环预留失败，收尾重试先抛普通异常、后抛 StreamInterruptedError，仍未译出项必须保留在 failed_batches
    async def one_each(rem, ct, **kw):
        return rem[:1]
    svc.plan_next_batch = one_each

    calls = []

    def reply(items, **kw):
        calls.append(items[0]['id'])
        if len(calls) == 1:
            return ({0: '主循环成功'}, [], {}, {})
        if len(calls) == 5:
            raise StreamInterruptedError('retry stream drop', salvaged={})
        raise RuntimeError('transient retry error')

    tr.translate_batch = reply
    body = text_tasks._make_translate_job(rt, 'dialogue', rows[:3])
    job = FakeJob()
    with pytest.raises(RuntimeError, match='收尾重试'):
        await body(job)
    assert calls == [row['id'] for row in rows[:3] + rows[1:3]]
    assert {item['id'] for batch in db.list_failed_batches('dialogue')
            for item in batch['items']} == {row['id'] for row in rows[1:3]}
    assert db.get_dialogue(rows[0]['id'])['translated_text'] == '主循环成功'
    assert db.get_dialogue(rows[1]['id'])['translated_text'] == ''


async def test_tasks_preplanned_fallback_and_scope_changed(svc_bundle, tmp_path):
    svc, tr, db, _ = svc_bundle
    rows = db.get_dialogues_filtered('all', '', '')[:2]

    # 没有 plan_next_batch 的旧服务桩走 prepare_batches 分支
    class LegacyService:
        translator = None
        logger = svc.logger

        def __init__(self):
            self.closed = False

        async def prepare_batches(self, items, content_type):
            return [items]

        async def translate_batch(self, batch, content_type, stash_on_failure=True):
            for it in batch:
                db.update_dialogue(it['id'], f'旧-{it["id"]}')
            return {it['id']: f'旧-{it["id"]}' for it in batch}

        def close(self):
            self.closed = True

    legacy = LegacyService()
    rt = _make_runtime(db, legacy, tmp_path)
    # 模拟 require_model_ready 被调用
    called = []
    rt.require_model_ready = lambda: called.append(True)
    rt.translator = None  # 不走 build_frozen_translator，直接用 legacy service
    body = text_tasks._make_translate_job(rt, 'dialogue', rows)
    res = await body(FakeJob())
    assert res == {'translated': 2, 'total': 2, 'stashed': 0}

    # start_translate_all 途中项目切换抛出 SCOPE_CHANGED
    async def switching_db_call(fn, *args, **kwargs):
        out = fn(*args, **kwargs)
        rt.db = object()
        return out
    rt.db_call = switching_db_call
    with pytest.raises(ApiError) as ei:
        await text_tasks.start_translate_all(rt, 'dialogue')
    assert ei.value.code == 'SCOPE_CHANGED'
    assert called == [True, True]  # 启动任务和新请求都检查模型可用性


async def test_tasks_failed_retry_full_success_error_and_create_fail(svc_bundle, tmp_path):
    svc, tr, db, _ = svc_bundle
    rows = db.get_dialogues_filtered('all', '', '')[:2]
    jobs = FakeJobs()
    rt = _make_runtime(db, svc, tmp_path, jobs=jobs)

    # 1. 全部成功清空暂存
    db.add_failed_batch('dialogue', rows, '失败1')
    tr.translate_batch = lambda items, **kw: ({i: f'修-{it["id"]}' for i, it in enumerate(items)}, [], {}, {})
    await text_tasks.start_failed_retry(rt, 'dialogue', chunk_size=5)
    res = await jobs.created[-1][3](jobs.created[-1][5])
    assert res == {'retried': 2, 'failed': 0}
    assert db.list_failed_batches('dialogue') == []

    # 2. 单批普通异常保留暂存条目
    rows2 = db.get_dialogues_filtered('all', '', '')[2:4]
    db.add_failed_batch('dialogue', rows2, '失败2')
    tr.translate_batch = lambda items, **kw: (_ for _ in ()).throw(RuntimeError('retry fail'))
    await text_tasks.start_failed_retry(rt, 'dialogue', chunk_size=5)
    res2 = await jobs.created[-1][3](jobs.created[-1][5])
    assert res2 == {'retried': 2, 'failed': 2}
    assert len(db.list_failed_batches('dialogue')) == 1

    # 3. jobs.create 失败时关闭 frozen_svc
    closed = []
    frozen_tr = AITranslator(TranslationConfig(
        api_base='http://127.0.0.1:9/v1', api_key='offline-test-key', max_context=4096, max_tokens=512))
    rt.build_frozen_translator = lambda: (frozen_tr, frozen_tr.config)
    rt.jobs = FakeJobs(fail_create=RuntimeError('cannot enqueue'))
    orig_close = TranslationService.close
    TranslationService.close = lambda self: (closed.append(True), orig_close(self))[1]
    try:
        with pytest.raises(RuntimeError, match='cannot enqueue'):
            await text_tasks.start_failed_retry(rt, 'dialogue', chunk_size=5)
    finally:
        TranslationService.close = orig_close
    assert closed == [True]


async def test_service_run_sub_batches_budget_exhaust_and_legacy_single(svc_bundle):
    svc, tr, db, _ = svc_bundle
    rows = db.get_dialogues_filtered('all', '', '')[:3]

    # _run_sub_batches 在 check_budget=True 且 budget<=0 时应暂存未执行子批
    saved = await svc._run_sub_batches(
        [rows[:1], rows[1:2]], 'dialogue',
        stash_on_failure=True, opts=TranslateOptions(),
        split_depth=1, attempt_budget=[0], tracker=BatchRuntimeTracker(),
        check_budget=True, exhaust_reason='token limit',
    )
    assert saved == {}
    failed = db.list_failed_batches('dialogue')
    assert len(failed) == 2

    # translate_single 对旧版无 name_templates 的数据库直接调用 update_ui_text / update_dialogue
    class LegacyDb:
        def __init__(self, inner):
            self._inner = inner

        def __getattr__(self, name):
            if name == 'name_templates':
                raise AttributeError(name)
            return getattr(self._inner, name)

    orig_db = svc.db
    svc.db = LegacyDb(db)
    try:
        ui = db.get_ui_texts_filtered('all', '')[0]
        tr.translate_ui = lambda text, **kw: ('旧版保存', [])
        assert await svc.translate_single(ui['id'], 'ui', ui['original_text']) is True
        assert db.get_ui_text(ui['id'])['translated_text'] == '旧版保存'

        dlg = rows[2]
        tr.translate_text = lambda **kw: ('旧版对话', [])
        assert await svc.translate_single(dlg['id'], 'dialogue', dlg['original_text'], character='a') is True
        assert db.get_dialogue(dlg['id'])['translated_text'] == '旧版对话'
    finally:
        svc.db = orig_db
