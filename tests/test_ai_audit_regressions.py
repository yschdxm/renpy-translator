"""审计回归测试：覆盖流式异常结束、超时不重发、协程上下文隔离、补译断流保留、
阻塞空闲超时、响应头阶段取消、单并发拆批防死锁、人名审查按批落库、动态收缩、单条超限与上下文透传。
"""
import asyncio
import json
import socket
import threading
import time
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import openai
import pytest

from database import ProjectDatabase
from llm_client import (
    LLMClient, OutputTruncatedError, RequestCancelledError, RetryExhaustedError,
    StreamInterruptedError, bind_request_context, get_request_context,
    run_in_executor_with_context,
)
from logger import TranslationLogger
from token_budget import BatchRuntimeTracker, RUNTIME_TRACKER, SingleItemOverflowError
from translation_service import TranslationService
from translator import AITranslator, TranslationConfig


def _chunk(content=None, reasoning=None, tool_calls=None, finish_reason=None, usage=None):
    delta = SimpleNamespace(
        content=content,
        reasoning_content=reasoning,
        tool_calls=tool_calls,
    )
    return SimpleNamespace(
        choices=[SimpleNamespace(delta=delta, finish_reason=finish_reason)],
        usage=usage,
    )


# =============================================================================
# P1-01: 流式正文缺少正常结束标志 / 长度截断，严禁当作完整译文返回
# =============================================================================

def test_p1_01_openai_stream_eof_without_finish_reason_and_length_truncation():
    logs = []
    cfg = TranslationConfig(
        api_key='k', api_base='https://api.example/v1', model='m',
        max_context=32768, max_tokens=4096,
    )
    llm = LLMClient(cfg, api_log_callback=lambda req, resp, ttype, meta: logs.append(meta))

    # 1) 提前断流：只有部分正文、没有 finish_reason
    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **kw: iter([_chunk(content='partial')])
    )))
    with pytest.raises(StreamInterruptedError) as exc_info:
        llm.chat_completion([{'role': 'user', 'content': 'hi'}])
    assert exc_info.value.phase == 'eof'
    assert exc_info.value.partial_received is True
    assert logs[-1]['ok'] is False

    # 2) 普通文本因 max_tokens 被截断（finish_reason='length'）：必须抛 OutputTruncatedError 且日志为失败
    logs.clear()
    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **kw: iter([_chunk(content='被截断的译', finish_reason='length')])
    )))
    with pytest.raises(OutputTruncatedError):
        llm.chat_completion([{'role': 'user', 'content': 'hi'}])
    assert len(logs) == 1 and logs[0]['ok'] is False


def test_p1_01_anthropic_stream_requires_message_stop():
    from anthropic_client import AnthropicAdapter

    class _EventStream:
        def __init__(self, events):
            self._events = events

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def __iter__(self):
            return iter(self._events)

    def _make_adapter(events):
        messages_api = SimpleNamespace(stream=lambda **kw: _EventStream(events))
        fake_client = SimpleNamespace(messages=messages_api, beta=SimpleNamespace(messages=messages_api))
        return AnthropicAdapter('k', client=fake_client)

    base_events = [
        {'type': 'message_start', 'message': {'usage': {'input_tokens': 10}}},
        {'type': 'content_block_start', 'index': 0, 'content_block': {'type': 'text', 'text': ''}},
        {'type': 'content_block_delta', 'index': 0, 'delta': {'type': 'text_delta', 'text': '半截译文'}},
        {'type': 'message_delta', 'delta': {'stop_reason': 'end_turn'}, 'usage': {'output_tokens': 5}},
    ]
    # 缺少 message_stop：判定为异常断流
    adapter_eof = _make_adapter(base_events)
    with pytest.raises(StreamInterruptedError) as exc_info:
        adapter_eof.chat.completions.create(
            model='claude-sonnet-4-5', messages=[{'role': 'user', 'content': 'hi'}])
    assert exc_info.value.phase == 'eof'
    assert exc_info.value.partial_received is True

    # 完整事件流（含 message_stop）：正常返回
    adapter_ok = _make_adapter(base_events + [{'type': 'message_stop'}])
    resp = adapter_ok.chat.completions.create(
        model='claude-sonnet-4-5', messages=[{'role': 'user', 'content': 'hi'}])
    assert resp.choices[0].message.content == '半截译文'


# =============================================================================
# P1-02: 首包/读取超时绝不自动重发；连接建立超时可重试
# =============================================================================

def test_p1_02_first_token_timeout_never_retries_while_connect_timeout_retries(monkeypatch):
    monkeypatch.setattr('time.sleep', lambda _: None)
    req = httpx.Request('POST', 'https://api.example/v1/chat/completions')
    cfg = TranslationConfig(api_key='k', api_base='https://api.example/v1', model='m')

    # 1) 请求发送后读取超时（含裸 APITimeoutError 与 ReadTimeout）：只尝试 1 次
    for cause in (None, httpx.ReadTimeout('read timed out')):
        calls = {'n': 0}

        def _raise_read(**kw):
            calls['n'] += 1
            err = openai.APITimeoutError(request=req)
            if cause is not None:
                err.__cause__ = cause
            raise err

        llm = LLMClient(cfg)
        llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_raise_read)))
        with pytest.raises(StreamInterruptedError) as exc_info:
            llm.chat_completion([{'role': 'user', 'content': 'hi'}])
        assert calls['n'] == 1
        assert exc_info.value.phase == 'first_token'
        assert exc_info.value.server_state_unknown is True

    # 2) 连接建立超时（ConnectTimeout）：确认未送达，重试 MAX_RETRIES 次
    calls_conn = {'n': 0}

    def _raise_connect(**kw):
        calls_conn['n'] += 1
        err = openai.APITimeoutError(request=req)
        err.__cause__ = httpx.ConnectTimeout('connect timed out')
        raise err

    llm2 = LLMClient(cfg)
    llm2.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_raise_connect)))
    with pytest.raises(Exception, match='连接建立超时'):
        llm2.chat_completion([{'role': 'user', 'content': 'hi'}])
    assert calls_conn['n'] == LLMClient.MAX_RETRIES


# =============================================================================
# P1-03: 同事件循环双协程请求上下文完全隔离（不串流）
# =============================================================================

def test_p1_03_async_coroutines_isolate_request_context():
    async def _run():
        seen = {}
        entered_a = asyncio.Event()
        checked_b = asyncio.Event()
        loop = asyncio.get_running_loop()

        async def task_a():
            with bind_request_context(job_id='A', stage='dialogue'):
                entered_a.set()
                await checked_b.wait()
                seen['a_loop'] = get_request_context().get('job_id')
                seen['a_worker'] = await run_in_executor_with_context(
                    loop, None, lambda: get_request_context().get('job_id'))

        async def task_b():
            await entered_a.wait()
            seen['b_loop'] = get_request_context().get('job_id')
            seen['b_worker'] = await run_in_executor_with_context(
                loop, None, lambda: get_request_context().get('job_id'))
            checked_b.set()

        await asyncio.gather(task_a(), task_b())
        return seen

    seen = asyncio.run(_run())
    assert seen['a_loop'] == 'A'
    assert seen['a_worker'] == 'A'
    assert seen['b_loop'] is None
    assert seen['b_worker'] is None


# =============================================================================
# P1-04: 补译阶段断流时，第一轮已校验译文与术语全部落库，仅余项进失败表
# =============================================================================

def test_p1_04_followup_stream_interruption_preserves_first_round_validated_results(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'p104.db'))
    try:
        rows = [dict(file_path='a.rpy', line_number=i, original_text=f'Hello line {i}')
                for i in range(1, 11)]
        db.insert_dialogues(rows)
        items = db.get_untranslated_dialogues()

        cfg = TranslationConfig(
            api_key='k', api_base='https://api.example/v1', model='m',
            max_context=65536, max_tokens=4096,
        )
        translator = AITranslator(cfg)
        round_no = {'n': 0}

        def fake_call_api(**kwargs):
            round_no['n'] += 1
            if round_no['n'] == 1:
                # 第一轮返回前 8 条有效译文 + 1 个术语，漏掉后 2 条
                payload = {
                    'translations': [
                        {'id': i, 'translation': f'你好第{i}句'}
                        for i in range(1, 9)
                    ],
                    'terms': [{'en_term': 'Arcadia', 'cn_term': '阿卡迪亚'}],
                }
                tc = SimpleNamespace(
                    id='call_1', type='function',
                    function=SimpleNamespace(
                        name='submit_translations',
                        arguments=json.dumps(payload, ensure_ascii=False),
                    ),
                )
                return SimpleNamespace(role='assistant', content=None, tool_calls=[tc])
            # 第二轮补译发生流中断
            raise StreamInterruptedError('补译断流', partial_received=True, phase='stream')

        translator._call_api = fake_call_api
        svc = TranslationService(translator, db, TranslationLogger())
        try:
            with pytest.raises(StreamInterruptedError) as exc_info:
                asyncio.run(svc.translate_batch(items, 'dialogue', stash_on_failure=True))
            assert len(getattr(exc_info.value, 'saved_results', {})) == 8

            # 验证数据库：前 8 条已落库，后 2 条未译且仅后 2 条进失败批次；术语已保存
            all_d = {r['id']: r for r in db.get_all_dialogues()}
            translated_ids = [r['id'] for r in all_d.values() if r['is_translated']]
            assert len(translated_ids) == 8
            failed_batches = db.list_failed_batches('dialogue')
            assert len(failed_batches) == 1
            stashed_ids = [it['id'] for it in failed_batches[0]['items']]
            assert len(stashed_ids) == 2
            assert set(stashed_ids).isdisjoint(set(translated_ids))
            glossary = db.get_glossary()
            assert glossary.get('Arcadia') == '阿卡迪亚'
        finally:
            svc.close()
    finally:
        db.close()


