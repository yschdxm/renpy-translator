"""审查测试矩阵（覆盖修改方案 1–8 项核心验收标准）。"""
import asyncio
import hashlib
import json
import threading
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from config_manager import (
    CONFIG_VERSION, ConfigManager, ModelConfig, check_model_config_ready,
    validate_model_capacity,
)
from database import ProjectDatabase
from llm_client import (
    ContextLengthError, FatalAPIError, LLMClient, OutputTruncatedError,
    RequestCancelledError, StreamInterruptedError,
)
from server.api import review as review_api
from server.api import translate_options as topts_api
from server.appdb import AppDatabase
from server.errors import ApiError
from server.jobs.activity import JobActivityState, sanitize_preview_text
from token_budget import (
    BatchRuntimeTracker, SingleItemOverflowError, dedup_identical_candidates,
    plan_dynamic_batch,
)
from translate_options import parse_options
from translator import AITranslator, TranslationConfig


# =============================================================================
# 1. 翻译页选项：context_lines 独立字段、无隐藏 8 条上限、跨文件隔离、旧项目迁移
# =============================================================================

def test_1_project_context_lines_api_and_boundaries(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'proj.db'))
    try:
        # 构造同文件同场景 15 句 + 另一文件 2 句
        rows = [
            dict(file_path='ch1.rpy', label='scene_a', line_number=i,
                 original_text=f'Line {i}', translated_text=f'句{i}', is_translated=True)
            for i in range(1, 16)
        ] + [
            dict(file_path='ch2.rpy', label='scene_a', line_number=1,
                 original_text='Other file line', translated_text='别的文件', is_translated=True),
        ]
        db.insert_dialogues(rows)

        class _State:
            def __init__(self, d):
                self.db = d

            async def db_call(self, fn, *a, **kw):
                return fn(*a, **kw)

        st = _State(db)
        # 默认 preset=deep, context_lines=3
        snap = asyncio.run(topts_api.get_translate_options(st))
        assert snap['preset'] == 'deep'
        assert snap['context_lines'] == 3

        # 仅改 context_lines=12 保留当前预设（不触发自定义）
        snap = asyncio.run(topts_api.update_translate_options(
            topts_api.OptionsIn(expected_revision=snap['revision'], context_lines=12), st))
        assert snap['preset'] == 'deep'
        assert snap['context_lines'] == 12

        # 切换预设为 light，保留 context_lines=12
        snap = asyncio.run(topts_api.update_translate_options(
            topts_api.OptionsIn(expected_revision=snap['revision'], preset='light'), st))
        assert snap['preset'] == 'light'
        assert snap['flags']['context'] is False
        assert snap['context_lines'] == 12

        # 允许显式设置为 0，保留预设
        snap = asyncio.run(topts_api.update_translate_options(
            topts_api.OptionsIn(expected_revision=snap['revision'], context_lines=0), st))
        assert snap['preset'] == 'light'
        assert snap['context_lines'] == 0

        # 同文件同场景可取 12 条（突破旧 8 条隐藏上限），且不会混入 ch2.rpy
        before, after = db.get_dialogue_context(15, 'dialogue', count=12)
        assert len(before) == 12
        assert all('Other file' not in r['original_text'] for r in before)
        assert before[-1]['original_text'] == 'Line 14'
        assert after == []

        # count=0 返回空
        assert db.get_dialogue_context(15, 'dialogue', count=0) == ([], [])

        # UI 文本按同文件隔离，不混入其他文件
        db.insert_ui_texts([
            dict(file_path='screens.rpy', line_number=1, original_text='Play'),
            dict(file_path='screens.rpy', line_number=2, original_text='Load'),
            dict(file_path='other.rpy', line_number=1, original_text='Unrelated'),
        ])
        ui_before, _ = db.get_dialogue_context(2, 'ui', count=5)
        assert [r['original_text'] for r in ui_before] == ['Play']
    finally:
        db.close()


