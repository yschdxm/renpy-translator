"""LLMClient 错误码分类测试（不打网络）

用 stub 替换 OpenAI client 的 chat.completions.create，抛出各类
openai 异常，验证 llm_client.chat_completion 的分类行为：

- 400/401/402/403/404 → 立即抛 FatalAPIError（不重试，批量任务应中止）
- 421/429/5xx → 指数退避重试 MAX_RETRIES 次后抛普通异常
- 超时 / 连接错误 → 同上按可重试处理
"""
import httpx
import openai
import pytest

from llm_client import LLMClient, FatalAPIError
from translator import TranslationConfig


def _status_error(code: int):
    req = httpx.Request('POST', 'https://api.test/v1/chat/completions')
    return openai.APIStatusError(
        f'HTTP {code}', response=httpx.Response(code, request=req), body=None)


def _json_status_error(code: int, payload: dict):
    req = httpx.Request('POST', 'https://api.test/v1/chat/completions')
    return openai.APIStatusError(
        f'HTTP {code}', response=httpx.Response(
            code, json=payload, request=req), body=payload)


class _StubCompletions:
    """按预设异常/返回值序列响应 create() 调用"""

    def __init__(self, outcomes: list):
        self.outcomes = outcomes
        self.calls = 0

    def create(self, **kwargs):
        self.calls += 1
        outcome = self.outcomes[min(self.calls - 1, len(self.outcomes) - 1)]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def _make_client(monkeypatch, outcomes: list) -> tuple[LLMClient, _StubCompletions]:
    llm = LLMClient(TranslationConfig(api_key='offline-test-key'))
    stub = _StubCompletions(outcomes)
    llm.client = type('C', (), {'chat': type('X', (), {'completions': stub})()})()
    monkeypatch.setattr('time.sleep', lambda s: None)  # 跳过退避等待
    return llm, stub


@pytest.mark.parametrize('code', [400, 401, 402, 403, 404])
def test_fatal_codes_raise_immediately(monkeypatch, code):
    """致命错误码：第一次调用就抛 FatalAPIError，带状态码与中文说明"""
    llm, stub = _make_client(monkeypatch, [_status_error(code)])
    with pytest.raises(FatalAPIError) as exc:
        llm.chat_completion(messages=[{'role': 'user', 'content': 'hi'}])
    assert exc.value.status_code == code
    assert stub.calls == 1  # 不重试


@pytest.mark.parametrize(('upstream_code', 'message'), [
    ('data_inspection_failed', 'Input data may contain inappropriate content.'),
    ('InvalidParameter', 'The parameter enable_thinking is not supported.'),
])
def test_fatal_error_preserves_upstream_response(
        monkeypatch, upstream_code, message):
    """诊断保留上游 JSON、错误码和消息，不被本地通用说明覆盖。"""
    payload = {
        'error': {
            'code': upstream_code,
            'type': upstream_code,
            'message': message,
            'param': None,
        },
        'request_id': 'req-offline-test',
    }
    logged = []
    llm, stub = _make_client(monkeypatch, [_json_status_error(400, payload)])
    llm.api_log_callback = lambda *args: logged.append(args)

    with pytest.raises(FatalAPIError) as exc:
        llm.chat_completion(messages=[{'role': 'user', 'content': 'hi'}])

    _, response, _, meta = logged[-1]
    assert response == payload
    assert upstream_code in meta['error']
    assert message in meta['error']
    assert str(exc.value) == meta['error']
    assert '请求格式错误' not in meta['error']
    assert stub.calls == 1


@pytest.mark.parametrize('code', [421, 429, 500, 502, 503, 504])
def test_retryable_codes_exhaust_then_raise(monkeypatch, code):
    """可重试错误码：重试 MAX_RETRIES 次后抛普通异常（非 FatalAPIError）"""
    llm, stub = _make_client(monkeypatch, [_status_error(code)])
    with pytest.raises(Exception) as exc:
        llm.chat_completion(messages=[{'role': 'user', 'content': 'hi'}])
    assert not isinstance(exc.value, FatalAPIError)
    assert stub.calls == LLMClient.MAX_RETRIES


def test_retryable_code_recovers_on_retry(monkeypatch):
    """429 后重试成功：返回内容"""
    req = httpx.Request('POST', 'https://api.test/v1/chat/completions')
    ok = type('R', (), {
        'choices': [type('Ch', (), {
            'message': type('M', (), {'content': ' 你好 '})()})()],
        'model_dump': lambda self: {},
    })()
    llm, stub = _make_client(monkeypatch, [_status_error(429), ok])
    assert llm.chat_completion(messages=[{'role': 'user', 'content': 'hi'}]) == '你好'
    assert stub.calls == 2


def test_timeout_and_connection_are_retryable(monkeypatch):
    from llm_client import StreamInterruptedError

    req = httpx.Request('POST', 'https://api.test/v1/chat/completions')
    # 确认建连前失败（ConnectTimeout / ConnectError）：请求未送达服务端，允许自动重试
    connect_timeout = openai.APITimeoutError(request=req)
    connect_timeout.__cause__ = httpx.ConnectTimeout('connect timed out')
    connect_refused = openai.APIConnectionError(message='boom', request=req)
    connect_refused.__cause__ = httpx.ConnectError('connection refused')
    for exc in (connect_timeout, connect_refused):
        llm, stub = _make_client(monkeypatch, [exc])
        with pytest.raises(Exception) as e:
            llm.chat_completion(messages=[{'role': 'user', 'content': 'hi'}])
        assert not isinstance(e.value, FatalAPIError)
        assert stub.calls == LLMClient.MAX_RETRIES

    # 请求发送后的读取超时、服务端断开或无法确认是否送达：只尝试 1 次，抛出 StreamInterruptedError 避免重复计费
    read_timeout = openai.APITimeoutError(request=req)
    read_timeout.__cause__ = httpx.ReadTimeout('read timed out')
    remote_drop = openai.APIConnectionError(message='disconnected', request=req)
    remote_drop.__cause__ = httpx.RemoteProtocolError('Server disconnected without sending a response.')
    ambiguous_conn = openai.APIConnectionError(message='unknown', request=req)
    for exc in (read_timeout, remote_drop, ambiguous_conn):
        llm, stub = _make_client(monkeypatch, [exc])
        with pytest.raises(StreamInterruptedError):
            llm.chat_completion(messages=[{'role': 'user', 'content': 'hi'}])
        assert stub.calls == 1


def test_unknown_status_code_is_retryable(monkeypatch):
    """未列出的状态码（如 422）不误判为致命，按可重试处理"""
    llm, stub = _make_client(monkeypatch, [_status_error(422)])
    with pytest.raises(Exception) as exc:
        llm.chat_completion(messages=[{'role': 'user', 'content': 'hi'}])
    assert not isinstance(exc.value, FatalAPIError)
    assert stub.calls == LLMClient.MAX_RETRIES


def test_empty_content_retried(monkeypatch):
    """内容审核拦截（空 content）：按可重试处理"""
    empty = type('R', (), {
        'choices': [type('Ch', (), {
            'message': type('M', (), {'content': None})()})()],
        'model_dump': lambda self: {},
    })()
    llm, stub = _make_client(monkeypatch, [empty])
    with pytest.raises(Exception, match='内容审核拦截'):
        llm.chat_completion(messages=[{'role': 'user', 'content': 'hi'}])
    assert stub.calls == LLMClient.MAX_RETRIES
