"""AITranslator 业务流程与异常恢复/协议解析测试。

不发起真实网络请求：通过 stub `_llm` / `_call_api` 验证真实业务状态、
提示词组装、标记纠错重译、拆批信号与异常抢救语义。
"""
import json
from types import SimpleNamespace

import pytest

from llm_client import (
    ContextLengthError, FatalAPIError, OutputTruncatedError,
    RequestCancelledError, RetryExhaustedError, StreamInterruptedError,
)
from translator import AITranslator, BatchSplitRequired, TranslationConfig


def _tool_msg(translations, terms=None):
    args = json.dumps({'translations': translations, 'terms': terms or []}, ensure_ascii=False)
    return SimpleNamespace(tool_calls=[SimpleNamespace(function=SimpleNamespace(arguments=args))])


def _make_translator(**kwargs):
    kwargs.setdefault('api_base', 'http://127.0.0.1:9/v1')
    cfg = TranslationConfig(api_key='offline-test-key', model='mock-model', **kwargs)
    return AITranslator(cfg)


def test_translator_config_callback_and_cache_delta():
    tr = _make_translator(max_context=4096)
    seen = []

    def cb(req, resp, kind):
        seen.append(kind)

    tr.api_log_callback = cb
    assert tr.api_log_callback is cb
    tr.update_config(TranslationConfig(api_key='offline-test-key', model='new-model', max_context=8192))
    assert tr.config.model == 'new-model'
    assert isinstance(tr.last_response_meta, dict)

    # 无 client 时所有业务入口都应拒绝
    empty = AITranslator(TranslationConfig(api_key=''))
    assert empty.client is None
    with pytest.raises(ValueError, match='API Key'):
        empty.translate_text('Hello')
    with pytest.raises(ValueError, match='API Key'):
        empty.translate_name('Alice')
    with pytest.raises(ValueError, match='API Key'):
        empty.translate_ui('Save')
    with pytest.raises(ValueError, match='API Key'):
        empty.translate_batch([{'original_text': 'Hi'}])
    with pytest.raises(ValueError, match='API Key'):
        empty.analyze_text('Analyze')
    assert empty.test_connection() == {'success': False, 'error': '请先配置API Key'}


def test_chat_completion_accumulates_cache_info(monkeypatch):
    tr = _make_translator()
    before = (tr.cache_hit_total, tr.cache_prompt_total)

    def fake_cc(**kwargs):
        tr._llm.last_cache_info = (120, 200)
        return 'ok'

    monkeypatch.setattr(tr._llm, 'chat_completion', fake_cc)
    assert tr.chat_completion([{'role': 'user', 'content': 'hi'}]) == 'ok'
    assert tr.cache_stats_delta(before) == (120, 200)


def test_translate_text_shortcuts_terms_and_markup_retry(monkeypatch, capsys):
    tr = _make_translator()
    assert tr.translate_text('   ') == ('', [])
    assert tr.translate_text('...?!') == ('...?!', [])

    # 正常返回含术语块（含空行和无效行）与说话人前缀
    calls = []

    def fake_api(messages, temperature, max_tokens, **kwargs):
        calls.append((messages, temperature, kwargs.get('task_type')))
        return '【Alice】你好，世界！\n\n【术语】\n\n无效行无箭头\nWorld → 世界\nEmpty → '

    monkeypatch.setattr(tr, '_call_api', fake_api)
    out, terms = tr.translate_text('Hello, World!', character='Alice', debug=True)
    assert out == '你好，世界！'
    assert terms == [{'en_term': 'World', 'cn_term': '世界'}]
    assert 'Alice' in capsys.readouterr().out

    # 标记损坏触发纠正重译，修复成功时采用修复译文
    replies = iter(['你好 name', '你好 [name]！\n【术语】\nHero → 勇者'])
    temps = []

    def fake_fix(messages, temperature, max_tokens, **kwargs):
        temps.append(temperature)
        return next(replies)

    monkeypatch.setattr(tr, '_call_api', fake_fix)
    out, terms = tr.translate_text('Hello [name]!', character='Bob')
    assert out == '你好 [name]！'
    assert terms == [{'en_term': 'Hero', 'cn_term': '勇者'}]
    assert temps[1] == 0.3

    # 纠错重译仍损坏时保留首轮译文（待导出闸门拦截）
    replies2 = iter(['损坏译文1', '损坏译文2'])
    monkeypatch.setattr(tr, '_call_api', lambda **kw: next(replies2))
    out, _ = tr.translate_text('Hello {b}[name]{/b}!')
    assert out == '损坏译文1'


def test_translate_text_name_issue_triggers_retry(monkeypatch):
    tr = _make_translator()
    replies = iter(['漏掉了占位符', '包含 @@RTN0@@ 的译文'])
    monkeypatch.setattr(tr, '_call_api', lambda **kw: next(replies))
    out, _ = tr.translate_text('Hello @@RTN0@@!')
    assert '@@RTN0@@' in out