def test_1_legacy_project_context_lines_migration_preserves_zero(tmp_path, monkeypatch):
    monkeypatch.setenv('RT_HOME', str(tmp_path))
    from server.state import AppState
    st = AppState(tmp_path)
    try:
        st.config_manager.save_all_configs([
            ModelConfig(
                name='legacy-zero', model='m', max_context=131072, max_tokens=8192,
                context_lines=0,
            )
        ], active_name='legacy-zero')
        db = ProjectDatabase(str(tmp_path / 'p.db'))
        try:
            # 尚未迁移的旧项目（meta 中无 translate_options）
            st._migrate_project_context_lines(db, st.config_manager.get_active_config())
            opts = parse_options(db.get_meta('translate_options'))
            assert opts.context_lines == 0

            # 已存在项目值时，再次打开绝不覆盖
            db.set_meta('translate_options', json.dumps({
                'preset': 'deep', 'flags': opts.flags(), 'context_lines': 7,
            }))
            st._migrate_project_context_lines(db, st.config_manager.get_active_config())
            assert parse_options(db.get_meta('translate_options')).context_lines == 7
        finally:
            db.close()
    finally:
        st.app_db.close()


# =============================================================================
# 2. 模型配置 v2 迁移与严格容量校验
# =============================================================================

def test_2_v1_migration_once_and_valid_1000_tokens(tmp_path):
    cfg_dir = tmp_path / 'config'
    cfg_dir.mkdir()
    models_file = cfg_dir / 'models.json'
    models_file.write_text(json.dumps({
        'active': 'old',
        'models': [{
            'name': 'old',
            'api_base': 'https://api.deepseek.com',
            'api_key': 'sk-test',
            'model': 'deepseek-chat',
            'max_context': 128,
            'max_tokens': 1000,   # v1 哨兵值 -> None
            'context_lines': 0,   # 显式 0 保留给未打开项目迁移
            'batch_lines': 50,
            'unknown_future_field': 'ignored',
        }],
    }), encoding='utf-8')

    cm = ConfigManager(str(cfg_dir))
    first = cm.load_all_configs()
    assert len(first) == 1
    assert first[0].max_context == 131072
    assert first[0].max_tokens is None
    assert first[0].context_lines == 0
    assert (cfg_dir / 'models.v1.bak.json').exists()

    # 第二次加载不再乘 1024
    second = cm.load_all_configs()
    assert second[0].max_context == 131072
    assert json.loads(models_file.read_text(encoding='utf-8'))['version'] == CONFIG_VERSION

    # 缺 max_tokens 的旧配置可读取，但生成前校验返回可操作错误
    ok, err = check_model_config_ready(second[0])
    assert not ok and '最大输出长度' in err

    # 新版合法的 1000 Tokens（例如窗口 4096、输出 1000）绝不被清空
    cm.add_config(ModelConfig(
        name='small-valid', model='local', max_context=4096, max_tokens=1000))
    reloaded = cm.get_config_by_name('small-valid')
    assert reloaded.max_context == 4096
    assert reloaded.max_tokens == 1000
    assert check_model_config_ready(reloaded)[0] is True

    # 非法输入校验
    for bad_ctx, bad_out in [
        (None, 1000), (4096, None), (0, 1000), (-1, 1000),
        (4096, 0), (4096, -5), (4096, 4096), (4096, 4000),
        (200_000_000, 1000), (True, 1000), (4096, 1.5),
    ]:
        with pytest.raises(ValueError):
            validate_model_capacity(bad_ctx, bad_out)


# =============================================================================
# 3. 流式接收、单调时钟超时、心跳区分、多工具跨分片、回退非流式、主动取消
# =============================================================================

class _FakeClock:
    def __init__(self, t=0.0):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, dt: float):
        self.t += dt


def _chunk(content=None, reasoning=None, tool_calls=None, finish_reason=None, usage=None, empty_choices=False):
    if empty_choices:
        return SimpleNamespace(choices=[], usage=usage)
    delta = SimpleNamespace(
        content=content,
        reasoning_content=reasoning,
        tool_calls=tool_calls,
    )
    return SimpleNamespace(
        choices=[SimpleNamespace(delta=delta, finish_reason=finish_reason)],
        usage=usage,
    )


