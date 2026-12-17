"""Claude 官方 SDK 适配：请求、响应、工具多轮与错误分类。"""
import json
from types import SimpleNamespace

import pytest


def _text(value):
    return SimpleNamespace(type='text', text=value)


def _tool_use(tool_id='call-1', name='submit_translations', value=None):
    return SimpleNamespace(
        type='tool_use', id=tool_id, name=name,
        input={'translations': value or [{'id': 1, 'translation': '你好'}]},
    )


def _message(stop_reason='tool_use'):
    return SimpleNamespace(
        content=[SimpleNamespace(type='thinking', thinking='思考'), _text('译文'),
                 _tool_use()],
        stop_reason=stop_reason,
        stop_details=None,
        usage=SimpleNamespace(
            input_tokens=100, output_tokens=20,
            cache_read_input_tokens=80, cache_creation_input_tokens=0),
        to_dict=lambda: {'content': ['raw-blocks']},
    )


class FakeStream:
    def __init__(self, message):
        self.message = message

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def get_final_message(self):
        if isinstance(self.message, Exception):
            raise self.message
        return self.message


class FakeMessages:
    def __init__(self, message):
        self.message = message
        self.calls = []

    def stream(self, **kwargs):
        self.calls.append(kwargs)
        return FakeStream(self.message)


class FakeClient:
    def __init__(self, message):
        self.messages = FakeMessages(message)
        self.beta = SimpleNamespace(messages=FakeMessages(message))
        self.models = SimpleNamespace(
            list=lambda **kwargs: self._models_list(kwargs))

    def _models_list(self, kwargs):
        self.model_list_kwargs = kwargs
        return SimpleNamespace(data=[
            SimpleNamespace(id='claude-sonnet-5-5'),
            SimpleNamespace(id='claude-opus-5-5'),
        ])


def _adapter(message=None):
    from anthropic_client import AnthropicAdapter
    return AnthropicAdapter('test-key', client=FakeClient(message or _message()))


def _openai_tool():
    return [{
        'type': 'function',
        'function': {
            'name': 'submit_translations', 'description': '提交译文',
            'parameters': {'type': 'object', 'properties': {}},
        },
    }]


def test_request_and_tool_response_conversion():
    adapter = _adapter()
    response = adapter.chat.completions.create(
        model='claude-opus-5-5',
        messages=[{'role': 'system', 'content': '系统提示'},
                  {'role': 'user', 'content': '翻译'}],
        tools=_openai_tool(), tool_choice='auto', temperature=0.3,
        max_tokens=None,
    )
    call = adapter._client.beta.messages.calls[0]
    assert call['model'] == 'claude-opus-5-5'
    assert call['max_tokens'] == 16000
    assert call['system'] == '系统提示'
    assert call['messages'] == [{'role': 'user', 'content': '翻译'}]
    assert 'temperature' not in call
    assert call['fallbacks'] == 'default'
    assert call['betas'] == ['server-side-fallback-2026-07-01']
    tool = call['tools'][0]
    assert tool['input_schema'] == {'type': 'object', 'properties': {}}
    assert tool['eager_input_streaming'] is True
    assert call['tool_choice'] == {'type': 'auto'}

    message = response.choices[0].message
    assert message.content == '译文'
    assert len(message.tool_calls) == 1
    call = message.tool_calls[0]
    assert call.id == 'call-1'
    assert call.function.name == 'submit_translations'
    assert json.loads(call.function.arguments)['translations'][0]['translation'] == '你好'
    dumped = response.model_dump()
    assert dumped['choices'][0]['message']['tool_calls']
    assert dumped['usage']['prompt_cache_hit_tokens'] == 80


def test_second_round_preserves_blocks_and_converts_tool_result():
    adapter = _adapter()
    first = adapter.chat.completions.create(
        model='claude-opus-5-5', messages=[{'role': 'user', 'content': '翻译'}],
        tools=_openai_tool())
    assistant = first.choices[0].message
    original_blocks = assistant._anthropic_content

    adapter.chat.completions.create(
        model='claude-opus-5-5',
        messages=[assistant, {'role': 'tool', 'tool_call_id': 'call-1',
                              'content': '{"ok": true}'}],
        tools=_openai_tool())
    call = adapter._client.beta.messages.calls[-1]
    assert call['messages'][0] == {'role': 'assistant', 'content': original_blocks}
    assert call['messages'][1]['role'] == 'user'
    assert call['messages'][1]['content'] == [{
        'type': 'tool_result', 'tool_use_id': 'call-1',
        'content': '{"ok": true}',
    }]