# =============================================================================
# P2-01: 响应完全停止发送数据按空闲超时中断 + 等待响应头时取消及时停止
# =============================================================================

def test_p2_01_silent_stream_aborted_by_idle_timeout():
    closed = threading.Event()

    class _SilentStream:
        def __iter__(self):
            yield _chunk(content='首片输出')
            # 模拟服务器此后彻底静默，直到 close() 唤醒
            closed.wait(5.0)
            raise OSError('stream closed by idle monitor')

        def close(self):
            closed.set()

    cfg = TranslationConfig(api_key='k', api_base='https://api.example/v1', model='m')
    llm = LLMClient(cfg)
    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **kw: _SilentStream()
    )))

    t0 = time.monotonic()
    with pytest.raises(StreamInterruptedError) as exc_info:
        llm.chat_completion(
            [{'role': 'user', 'content': 'hi'}],
            first_token_timeout=2.0,
            idle_timeout=0.15,
        )
    elapsed = time.monotonic() - t0
    assert closed.is_set()
    assert exc_info.value.phase == 'idle'
    assert exc_info.value.partial_received is True
    assert elapsed < 1.5


def test_p2_01_cancel_while_waiting_for_response_headers():
    # 使用真实本地 TCP 服务接受连接但绝不返回响应头，验证底层 socket 被监控线程立即关闭
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(('127.0.0.1', 0))
    port = srv.getsockname()[1]
    srv.listen(2)
    accepted = threading.Event()
    stop_srv = threading.Event()

    def _accept_and_hang():
        srv.settimeout(3.0)
        try:
            conn, _ = srv.accept()
            accepted.set()
            try:
                conn.recv(4096)
            except OSError:
                pass
            stop_srv.wait(5.0)
            conn.close()
        except OSError:
            pass
        finally:
            srv.close()

    srv_thread = threading.Thread(target=_accept_and_hang, daemon=True)
    srv_thread.start()

    cancel_ev = threading.Event()

    def _trigger_cancel():
        accepted.wait(2.0)
        time.sleep(0.08)
        cancel_ev.set()

    threading.Thread(target=_trigger_cancel, daemon=True).start()

    cfg = TranslationConfig(
        api_key='sk-local', api_base=f'http://127.0.0.1:{port}/v1', model='m',
        max_context=32768, max_tokens=4096,
    )
    llm = LLMClient(cfg)
    t0 = time.monotonic()
    try:
        with pytest.raises(RequestCancelledError):
            llm.chat_completion(
                [{'role': 'user', 'content': 'hi'}],
                cancel_event=cancel_ev,
                first_token_timeout=30.0,
            )
        elapsed = time.monotonic() - t0
        assert elapsed < 2.0
    finally:
        stop_srv.set()
        srv_thread.join(timeout=1.0)


# =============================================================================
# P2-02: 并发数为 1 时触发递归拆批无信号量死锁
# =============================================================================

def test_p2_02_max_concurrent_1_split_batch_no_deadlock(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'p202.db'))
    try:
        db.insert_dialogues([
            dict(file_path='a.rpy', line_number=i, original_text=f'Sentence {i}')
            for i in range(1, 5)
        ])
        items = db.get_untranslated_dialogues()

        translator = Mock()
        translator.config = TranslationConfig(model='m', max_context=32768, max_tokens=4096)
        translator.MAX_RETRIES = 3
        translator.cache_hit_total = 0
        translator.cache_prompt_total = 0
        translator.cache_stats_delta.return_value = (0, 0)
        translator.last_batch_telemetry = {'usage': {'prompt_tokens': 50, 'completion_tokens': 30}}

        def _fake_translate_batch(req_items, **kw):
            if len(req_items) > 1:
                raise OutputTruncatedError('truncated', usage={'prompt_tokens': 100, 'completion_tokens': 4096})
            return ({0: f"译:{req_items[0]['original_text']}"}, [], {}, {})

        translator.translate_batch.side_effect = _fake_translate_batch
        svc = TranslationService(translator, db, TranslationLogger(), max_concurrent=1)
        try:
            res = asyncio.run(asyncio.wait_for(
                svc.translate_batch(items, 'dialogue', tracker=BatchRuntimeTracker()),
                timeout=3.0,
            ))
            assert len(res) == 4
            assert all(r['is_translated'] for r in db.get_all_dialogues())
        finally:
            svc.close()
    finally:
        db.close()


# =============================================================================
# P2-03: 人名初审中途取消时，已完成批次的结果已实时落库
# =============================================================================

def test_p2_03_name_review_persists_completed_batches_before_cancel(tmp_path, monkeypatch):
    from services import name_review
    from services.name_review import review, scan

    db = ProjectDatabase(str(tmp_path / 'p203.db'))
    try:
        # 插入 40 条需初审的对话，触发至少 2 批（冷启动上限 32）
        db.insert_dialogues([
            dict(original_text=f'Hello ALICE line {i}', translated_text=f'你好艾莉丝第{i}句', is_translated=True)
            for i in range(1, 41)
        ])
        db.insert_characters([dict(display_name='Alice', cn_name='爱丽丝')])

        monkeypatch.setattr(name_review, 'NAME_REVIEW_CONCURRENCY', 1)

        translator = Mock()
        translator.config = TranslationConfig(
            config_name='cfg-p203', provider='openai', model='m-p203',
            max_context=65536, max_tokens=4096,
        )
        translator.last_response_meta = {'usage': {'prompt_tokens': 500, 'completion_tokens': 300}, 'finish_reason': 'stop'}

        batch_calls = {'n': 0}

        def _fake_analyze(prompt, **kw):
            batch_calls['n'] += 1
            # 从 prompt 抽取本批所有 key，全部返回高置信 ordinary 以便第一批完成后立即落库
            import re
            keys = re.findall(r'"key":\s*"(dialogue-\d+)"', prompt)
            return json.dumps([
                {'key': k, 'status': 'ordinary', 'confidence': 'high', 'links': [], 'reason': '普通词'}
                for k in keys
            ], ensure_ascii=False)

        translator.analyze_text.side_effect = _fake_analyze

        class _CancelAfterFirstBatchJob:
            def check_cancelled(self):
                if batch_calls['n'] >= 1:
                    raise RequestCancelledError('中途取消')

            def emit_progress(self, *a, **kw):
                pass

        with pytest.raises(RequestCancelledError):
            review(db, translator, 'smart', False, None, _CancelAfterFirstBatchJob())

        assert batch_calls['n'] == 1
        # 第一批结果（≥ 20 条）必须已写入缓存，未因第二批前取消而丢失
        cached_ordinary = [r for r in scan(db) if r['status'] == 'ordinary' and r['confidence'] == 'high']
        assert len(cached_ordinary) >= 20
    finally:
        db.close()


# =============================================================================
# P2-04: 审查连续出现输出截断时记录运行时统计并自动收缩后续批量
# =============================================================================

def test_p2_04_review_truncation_records_runtime_and_shrinks_batches(tmp_path, monkeypatch):
    from services import name_review
    from services.name_review import review

    db = ProjectDatabase(str(tmp_path / 'p204.db'))
    try:
        db.insert_dialogues([
            dict(original_text=f'Hello ALICE item {i}', translated_text=f'你好艾莉丝条目{i}', is_translated=True)
            for i in range(1, 51)
        ])
        db.insert_characters([dict(display_name='Alice', cn_name='爱丽丝')])

        monkeypatch.setattr(name_review, 'NAME_REVIEW_CONCURRENCY', 1)
        fresh_tracker = BatchRuntimeTracker()
        monkeypatch.setattr(name_review, 'RUNTIME_TRACKER', fresh_tracker)

        translator = Mock()
        translator.config = TranslationConfig(
            config_name='cfg-shrink', provider='openai', model='m-shrink',
            max_context=65536, max_tokens=4096,
        )
        translator.last_response_meta = {'usage': {'prompt_tokens': 400, 'completion_tokens': 4096}, 'finish_reason': 'length'}

        seen_sizes = []

        def _fake_analyze(prompt, **kw):
            import re
            keys = re.findall(r'"key":\s*"(dialogue-\d+)"', prompt)
            seen_sizes.append(len(keys))
            if len(seen_sizes) == 1:
                raise OutputTruncatedError('truncated', usage={'prompt_tokens': 400, 'completion_tokens': 4096})
            translator.last_response_meta = {
                'usage': {'prompt_tokens': 200, 'completion_tokens': 150},
                'finish_reason': 'stop',
            }
            return json.dumps([
                {'key': k, 'status': 'ordinary', 'confidence': 'high', 'links': [], 'reason': 'ok'}
                for k in keys
            ], ensure_ascii=False)

        translator.analyze_text.side_effect = _fake_analyze
        review(db, translator, 'smart', False, None, Mock())

        # 第一批为冷启动 32 条并截断；拆分重试后，后续主批次必须小于 32 条（已收缩）
        assert seen_sizes[0] == 32
        assert seen_sizes[-1] < 32
        limits = fresh_tracker.current_limits(
            name_review.model_cache_id(translator), 'name_review_smart', 'default')
        assert limits['truncations'] >= 1
    finally:
        db.close()