def test_3_streaming_long_run_over_600s_and_multi_tool_and_usage_tail():
    clock = _FakeClock(100.0)
    activities = []

    def gen_stream():
        # 模拟持续有效输出超过 600 秒（总计 1200 秒，每 200 秒来一片，远低于 900s 空闲上限）
        clock.advance(50.0)
        yield _chunk(reasoning='思考过程不应进正文')
        clock.advance(200.0)
        yield _chunk(content='正文A')
        clock.advance(200.0)
        yield _chunk(tool_calls=[
            SimpleNamespace(index=0, id='call_a', function=SimpleNamespace(name='read_', arguments='{"file":')),
            SimpleNamespace(index=1, id='call_b', function=SimpleNamespace(name='search_code', arguments='{"query":"x"}')),
        ])
        clock.advance(250.0)
        yield _chunk(tool_calls=[
            SimpleNamespace(index=0, id=None, function=SimpleNamespace(name='code', arguments='"a.rpy"}')),
        ])
        clock.advance(250.0)
        yield _chunk(content='正文B', finish_reason='tool_calls')
        clock.advance(250.0)
        # 无正文用量尾包
        yield _chunk(empty_choices=True, usage={'prompt_tokens': 500, 'completion_tokens': 120, 'prompt_cache_hit_tokens': 400})

    cfg = TranslationConfig(api_key='k', api_base='https://api.example/v1', model='m', max_context=32768, max_tokens=4096)
    llm = LLMClient(cfg, clock=clock)
    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **kw: gen_stream()
    )))

    msg = llm.chat_completion(
        [{'role': 'user', 'content': 'hi'}], return_message=True,
        on_activity=activities.append,
    )
    # 总耗时 1200s > 600s 仍正常完成；思考内容绝不污染正文
    assert msg.content == '正文A正文B'
    assert '思考过程' not in msg.content
    assert len(msg.tool_calls) == 2
    assert msg.tool_calls[0].function.name == 'read_code'
    assert json.loads(msg.tool_calls[0].function.arguments) == {'file': 'a.rpy'}
    assert msg.tool_calls[1].function.name == 'search_code'
    assert llm.last_cache_info == (400, 500)
    assert any(a['kind'] == 'thinking' for a in activities)


def test_3_heartbeat_does_not_reset_first_token_or_idle_timeout():
    clock = _FakeClock(0.0)

    def heartbeat_only_stream():
        for _ in range(5):
            clock.advance(500.0)  # 累计 2500s > 1800s，全都是空心跳
            yield _chunk()

    cfg = TranslationConfig(api_key='k', api_base='https://api.example/v1', model='m')
    llm = LLMClient(cfg, clock=clock)
    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **kw: heartbeat_only_stream()
    )))
    with pytest.raises(StreamInterruptedError) as exc_info:
        llm.chat_completion([{'role': 'user', 'content': 'hi'}])
    assert exc_info.value.phase == 'first_token'
    assert exc_info.value.server_state_unknown is True
    assert exc_info.value.partial_received is False

    # 收到首包后空闲超过 900s：标明 partial_received=True 且不盲目整批重发
    clock2 = _FakeClock(0.0)
    calls = {'n': 0}

    def idle_after_content():
        calls['n'] += 1
        clock2.advance(5.0)
        yield _chunk(content='部分')
        clock2.advance(950.0)  # > 900s 空闲超时
        yield _chunk()

    llm2 = LLMClient(cfg, clock=clock2)
    llm2.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **kw: idle_after_content()
    )))
    with pytest.raises(StreamInterruptedError) as exc2:
        llm2.chat_completion([{'role': 'user', 'content': 'hi'}])
    assert exc2.value.phase == 'idle'
    assert exc2.value.partial_received is True
    assert calls['n'] == 1  # 禁止无条件整批重发