def test_translate_name_shortcuts_and_cleaning(monkeypatch, capsys):
    tr = _make_translator()
    assert tr.translate_name('  ') == ''
    assert tr.translate_name('[player_name]') == '[player_name]'
    assert tr.translate_name('---') == '---'

    monkeypatch.setattr(tr, '_call_api', lambda **kw: '"艾莉丝"。')
    assert tr.translate_name('Alice', debug=True) == '艾莉丝'
    assert 'Alice' in capsys.readouterr().out


def test_translate_ui_shortcuts_and_markup_retry(monkeypatch):
    tr = _make_translator()
    assert tr.translate_ui('  ') == ('', [])
    assert tr.translate_ui('...') == ('...', [])

    replies = iter(['开始游戏', '{b}开始游戏{/b}'])
    temps = []

    def fake_api(messages, temperature, max_tokens, **kwargs):
        temps.append(temperature)
        return next(replies)

    monkeypatch.setattr(tr, '_call_api', fake_api)
    out, _ = tr.translate_ui('{b}Start Game{/b}')
    assert out == '{b}开始游戏{/b}'
    assert temps == [0.3, 0.3]


def test_parse_tool_response_edge_cases():
    items = [{'original_text': 'One sentence here.'}, {'original_text': 'Two sentence here.'}]
    assert AITranslator._parse_tool_response(SimpleNamespace(tool_calls=[]), items) == ({}, [], {}, {})
    bad_json = SimpleNamespace(tool_calls=[SimpleNamespace(function=SimpleNamespace(arguments='{bad'))])
    assert AITranslator._parse_tool_response(bad_json, items) == ({}, [], {}, {})
    not_list = SimpleNamespace(tool_calls=[SimpleNamespace(function=SimpleNamespace(arguments='{"translations": "x"}'))])
    assert AITranslator._parse_tool_response(not_list, items) == ({}, [], {}, {})

    msg = _tool_msg([
        'not-a-dict',
        {'id': 99, 'translation': '越界'},
        {'id': 1, 'translation': '第一句'},
        {'id': 1, 'translation': '重复忽略'},
        {'id': 2, 'translation': ''},
    ], terms=[{'en_term': 'Sword', 'cn_term': '剑'}, {'en_term': 'Missing'}])
    placed, terms, suspicious, rejected = AITranslator._parse_tool_response(msg, items)
    assert placed == {0: '第一句'}
    assert terms == [{'en_term': 'Sword', 'cn_term': '剑'}]
    assert suspicious == {}
    assert rejected == {}


def test_content_sanity_check_validation_markup_and_length():
    items = [
        {'original_text': 'Hello @@RTN0@@!'},
        {'original_text': 'Hello [player]!'},
        {'original_text': 'This is a reasonably long sentence for checking ratio.'},
        {'original_text': 'Short line text here.'},
    ]
    placed = {
        0: '你好世界',  # name_template 占位符缺失
        1: '你好',      # markup [player] 缺失
        2: '短',        # 过短
        3: '很长' * 60,  # 过长且超出 40
    }
    susp = AITranslator._content_sanity_check(items, placed)
    assert 0 in susp
    assert '标记校验' in susp[1]
    assert '悬殊' in susp[2]
    assert '悬殊' in susp[3]


def test_translate_batch_empty_ui_and_debug(monkeypatch, capsys):
    tr = _make_translator()
    assert tr.translate_batch([]) == ([], [])

    meta_box = {}
    monkeypatch.setattr(AITranslator, 'last_response_meta', property(lambda self: meta_box))

    def fake_api(**kw):
        meta_box.clear()
        meta_box.update({'usage': {'prompt_tokens': 10, 'completion_tokens': 5}, 'finish_reason': 'stop'})
        return _tool_msg([{'id': 1, 'translation': '保存'}], terms=[{'en_term': 'Save', 'cn_term': '保存'}])

    monkeypatch.setattr(tr, '_call_api', fake_api)
    merged, terms, fail_reasons, rej = tr.translate_batch(
        [{'original_text': 'Save', 'character': ''}],
        content_type='ui',
        debug=True,
    )
    assert merged == {0: '保存'}
    assert terms == [{'en_term': 'Save', 'cn_term': '保存'}]
    assert fail_reasons == {}
    assert rej == {}
    assert '成功解析 1 句' in capsys.readouterr().out