def test_p2_04_embedded_screener_records_runtime_and_compacts_context(tmp_path, monkeypatch):
    import ai_screener
    from ai_screener import AIScreener
    from embedded_strings import Candidate

    game = tmp_path / 'game'
    game.mkdir()
    rpy = game / 's.rpy'
    rpy.write_text('\n'.join(f'    text "Button {i}"' for i in range(1, 200)), encoding='utf-8')

    fresh_tracker = BatchRuntimeTracker()
    monkeypatch.setattr(ai_screener, 'RUNTIME_TRACKER', fresh_tracker)

    translator = Mock()
    translator.config = TranslationConfig(
        config_name='cfg-emb', provider='openai', model='m-emb',
        max_context=4096, max_tokens=512,
    )
    translator.last_response_meta = {'usage': {'prompt_tokens': 300, 'completion_tokens': 100}, 'finish_reason': 'stop'}

    # 模拟多轮工具调用不断返回大块源码，验证上下文预算检查会提前压缩/收敛而不会无限膨胀
    round_calls = {'n': 0}

    def _fake_chat(messages, **kw):
        round_calls['n'] += 1
        if kw.get('tools') and round_calls['n'] <= 6:
            tc = SimpleNamespace(
                id=f'tc_{round_calls["n"]}', type='function',
                function=SimpleNamespace(
                    name='read_code',
                    arguments=json.dumps({'file': 's.rpy', 'start_line': 1, 'end_line': 120}),
                ),
            )
            return SimpleNamespace(role='assistant', content=None, tool_calls=[tc])
        return SimpleNamespace(
            role='assistant',
            content='[{"id": 0, "keep": true, "reason": "界面文本", "evidence": "s.rpy:1"}]',
            tool_calls=None,
        )

    translator.chat_completion.side_effect = _fake_chat
    screener = AIScreener(translator, str(game))
    try:
        cand = Candidate(str(rpy), 's.rpy', 1, 9, 19, '"Button 1"', 'Button 1', 'screen', 'screen', 'high')
        verdicts = screener._refine_batch([(0, cand)])
        assert verdicts[0][0] is True
        # 由于上下文窗口仅 4096，必须在达到 10 轮上限前收敛退出
        assert round_calls['n'] < screener.MAX_ROUNDS
        limits = fresh_tracker.current_limits(
            ai_screener.model_cache_id(translator), 'embedded_refine', 'default')
        assert limits['samples'] >= 1
    finally:
        screener.close()


# =============================================================================
# P2-05: 单条候选超限时显式报错，绝不回退绕过容量限制
# =============================================================================

def test_p2_05_single_item_overflow_does_not_bypass_budget(tmp_path):
    from ai_screener import AIScreener
    from embedded_strings import Candidate
    from services.name_review import _plan_name_batches

    tiny_translator = SimpleNamespace(config=TranslationConfig(
        config_name='tiny', model='m-tiny', max_context=1024, max_tokens=256,
    ))

    # 1) 人名审查单条超限直接抛出 SingleItemOverflowError
    huge_row = {
        'id': 7, 'key': 'dialogue-7', 'file': 'a.rpy',
        'original': 'word ' * 1500, 'raw': '译文 ' * 500, 'context': [],
    }
    with pytest.raises(SingleItemOverflowError, match='dialogue-7'):
        _plan_name_batches([huge_row], stage='name_review_smart', translator=tiny_translator, include_ctx=False)

    # 2) 内嵌粗筛与精审单条超限均直接抛出 SingleItemOverflowError（绝不回退到 40/6 条）
    game = tmp_path / 'game'
    game.mkdir()
    rpy = game / 'big.rpy'
    rpy.write_text('    text "huge"\n', encoding='utf-8')
    huge_cand = Candidate(
        str(rpy), 'big.rpy', 1, 9, 15, '"huge"', 'Long text ' * 1200,
        'screen', 'screen', 'high',
    )
    screener = AIScreener(tiny_translator, str(game))
    try:
        with pytest.raises(SingleItemOverflowError, match='big.rpy:1'):
            screener._coarse_screen([huge_cand], {})
        with pytest.raises(SingleItemOverflowError, match='big.rpy:1'):
            screener._plan_refine_batches([(0, huge_cand)])
    finally:
        screener.close()


# =============================================================================
# P2-06: 单条翻译与角色分析/翻译调用链透传请求上下文
# =============================================================================

def test_p2_06_single_translate_and_name_translation_propagate_request_context(tmp_path):
    from services.name_translation import NameTranslationService

    db = ProjectDatabase(str(tmp_path / 'p206.db'))
    try:
        db.insert_dialogues([dict(file_path='a.rpy', line_number=1, character='e', original_text='Good morning!')])
        db.insert_characters([dict(variable='e', display_name='Eileen')])
        d_id = db.get_all_dialogues()[0]['id']

        seen_single = {}
        translator = Mock()
        translator.config = TranslationConfig(model='m', max_context=32768, max_tokens=4096)

        def _fake_translate_text(*args, **kwargs):
            seen_single.update(get_request_context())
            return ('早安！', [])

        translator.translate_text.side_effect = _fake_translate_text

        svc = TranslationService(translator, db, TranslationLogger())
        cancel_ev = threading.Event()
        on_act = lambda ev: None

        async def _run_single():
            with bind_request_context(job_id='job-single', cancel_event=cancel_ev, on_activity=on_act):
                return await svc.translate_single(d_id, 'dialogue', 'Good morning!', 'e')

        try:
            assert asyncio.run(_run_single()) is True
            assert seen_single.get('job_id') == 'job-single'
            assert seen_single.get('cancel_event') is cancel_ev
            assert seen_single.get('on_activity') is on_act
        finally:
            svc.close()

        seen_name = {}
        seen_analyze = {}
        translator.translate_name.side_effect = lambda *a, **kw: (seen_name.update(get_request_context()) or '艾琳')
        translator.analyze_text.side_effect = lambda *a, **kw: (
            seen_analyze.update(get_request_context()) or '人名翻译：艾琳\n性格特点：开朗'
        )
        nt_svc = NameTranslationService(db, translator, svc, TranslationLogger())

        async def _run_names():
            with bind_request_context(job_id='job-name', cancel_event=cancel_ev, on_activity=on_act):
                await nt_svc.translate_name_only('Eileen', variable='e')
                await nt_svc.translate_and_analyze('Eileen', variable='e', mode='analyze')

        try:
            asyncio.run(_run_names())
            assert seen_name.get('job_id') == 'job-name'
            assert seen_name.get('cancel_event') is cancel_ev
            assert seen_analyze.get('job_id') == 'job-name'
            assert seen_analyze.get('on_activity') is on_act
        finally:
            nt_svc.close()
    finally:
        db.close()


# =============================================================================
# 第二次审计回归测试（R01 - R08）
# =============================================================================

def test_r01_server_disconnects_after_receiving_request_only_sent_once(monkeypatch):
    """R01: 真实本地 HTTP 服务完整接收请求正文后直接断开连接，客户端绝不重复发送。"""
    monkeypatch.setattr('time.sleep', lambda _: None)
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(('127.0.0.1', 0))
    port = srv.getsockname()[1]
    srv.listen(5)

    received_payloads = []
    stop_ev = threading.Event()

    def _serve():
        srv.settimeout(0.2)
        while not stop_ev.is_set():
            try:
                conn, _ = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                conn.settimeout(1.0)
                data = conn.recv(65536)
                received_payloads.append(data)
            finally:
                # 完整读到请求后直接断开，不发响应
                conn.close()
        srv.close()

    t = threading.Thread(target=_serve, daemon=True)
    t.start()
    try:
        cfg = TranslationConfig(
            api_key='sk-local', api_base=f'http://127.0.0.1:{port}/v1',
            model='m', max_context=32768, max_tokens=4096,
        )
        llm = LLMClient(cfg)
        with bind_request_context(extra={'retry_stream_disconnect': True}), pytest.raises(StreamInterruptedError):
            llm.chat_completion([{'role': 'user', 'content': 'hello'}], task_type='dialogue')
        assert len(received_payloads) == 1
        assert len(received_payloads[0]) > 0
    finally:
        stop_ev.set()
        t.join(timeout=1.0)


def test_r02_connection_reset_while_waiting_response_does_not_retry(monkeypatch):
    """R02: 首次等待响应时连接重置（OpenAI 与 Anthropic 均覆盖），绝不自动重发。"""
    import anthropic
    import httpx2

    monkeypatch.setattr('time.sleep', lambda _: None)

    # 1) OpenAI 路径：ReadError / ConnectionResetError
    req = httpx.Request('POST', 'https://api.example/v1/chat/completions')
    oa_calls = {'n': 0}

    def _oa_reset(**kw):
        oa_calls['n'] += 1
        err = openai.APIConnectionError(message='reset by peer', request=req)
        err.__cause__ = httpx.ReadError('ConnectionResetError')
        err.__cause__.__cause__ = ConnectionResetError('reset by peer')
        raise err

    llm_oa = LLMClient(TranslationConfig(api_key='k', api_base='https://api.example/v1', model='m'))
    llm_oa.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_oa_reset)))
    with pytest.raises(StreamInterruptedError):
        llm_oa.chat_completion([{'role': 'user', 'content': 'hi'}])
    assert oa_calls['n'] == 1

    # 2) Anthropic 路径：APIConnectionError(RemoteProtocolError)
    an_req = httpx2.Request('POST', 'https://api.anthropic.com/v1/messages')
    an_calls = {'n': 0}

    class _ResetStreamCM:
        def __enter__(self):
            an_calls['n'] += 1
            err = anthropic.APIConnectionError(message='reset', request=an_req)
            err.__cause__ = httpx2.ReadError('ConnectionResetError')
            raise err

        def __exit__(self, *args):
            return False

    from anthropic_client import AnthropicAdapter
    fake_api = SimpleNamespace(stream=lambda **kw: _ResetStreamCM())
    adapter = AnthropicAdapter('k', client=SimpleNamespace(
        messages=fake_api, beta=SimpleNamespace(messages=fake_api)))
    llm_an = LLMClient(TranslationConfig(
        api_key='k', provider='anthropic', api_base='https://api.anthropic.com', model='claude-sonnet-4-5'))
    llm_an.client = adapter
    with pytest.raises(StreamInterruptedError):
        llm_an.chat_completion([{'role': 'user', 'content': 'hi'}])
    assert an_calls['n'] == 1