def test_3_non_stream_fallback_and_cancel_closes_stream():
    import httpx
    import openai

    cfg = TranslationConfig(api_key='k', api_base='https://fallback.example/v1', model='no-stream-m')
    LLMClient._non_streaming_models.clear()
    LLMClient._no_stream_options.clear()
    llm = LLMClient(cfg)
    seen_streams = []

    def fake_create(**kw):
        seen_streams.append(kw.get('stream', False))
        if kw.get('stream'):
            req = httpx.Request('POST', 'https://fallback.example/v1/chat/completions')
            resp = httpx.Response(400, json={'error': {'message': 'streaming is not supported'}}, request=req)
            raise openai.BadRequestError('streaming is not supported', response=resp, body=resp.json())
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='fallback-ok', tool_calls=None), finish_reason='stop')],
            model_dump=lambda: {'choices': [{'message': {'content': 'fallback-ok'}}]},
        )

    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=fake_create)))
    assert llm.chat_completion([{'role': 'user', 'content': 'hi'}]) == 'fallback-ok'
    assert seen_streams == [True, False]
    # 第二次直接走已记录的兼容状态（不再尝试 stream=True）
    assert llm.chat_completion([{'role': 'user', 'content': 'hi2'}]) == 'fallback-ok'
    assert seen_streams == [True, False, False]

    # 取消流：主动调用 stream.close() 并抛出 RequestCancelledError
    cancel_ev = threading.Event()
    closed = {'flag': False}

    class _CancellableStream:
        def __iter__(self):
            yield _chunk(content='开始')
            cancel_ev.set()
            yield _chunk(content='迟到')

        def close(self):
            closed['flag'] = True

    llm_cancel = LLMClient(TranslationConfig(api_key='k', api_base='https://cancel.example/v1', model='m'))
    llm_cancel.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **kw: _CancellableStream()
    )))
    with pytest.raises(RequestCancelledError):
        llm_cancel.chat_completion([{'role': 'user', 'content': 'hi'}], cancel_event=cancel_ev)
    assert closed['flag'] is True


# =============================================================================
# 4. 实时活动行：并发防串流、思考/摘要/工具/脱敏、过期丢弃
# =============================================================================

def test_first_visible_chunk_does_not_wait_for_next_progress_poll():
    clock = _FakeClock(10)
    act = JobActivityState('names', clock=clock)
    act.update(dict(request_id='n', kind='waiting'))
    assert act.update(dict(request_id='n', kind='thinking', text='思考中'))
    assert act.update(dict(request_id='n', kind='content', text='安'))
    assert act.snapshot()['text'] == '安'
    act.update(dict(request_id='n', kind='done'))
    assert act.snapshot() is None


def test_last_chunk_during_throttle_is_visible_on_next_sse_poll():
    clock = _FakeClock(10.0)
    act = JobActivityState('job-1', clock=clock)
    act.update(dict(request_id='r', seq=1, kind='content', text='新'))
    before = act.version
    for i, piece in enumerate(['港口', '一'], start=2):
        clock.advance(.02)
        act.update(dict(request_id='r', seq=i, kind='content', text=piece))
        assert act.version == before
    # 不依赖下一段输出触发推送。空闲期间只更新一次。
    clock.advance(.2)
    assert act.version == before + 1
    assert act.snapshot()['text'] == '新港口一'
    clock.advance(.2)
    assert act.version == before + 1


def test_4_live_activity_isolation_sanitization_and_switching():
    clock = _FakeClock(10.0)
    act = JobActivityState('job-1', clock=clock)

    # 请求 A 启动并输出思考文本（含凭据与换行，必须被脱敏且压缩单行）
    act.update({'request_id': 'reqA', 'attempt': 1, 'seq': 1, 'kind': 'waiting'})
    assert act.snapshot()['label'] == '等待模型响应'

    clock.advance(0.2)
    act.update({'request_id': 'reqA', 'attempt': 1, 'seq': 2, 'kind': 'thinking',
                'text': '分析上下文\nBearer sk-secret1234567890123'})
    snap = act.snapshot()
    assert snap['request_id'] == 'reqA'
    assert snap['label'] == '思考'
    assert 'sk-secret' not in snap['text']
    assert '\n' not in snap['text']

    # 并发请求 B 同时发内容：固定展示 reqA，绝不交叉拼接
    clock.advance(0.2)
    act.update({'request_id': 'reqB', 'attempt': 1, 'seq': 1, 'kind': 'content', 'text': 'B的内容'})
    assert act.snapshot()['request_id'] == 'reqA'
    assert 'B的内容' not in act.snapshot()['text']

    # reqA 乱序旧 seq 被丢弃
    old_ver = act.version
    assert act.update({'request_id': 'reqA', 'attempt': 1, 'seq': 1, 'kind': 'content', 'text': '过期'}) is False
    assert act.version == old_ver

    # reqA 完成后切换到仍在运行的 reqB
    act.update({'request_id': 'reqA', 'attempt': 1, 'seq': 3, 'kind': 'done'})
    snap2 = act.snapshot()
    assert snap2['request_id'] == 'reqB'
    assert snap2['text'] == 'B的内容'

    # 工具调用仅显示操作名，不泄露参数/源码
    act.update({'request_id': 'reqB', 'attempt': 1, 'seq': 2, 'kind': 'tool', 'tool_name': 'read_code'})
    assert act.snapshot()['text'] == '查看源码'

    # clear 后彻底清空不占位
    act.clear()
    assert act.snapshot() is None
    assert sanitize_preview_text('ok sk-abcdefghijklmno\x1b[31m\nnext') == 'ok [已隐藏] next'


