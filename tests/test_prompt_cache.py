"""通过发送边界验证缓存策略，避免把 SDK 参数误发给代理或未知型号。"""
from types import SimpleNamespace

import pytest

from provider_presets import list_provider_presets
from translator import TranslationConfig
from llm_client import LLMClient, bind_request_context

PRESETS = {p['id']: p for p in list_provider_presets()}
SYSTEM = '保持人名与术语一致。' * 600


def client(provider, model=None, enabled=True):
    preset = PRESETS[provider]
    cfg = TranslationConfig(model=model or preset['models'][0]['id'],
                            provider=provider, api_base=preset['api_base'])
    cfg.explicit_cache = enabled
    cfg.cache_project = 'project-a'
    return LLMClient(cfg)


def request(system=SYSTEM, text='待翻译文本'):
    return [{'role': 'system', 'content': system}, {'role': 'user', 'content': text}]


def invoke(c, messages, *, stream=False, tools=None, handler=None):
    sent = []
    def send(**kwargs):
        sent.append(kwargs)
        if handler:
            handler(kwargs, len(sent))
        msg = SimpleNamespace(content='译文')
        return SimpleNamespace(choices=[SimpleNamespace(message=msg, finish_reason='stop')],
                               usage=None, model_dump=lambda: {})
    c.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=send)))
    assert c.chat_completion(messages, stream=stream, tools=tools, task_type='dialogue') == '译文'
    return sent


@pytest.mark.parametrize('provider', list(PRESETS))
def test_unknown_model_no_extensions_even_with_stale_switch(provider):
    p = PRESETS[provider]
    assert p['cache']['mode'] in ('automatic', 'marker', 'resource', 'routing', 'unknown')
    c = client(provider, 'unverified')
    row = invoke(c, request())[0]
    assert row['messages'] == request()
    assert not set(row).intersection({'extra_body', 'prompt_cache_key', '_cache_prefix', 'extra_headers'})


@pytest.mark.parametrize('stream', [True, False])
def test_dashscope_breakpoint_does_not_mark_user_or_change_thinking(stream):
    c = client('dashscope')
    c.config.thinking = 'disabled'
    messages = request()
    row = invoke(c, messages, stream=stream)[0]
    assert messages == request()
    assert row['messages'][0]['content'] == [
        {'type': 'text', 'text': SYSTEM, 'cache_control': {'type': 'ephemeral'}}]
    assert row['messages'][1] == messages[1]
    assert row['extra_body'] == {'enable_thinking': False}
    for mutated in (request('短'), request(''), messages[1:], []):
        assert invoke(c, mutated)[0]['messages'] == mutated
    c.config.explicit_cache = False
    assert invoke(c, messages)[0]['messages'] == messages


@pytest.mark.parametrize('base', ['https://example.org', 'https://dashscope.aliyuncs.com/compatible-mode/v1?proxy=1',
                                   'https://user@dashscope.aliyuncs.com/compatible-mode/v1'])
def test_switching_endpoint_revokes_cache(base):
    c = client('dashscope')
    c.config.api_base = base
    assert invoke(c, request())[0]['messages'] == request()


def test_anthropic_native_breakpoint():
    from anthropic_client import AnthropicAdapter
    c = client('anthropic')
    adapter = object.__new__(AnthropicAdapter)
    params = adapter._request_params(invoke(c, request())[0])
    assert params['system'][0]['cache_control'] == {'type': 'ephemeral'}
    assert params['messages'] == request()[1:]
    c.config.explicit_cache = False
    assert adapter._request_params(invoke(c, request())[0])['system'] == SYSTEM


@pytest.mark.parametrize('provider,model', [('openai','gpt-4.1'),('mistral','mistral-large-latest'),
                                             ('volcengine','doubao-seed-2.1-pro')])
def test_routing_key_scoped_to_project_language_template_tools(provider, model):
    c = client(provider, model, False)
    def key(text='Hello', **kw):
        return invoke(c, request(text=text), **kw)[0]['prompt_cache_key']
    k = key()
    assert k == key('different') and 'project' not in k and len(k) <= 64
    with bind_request_context(extra={'target_lang': 'ja'}):
        assert key() != k
    assert key(tools=[{'type':'function','function':{'name':'new'}}]) != k
    c.config.cache_project = 'other'
    assert key() != k
    c.config.provider = 'custom'
    assert 'prompt_cache_key' not in invoke(c, request())[0]


def test_dynamic_scope_stops_at_style_and_survives_retry():
    from prompts import batch_messages, build_system_prompt, build_batch_user_prompt
    import prompt_store
    style = '叙述平实，角色对话简短。' * 120
    c = client('dashscope')
    def render(terms, lines):
        sys = build_system_prompt(terms, style_guide=style)
        user = build_batch_user_prompt([{'original_text': text} for text in lines])
        return batch_messages(sys, user, 'dialogue', style)
    first = render('A → 甲', ['Hello', 'Bye'])
    retry = render('B → 乙', ['Bye'])
    x, y = (invoke(c, rows)[0]['messages'] for rows in (first, retry))
    assert x[0]['content'][0] == y[0]['content'][0]
    prefix = x[0]['content'][0]['text']
    assert prefix.index('submit_translations') < prefix.index(style)
    assert '甲' not in prefix and '乙' not in prefix
    assert x[0]['content'][1] == {'type': 'text', 'text': '\n\nA → 甲'}
    assert 'Hello' not in y[1]['content'] and 'Bye' in y[1]['content']
    assert '共 1 条' in y[1]['content']
    old = prompt_store.get_project_overrides()
    try:
        prompt_store.set_project_overrides({'dialogue.batch_user': 'custom [[items_json]]'})
        custom = render('C → 丙', ['Next'])
        assert invoke(c, custom)[0]['messages'] == custom
        assert custom[1]['content'].startswith('custom ')
        assert 'submit_translations' not in custom[0]['content']
    finally:
        prompt_store.set_project_overrides(old)