def test_r03_followup_last_item_truncated_preserves_9_and_full_length_ok(tmp_path):
    """R03: 初审成功 9 条，补译最后 1 条发生截断 -> 保存 9 条、仅暂存 1 条、只调 2 次 API；
    同时验证全量已解析成功但 finish_reason='length' 时不丢弃有效结果。
    """
    db = ProjectDatabase(str(tmp_path / 'r03.db'))
    try:
        db.insert_dialogues([
            dict(file_path='a.rpy', line_number=i, original_text=f'Dialogue line {i}')
            for i in range(1, 11)
        ])
        items = db.get_untranslated_dialogues()

        cfg = TranslationConfig(
            api_key='k', api_base='https://api.example/v1', model='m',
            max_context=65536, max_tokens=4096,
        )
        translator = AITranslator(cfg)
        calls = {'n': 0}

        def fake_call_api(**kwargs):
            calls['n'] += 1
            if calls['n'] == 1:
                payload = {
                    'translations': [
                        {'id': i, 'translation': f'对话第{i}句'}
                        for i in range(1, 10)
                    ],
                    'terms': [{'en_term': 'Valhalla', 'cn_term': '瓦尔哈拉'}],
                }
                tc = SimpleNamespace(
                    id='call_1', type='function',
                    function=SimpleNamespace(
                        name='submit_translations',
                        arguments=json.dumps(payload, ensure_ascii=False),
                    ),
                )
                return SimpleNamespace(role='assistant', content=None, tool_calls=[tc])
            # 第 2 轮仅补译剩余 1 条时发生输出截断
            raise OutputTruncatedError('max_tokens reached', usage={'prompt_tokens': 200, 'completion_tokens': 4096})

        translator._call_api = fake_call_api
        svc = TranslationService(translator, db, TranslationLogger())
        try:
            saved = asyncio.run(svc.translate_batch(items, 'dialogue', stash_on_failure=True))
            assert len(saved) == 9
            assert calls['n'] == 2  # 绝不重新拆批重发已成功的 9 条
            translated = [r for r in db.get_all_dialogues() if r['is_translated']]
            assert len(translated) == 9
            failed_batches = db.list_failed_batches('dialogue')
            assert len(failed_batches) == 1
            assert len(failed_batches[0]['items']) == 1
            assert failed_batches[0]['items'][0]['id'] == items[9]['id']
            assert db.get_glossary().get('Valhalla') == '瓦尔哈拉'
        finally:
            svc.close()

        # 附加边界：全部解析成功但服务商返回 OutputTruncatedError(partial_message 含全部条目)
        single_item = [items[9]]
        full_tc = SimpleNamespace(
            id='call_full', type='function',
            function=SimpleNamespace(
                name='submit_translations',
                arguments=json.dumps({'translations': [{'id': 1, 'translation': '第十句译文'}]}, ensure_ascii=False),
            ),
        )
        translator._call_api = lambda **kw: (_ for _ in ()).throw(
            OutputTruncatedError(
                'length',
                partial_message=SimpleNamespace(role='assistant', content=None, tool_calls=[full_tc]),
            )
        )
        placed, _, fail_reasons, _ = translator.translate_batch(single_item, content_type='dialogue')
        assert placed == {0: '第十句译文'}
        assert fail_reasons == {}
    finally:
        db.close()


def test_r04_followup_last_item_context_overflow_preserves_9_results(tmp_path):
    """R04: 初审成功 9 条，补译最后 1 条上下文超限 -> 已验证 9 条全部保存，仅 1 条进失败批次。"""
    from llm_client import ContextLengthError

    db = ProjectDatabase(str(tmp_path / 'r04.db'))
    try:
        db.insert_dialogues([
            dict(file_path='a.rpy', line_number=i, original_text=f'Story line {i}')
            for i in range(1, 11)
        ])
        items = db.get_untranslated_dialogues()
        translator = AITranslator(TranslationConfig(
            api_key='k', api_base='https://api.example/v1', model='m',
            max_context=65536, max_tokens=4096,
        ))
        calls = {'n': 0}

        def fake_call_api(**kwargs):
            calls['n'] += 1
            if calls['n'] == 1:
                payload = {
                    'translations': [
                        {'id': i, 'translation': f'剧情第{i}句'}
                        for i in range(1, 10)
                    ],
                }
                tc = SimpleNamespace(
                    id='call_1', type='function',
                    function=SimpleNamespace(
                        name='submit_translations',
                        arguments=json.dumps(payload, ensure_ascii=False),
                    ),
                )
                return SimpleNamespace(role='assistant', content=None, tool_calls=[tc])
            raise ContextLengthError('context length exceeded', 400)

        translator._call_api = fake_call_api
        svc = TranslationService(translator, db, TranslationLogger())
        try:
            saved = asyncio.run(svc.translate_batch(items, 'dialogue', stash_on_failure=True))
            assert len(saved) == 9
            assert calls['n'] == 2
            assert len([r for r in db.get_all_dialogues() if r['is_translated']]) == 9
            failed_batches = db.list_failed_batches('dialogue')
            assert len(failed_batches) == 1
            assert len(failed_batches[0]['items']) == 1
        finally:
            svc.close()
    finally:
        db.close()


def test_r05_embedded_coarse_screen_stops_immediately_on_stream_interrupted(tmp_path):
    """R05: 内嵌粗筛收到 StreamInterruptedError 时立即停止后续补发与投票，仅发起 1 次请求。"""
    from ai_screener import AIScreener
    from embedded_strings import Candidate

    game = tmp_path / 'game'
    game.mkdir()
    rpy = game / 'ui.rpy'
    rpy.write_text('    text "Play Game"\n', encoding='utf-8')

    calls = {'n': 0}
    translator = Mock()
    translator.config = TranslationConfig(model='m', max_context=32768, max_tokens=4096)

    def _interrupt(*args, **kwargs):
        calls['n'] += 1
        raise StreamInterruptedError('服务端状态未知', partial_received=False, phase='first_token')

    translator.analyze_text.side_effect = _interrupt
    screener = AIScreener(translator, str(game))
    try:
        cand = Candidate(str(rpy), 'ui.rpy', 1, 9, 20, '"Play Game"', 'Play Game', 'screen', 'screen', 'high')
        with pytest.raises(StreamInterruptedError):
            screener._coarse_screen([cand], {})
        assert calls['n'] == 1
    finally:
        screener.close()


def test_r06_embedded_refine_stops_immediately_on_fatal_auth_or_quota_error(tmp_path):
    """R06: 内嵌精审收到鉴权/额度致命错误（401/402）时立即停止并抛出 FatalAPIError。"""
    from ai_screener import AIScreener
    from embedded_strings import Candidate
    from llm_client import FatalAPIError

    game = tmp_path / 'game'
    game.mkdir()
    rpy = game / 'ui.rpy'
    rpy.write_text('\n'.join(f'    text "Item {i}"' for i in range(1, 20)), encoding='utf-8')

    calls = {'n': 0}
    translator = Mock()
    translator.config = TranslationConfig(model='m', max_context=32768, max_tokens=4096)

    def _auth_fail(*args, **kwargs):
        calls['n'] += 1
        raise FatalAPIError(402, '账户余额不足，请及时充值')

    translator.chat_completion.side_effect = _auth_fail
    screener = AIScreener(translator, str(game))
    screener.REFINE_CONCURRENCY = 1
    try:
        cands = [
            Candidate(str(rpy), 'ui.rpy', i, 9, 18, f'"Item {i}"', f'Item {i}', 'screen', 'screen', 'high')
            for i in range(1, 15)
        ]
        for c in cands:
            c.ai_confident = False
        with pytest.raises(FatalAPIError, match='余额不足'):
            screener._refine_screen(cands, {})
        assert calls['n'] == 1  # 第一批即中止，绝不继续提交后续批次和决胜跑
    finally:
        screener.close()


def test_r07_max_tokens_clamped_to_remaining_shared_window():
    """R07: 共享窗口模型中最大输出长度接近上下文窗口时，实际发送的 max_tokens 按剩余窗口动态收敛。"""
    from token_budget import estimate_messages_tokens

    cfg = TranslationConfig(
        api_key='k', api_base='https://api.openai.com/v1', model='gpt-4o-mini',
        max_context=8192, max_tokens=7900,
    )
    llm = LLMClient(cfg)
    captured = {}

    def _capture_create(**kw):
        captured.update(kw)
        return iter([_chunk(content='ok', finish_reason='stop')])

    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_capture_create)))

    messages = [
        {'role': 'system', 'content': '你是专业游戏本地化翻译。' * 120},
        {'role': 'user', 'content': '\n'.join(f'{i}. Hello world sentence number {i}.' for i in range(1, 6))},
    ]
    actual_input = estimate_messages_tokens(messages)
    assert actual_input + 7900 > 8192  # 未收敛前会超窗口

    assert llm.chat_completion(messages) == 'ok'
    sent_max = captured['max_tokens']
    assert sent_max < 7900
    assert actual_input + sent_max <= 8192