# =============================================================================
# 5. 共用动态分批、自适应扩缩、单条超限报错、去重与截断二分拆批
# =============================================================================

def test_5_dynamic_batching_adaptation_overflow_and_dedup():
    tracker = BatchRuntimeTracker()
    # 冷启动对话上限 32，连续稳定 2 批后缓慢放大，缺失 usage 不记作 0
    assert tracker.current_limits('m1', 'dialogue', 'default')['item_cap'] == 32
    tracker.record('m1', 'dialogue', 'default', sent_items=32, missing_items=0, src_tokens=500, usage=None)
    tracker.record('m1', 'dialogue', 'default', sent_items=32, missing_items=0, src_tokens=500,
                   usage={'prompt_tokens': 1200, 'completion_tokens': 650})
    grown = tracker.current_limits('m1', 'dialogue', 'default')['item_cap']
    assert grown > 32

    # 发生截断后立即收缩
    tracker.record('m1', 'dialogue', 'default', sent_items=30, missing_items=5, src_tokens=600,
                   usage={'prompt_tokens': 1400, 'completion_tokens': 4096}, truncated=True)
    shrunk = tracker.current_limits('m1', 'dialogue', 'default')['item_cap']
    assert shrunk < 30

    # 单条超限明确提示条目与缺口
    huge = [{'id': 99, 'original_text': 'word ' * 3000}]
    with pytest.raises(SingleItemOverflowError, match='#99'):
        plan_dynamic_batch(
            huge, window_tokens=2048, max_output_tokens=512, fixed_tokens=400,
            item_tokens_fn=lambda it: 2500, stage='dialogue', tracker=tracker,
        )

    # 精确去重：依据完全一致才合并，上下文不同保留独立请求
    cands = [
        {'id': 1, 'text': 'Hero', 'ctx': 'A'},
        {'id': 2, 'text': 'Hero', 'ctx': 'A'},
        {'id': 3, 'text': 'Hero', 'ctx': 'B'},
    ]
    reps, groups = dedup_identical_candidates(cands, lambda x: (x['text'], x['ctx']))
    assert [r['id'] for r in reps] == [1, 3]
    assert len(groups[('Hero', 'A')]) == 2


# =============================================================================
# 6. 人名审查：同不确定转人工不发第三轮、顺序归一化、实质分歧才进第三轮
# =============================================================================