def test_refusal_does_not_accept_partial_text():
    adapter = _adapter(_message(stop_reason='refusal'))
    response = adapter.chat.completions.create(
        model='claude-opus-5-5', messages=[{'role': 'user', 'content': 'x'}])
    message = response.choices[0].message
    assert message.content is None
    assert message.tool_calls == []


def test_max_tokens_is_actionable_error():
    from llm_client import FatalAPIError
    adapter = _adapter(_message(stop_reason='max_tokens'))
    with pytest.raises(FatalAPIError, match='max_tokens'):
        adapter.chat.completions.create(
            model='claude-opus-5-5', messages=[{'role': 'user', 'content': 'x'}])


def test_models_list_uses_sdk():
    adapter = _adapter()
    assert adapter.list_models() == ['claude-opus-5-5', 'claude-sonnet-5-5']
    assert adapter._client.model_list_kwargs == {
        'lifecycle': ['active'], 'limit': 1000, 'timeout': 20,
    }


def test_explicit_base_url_ignores_environment_and_disables_redirects(monkeypatch):
    monkeypatch.setenv('ANTHROPIC_BASE_URL', 'http://proxy.example')
    from anthropic_client import AnthropicAdapter
    adapter = AnthropicAdapter('test-key', base_url='https://api.anthropic.com')
    assert str(adapter._client.base_url).rstrip('/') == 'https://api.anthropic.com'
    assert adapter._client._client.follow_redirects is False


def test_refusal_retries_through_llm_client(monkeypatch):
    from llm_client import LLMClient
    from translator import TranslationConfig
    llm = LLMClient(TranslationConfig(
        api_key='x', provider='anthropic', api_base='https://api.anthropic.com',
        model='claude-opus-5-5'))
    adapter = _adapter(_message(stop_reason='refusal'))
    llm.client = adapter
    monkeypatch.setattr('time.sleep', lambda _: None)
    with pytest.raises(Exception, match='内容审核拦截'):
        llm.chat_completion([{'role': 'user', 'content': 'x'}])
    assert len(adapter._client.beta.messages.calls) == llm.MAX_RETRIES


def test_llm_client_selects_anthropic_and_retries_status_errors(monkeypatch):
    import anthropic
    import httpx2
    from llm_client import LLMClient
    from translator import TranslationConfig

    cfg = TranslationConfig(
        api_key='test-key', provider='anthropic',
        api_base='https://api.anthropic.com', model='claude-opus-5-5')
    llm = LLMClient(cfg)
    assert type(llm.client).__name__ == 'AnthropicAdapter'

    class Completions:
        def __init__(self, exc_factory):
            self.calls = 0
            self.exc_factory = exc_factory
            self.request = httpx2.Request(
                'POST', 'https://api.anthropic.com/v1/messages')

        def create(self, **kwargs):
            self.calls += 1
            raise self.exc_factory(self.request)

    from llm_client import StreamInterruptedError

    # 1) 连接建立超时（确认未送达）：允许自动重试 MAX_RETRIES 次
    def _connect_timeout(req):
        err = anthropic.APITimeoutError(request=req)
        err.__cause__ = httpx2.ConnectTimeout('connect timed out')
        return err

    completions = Completions(_connect_timeout)
    llm.client = type('C', (), {
        'chat': type('X', (), {'completions': completions})()})()
    monkeypatch.setattr('time.sleep', lambda _: None)
    with pytest.raises(Exception, match='连接建立超时'):
        llm.chat_completion([{'role': 'user', 'content': 'hi'}])
    assert completions.calls == llm.MAX_RETRIES

    # 2) 请求发出后的读取/首次响应超时（服务端状态未知）：严禁自动重复提交
    read_completions = Completions(lambda req: anthropic.APITimeoutError(request=req))
    llm.client = type('C', (), {
        'chat': type('X', (), {'completions': read_completions})()})()
    with pytest.raises(StreamInterruptedError):
        llm.chat_completion([{'role': 'user', 'content': 'hi'}])
    assert read_completions.calls == 1


def test_anthropic_test_connection_uses_larger_token_limit():
    from translator import AITranslator, TranslationConfig
    translator = AITranslator(TranslationConfig(
        api_key='x', provider='anthropic', api_base='https://api.anthropic.com',
        model='claude-opus-5-5'))
    captured = {}

    def fake_call(**kwargs):
        captured.update(kwargs)
        return 'ok'

    translator._call_api = fake_call
    assert translator.test_connection()['success'] is True
    assert captured['max_tokens'] == 1024