def test_r08_multi_round_tool_calls_recompute_max_tokens_each_round():
    """R08: 多轮工具调用不断累积消息历史时，每轮都按当前完整消息重新收敛 max_tokens。"""
    from token_budget import estimate_messages_tokens

    cfg = TranslationConfig(
        api_key='k', api_base='https://api.openai.com/v1', model='gpt-4o-mini',
        max_context=8192, max_tokens=7000,
    )
    llm = LLMClient(cfg)
    tools = [{
        'type': 'function',
        'function': {
            'name': 'read_code',
            'description': '读取源码',
            'parameters': {'type': 'object', 'properties': {'file': {'type': 'string'}}},
        },
    }]
    sent_max_tokens = []
    sent_inputs = []

    def _fake_create(**kw):
        sent_max_tokens.append(kw['max_tokens'])
        sent_inputs.append(estimate_messages_tokens(kw['messages'], tools=kw.get('tools')))
        if len(sent_max_tokens) < 3:
            return iter([
                _chunk(tool_calls=[SimpleNamespace(
                    index=0, id=f'tc_{len(sent_max_tokens)}',
                    function=SimpleNamespace(name='read_code', arguments='{"file":"a.rpy"}'),
                )]),
                _chunk(finish_reason='tool_calls'),
            ])
        return iter([_chunk(content='[{"id":0,"keep":true}]', finish_reason='stop')])

    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_fake_create)))

    messages = [{'role': 'user', 'content': '请审查以下候选'}]
    for r in range(3):
        msg = llm.chat_completion(messages, tools=tools, tool_choice='auto', return_message=True)
        if msg.tool_calls:
            messages.append(msg)
            messages.append({
                'role': 'tool', 'tool_call_id': msg.tool_calls[0].id,
                'content': f'第 {r + 1} 轮源码片段：' + ('text "Status Menu Window"\n' * 180),
            })

    assert len(sent_max_tokens) == 3
    # 随着消息历史增长，每轮 max_tokens 严格递减，且每轮 input + max_tokens 绝不超过 8192
    assert sent_max_tokens[0] > sent_max_tokens[1] > sent_max_tokens[2] > 0
    for inp, out_cap in zip(sent_inputs, sent_max_tokens):
        assert inp + out_cap <= 8192


# =============================================================================
# 第三次审计回归测试（R09 - R14）
# =============================================================================

def _start_http200_sse_drop_server():
    """启动本地 HTTP 服务：完整读取请求后返回 HTTP 200 SSE 响应头，随后在首个分片前直接断连。"""
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(('127.0.0.1', 0))
    port = srv.getsockname()[1]
    srv.listen(5)
    hits = {'n': 0}
    stop_ev = threading.Event()

    def _serve():
        srv.settimeout(0.2)
        while not stop_ev.is_set():
            try:
                conn, _ = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                conn.settimeout(1.0)
                conn.recv(65536)
                hits['n'] += 1
                conn.sendall(
                    b'HTTP/1.1 200 OK\r\n'
                    b'Content-Type: text/event-stream\r\n'
                    b'Transfer-Encoding: chunked\r\n'
                    b'\r\n'
                )
                # 留出短暂窗口让客户端读取完 HTTP 200 响应头并进入流消费循环，再在首个分片前断连
                stop_ev.wait(0.05)
            finally:
                # 尚未发送任何分片和终止块即直接断开连接（触发 RemoteProtocolError）
                conn.close()
        srv.close()

    t = threading.Thread(target=_serve, daemon=True)
    t.start()
    return port, hits, stop_ev, t


def test_r09_http200_sse_drop_before_first_chunk_raises_stream_interrupted(monkeypatch):
    """R09: 返回 HTTP 200 SSE 响应头后在首个分片前断开，OpenAI 与 Anthropic 均统一抛 StreamInterruptedError。"""
    monkeypatch.setattr('time.sleep', lambda _: None)
    port, hits, stop_ev, t = _start_http200_sse_drop_server()
    try:
        cfg = TranslationConfig(
            api_key='sk-local', api_base=f'http://127.0.0.1:{port}/v1',
            model='m', max_context=32768, max_tokens=4096,
        )
        llm = LLMClient(cfg)
        with pytest.raises(StreamInterruptedError) as exc_info:
            llm.chat_completion([{'role': 'user', 'content': 'hello'}])
        assert hits['n'] == 1
        assert exc_info.value.partial_received is False
        assert exc_info.value.phase == 'first_token'
        # 同一断点，批翻已进入响应流，允许重试。首个分片前断线和首包超时分别处理。
        with bind_request_context(extra={'retry_stream_disconnect': True}), pytest.raises(RetryExhaustedError):
            llm.chat_completion([{'role': 'user', 'content': 'hello'}], task_type='dialogue')
        assert hits['n'] == 1 + LLMClient.MAX_RETRIES
    finally:
        stop_ev.set()
        t.join(timeout=1.0)

    # Anthropic 流式消费在首个事件前抛协议断流异常：同样统一转为 StreamInterruptedError
    import httpx2
    from anthropic_client import AnthropicAdapter

    class _DroppingAnthropicStream:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def __iter__(self):
            raise httpx2.RemoteProtocolError('peer closed connection without sending complete message body')
            yield  # pragma: no cover

    fake_api = SimpleNamespace(stream=lambda **kw: _DroppingAnthropicStream())
    adapter = AnthropicAdapter('k', client=SimpleNamespace(
        messages=fake_api, beta=SimpleNamespace(messages=fake_api)))
    with pytest.raises(StreamInterruptedError) as exc_an:
        adapter.chat.completions.create(
            model='claude-sonnet-4-5', messages=[{'role': 'user', 'content': 'hi'}])
    assert exc_an.value.partial_received is False
    assert exc_an.value.phase == 'first_token'


def test_r10_embedded_coarse_http200_sse_drop_only_sends_once(tmp_path, monkeypatch):
    """R10: 内嵌粗筛在收到 HTTP 200 SSE 响应头后首个分片前断开，仅发送 1 次请求即中止。"""
    from ai_screener import AIScreener
    from embedded_strings import Candidate

    monkeypatch.setattr('time.sleep', lambda _: None)
    port, hits, stop_ev, t = _start_http200_sse_drop_server()
    game = tmp_path / 'game'
    game.mkdir()
    rpy = game / 'ui.rpy'
    rpy.write_text('    text "Start Game"\n', encoding='utf-8')
    try:
        translator = AITranslator(TranslationConfig(
            api_key='sk-local', api_base=f'http://127.0.0.1:{port}/v1',
            model='m', max_context=32768, max_tokens=4096,
        ))
        screener = AIScreener(translator, str(game))
        try:
            cand = Candidate(str(rpy), 'ui.rpy', 1, 9, 21, '"Start Game"', 'Start Game', 'screen', 'screen', 'high')
            with pytest.raises(StreamInterruptedError):
                screener._coarse_screen([cand], {})
            assert hits['n'] == 1
        finally:
            screener.close()
    finally:
        stop_ev.set()
        t.join(timeout=1.0)


def test_r11_cancel_during_followup_retry_preserves_9_validated_and_no_failed_stash(tmp_path):
    """R11: 第一轮验证通过 9 条，补译第 10 条期间用户取消 -> 保留 9 条译文与术语，第 10 条保持未译且不进失败批次。"""
    db = ProjectDatabase(str(tmp_path / 'r11.db'))
    try:
        db.insert_dialogues([
            dict(file_path='a.rpy', line_number=i, original_text=f'Cancel test {i}')
            for i in range(1, 11)
        ])
        items = db.get_untranslated_dialogues()
        translator = AITranslator(TranslationConfig(
            api_key='k', api_base='https://api.example/v1', model='m',
            max_context=65536, max_tokens=4096,
        ))
        calls = {'n': 0}

        def fake_call_api(**kwargs):
            calls['n'] += 1
            if calls['n'] == 1:
                payload = {
                    'translations': [
                        {'id': i, 'translation': f'取消测试第{i}句'}
                        for i in range(1, 10)
                    ],
                    'terms': [{'en_term': 'Solstice', 'cn_term': '至日'}],
                }
                tc = SimpleNamespace(
                    id='call_1', type='function',
                    function=SimpleNamespace(
                        name='submit_translations',
                        arguments=json.dumps(payload, ensure_ascii=False),
                    ),
                )
                return SimpleNamespace(role='assistant', content=None, tool_calls=[tc])
            raise RequestCancelledError('用户取消了任务')

        translator._call_api = fake_call_api
        svc = TranslationService(translator, db, TranslationLogger())
        try:
            with pytest.raises(RequestCancelledError) as exc_info:
                asyncio.run(svc.translate_batch(items, 'dialogue', stash_on_failure=True))
            assert len(getattr(exc_info.value, 'saved_results', {})) == 9
            assert calls['n'] == 2
            all_d = db.get_all_dialogues()
            assert len([r for r in all_d if r['is_translated']]) == 9
            assert all_d[9]['is_translated'] == 0
            # 主动取消的剩余项不记为模型失败
            assert db.list_failed_batches('dialogue') == []
            assert db.get_glossary().get('Solstice') == '至日'
        finally:
            svc.close()
    finally:
        db.close()