def test_6_name_review_round_gating_normalization_and_optimistic_commit(tmp_path):
    from services.name_review import canonical_links, has_substantive_conflict, review, scan

    # 1) 关联数组顺序不同不视为实质分歧
    a = {'status': 'bind', 'confidence': 'low', 'name': '', 'links': [
        {'id': 1, 'source': 'Alice', 'source_n': 1, 'target': '爱丽丝', 'target_n': 1},
        {'id': 2, 'source': 'May', 'source_n': 1, 'target': '梅', 'target_n': 1},
    ]}
    b = {'status': 'bind', 'confidence': 'low', 'name': '', 'links': list(reversed(a['links']))}
    assert canonical_links(a['links']) == canonical_links(b['links'])
    assert has_substantive_conflict(a, b) is False

    # 2) 两轮均为 uncertain 不触发第三轮
    u1 = {'status': 'uncertain', 'confidence': 'low', 'name': '', 'links': []}
    u2 = {'status': 'uncertain', 'confidence': 'low', 'name': '', 'links': []}
    assert has_substantive_conflict(u1, u2) is False

    # 3) 角色归属冲突触发第三轮
    c_diff = {'status': 'bind', 'confidence': 'high', 'name': '', 'links': [
        {'id': 2, 'source': 'Alice', 'source_n': 1, 'target': '爱丽丝', 'target_n': 1},
    ]}
    assert has_substantive_conflict(a, c_diff) is True

    # 端到端回放：两轮相同 uncertain → 只调用 2 次（不触发第 3 轮）
    db = ProjectDatabase(str(tmp_path / 'nr.db'))
    try:
        db.insert_dialogues([dict(original_text='Hello ALICE', translated_text='你好艾莉丝', is_translated=True)])
        db.insert_characters([dict(display_name='Alice', cn_name='爱丽丝')])
        translator = Mock()
        translator.config = TranslationConfig(model='m', max_context=65536, max_tokens=4096)
        translator.analyze_text.return_value = json.dumps([
            {'key': 'dialogue-1', 'status': 'uncertain', 'confidence': 'low', 'links': [], 'reason': '不确定'},
        ])
        res = review(db, translator, 'smart', False, None, Mock())
        assert res['reviewed'] == 1
        assert res['manual_needed'] == 1
        assert translator.analyze_text.call_count == 2  # 初审 + 二轮精审，绝不发第三轮
        assert scan(db)[0]['status'] == 'uncertain'
    finally:
        db.close()


# =============================================================================
# 7. 内嵌审查：伪造引用、越界路径、错误行号、无关源码、源码变更均不得推翻灰区原判
# =============================================================================

def test_7_embedded_grayzone_strict_evidence_verification(tmp_path):
    from ai_screener import AIScreener
    from embedded_strings import Candidate
    from source_tree import SourceTree

    game = tmp_path / 'game'
    game.mkdir()
    rpy = game / 'ui.rpy'
    rpy.write_text(
        'screen menu():\n'
        '    text "Hero Status"\n'
        '    # unrelated comment line\n'
        '    $ internal_flag = "debug_key"\n',
        encoding='utf-8',
    )
    tree = SourceTree(str(game))
    lines = tree.lines('ui.rpy')
    ctx_hash = hashlib.sha256('\n'.join(lines[0:4]).encode()).hexdigest()

    cand = Candidate(
        file=str(rpy), rel_file='ui.rpy', line=2, col_start=9, col_end=22,
        raw='"Hero Status"', text='Hero Status', kind='screen', hint='screen', confidence='high',
    )
    cand.context_hash = ctx_hash

    screener = AIScreener(Mock(), str(game), source_tree=tree)
    try:
        # 1) 越界路径 ../outside.py:1 → 拒绝
        ok, _ = screener._verify_grayzone_evidence(
            cand, '../outside.py:1', {'ui.rpy': [(1, 4)]}, set(), prior_keep=False, new_keep=True)
        assert not ok

        # 2) 不存在的文件或越界行号 → 拒绝
        ok, _ = screener._verify_grayzone_evidence(
            cand, 'missing.rpy:1', {'ui.rpy': [(1, 4)]}, set(), prior_keep=False, new_keep=True)
        assert not ok
        ok, _ = screener._verify_grayzone_evidence(
            cand, 'ui.rpy:999', {'ui.rpy': [(1, 4)]}, set(), prior_keep=False, new_keep=True)
        assert not ok

        # 3) 引用未落在工具实读区间（伪造引用）且在候选片段外 → 拒绝
        other = game / 'far.rpy'
        other.write_text('\n' * 10 + '    text "Hero Status"\n', encoding='utf-8')
        tree2 = SourceTree(str(game))
        screener2 = AIScreener(Mock(), str(game), source_tree=tree2)
        try:
            ok, _ = screener2._verify_grayzone_evidence(
                cand, 'far.rpy:11', {}, set(), prior_keep=False, new_keep=True)
            assert not ok

            # 工具实读了 far.rpy:10-12 后，有效证据通过校验！
            ok, _ = screener2._verify_grayzone_evidence(
                cand, 'far.rpy:11', {'far.rpy': [(10, 12)]}, set(), prior_keep=False, new_keep=True)
            assert ok

            # 源码变化（context_hash 不匹配）→ 拒绝改判
            cand.context_hash = 'stale-hash'
            ok, msg = screener2._verify_grayzone_evidence(
                cand, 'far.rpy:11', {'far.rpy': [(10, 12)]}, set(), prior_keep=False, new_keep=True)
            assert not ok and '源码已变化' in msg
        finally:
            screener2.close()
    finally:
        screener.close()