def test_translate_batch_length_finish_triggers_split(monkeypatch):
    tr = _make_translator()
    items = [{'original_text': 'First line.'}, {'original_text': 'Second line.'}]

    meta_box = {}
    monkeypatch.setattr(AITranslator, 'last_response_meta', property(lambda self: meta_box))

    def fake_api(**kw):
        meta_box.clear()
        meta_box.update({'usage': {'prompt_tokens': 10, 'completion_tokens': 20}, 'finish_reason': 'length'})
        return _tool_msg([{'id': 1, 'translation': '第一句'}])

    monkeypatch.setattr(tr, '_call_api', fake_api)
    with pytest.raises(BatchSplitRequired) as ei:
        tr.translate_batch(items)
    assert ei.value.truncated is True
    assert ei.value.salvaged == {0: '第一句'}


def test_translate_batch_attempt1_total_failure_splits(monkeypatch):
    tr = _make_translator()
    items = [{'original_text': 'First line.'}, {'original_text': 'Second line.'}]
    monkeypatch.setattr(tr, '_call_api', lambda **kw: SimpleNamespace(tool_calls=[]))
    with pytest.raises(BatchSplitRequired, match='结构无效'):
        tr.translate_batch(items)


def test_translate_batch_exceptions_salvage_and_propagate(monkeypatch):
    items = [{'original_text': 'One.', 'character': 'A'}, {'original_text': 'Two.', 'character': 'B'}]

    # 1. 首轮直接 RequestCancelledError -> 原样上抛（无 salvaged）
    tr = _make_translator()
    monkeypatch.setattr(tr, '_call_api', lambda **kw: (_ for _ in ()).throw(RequestCancelledError('stop')))
    with pytest.raises(RequestCancelledError) as ei:
        tr.translate_batch(items)
    assert not getattr(ei.value, 'salvaged', None)

    # 2. 首轮部分成功，次轮 RequestCancelledError -> 抢救已成功项
    seq = iter([_tool_msg([{'id': 1, 'translation': '【A】一。'}]), RequestCancelledError('cancel')])
    def step(**kw):
        v = next(seq)
        if isinstance(v, Exception):
            raise v
        return v
    monkeypatch.setattr(tr, '_call_api', step)
    with pytest.raises(RequestCancelledError) as ei:
        tr.translate_batch(items)
    assert ei.value.salvaged == {0: '一。'}
    assert ei.value.remaining_indices == [1]

    # 3. 首轮部分成功，次轮 StreamInterruptedError -> 抢救已成功项
    seq = iter([_tool_msg([{'id': 1, 'translation': '一。'}]), StreamInterruptedError('drop', phase='stream')])
    monkeypatch.setattr(tr, '_call_api', step)
    with pytest.raises(StreamInterruptedError) as ei:
        tr.translate_batch(items)
    assert ei.value.salvaged == {0: '一。'}
    assert ei.value.partial_received is True

    # 4. 首轮部分成功，次轮 FatalAPIError -> 附加 salvaged
    seq = iter([_tool_msg([{'id': 1, 'translation': '一。'}]), FatalAPIError(401, 'bad key')])
    monkeypatch.setattr(tr, '_call_api', step)
    with pytest.raises(FatalAPIError) as ei:
        tr.translate_batch(items)
    assert ei.value.salvaged == {0: '一。'}

    # 5. 首轮部分成功，次轮 RetryExhaustedError -> 抢救已成功项
    seq = iter([_tool_msg([{'id': 1, 'translation': '一。'}]), RetryExhaustedError('max', attempts=3)])
    monkeypatch.setattr(tr, '_call_api', step)
    with pytest.raises(RetryExhaustedError) as ei:
        tr.translate_batch(items)
    assert ei.value.salvaged == {0: '一。'}

    # 6. 首轮部分成功，次轮普通异常 -> 保留已成功项并写 fail_reasons
    seq = iter([_tool_msg([{'id': 1, 'translation': '一。'}]), RuntimeError('boom')])
    monkeypatch.setattr(tr, '_call_api', step)
    merged, _, fail_reasons, _ = tr.translate_batch(items)
    assert merged == {0: '一。'}
    assert '补译请求失败' in fail_reasons[1]

    # 7. 首轮直接普通异常 -> 上抛
    monkeypatch.setattr(tr, '_call_api', lambda **kw: (_ for _ in ()).throw(RuntimeError('boom')))
    with pytest.raises(RuntimeError, match='boom'):
        tr.translate_batch(items)