def test_r12_end_of_job_auto_retry_pauses_on_stream_interrupted_and_counts_saved(tmp_path):
    """R12: 收尾自动补译遇到 StreamInterruptedError 时停止任务并保存有效结果。"""
    from server.api import texts as texts_api

    db = ProjectDatabase(str(tmp_path / 'r12.db'))
    try:
        db.insert_dialogues([
            dict(file_path='a.rpy', line_number=i, original_text=f'Retry tail {i}')
            for i in range(1, 5)
        ])
        rows = db.get_all_dialogues()
        ids = [r['id'] for r in rows]

        call_log = []

        class _StubSvc:
            async def plan_next_batch(self, remaining, content_type, opts=None, hard_item_cap=None):
                return remaining[:2]

            async def translate_batch(self, batch, content_type, stash_on_failure=True, opts=None):
                call_log.append(([it['id'] for it in batch], stash_on_failure))
                if stash_on_failure:
                    # 主流程全部暂存到失败批次，触发收尾自动补译
                    db.add_failed_batch(
                        content_type,
                        [{'id': it['id'], 'original_text': it['original_text'], 'reason': '主流程失败'}
                         for it in batch],
                        'main failed',
                    )
                    return {}
                # 收尾自动重试第 1 批：保存其中第 1 条后发生流中断
                first = batch[0]
                db.update_dialogue(first['id'], '收尾已保存')
                exc = StreamInterruptedError('收尾断流', partial_received=True, phase='stream')
                exc.saved_results = {first['id']: '收尾已保存'}
                raise exc

            def close(self):
                pass

        captured = {}

        class _Jobs:
            def create(self, kind, label, payload, body, exclusive=False):
                captured['body'] = body
                return SimpleNamespace(id='job-r12')

        async def _db_call(fn, *a, **kw):
            return fn(*a, **kw)

        stub_svc = _StubSvc()
        state = SimpleNamespace(
            db=db,
            translator=SimpleNamespace(config=TranslationConfig(model='m', max_context=32768, max_tokens=4096)),
            translation_service=stub_svc,
            logger=TranslationLogger(),
            jobs=_Jobs(),
            db_call=_db_call,
            make_translation_service=lambda *a, **kw: stub_svc,
            config_manager=SimpleNamespace(get_active_config=lambda: SimpleNamespace(
                name='c', model='m', max_context=32768, max_tokens=4096, provider='openai', api_base='https://api.openai.com/v1',
            )),
            current_project='demo',
        )

        body = texts_api._make_translate_job(state, 'dialogue', rows)
        logs = []
        job = SimpleNamespace(
            cancel_event=threading.Event(),
            check_cancelled=lambda: None,
            emit_progress=lambda *a: None,
            emit_log=logs.append,
        )
        with pytest.raises(RuntimeError, match='收尾重试请求中断.*翻译任务已停止.*剩余条目已保留'):
            asyncio.run(body(job))

        # 主流程 2 批 + 收尾重试只执行 1 批即中断（绝不执行第 2 批收尾重试）
        retry_calls = [c for c in call_log if c[1] is False]
        assert len(retry_calls) == 1
        # 第 1 条已保存且已从失败暂存中移除，剩余 3 条仍保留在失败暂存中
        assert db.get_dialogue(ids[0])['translated_text'] == '收尾已保存'
        left_ids = [it['id'] for rec in db.list_failed_batches('dialogue') for it in rec['items']]
        assert set(left_ids) == set(ids[1:])
    finally:
        db.close()


def test_r13_manual_failed_retry_pauses_on_stream_interrupted_and_keeps_remaining(tmp_path):
    """R13: 手动失败条目重试遇到 StreamInterruptedError -> 保留已保存项、停止后续批次、未完成项全部保留在暂存中。"""
    from server.api import texts as texts_api

    db = ProjectDatabase(str(tmp_path / 'r13.db'))
    try:
        db.insert_dialogues([
            dict(file_path='a.rpy', line_number=i, original_text=f'Manual retry {i}')
            for i in range(1, 5)
        ])
        rows = db.get_all_dialogues()
        ids = [r['id'] for r in rows]
        db.add_failed_batch(
            'dialogue',
            [{'id': r['id'], 'original_text': r['original_text'], 'reason': 'fail'} for r in rows],
            '4 failed',
        )

        retry_batches_called = []

        class _StubSvc:
            async def plan_next_batch(self, remaining, content_type, opts=None, hard_item_cap=None):
                return remaining[:2]

            async def translate_batch(self, batch, content_type, stash_on_failure=False, opts=None):
                retry_batches_called.append([it['id'] for it in batch])
                first = batch[0]
                db.update_dialogue(first['id'], '手动重试已保存')
                exc = StreamInterruptedError('手动重试断流', partial_received=True, phase='stream')
                exc.saved_results = {first['id']: '手动重试已保存'}
                raise exc

            def close(self):
                pass

        captured = {}

        class _Jobs:
            def create(self, kind, label, payload, body, exclusive=False):
                captured['body'] = body
                return SimpleNamespace(id='job-r13')

        async def _db_call(fn, *a, **kw):
            return fn(*a, **kw)

        stub_svc = _StubSvc()
        state = SimpleNamespace(
            db=db,
            translator=SimpleNamespace(config=TranslationConfig(model='m', max_context=32768, max_tokens=4096)),
            translation_service=stub_svc,
            logger=TranslationLogger(),
            jobs=_Jobs(),
            db_call=_db_call,
            make_translation_service=lambda *a, **kw: stub_svc,
            config_manager=SimpleNamespace(get_active_config=lambda: SimpleNamespace(
                name='c', model='m', max_context=32768, max_tokens=4096, provider='openai', api_base='https://api.openai.com/v1',
            )),
            current_project='demo',
        )

        asyncio.run(texts_api.retry_failed_items('dialogue', texts_api.RetryFailedIn(chunk_size=2), state))
        job = SimpleNamespace(
            cancel_event=threading.Event(),
            check_cancelled=lambda: None,
            emit_progress=lambda *a: None,
            emit_log=lambda *a: None,
        )
        with pytest.raises(RuntimeError, match='重试请求中断'):
            asyncio.run(captured['body'](job))

        # 只发了第 1 批，绝不继续发送第 2 批
        assert len(retry_batches_called) == 1
        assert db.get_dialogue(ids[0])['translated_text'] == '手动重试已保存'
        # 第 1 条已移除；第 1 批剩余 1 条 + 未执行的第 2 批 2 条全部保留在暂存中
        left_ids = [it['id'] for rec in db.list_failed_batches('dialogue') for it in rec['items']]
        assert set(left_ids) == set(ids[1:])
    finally:
        db.close()


def test_r14_embedded_refine_respects_refine_concurrency_3(tmp_path):
    """R14: 内嵌精审 REFINE_CONCURRENCY=3 时，实际最大并发能达到 3 且不超过 3。"""
    from ai_screener import AIScreener
    from embedded_strings import Candidate

    game = tmp_path / 'game'
    game.mkdir()
    rpy = game / 'ui.rpy'
    rpy.write_text('\n'.join(f'    text "Btn {i}"' for i in range(1, 30)), encoding='utf-8')

    translator = Mock()
    translator.config = TranslationConfig(model='m', max_context=65536, max_tokens=4096)
    screener = AIScreener(translator, str(game))
    assert screener.REFINE_CONCURRENCY == 3

    lock = threading.Lock()
    state = {'active': 0, 'peak': 0}
    reached_three = threading.Event()

    def _slow_refine_batch(batch, progress=None, anchored=None):
        with lock:
            state['active'] += 1
            if state['active'] > state['peak']:
                state['peak'] = state['active']
            if state['active'] >= 3:
                reached_three.set()
        reached_three.wait(timeout=1.5)
        time.sleep(0.05)
        with lock:
            state['active'] -= 1
        return {idx: (True, 'ok', 'ui.rpy:1', 'table') for idx, _ in batch}

    screener._refine_batch = _slow_refine_batch
    try:
        # 18 条候选 -> 至少 3 批 × 双跑 = 6 个任务，足以拉满 3 并发
        cands = [
            Candidate(str(rpy), 'ui.rpy', i, 9, 16, f'"Btn {i}"', f'Btn {i}', 'screen', 'screen', 'high')
            for i in range(1, 19)
        ]
        for c in cands:
            c.ai_confident = False
        screener._refine_screen(cands, {})
        assert state['peak'] == 3
    finally:
        screener.close()


# =============================================================================
# 第四次审计回归测试（R15 - R20）
# =============================================================================

def test_r15_split_first_subbatch_interrupted_stashes_unrun_subbatch_without_duplicates(tmp_path):
    """R15: 拆批后第一个子批次断流 -> 当前失败子批与尚未执行的第二个子批全部可从失败条目恢复且不重复暂存。"""
    db = ProjectDatabase(str(tmp_path / 'r15.db'))
    try:
        db.insert_dialogues([
            dict(file_path='a.rpy', line_number=i, original_text=f'Split line {i}')
            for i in range(1, 11)
        ])
        items = db.get_untranslated_dialogues()

        translator = Mock()
        translator.config = TranslationConfig(model='m', max_context=32768, max_tokens=4096)
        translator.MAX_RETRIES = 3
        translator.cache_hit_total = 0
        translator.cache_prompt_total = 0
        translator.cache_stats_delta.return_value = (0, 0)

        calls = []

        def _fake_translate(req_items, **kw):
            calls.append(len(req_items))
            if len(req_items) == 10:
                raise OutputTruncatedError('length', usage={'prompt_tokens': 100, 'completion_tokens': 4096})
            # 第一个子批次（5 条）发生流中断
            raise StreamInterruptedError('子批断流', partial_received=False, phase='first_token')

        translator.translate_batch.side_effect = _fake_translate
        svc = TranslationService(translator, db, TranslationLogger())
        try:
            with pytest.raises(StreamInterruptedError) as exc_info:
                asyncio.run(svc.translate_batch(
                    items, 'dialogue', stash_on_failure=True, tracker=BatchRuntimeTracker()))
            assert getattr(exc_info.value, 'saved_results', {}) == {}
            assert calls == [10, 5]  # 第二个子批绝不再发请求

            stashed_ids = [
                it['id']
                for rec in db.list_failed_batches('dialogue')
                for it in rec['items']
            ]
            assert len(stashed_ids) == 10
            assert set(stashed_ids) == {it['id'] for it in items}
        finally:
            svc.close()
    finally:
        db.close()