# =============================================================================
# 8. 三档缓存策略、旧记录不作高置信、诊断分离 name_review vs screener 与扩展元数据
# =============================================================================

def test_8_cache_policies_and_separate_diagnostics(tmp_path):
    # 1) 诊断日志区分 name_review / screener 且保留旧日志不篡改
    app_db = AppDatabase(tmp_path / 'app.db')
    try:
        app_db.insert_api_log_entry({
            'ts': '2026-12-16 12:00:00', 'duration_ms': 420, 'ok': True,
            'attempt': 1, 'error': '', 'task_type': 'screener', 'model': 'm1',
            'usage': {'prompt_tokens': 100, 'completion_tokens': 20},
            'request': {}, 'response': {},
            'meta': {'stage': 'embedded_refine', 'batch_size': 6, 'ttfb_ms': 120, 'tool_rounds': 3},
        })
        app_db.insert_api_log_entry({
            'ts': '2026-12-16 12:00:05', 'duration_ms': 310, 'ok': True,
            'attempt': 1, 'error': '', 'task_type': 'name_review', 'model': 'm1',
            'usage': {'prompt_tokens': 80, 'completion_tokens': 15},
            'request': {}, 'response': {},
            'meta': {'stage': 'name_review_smart', 'batch_size': 32, 'ttfb_ms': 95},
        })
        nr_logs = app_db.list_api_log_entries(limit=50, task_type='name_review')
        sc_logs = app_db.list_api_log_entries(limit=50, task_type='screener')
        assert len(nr_logs) == 1 and nr_logs[0]['meta']['batch_size'] == 32
        assert len(sc_logs) == 1 and sc_logs[0]['meta']['tool_rounds'] == 3
    finally:
        app_db.close()

    # 2) 内嵌审查：粗筛缓存不能替代深度审查；变更模型后缓存失效；单条跳过缓存
    db = ProjectDatabase(str(tmp_path / 'emb.db'))
    try:
        from ai_screener import SCREENER_ALGO_VERSION, current_prompt_version
        from embedded_strings import Candidate
        rows = db.merge_embedded_candidates([
            Candidate('a.rpy', 'a.rpy', 1, 0, 5, '"Play"', 'Play', 'screen', 'screen', 'high'),
        ], True)
        row_id = rows[0]['id']
        db.update_embedded_ai(
            row_id, 1, '界面按钮', False, '', 'table', 'coarse', False,
            cache_tier='high', model_id='cfgA|deepseek|m1|default',
            prompt_version=current_prompt_version(), algo_version=SCREENER_ALGO_VERSION,
        )
        t_same = SimpleNamespace(config=TranslationConfig(
            config_name='cfgA', provider='deepseek', model='m1', thinking='default'))
        t_diff = SimpleNamespace(config=TranslationConfig(
            config_name='cfgB', provider='deepseek', model='m2', thinking='default'))

        # 同模型 smart + skip_high 可复用粗筛高置信缓存
        p1, _ = review_api.plan(db, review_api.Request(
            domain='embedded', mode='smart', scope='all', cache_policy='skip_high'), t_same)
        assert p1['cached'] == 1 and p1['count'] == 0

        # 切到 deep 模式：粗筛缓存不能替代深度精审！
        p2, _ = review_api.plan(db, review_api.Request(
            domain='embedded', mode='deep', scope='all', cache_policy='skip_high'), t_same)
        assert p2['cached'] == 0 and p2['count'] == 1

        # 换模型：缓存失效！
        p3, _ = review_api.plan(db, review_api.Request(
            domain='embedded', mode='smart', scope='all', cache_policy='skip_high'), t_diff)
        assert p3['cached'] == 0 and p3['count'] == 1

        # 单条模式永远绕过缓存
        p4, _ = review_api.plan(db, review_api.Request(
            domain='embedded', mode='one', scope='selected', keys=[str(row_id)],
            cache_policy='skip_all'), t_same)
        assert p4['cached'] == 0 and p4['count'] == 1
    finally:
        db.close()