def test_translate_batch_context_length_and_output_truncated(monkeypatch):
    items = [{'original_text': 'One.'}, {'original_text': 'Two.'}]
    tr = _make_translator()

    # ContextLengthError on multi-item -> BatchSplitRequired
    monkeypatch.setattr(tr, '_call_api', lambda **kw: (_ for _ in ()).throw(ContextLengthError(400, 'too long')))
    with pytest.raises(BatchSplitRequired) as ei:
        tr.translate_batch(items)
    assert ei.value.can_split_remaining is True

    # ContextLengthError on single item -> propagates
    with pytest.raises(ContextLengthError):
        tr.translate_batch(items[:1])

    # OutputTruncatedError salvaging all items -> returns cleanly without raising
    partial_all = _tool_msg([{'id': 1, 'translation': '一。'}, {'id': 2, 'translation': '二。'}],
                            terms=[{'en_term': 'One', 'cn_term': '一'}])
    monkeypatch.setattr(tr, '_call_api', lambda **kw: (_ for _ in ()).throw(
        OutputTruncatedError('trunc', partial_message=partial_all, usage={'completion_tokens': 50})))
    merged, terms, fail_reasons, _ = tr.translate_batch(items)
    assert merged == {0: '一。', 1: '二。'}
    assert terms == [{'en_term': 'One', 'cn_term': '一'}]
    assert fail_reasons == {}

    # OutputTruncatedError salvaging partial -> BatchSplitRequired
    partial_one = _tool_msg([{'id': 1, 'translation': '一。'}])
    monkeypatch.setattr(tr, '_call_api', lambda **kw: (_ for _ in ()).throw(
        OutputTruncatedError('trunc', partial_message=partial_one, usage={'completion_tokens': 50})))
    with pytest.raises(BatchSplitRequired) as ei:
        tr.translate_batch(items)
    assert ei.value.salvaged == {0: '一。'}

    # OutputTruncatedError on single item without salvage -> raises
    monkeypatch.setattr(tr, '_call_api', lambda **kw: (_ for _ in ()).throw(
        OutputTruncatedError('trunc', partial_message=None)))
    with pytest.raises(OutputTruncatedError):
        tr.translate_batch(items[:1])


@pytest.mark.parametrize('thinking,limit', [
    ('default', 384 * 1024), ('enabled', 128), ('enabled', 10),
])
def test_connection_reasoning_budget(model_script, monkeypatch, thinking, limit):
    tr = AITranslator(TranslationConfig(
        api_key='offline-test-key', provider='deepseek', api_base='https://api.deepseek.com',
        model='deepseek-flash', max_context=1024 * 1024, max_tokens=limit, thinking=thinking,
    ))
    queue, send = model_script
    monkeypatch.setattr(tr.client.chat.completions, 'create', send)

    def reply(**kwargs):
        # 模拟思考占用 32 个输出 Token，余额不足时没有正文。
        enough = kwargs['max_tokens'] > 32
        return [
            {'choices': [{'delta': {'reasoning_content': 'thinking'}}]},
            {'choices': [{'delta': {'content': 'OK'} if enough else {},
                          'finish_reason': 'stop' if enough else 'length'}]},
        ]

    queue.append(reply)
    result = tr.test_connection()
    if limit > 32:
        assert result == {'success': True, 'model': 'deepseek-flash', 'response': 'OK'}
    else:
        assert not result['success'] and '截断' in result['error']
    send.assert_called_once()
    sent = send.call_args.kwargs
    assert sent['messages'] == [{'role': 'user', 'content': 'Reply with only OK.'}]
    assert sent['max_tokens'] == min(limit, 1024)
    assert sent.get('extra_body', {}).get('thinking') == (
        None if thinking == 'default' else {'type': thinking})
    assert tr.config.max_tokens == limit


def test_analyze_style_guide_and_test_connection(monkeypatch):
    tr = _make_translator(provider='openai')
    assert tr.analyze_text('   ') == ''
    assert tr.generate_style_guide('   ') == ''

    captured = []

    def fake_api(messages, temperature, max_tokens, **kwargs):
        captured.append((temperature, max_tokens, kwargs.get('task_type')))
        return 'ok-response'

    monkeypatch.setattr(tr, '_call_api', fake_api)
    assert tr.analyze_text('Sample prompt', max_tokens=200, temperature=0.0, task_type='screener') == 'ok-response'
    assert captured[-1] == (0.0, 200, 'screener')
    assert tr.generate_style_guide('Alice: Hello!') == 'ok-response'
    assert captured[-1][2] == 'style_guide'

    res = tr.test_connection()
    assert res == {'success': True, 'model': 'mock-model', 'response': 'ok-response'}
    assert captured[-1] == (0.0, 1024, 'test')

    # Anthropic preset uses max_tokens=1024
    anth = _make_translator(provider='anthropic', api_base='https://api.anthropic.com')
    anth_tokens = []
    monkeypatch.setattr(anth, '_call_api', lambda **kw: (anth_tokens.append(kw['max_tokens']) or 'pong'))
    assert anth.test_connection()['success'] is True
    assert anth_tokens == [1024]

    # Connection error returns structured failure
    monkeypatch.setattr(tr, '_call_api', lambda **kw: (_ for _ in ()).throw(RuntimeError('network down')))
    assert tr.test_connection() == {'success': False, 'error': 'network down'}