def test_r16_split_first_subbatch_succeeds_second_interrupted_reports_all_saved(tmp_path):
    """R16: 拆批后第一个子批（5 条）成功，第二个子批（5 条）断流 -> 异常携带累计 5 条已保存结果，失败表仅含后 5 条。"""
    db = ProjectDatabase(str(tmp_path / 'r16.db'))
    try:
        db.insert_dialogues([
            dict(file_path='a.rpy', line_number=i, original_text=f'Split ok then drop {i}')
            for i in range(1, 11)
        ])
        items = db.get_untranslated_dialogues()

        translator = Mock()
        translator.config = TranslationConfig(model='m', max_context=32768, max_tokens=4096)
        translator.MAX_RETRIES = 3
        translator.cache_hit_total = 0
        translator.cache_prompt_total = 0
        translator.cache_stats_delta.return_value = (0, 0)
        translator.last_batch_telemetry = {'usage': {'prompt_tokens': 100, 'completion_tokens': 100}}

        sub_calls = {'n': 0}

        def _fake_translate(req_items, **kw):
            if len(req_items) == 10:
                raise OutputTruncatedError('length', usage={'prompt_tokens': 100, 'completion_tokens': 4096})
            sub_calls['n'] += 1
            if sub_calls['n'] == 1:
                return ({i: f'译文{i}' for i in range(len(req_items))}, [], {}, {})
            raise StreamInterruptedError('第二子批断流', partial_received=False, phase='first_token')

        translator.translate_batch.side_effect = _fake_translate
        svc = TranslationService(translator, db, TranslationLogger())
        try:
            with pytest.raises(StreamInterruptedError) as exc_info:
                asyncio.run(svc.translate_batch(
                    items, 'dialogue', stash_on_failure=True, tracker=BatchRuntimeTracker()))
            saved_reported = getattr(exc_info.value, 'saved_results', {})
            assert len(saved_reported) == 5
            assert set(saved_reported.keys()) == {it['id'] for it in items[:5]}

            translated_ids = {r['id'] for r in db.get_all_dialogues() if r['is_translated']}
            assert translated_ids == {it['id'] for it in items[:5]}
            stashed_ids = [
                it['id']
                for rec in db.list_failed_batches('dialogue')
                for it in rec['items']
            ]
            assert len(stashed_ids) == 5
            assert set(stashed_ids) == {it['id'] for it in items[5:]}
        finally:
            svc.close()
    finally:
        db.close()


def test_r17_multilevel_recursive_split_cancel_preserves_saved_without_failed_stash(tmp_path):
    """R17: 多层递归拆批期间主动取消 -> 保留已保存译文并随取消异常汇总上报，不把未执行项记为失败。"""
    db = ProjectDatabase(str(tmp_path / 'r17.db'))
    try:
        db.insert_dialogues([
            dict(file_path='a.rpy', line_number=i, original_text=f'Deep split {i}')
            for i in range(1, 9)
        ])
        items = db.get_untranslated_dialogues()

        translator = Mock()
        translator.config = TranslationConfig(model='m', max_context=32768, max_tokens=4096)
        translator.MAX_RETRIES = 3
        translator.cache_hit_total = 0
        translator.cache_prompt_total = 0
        translator.cache_stats_delta.return_value = (0, 0)
        translator.last_batch_telemetry = {'usage': {'prompt_tokens': 80, 'completion_tokens': 60}}

        leaf_calls = {'n': 0}

        def _fake_translate(req_items, **kw):
            if len(req_items) > 2:
                raise OutputTruncatedError('length', usage={'prompt_tokens': 100, 'completion_tokens': 4096})
            leaf_calls['n'] += 1
            if leaf_calls['n'] == 1:
                # 深度 2 第一个 2 条叶子成功
                return ({0: '叶子译1', 1: '叶子译2'}, [], {}, {})
            # 深度 2 第二个 2 条叶子期间用户取消
            raise RequestCancelledError('用户取消')

        translator.translate_batch.side_effect = _fake_translate
        svc = TranslationService(translator, db, TranslationLogger())
        try:
            with pytest.raises(RequestCancelledError) as exc_info:
                asyncio.run(svc.translate_batch(
                    items, 'dialogue', stash_on_failure=True, tracker=BatchRuntimeTracker()))
            assert len(getattr(exc_info.value, 'saved_results', {})) == 2
            assert len([r for r in db.get_all_dialogues() if r['is_translated']]) == 2
            assert db.list_failed_batches('dialogue') == []
        finally:
            svc.close()
    finally:
        db.close()


def test_r18_embedded_coarse_429_respects_unified_retry_budget(tmp_path, monkeypatch):
    """R18: 内嵌粗筛持续返回 HTTP 429 -> 仅执行底层统一重试预算（3 次），绝不叠加上层补发和后续投票。"""
    from ai_screener import AIScreener
    from embedded_strings import Candidate
    from llm_client import RetryExhaustedError

    monkeypatch.setattr('time.sleep', lambda _: None)
    game = tmp_path / 'game'
    game.mkdir()
    rpy = game / 'ui.rpy'
    rpy.write_text('    text "Options"\n', encoding='utf-8')

    req = httpx.Request('POST', 'https://api.example/v1/chat/completions')
    resp_429 = httpx.Response(429, json={'error': {'message': 'rate limited'}}, request=req)
    calls = {'n': 0}

    def _always_429(**kw):
        calls['n'] += 1
        raise openai.RateLimitError('rate limited', response=resp_429, body=resp_429.json())

    translator = AITranslator(TranslationConfig(
        api_key='k', api_base='https://api.example/v1', model='m',
        max_context=32768, max_tokens=4096,
    ))
    translator._llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_always_429)))

    screener = AIScreener(translator, str(game))
    try:
        cand = Candidate(str(rpy), 'ui.rpy', 1, 9, 18, '"Options"', 'Options', 'screen', 'screen', 'high')
        with pytest.raises(RetryExhaustedError):
            screener._coarse_screen([cand], {})
        assert calls['n'] == LLMClient.MAX_RETRIES  # 精确 3 次，不再是 12 次
    finally:
        screener.close()


def test_r19_embedded_refine_503_stops_after_retry_exhausted(tmp_path, monkeypatch):
    """R19: 内嵌精审持续返回 HTTP 503 -> 底层重试耗尽后立即中止并停止提交后续批次与决胜跑。"""
    from ai_screener import AIScreener
    from embedded_strings import Candidate
    from llm_client import RetryExhaustedError

    monkeypatch.setattr('time.sleep', lambda _: None)
    game = tmp_path / 'game'
    game.mkdir()
    rpy = game / 'ui.rpy'
    rpy.write_text('\n'.join(f'    text "Menu {i}"' for i in range(1, 20)), encoding='utf-8')

    req = httpx.Request('POST', 'https://api.example/v1/chat/completions')
    resp_503 = httpx.Response(503, json={'error': {'message': 'service unavailable'}}, request=req)
    calls = {'n': 0}

    def _always_503(**kw):
        calls['n'] += 1
        raise openai.InternalServerError('unavailable', response=resp_503, body=resp_503.json())

    translator = AITranslator(TranslationConfig(
        api_key='k', api_base='https://api.example/v1', model='m',
        max_context=32768, max_tokens=4096,
    ))
    translator._llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_always_503)))

    screener = AIScreener(translator, str(game))
    screener.REFINE_CONCURRENCY = 1
    try:
        cands = [
            Candidate(str(rpy), 'ui.rpy', i, 9, 18, f'"Menu {i}"', f'Menu {i}', 'screen', 'screen', 'high')
            for i in range(1, 15)
        ]
        for c in cands:
            c.ai_confident = False
        with pytest.raises(RetryExhaustedError):
            screener._refine_screen(cands, {})
        assert calls['n'] == LLMClient.MAX_RETRIES  # 仅首批尝试 3 次即中止
    finally:
        screener.close()


def test_r20_embedded_refine_cancel_during_retry_backoff_wakes_immediately(tmp_path):
    """R20: 内嵌精审处于 Retry-After 退避等待期间触发用户取消 -> 组合取消事件快速唤醒并终止，不再干等退避时间。"""
    from ai_screener import AIScreener, ScreeningCancelled
    from embedded_strings import Candidate

    game = tmp_path / 'game'
    game.mkdir()
    rpy = game / 'ui.rpy'
    rpy.write_text('    text "Settings"\n', encoding='utf-8')

    req = httpx.Request('POST', 'https://api.example/v1/chat/completions')
    resp_429 = httpx.Response(
        429,
        headers={'Retry-After': '5'},
        json={'error': {'message': 'rate limited'}},
        request=req,
    )
    entered_first = threading.Event()
    calls = {'n': 0}

    def _rate_limited(**kw):
        calls['n'] += 1
        entered_first.set()
        raise openai.RateLimitError('rate limited', response=resp_429, body=resp_429.json())

    translator = AITranslator(TranslationConfig(
        api_key='k', api_base='https://api.example/v1', model='m',
        max_context=32768, max_tokens=4096,
    ))
    translator._llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_rate_limited)))

    cancel_ev = threading.Event()

    def _cancel_after_backoff_starts():
        entered_first.wait(2.0)
        time.sleep(0.15)  # 故意超过 50ms，精准验证 _CombinedEvent.wait 循环轮询修复
        cancel_ev.set()

    threading.Thread(target=_cancel_after_backoff_starts, daemon=True).start()

    screener = AIScreener(translator, str(game))
    screener.REFINE_CONCURRENCY = 1
    try:
        cand = Candidate(str(rpy), 'ui.rpy', 1, 9, 19, '"Settings"', 'Settings', 'screen', 'screen', 'high')
        cand.ai_confident = False
        t0 = time.monotonic()
        with bind_request_context(cancel_event=cancel_ev, job_id='job-r20'):
            with pytest.raises(ScreeningCancelled):
                screener._refine_screen([cand], {}, cancel_event=cancel_ev)
        elapsed = time.monotonic() - t0
        assert calls['n'] == 1
        assert elapsed < 1.2  # 远小于 5 秒 Retry-After，取消后迅速退出
    finally:
        screener.close()