def test_regression_streamed_tool_message_is_json_serializable_in_next_round():
    """多轮工具调用把流式返回的 assistant message 追加进 messages 后，下一轮必须可 JSON 序列化。"""
    cfg = TranslationConfig(api_key='k', api_base='https://api.example/v1', model='m',
                            max_context=32768, max_tokens=4096)
    llm = LLMClient(cfg)
    recorded_payloads = []
    round_no = {'n': 0}

    def fake_create(**kw):
        # 真实 OpenAI SDK/httpx 会对 messages 做 json.dumps
        json.dumps(kw['messages'], ensure_ascii=False)
        recorded_payloads.append(kw['messages'])
        round_no['n'] += 1
        if round_no['n'] == 1:
            return iter([
                _chunk(tool_calls=[SimpleNamespace(
                    index=0, id='tc_1',
                    function=SimpleNamespace(name='read_code', arguments='{"file":"a.rpy","start_line":1,"end_line":5}'),
                )]),
                _chunk(finish_reason='tool_calls'),
            ])
        return iter([
            _chunk(content='[{"id":0,"keep":true,"reason":"ok"}]', finish_reason='stop'),
        ])

    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=fake_create)))
    messages = [{'role': 'user', 'content': 'check'}]
    first_msg = llm.chat_completion(messages, return_message=True)
    messages.append(first_msg)
    messages.append({'role': 'tool', 'tool_call_id': 'tc_1', 'content': '1│text "Hi"'})
    second_msg = llm.chat_completion(messages, return_message=True)
    assert second_msg.content == '[{"id":0,"keep":true,"reason":"ok"}]'
    assert isinstance(recorded_payloads[1][1], dict)
    assert recorded_payloads[1][1]['tool_calls'][0]['function']['name'] == 'read_code'


def test_regression_embedded_review_job_fails_when_refine_fails(tmp_path, monkeypatch):
    """内嵌精审失败时，任务体必须抛错（任务标为 failed），不能误显示成功。"""
    from embedded_strings import Candidate
    from server.api import embedded as embedded_api

    db = ProjectDatabase(str(tmp_path / 'fail.db'))
    try:
        rows = db.merge_embedded_candidates([
            Candidate('a.rpy', 'a.rpy', 1, 0, 5, '"Play"', 'Play', 'screen', 'screen', 'high'),
        ], True)
        translator = SimpleNamespace(config=TranslationConfig(
            model='m', max_context=32768, max_tokens=4096))
        req = review_api.Request(domain='embedded', mode='deep', scope='all')
        preview, _ = review_api.plan(db, req, translator)
        req.digest = preview['digest']

        async def _run_sync(fn, *args, **kwargs):
            return fn(*args, **kwargs)

        class _FailingPipe:
            def __init__(self):
                self.translator = None

            def saved_row(self, r):
                return {**r, 'candidate': SimpleNamespace(ai_failed=False)}

            async def refine_rows(self, target_rows, **opts):
                for r in target_rows:
                    r['ai_keep'] = -1
                    r['ai_reason'] = '精审失败，保持未决: 模拟错误'
                    r['candidate'].ai_failed = True

        captured = {}

        class _Jobs:
            def create(self, kind, label, payload, body, exclusive=False):
                captured['body'] = body
                return SimpleNamespace(id='job-x')

        state = SimpleNamespace(
            db=db,
            translator=translator,
            current_project='demo',
            jobs=_Jobs(),
            run_sync=_run_sync,
        )
        monkeypatch.setattr(embedded_api, 'auto_active', lambda s, p: False)
        monkeypatch.setattr(embedded_api, '_pipeline', lambda s: _FailingPipe())

        asyncio.run(review_api.ai_review(req, state))
        job = SimpleNamespace(
            cancel_event=threading.Event(),
            check_cancelled=lambda: None,
            emit_progress=lambda *a: None,
            emit_log=lambda *a: None,
        )
        with pytest.raises(RuntimeError, match='内嵌审查失败'):
            asyncio.run(captured['body'](job))
    finally:
        db.close()