def test_gemini_creation_and_generation_do_not_repeat_system_or_tools(monkeypatch):
    import json
    import httpx
    import gemini_cache
    from translator import _submit_translations_tools
    calls = []
    def transport(req):
        calls.append(req)
        return httpx.Response(200, json={'name': f'cachedContents/c{len(calls)}'})
    real = gemini_cache.GeminiCache
    with httpx.Client(transport=httpx.MockTransport(transport)) as http:
        monkeypatch.setattr(gemini_cache, 'GeminiCache', lambda: real(client=http))
        c = client('gemini')
        c.config.api_key = 'simulated'
        assert invoke(c, request('短'))[0]['messages'] == request('短')
        for text in ['A', 'B']:
            sent = invoke(c, request(text=text), tools=_submit_translations_tools())[0]
            assert sent['messages'] == request(text=text)[1:]
            assert 'tools' not in sent and 'tool_choice' not in sent
            assert sent['extra_body']['extra_body']['google']['cached_content'] == 'cachedContents/c1'
        assert len(calls) == 1
        payload = json.loads(calls[0].content)
        assert payload['tools'][0]['functionDeclarations'] == [_submit_translations_tools()[0]['function']]
        assert payload['systemInstruction']['parts'] == [{'text': SYSTEM}]
        assert 'cachedContents/c2' in str(invoke(c, request())[0]['extra_body'])
        c.prompt_cache.close()
        assert [r.method for r in calls] == ['POST', 'POST', 'DELETE', 'DELETE']


def test_gemini_uncertain_failure_never_resends_or_logs_body(monkeypatch):
    import gemini_cache
    from llm_client import FatalAPIError, RequestCancelledError
    c = client('gemini')
    calls = []
    def create(*args, **kwargs):
        calls.append('create')
        raise gemini_cache.GeminiCacheError('synthetic-private', status_code=503)
    monkeypatch.setattr(gemini_cache.GeminiCache, 'acquire', create)
    with pytest.raises(FatalAPIError) as err:
        invoke(c, request())
    assert 'synthetic-private' not in str(err.value) and calls == ['create']
    def cancelled(*args, **kwargs):
        raise gemini_cache.GeminiCacheCancelledError('cancelled')
    monkeypatch.setattr(gemini_cache.GeminiCache, 'acquire', cancelled)
    with pytest.raises(RequestCancelledError):
        invoke(c, request())
    c.prompt_cache.close()


def test_only_explicit_parameter_rejection_may_fallback():
    import httpx
    import openai
    from llm_client import FatalAPIError
    c = client('dashscope')
    def reject(msg):
        req = httpx.Request('POST', 'https://example.invalid')
        raise openai.BadRequestError(msg, response=httpx.Response(400, request=req),
                                    body={'error': {'message': msg}})
    def once(kwargs, number):
        if number == 1:
            reject('Unsupported parameter cache_control')
    first, second = invoke(c, request(), handler=once)
    assert first['messages'][0]['content'][0]['cache_control']
    assert second['messages'] == request()
    calls = []
    def invalid(kwargs, number):
        calls.append(number)
        reject('invalid input')
    with pytest.raises(FatalAPIError):
        invoke(c, request(), handler=invalid)
    assert calls == [1]


@pytest.mark.parametrize('stream', [False, True])
def test_real_sdk_serializes_breakpoint_and_stream_usage_without_credentials(stream):
    """模拟 HTTP 边界，验证 SDK 序列化后两条业务路径的实际载荷和尾包用量。"""
    import httpx
    import json
    import openai
    from usage_accounting import normalized
    requests = []
    def model(req):
        payload = json.loads(req.content)
        requests.append(payload)
        usage = {'prompt_tokens': 1800, 'completion_tokens': 90,
                 'prompt_tokens_details': {'cached_tokens': 1250, 'cache_creation_input_tokens': 40},
                 'completion_tokens_details': {'reasoning_tokens': 15}}
        base = dict(id='fixture', model=payload['model'], created=1)
        text = {'role': 'assistant', 'content': '已完成'}
        if not payload.get('stream'):
            return httpx.Response(200, json=dict(base, object='chat.completion', usage=usage,
                choices=[dict(index=0, message=text, finish_reason='stop')]))
        base['object'] = 'chat.completion.chunk'
        chunks = [dict(base, choices=[dict(index=0, delta=text, finish_reason='stop')]),
                  dict(base, choices=[], usage=usage)]
        data = ''.join(f'data: {json.dumps(chunk)}\n\n' for chunk in chunks)
        return httpx.Response(200, text=data + 'data: [DONE]\n\n',
                              headers={'Content-Type': 'text/event-stream'})

    c = client('dashscope')
    logged = []
    c.api_log_callback = lambda *args: logged.append(args)
    c.config.thinking = 'enabled'
    with httpx.Client(transport=httpx.MockTransport(model)) as session:
        c.client = openai.OpenAI(base_url=c.config.api_base, http_client=session,
                                 api_key='synthetic', max_retries=0)
        assert c.chat_completion(request(), stream=stream, task_type='dialogue') == '已完成'
    sent, = requests
    assert sent['messages'][0]['content'][0]['cache_control'] == {'type': 'ephemeral'}
    assert sent['enable_thinking'] is True and bool(sent.get('stream')) == stream
    assert len(logged) == 1
    assert normalized(logged[0][1]['usage']) == dict(input=1800, output=90, reasoning=15,
                                                    write=40, hit=1250, miss=550, uncached=510)