# =============================================================================
# 第五次审计回归测试（R21 - R23）
# =============================================================================

@pytest.mark.parametrize('total', [1, 10])
def test_r21_normal_translation_429_stops_after_3_attempts_without_auto_retry(tmp_path, monkeypatch, total):
    """R21: 普通对话翻译持续返回 HTTP 429 -> 仅尝试 3 次即停止任务，绝不进入收尾自动补译。"""
    from server.api import texts as texts_api

    monkeypatch.setattr('time.sleep', lambda _: None)
    db = ProjectDatabase(str(tmp_path / 'r21.db'))
    try:
        db.insert_dialogues([
            dict(file_path='a.rpy', line_number=i, original_text=f'Hello world {i}')
            for i in range(1, total + 1)
        ])
        rows = db.get_all_dialogues()

        req = httpx.Request('POST', 'https://api.example/v1/chat/completions')
        resp_429 = httpx.Response(429, json={'error': {'message': 'rate limited'}}, request=req)
        api_calls = {'n': 0}

        def _always_429(**kw):
            api_calls['n'] += 1
            raise openai.RateLimitError('rate limited', response=resp_429, body=resp_429.json())

        translator = AITranslator(TranslationConfig(
            api_key='k', api_base='https://api.example/v1', model='m',
            max_context=32768, max_tokens=4096,
        ))
        translator._llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_always_429)))
        svc = TranslationService(translator, db, TranslationLogger())

        async def _db_call(fn, *a, **kw):
            return fn(*a, **kw)

        state = SimpleNamespace(
            db=db,
            translator=translator,
            translation_service=svc,
            logger=TranslationLogger(),
            db_call=_db_call,
            config_manager=SimpleNamespace(get_active_config=lambda: SimpleNamespace(
                name='c', model='m', max_context=32768, max_tokens=4096,
                provider='openai', api_base='https://api.example/v1',
            )),
            current_project='demo',
        )
        async def plan_three(remaining, content_type, opts=None):
            return remaining[:3]

        svc.plan_next_batch = plan_three
        body = texts_api._make_translate_job(state, 'dialogue', rows)
        job = SimpleNamespace(
            cancel_event=threading.Event(),
            check_cancelled=lambda: None,
            emit_progress=lambda *a: None,
            emit_log=lambda *a: None,
        )
        try:
            with pytest.raises(RuntimeError, match='重试预算已耗尽') as stopped:
                asyncio.run(body(job))
            assert '翻译任务已停止' in str(stopped.value)
            assert '本批未完成的条目已加入「失败条目」' in str(stopped.value)
            if total > 3:
                assert '另有 7 条尚未开始，请按原范围重新发起翻译' in str(stopped.value)
            else:
                assert '尚未开始' not in str(stopped.value)
            assert api_calls['n'] == LLMClient.MAX_RETRIES  # 精确 3 次，不再是 6 次
            batches = db.list_failed_batches('dialogue')
            assert len(batches) == 1
            assert [it['id'] for it in batches[0]['items']] == [r['id'] for r in rows[:3]]
        finally:
            svc.close()
    finally:
        db.close()


@pytest.mark.parametrize('interrupt', [False, True])
def test_r22_followup_503_retry_exhausted_preserves_validated_and_stops_later_batches(tmp_path, monkeypatch, interrupt):
    """补译遇到 503 或断流时共用三次尝试，保留首轮译文与术语。"""

    monkeypatch.setattr('time.sleep', lambda _: None)
    db = ProjectDatabase(str(tmp_path / 'r22.db'))
    try:
        db.insert_dialogues([
            dict(file_path='a.rpy', line_number=i, original_text=f'Batch line {i}')
            for i in range(1, 11)
        ])
        items = db.get_untranslated_dialogues()

        req = httpx.Request('POST', 'https://api.example/v1/chat/completions')
        resp_503 = httpx.Response(503, json={'error': {'message': 'backend down'}}, request=req)
        api_calls = {'n': 0}

        def _first_ok_then_503(**kw):
            api_calls['n'] += 1
            if api_calls['n'] == 1:
                payload = {
                    'translations': [
                        {'id': i, 'translation': f'第{i}句译文'}
                        for i in range(1, 9)
                    ],
                    'terms': [{'en_term': 'Aether', 'cn_term': '以太'}],
                }
                return iter([
                    _chunk(tool_calls=[SimpleNamespace(
                        index=0, id='call_1',
                        function=SimpleNamespace(
                            name='submit_translations',
                            arguments=json.dumps(payload, ensure_ascii=False),
                        ),
                    )]),
                    _chunk(finish_reason='tool_calls'),
                ])
            if interrupt and api_calls['n'] != 3:
                return iter([_chunk(content='partial')])
            raise openai.InternalServerError('backend down', response=resp_503, body=resp_503.json())

        translator = AITranslator(TranslationConfig(
            api_key='k', api_base='https://api.example/v1', model='m',
            max_context=65536, max_tokens=4096,
        ))
        translator._llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_first_ok_then_503)))
        svc = TranslationService(translator, db, TranslationLogger())
        try:
            with pytest.raises(RetryExhaustedError) as exc_info:
                asyncio.run(svc.translate_batch(items, 'dialogue', stash_on_failure=True))
            # 首轮 1 次 + 补译耗尽 3 次 = 4 次，绝不继续无休止重试
            assert api_calls['n'] == 1 + LLMClient.MAX_RETRIES
            assert len(getattr(exc_info.value, 'saved_results', {})) == 8
            translated_ids = {r['id'] for r in db.get_all_dialogues() if r['is_translated']}
            assert translated_ids == {it['id'] for it in items[:8]}
            stashed_ids = [
                it['id']
                for rec in db.list_failed_batches('dialogue')
                for it in rec['items']
            ]
            assert set(stashed_ids) == {it['id'] for it in items[8:]}
            assert db.get_glossary().get('Aether') == '以太'
        finally:
            svc.close()
    finally:
        db.close()


def test_r23_manual_failed_retry_stops_on_retry_exhausted_and_keeps_remaining(tmp_path):
    """R23: 手动失败条目重试期间耗尽网络重试预算 -> 保留已保存项与全部未完成失败记录并立即终止任务。"""
    from llm_client import RetryExhaustedError
    from server.api import texts as texts_api

    db = ProjectDatabase(str(tmp_path / 'r23.db'))
    try:
        db.insert_dialogues([
            dict(file_path='a.rpy', line_number=i, original_text=f'Manual 429 {i}')
            for i in range(1, 5)
        ])
        rows = db.get_all_dialogues()
        ids = [r['id'] for r in rows]
        db.add_failed_batch(
            'dialogue',
            [{'id': r['id'], 'original_text': r['original_text'], 'reason': 'fail'} for r in rows],
            '4 failed',
        )

        called_batches = []

        class _StubSvc:
            async def plan_next_batch(self, remaining, content_type, opts=None, hard_item_cap=None):
                return remaining[:2]

            async def translate_batch(self, batch, content_type, stash_on_failure=False, opts=None):
                called_batches.append([it['id'] for it in batch])
                first = batch[0]
                db.update_dialogue(first['id'], '手动重试保留')
                exc = RetryExhaustedError('API 调用失败（已重试 3 次）：请求频率超限(429)', attempts=3, reason='429')
                exc.saved_results = {first['id']: '手动重试保留'}
                raise exc

            def close(self):
                pass

        captured = {}

        class _Jobs:
            def create(self, kind, label, payload, body, exclusive=False):
                captured['body'] = body
                return SimpleNamespace(id='job-r23')

        async def _db_call(fn, *a, **kw):
            return fn(*a, **kw)

        stub_svc = _StubSvc()
        state = SimpleNamespace(
            db=db,
            translator=SimpleNamespace(config=TranslationConfig(model='m', max_context=32768, max_tokens=4096)),
            translation_service=stub_svc,
            logger=TranslationLogger(),
            jobs=_Jobs(),
            db_call=_db_call,
            make_translation_service=lambda *a, **kw: stub_svc,
            config_manager=SimpleNamespace(get_active_config=lambda: SimpleNamespace(
                name='c', model='m', max_context=32768, max_tokens=4096,
                provider='openai', api_base='https://api.openai.com/v1',
            )),
            current_project='demo',
        )

        asyncio.run(texts_api.retry_failed_items('dialogue', texts_api.RetryFailedIn(chunk_size=2), state))
        job = SimpleNamespace(
            cancel_event=threading.Event(),
            check_cancelled=lambda: None,
            emit_progress=lambda *a: None,
            emit_log=lambda *a: None,
        )
        with pytest.raises(RuntimeError, match='重试预算已耗尽.*翻译任务已停止.*剩余条目已保留'):
            asyncio.run(captured['body'](job))

        assert len(called_batches) == 1  # 第 2 批绝不再执行
        assert db.get_dialogue(ids[0])['translated_text'] == '手动重试保留'
        left_ids = [it['id'] for rec in db.list_failed_batches('dialogue') for it in rec['items']]
        assert set(left_ids) == set(ids[1:])
    finally:
        db.close()
