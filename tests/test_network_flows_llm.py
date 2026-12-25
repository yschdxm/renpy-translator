"""LLMClient OpenAI 兼容协议真实回环流式、降级、重试与传输中断测试。"""
import asyncio
import email.utils
import json
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import httpx
import openai
import pytest

from llm_client import (
    ContextLengthError,
    FatalAPIError,
    LLMClient,
    OutputTruncatedError,
    RequestCancelledError,
    RetryExhaustedError,
    StreamInterruptedError,
    _CancelableNetworkBackend,
    _RequestAbortHandle,
    _TrackedSyncStream,
    _classify_network_error,
    _close_stream_obj,
    _extract_cache_info,
    _extract_usage_dict,
    _get_field,
    _is_pre_send_timeout,
    _needs_opencode_session,
    _parse_retry_after,
    _serialize_openai_message,
    _upstream_error,
    bind_request_context,
    get_request_context,
    install_cancelable_backend,
    run_in_executor_with_context,
)


def _cfg(base_url, **overrides):
    data = dict(
        provider='custom',
        api_base=base_url,
        api_key='sk-test-local-only',
        model='mock-model',
        temperature=0.2,
        max_tokens=512,
        max_context=0,
        thinking='default',
    )
    data.update(overrides)
    return SimpleNamespace(**data)


def _openai_sse(payload) -> bytes:
    if payload == '[DONE]':
        return b'data: [DONE]\n\n'
    return f'data: {json.dumps(payload, ensure_ascii=False)}\n\n'.encode('utf-8')


class _LoopbackOpenAIServer:
    def __init__(self, handler_fn):
        self.handler_fn = handler_fn
        self.requests: list[dict] = []
        parent = self

        class _Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get('Content-Length') or 0)
                body = json.loads(self.rfile.read(length).decode('utf-8')) if length else {}
                parent.requests.append({'path': self.path, 'headers': dict(self.headers), 'body': body})
                parent.handler_fn(self, body, len(parent.requests))

            def log_message(self, format, *args):
                return

        self._server = ThreadingHTTPServer(('127.0.0.1', 0), _Handler)
        self.base_url = f'http://127.0.0.1:{self._server.server_address[1]}/v1'
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def close(self):
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2)


def _send_json(handler, status: int, payload: dict, headers: dict = None):
    raw = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    handler.send_response(status)
    handler.send_header('Content-Type', 'application/json')
    handler.send_header('Content-Length', str(len(raw)))
    for k, v in (headers or {}).items():
        handler.send_header(k, v)
    handler.end_headers()
    handler.wfile.write(raw)


def _send_sse(handler, chunks: list[bytes]):
    handler.send_response(200)
    handler.send_header('Content-Type', 'text/event-stream; charset=utf-8')
    handler.send_header('Cache-Control', 'no-cache')
    handler.end_headers()
    for ch in chunks:
        handler.wfile.write(ch)
        handler.wfile.flush()


class _FakeClock:
    def __init__(self, values):
        self._values = list(values)
        self._last = self._values[-1] if self._values else 0.0

    def __call__(self):
        if self._values:
            self._last = self._values.pop(0)
        return self._last


def test_context_propagation_and_executor():
    async def _run():
        with bind_request_context(job_id='j1', stage='s1', batch_size=12, tool_rounds=3, extra={'k': 'v'}):
            assert get_request_context()['batch_size'] == 12
            assert get_request_context()['tool_rounds'] == 3
            loop = asyncio.get_running_loop()
            with ThreadPoolExecutor(max_workers=1) as pool:
                got = await run_in_executor_with_context(
                    loop, pool, lambda: dict(get_request_context()), extra_ctx={'stage': 's2'}
                )
        assert got['job_id'] == 'j1'
        assert got['stage'] == 's2'
        assert got['k'] == 'v'

    asyncio.run(_run())


def test_abort_handle_tracked_stream_and_cancelable_backend():
    handle = _RequestAbortHandle(0.0)
    closed = []

    def _bad_closer():
        closed.append('bad')
        raise RuntimeError('ignore')

    handle.register_closer(_bad_closer)
    handle.unregister_closer(lambda: None)  # 不存在的 closer 不报错
    handle.abort('first_token', '')
    handle.abort('idle', 'ignored')  # 幂等
    assert closed == ['bad']
    late_closed = []
    handle.register_closer(lambda: late_closed.append('late'))
    assert late_closed == ['late']
    with pytest.raises(StreamInterruptedError) as exc_ft:
        handle.raise_if_aborted()
    assert exc_ft.value.phase == 'first_token'

    handle_idle = _RequestAbortHandle(0.0)
    handle_idle.abort('idle', '')
    with pytest.raises(StreamInterruptedError) as exc_idle:
        handle_idle.raise_if_aborted()
    assert exc_idle.value.phase == 'idle'

    # _TrackedSyncStream 与 _CancelableNetworkBackend
    class _RawStream:
        def __init__(self):
            self.closed = False

        def read(self, n, timeout=None):
            return b'data'

        def write(self, buf, timeout=None):
            return None

        def start_tls(self, *args, **kwargs):
            return _RawStream()

        def close(self):
            self.closed = True
            raise RuntimeError('close boom')

        def get_extra_info(self, info):
            return f'info:{info}'

    class _RawBackend:
        def connect_tcp(self, *args, **kwargs):
            return _RawStream()

        def connect_unix_socket(self, *args, **kwargs):
            return _RawStream()

        def sleep(self, seconds):
            return ('slept', seconds)

    backend = _CancelableNetworkBackend(_RawBackend())
    assert backend.sleep(0.5) == ('slept', 0.5)
    ts = backend.connect_tcp('127.0.0.1', 80)
    assert ts.read(4) == b'data'
    assert ts.get_extra_info('sock') == 'info:sock'
    us = backend.connect_unix_socket('/tmp/x')
    assert isinstance(us.start_tls(), _TrackedSyncStream)
    ts.close()

    # install_cancelable_backend 支持 mounts 与 None
    install_cancelable_backend(None)
    pool_main = SimpleNamespace(_network_backend=_RawBackend())
    pool_mount = SimpleNamespace(_network_backend=_RawBackend())
    fake_http = SimpleNamespace(
        _transport=SimpleNamespace(_pool=pool_main),
        _mounts={'https://': SimpleNamespace(_pool=pool_mount)},
    )
    install_cancelable_backend(fake_http)
    assert isinstance(pool_main._network_backend, _CancelableNetworkBackend)
    assert isinstance(pool_mount._network_backend, _CancelableNetworkBackend)


def test_network_error_classification_and_helpers():
    class ReadTimeout(Exception):
        pass

    class ConnectTimeout(Exception):
        pass

    class ConnectError(Exception):
        pass

    assert _classify_network_error(ConnectError(), request_sent=True)[0] is False
    assert _classify_network_error(ReadTimeout(), request_sent=False)[0] is False
    assert _is_pre_send_timeout(ConnectTimeout()) is True
    assert _classify_network_error(ConnectError(), request_sent=False)[0] is True
    assert _classify_network_error(ValueError('weird'), request_sent=False)[0] is False

    # _upstream_error
    r_text = SimpleNamespace(json=lambda: (_ for _ in ()).throw(ValueError()), text='  raw err  ')
    assert _upstream_error(SimpleNamespace(response=r_text)) == ({'raw_response': 'raw err'}, 'raw err')
    r_fail = SimpleNamespace(json=lambda: (_ for _ in ()).throw(ValueError()), text=None)
    assert _upstream_error(SimpleNamespace(response=r_fail, body={'error': 'plain'})) == ({'error': 'plain'}, 'plain')
    assert _upstream_error(SimpleNamespace(response=None, body=None))[0] is None

    # _parse_retry_after
    assert _parse_retry_after(SimpleNamespace(response=SimpleNamespace(headers={'Retry-After': '5'}))) == 5.0
    http_date = email.utils.formatdate(time.time() + 10, usegmt=True)
    ra_date = _parse_retry_after(SimpleNamespace(response=SimpleNamespace(headers={'retry-after': http_date})))
    assert ra_date is not None and 0 <= ra_date <= 12
    assert _parse_retry_after(SimpleNamespace(response=SimpleNamespace(headers={'retry-after': 'bad-date'}))) is None
    assert _needs_opencode_session('https://opencode.ai/v1') is True
    assert _extract_cache_info(SimpleNamespace(model_dump=lambda: (_ for _ in ()).throw(RuntimeError()))) is None

    # _extract_usage_dict
    assert _extract_usage_dict(None) is None
    assert _extract_usage_dict(SimpleNamespace(usage={'prompt_tokens': 3})) == {'prompt_tokens': 3}
    usage_obj = SimpleNamespace(
        prompt_tokens=10, completion_tokens=5,
        prompt_tokens_details=SimpleNamespace(cached_tokens=4),
        completion_tokens_details=SimpleNamespace(reasoning_tokens=2),
    )
    ud = _extract_usage_dict(SimpleNamespace(usage=usage_obj))
    assert ud['prompt_tokens_details']['cached_tokens'] == 4
    assert ud['completion_tokens_details']['reasoning_tokens'] == 2

    # _get_field & _close_stream_obj
    assert _get_field(None, 'x', 9) == 9
    assert _get_field({'x': 1}, 'x') == 1
    assert _get_field(SimpleNamespace(model_extra={'extra_k': 42}), 'extra_k') == 42
    _close_stream_obj(None)
    _close_stream_obj(SimpleNamespace(
        close=lambda: (_ for _ in ()).throw(RuntimeError()),
        response=SimpleNamespace(close=lambda: (_ for _ in ()).throw(RuntimeError())),
    ))

    # _serialize_openai_message
    assert _serialize_openai_message({'role': 'user', 'content': 'a'}) == {'role': 'user', 'content': 'a'}
    def _dump_type_err():
        raise TypeError('no exclude_none')
    assert _serialize_openai_message(SimpleNamespace(model_dump=_dump_type_err)) is not None
    msg_tc = SimpleNamespace(
        role='assistant', content=None,
        tool_calls=[
            {'id': 'd1', 'type': 'function', 'function': {'name': 'f', 'arguments': '{}'}},
            SimpleNamespace(id='o1', type='function', function=SimpleNamespace(name='g', arguments='{"a":1}')),
        ],
    )
    ser = _serialize_openai_message(msg_tc)
    assert len(ser['tool_calls']) == 2
    assert _serialize_openai_message(SimpleNamespace(role='assistant', content=None, tool_calls=None)) == {
        'role': 'assistant', 'content': '',
    }


def test_streamed_tool_split_unicode_is_safe_for_sse():
    from llm_client import stream_tool_preview
    from server.jobs.activity import JobActivityState

    act = JobActivityState('translate')
    partial = ''
    for piece in [r'{"translation":"\u4', r'e2d\ud83d', r'\ude0a"}']:
        partial += piece
        preview = stream_tool_preview('submit_translations', partial)
        act.update(dict(request_id='t', kind='tool', tool_name='submit_translations',
                        preview=preview))
        payload = json.dumps(act.snapshot(), ensure_ascii=False).encode('utf-8')
    assert json.loads(payload)['text'] == '中😊'
    assert not stream_tool_preview('read_code', partial)
    assert not stream_tool_preview('submit_verdicts', partial)


def test_live_translation_tool_shows_only_streamed_translation():
    from server.jobs.activity import JobActivityState

    pieces = ['{"translations":[{"id":1,"translation":"港', '口"}],"terms":[]}']
    def tool_chunk(i, piece):
        fn = dict(arguments=piece)
        if i == 0:
            fn['name'] = 'submit_translations'
        delta = dict(tool_calls=[dict(index=0, function=fn)])
        return _openai_sse(dict(choices=[dict(index=0, delta=delta)]))

    chunks = [tool_chunk(i, part) for i, part in enumerate(pieces)]
    chunks.extend([_openai_sse({'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'tool_calls'}]}),
                   _openai_sse('[DONE]')])
    srv = _LoopbackOpenAIServer(lambda h, _b, _n: _send_sse(h, chunks))
    act = JobActivityState('translate')
    previews = []

    def observe(event):
        act.update(event)
        if event['kind'] == 'tool':
            previews.append(act.snapshot()['text'])

    try:
        msg = LLMClient(_cfg(srv.base_url)).chat_completion(
            [{'role': 'user', 'content': 'translate'}], return_message=True, on_activity=observe)
    finally:
        srv.close()
    assert previews == ['港', '港口']
    assert act.snapshot() is None
    assert msg.tool_calls[0].function.arguments == ''.join(pieces)


def test_real_sdk_loopback_stream_reasoning_tools_and_usage():
    chunks = [
        _openai_sse({'choices': []}),  # 心跳
        _openai_sse({'choices': [{'index': 0, 'delta': None}]}),
        _openai_sse({'choices': [{'index': 0, 'delta': {'reasoning_content': '思考中'}}]}),
        _openai_sse({'choices': [{'index': 0, 'delta': {'content': '你好'}}]}),
        _openai_sse({'choices': [{'index': 0, 'delta': {'tool_calls': [
            {'index': 0, 'id': 'call_a', 'function': {'name': 'sub', 'arguments': '{"x":'}},
        ]}}]}),
        _openai_sse({'choices': [{'index': 0, 'delta': {'tool_calls': [
            {'index': 0, 'function': {'name': 'mit', 'arguments': '1}'}},
        ]}}]}),
        _openai_sse({'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'tool_calls'}]}),
        _openai_sse({'choices': [], 'usage': {
            'prompt_tokens': 100, 'completion_tokens': 25,
            'prompt_tokens_details': {'cached_tokens': 60},
        }}),
        _openai_sse('[DONE]'),
    ]

    srv = _LoopbackOpenAIServer(lambda h, _b, _n: _send_sse(h, chunks))
    logs = []
    activities = []
    try:
        client = LLMClient(
            _cfg(srv.base_url, thinking='enabled'),
            api_log_callback=lambda req, resp, t, meta: logs.append((req, resp, t, meta)),
        )
        msg = client.chat_completion(
            [{'role': 'user', 'content': '翻译'}],
            tools=[{'type': 'function', 'function': {'name': 'submit', 'parameters': {}}}],
            tool_choice='auto',
            return_message=True,
            task_type='translate',
            on_activity=activities.append,
        )
    finally:
        srv.close()

    assert msg.content == '你好'
    assert msg.tool_calls[0].id == 'call_a'
    assert msg.tool_calls[0].function.name == 'submit'
    assert json.loads(msg.tool_calls[0].function.arguments) == {'x': 1}
    assert client.last_cache_info == (60, 100)
    assert client.last_response_meta['streamed'] is True
    assert logs and logs[0][3]['ok'] is True
    assert any(a['kind'] == 'thinking' for a in activities)
    assert any(a['kind'] == 'heartbeat' for a in activities)


def test_real_sdk_loopback_stream_compat_fallback_and_caching():
    """第1次报不支持 stream_options，第2次报不支持 streaming，第3次非流式成功并缓存兼容状态。"""
    def _handler(h, body, n):
        if n == 1:
            _send_json(h, 400, {'error': {'message': 'Unrecognized request argument: stream_options'}})
        elif n == 2:
            _send_json(h, 400, {'error': {'message': 'streaming is not supported for this model'}})
        else:
            assert not body.get('stream')
            _send_json(h, 200, {
                'id': 'chatcmpl-1', 'object': 'chat.completion', 'created': 1, 'model': 'compat-model',
                'choices': [{'index': 0, 'finish_reason': 'stop', 'message': {'role': 'assistant', 'content': '完成'}}],
                'usage': {'prompt_tokens': 20, 'completion_tokens': 5},
            })

    srv = _LoopbackOpenAIServer(_handler)
    client = LLMClient(_cfg(srv.base_url, model='compat-model'))
    ep_key = client._endpoint_key()
    try:
        out = client.chat_completion([{'role': 'user', 'content': 'hi'}], task_type='test')
        assert out == '完成'
        assert ep_key in LLMClient._no_stream_options
        assert ep_key in LLMClient._non_streaming_models
        assert len(srv.requests) == 3
    finally:
        LLMClient._no_stream_options.discard(ep_key)
        LLMClient._non_streaming_models.discard(ep_key)
        srv.close()


def test_real_sdk_loopback_context_length_fatal_and_retry_after():
    # 1) ContextLengthError
    srv_ctx = _LoopbackOpenAIServer(lambda h, _b, _n: _send_json(
        h, 400, {'error': {'code': 'context_length_exceeded', 'message': 'maximum context length'}}
    ))
    try:
        with pytest.raises(ContextLengthError):
            LLMClient(_cfg(srv_ctx.base_url)).chat_completion([{'role': 'user', 'content': 'long'}])
    finally:
        srv_ctx.close()

    # 2) FatalAPIError (401)
    srv_401 = _LoopbackOpenAIServer(lambda h, _b, _n: _send_json(
        h, 401, {'error': {'message': 'invalid api key'}}
    ))
    try:
        with pytest.raises(FatalAPIError) as exc:
            LLMClient(_cfg(srv_401.base_url)).chat_completion([{'role': 'user', 'content': 'hi'}])
        assert exc.value.status_code == 401
    finally:
        srv_401.close()

    # 3) 429 + Retry-After: 0 后重试成功
    def _retry_handler(h, _b, n):
        if n == 1:
            _send_json(h, 429, {'error': {'message': 'rate limited'}}, headers={'Retry-After': '0'})
        else:
            _send_sse(h, [
                _openai_sse({'choices': [{'index': 0, 'delta': {'content': 'ok'}}]}),
                _openai_sse({'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'stop'}]}),
                _openai_sse('[DONE]'),
            ])

    srv_429 = _LoopbackOpenAIServer(_retry_handler)
    try:
        assert LLMClient(_cfg(srv_429.base_url)).chat_completion([{'role': 'user', 'content': 'hi'}]) == 'ok'
        assert len(srv_429.requests) == 2
    finally:
        srv_429.close()

    # 4) 503 重试耗尽 -> RetryExhaustedError
    srv_503 = _LoopbackOpenAIServer(lambda h, _b, _n: _send_json(
        h, 503, {'error': {'message': 'overloaded'}}, headers={'Retry-After': '0'}
    ))
    try:
        with pytest.raises(RetryExhaustedError) as exc_re:
            LLMClient(_cfg(srv_503.base_url)).chat_completion([{'role': 'user', 'content': 'hi'}])
        assert exc_re.value.attempts == 3
    finally:
        srv_503.close()


def test_stream_truncation_empty_and_interrupt_branches():
    # 1) 缺少 finish_reason -> StreamInterruptedError
    client = LLMClient(_cfg('http://127.0.0.1:9/v1'), clock=_FakeClock([0.0, 0.5, 1.0, 1.5, 2.0, 2.5]))
    with pytest.raises(StreamInterruptedError) as exc_eof:
        client._consume_openai_stream(
            iter([{'choices': [{'delta': {'content': '半'}}]}]),
            cancel_event=None, on_activity=None,
            attempt_started=0.0, first_timeout=10.0, idle_timeout=10.0,
        )
    assert exc_eof.value.phase == 'eof'

    # 2) 工具 JSON 不完整且非 length -> StreamInterruptedError(phase='tool_json')
    client_tj = LLMClient(_cfg('http://127.0.0.1:9/v1'), clock=_FakeClock([0.0, 0.5, 1.0, 1.5, 2.0, 2.5]))
    with pytest.raises(StreamInterruptedError) as exc_tj:
        client_tj._consume_openai_stream(
            iter([
                {'choices': [{'delta': {'tool_calls': [{'index': 0, 'function': {'name': 'f', 'arguments': '{"a":'}}]}}]},
                {'choices': [{'delta': {}, 'finish_reason': 'tool_calls'}]},
            ]),
            cancel_event=None, on_activity=None,
            attempt_started=0.0, first_timeout=10.0, idle_timeout=10.0,
        )
    assert exc_tj.value.phase == 'tool_json'

    # 3) 流消费中途抛出异常 -> StreamInterruptedError
    def _boom_stream():
        yield {'choices': [{'delta': {'content': 'hi'}}]}
        raise RuntimeError('socket read error')

    client_mid = LLMClient(_cfg('http://127.0.0.1:9/v1'), clock=_FakeClock([0.0, 0.5, 1.0, 1.5, 2.0, 2.5]))
    with pytest.raises(StreamInterruptedError) as exc_mid:
        client_mid._consume_openai_stream(
            _boom_stream(), cancel_event=None, on_activity=lambda _e: (_ for _ in ()).throw(RuntimeError()),
            attempt_started=0.0, first_timeout=10.0, idle_timeout=10.0,
        )
    assert exc_mid.value.partial_received is True

    # 4) chat_completion 截断（文本 & 工具）
    srv_len_txt = _LoopbackOpenAIServer(lambda h, _b, _n: _send_json(h, 200, {
        'id': 'c3', 'object': 'chat.completion', 'created': 1, 'model': 'mock-model',
        'choices': [{'index': 0, 'finish_reason': 'length', 'message': {'role': 'assistant', 'content': '截'}}],
        'usage': {'prompt_tokens': 10, 'completion_tokens': 5},
    }))
    try:
        with pytest.raises(OutputTruncatedError):
            LLMClient(_cfg(srv_len_txt.base_url)).chat_completion([{'role': 'user', 'content': 'hi'}], stream=False)
    finally:
        srv_len_txt.close()

    srv_len_tc = _LoopbackOpenAIServer(lambda h, _b, _n: _send_json(h, 200, {
        'id': 'c4', 'object': 'chat.completion', 'created': 1, 'model': 'mock-model',
        'choices': [{'index': 0, 'finish_reason': 'length', 'message': {
            'role': 'assistant', 'content': None,
            'tool_calls': [{'id': 't1', 'type': 'function', 'function': {'name': 'submit', 'arguments': '{"a":'}}],
        }}],
        'usage': {'prompt_tokens': 10, 'completion_tokens': 5},
    }))
    try:
        with pytest.raises(OutputTruncatedError):
            LLMClient(_cfg(srv_len_tc.base_url)).chat_completion(
                [{'role': 'user', 'content': 'hi'}], return_message=True, stream=False
            )
    finally:
        srv_len_tc.close()


def test_generic_exceptions_cancel_and_max_tokens_clamp():
    # 通用异常带 status_code=400 (context overflow) / 403 (fatal) / TimeoutError / ConnectionError
    client = LLMClient(_cfg('http://127.0.0.1:9/v1', max_context=500, max_tokens=200))
    client.update_config(_cfg('http://127.0.0.1:9/v1', max_context=500, max_tokens=200))

    class _StatusErr(Exception):
        def __init__(self, status_code, msg):
            self.status_code = status_code
            self.body = {'error': {'message': msg}}
            super().__init__(msg)

    client.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **_kw: (_ for _ in ()).throw(_StatusErr(400, 'prompt is too long'))
    )))
    with pytest.raises(ContextLengthError):
        client.chat_completion([{'role': 'user', 'content': 'hi'}])

    client.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **_kw: (_ for _ in ()).throw(_StatusErr(403, 'forbidden'))
    )))
    with pytest.raises(FatalAPIError):
        client.chat_completion([{'role': 'user', 'content': 'hi'}])

    # 未知来源 TimeoutError -> StreamInterruptedError（不盲目重试）
    client.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **_kw: (_ for _ in ()).throw(TimeoutError('read timed out'))
    )))
    with pytest.raises(StreamInterruptedError):
        client.chat_completion([{'role': 'user', 'content': 'hi'}])

    # Pre-cancelled
    ev = threading.Event()
    ev.set()
    with pytest.raises(RequestCancelledError):
        client.chat_completion([{'role': 'user', 'content': 'hi'}], cancel_event=ev)

    # 退避期间取消（429 后等待 Retry-After 时置位）
    cancel_sleep = threading.Event()
    def _raise_429(**_kw):
        threading.Timer(0.05, cancel_sleep.set).start()
        err = _StatusErr(429, 'slow down')
        err.response = SimpleNamespace(headers={'Retry-After': '5'}, json=lambda: {'error': {'message': 'slow down'}})
        raise err

    client.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_raise_429)))
    with pytest.raises(RequestCancelledError):
        client.chat_completion([{'role': 'user', 'content': 'hi'}], cancel_event=cancel_sleep)

    # opencode.ai 会话头与 api-key 鉴权风格（不发请求）
    oc = LLMClient(_cfg('https://opencode.ai/v1', provider='custom'))
    assert oc.client is not None
    # api_log_callback 抛错不影响正常返回值
    bad_log_client = LLMClient(
        _cfg('http://127.0.0.1:9/v1'),
        api_log_callback=lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError('log fail')),
    )
    bad_log_client.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **_kw: SimpleNamespace(
            choices=[SimpleNamespace(finish_reason='stop', message=SimpleNamespace(content='hi', tool_calls=None))],
            model_dump=lambda: {'choices': [{'message': {'content': 'hi'}}], 'usage': {}},
        )
    )))
    assert bad_log_client.chat_completion([{'role': 'user', 'content': 'hi'}]) == 'hi'


def test_abort_monitor_lifecycle_and_remaining_serialization_edges():
    """补齐 _ABORT_HANDLE_CTX 已中止路径、生命周期监控线程超时、消息序列化兜底与空内容重试耗尽。"""
    from llm_client import _ABORT_HANDLE_CTX, _call_with_abort_monitor, _start_lifecycle_monitor

    # 1) _TrackedSyncStream 与 _CancelableNetworkBackend 在 handle 已中止时的行为
    handle = _RequestAbortHandle(0.0)
    handle.abort('cancelled', 'stop')
    raw_stream = SimpleNamespace(
        read=lambda *_a, **_kw: b'',
        write=lambda *_a, **_kw: None,
        close=lambda: None,
    )
    raw_backend = SimpleNamespace(
        connect_tcp=lambda *_a, **_kw: raw_stream,
        connect_unix_socket=lambda *_a, **_kw: raw_stream,
        sleep=lambda _s: None,
    )
    tok = _ABORT_HANDLE_CTX.set(handle)
    try:
        with pytest.raises(OSError, match='aborted'):
            _TrackedSyncStream(raw_stream).read(4)
        with pytest.raises(OSError, match='aborted'):
            _CancelableNetworkBackend(raw_backend).connect_unix_socket('/tmp/a')
    finally:
        _ABORT_HANDLE_CTX.reset(tok)

    # 2) _start_lifecycle_monitor 触发 first_token / idle 超时
    h_ft = _RequestAbortHandle(0.0)
    stop_ft = _start_lifecycle_monitor(
        h_ft, cancel_event=None, clock=_FakeClock([10.0, 20.0]),
        attempt_started=0.0, first_timeout=5.0, idle_timeout=5.0,
    )
    time.sleep(0.06)
    stop_ft.set()
    assert h_ft.aborted and h_ft.abort_kind == 'first_token'

    h_idle = _RequestAbortHandle(0.0)
    h_idle.mark_meaningful(1.0)
    stop_idle = _start_lifecycle_monitor(
        h_idle, cancel_event=None, clock=_FakeClock([20.0, 30.0]),
        attempt_started=0.0, first_timeout=10.0, idle_timeout=5.0,
    )
    time.sleep(0.06)
    stop_idle.set()
    assert h_idle.aborted and h_idle.abort_kind == 'idle'

    # 3) _call_with_abort_monitor 在等待中取消
    ev_c = threading.Event()
    release = threading.Event()
    threading.Timer(0.03, ev_c.set).start()
    h_call = _RequestAbortHandle(0.0)
    try:
        with pytest.raises(RequestCancelledError):
            _call_with_abort_monitor(
                lambda: release.wait(2.0), h_call,
                cancel_event=ev_c, clock=time.monotonic,
                attempt_started=time.monotonic(), first_timeout=10.0,
            )
    finally:
        release.set()

    # 4) _upstream_error 非 dict details 与 _serialize_openai_message 异常兜底
    payload, summary = _upstream_error(SimpleNamespace(response=None, body={'error': 'scalar error'}))
    assert payload == {'error': 'scalar error'} and summary == 'scalar error'

    def _dump_boom():
        raise RuntimeError('boom')

    ser = _serialize_openai_message(SimpleNamespace(role='assistant', content='txt', tool_calls=None, model_dump=_dump_boom))
    assert ser == {'role': 'assistant', 'content': 'txt'}

    # 5) chat_completion 连续返回空内容 -> 重试耗尽 RetryExhaustedError（走无 cancel_event 睡眠路径）
    client = LLMClient(_cfg('http://127.0.0.1:9/v1'))
    client.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **_kw: SimpleNamespace(
            choices=[SimpleNamespace(finish_reason='stop', message=SimpleNamespace(content=None, tool_calls=None))],
            model_dump=lambda: {'choices': [{'message': {'content': None}}], 'usage': {}},
        )
    )))
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(time, 'sleep', lambda _s: None)
        with pytest.raises(RetryExhaustedError, match='空内容'):
            client.chat_completion([{'role': 'user', 'content': 'hi'}])

    # 6) FatalAPIError 从客户端直接抛出时的日志路径
    client.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **_kw: (_ for _ in ()).throw(FatalAPIError(401, 'unauthorized'))
    )))
    with pytest.raises(FatalAPIError):
        client.chat_completion([{'role': 'user', 'content': 'hi'}])

    # 7) _consume_openai_stream：工具 JSON 完整但带 reasoning 字段 + finish_reason='error'
    c_err = LLMClient(_cfg('http://127.0.0.1:9/v1'), clock=_FakeClock([0.0, 0.5, 1.0, 1.5]))
    with pytest.raises(StreamInterruptedError) as exc_abn:
        c_err._consume_openai_stream(
            iter([
                {'choices': [{'delta': {'reasoning': 'think'}}]},
                {'choices': [{'delta': {}, 'finish_reason': 'error'}]},
            ]),
            cancel_event=None, on_activity=None,
            attempt_started=0.0, first_timeout=10.0, idle_timeout=10.0,
        )
    assert exc_abn.value.phase == 'eof'


def test_abort_interrupts_read_before_closing_response():
    from llm_client import _ABORT_HANDLE_CTX

    events = []
    handle = _RequestAbortHandle(time.monotonic())
    sock = SimpleNamespace(shutdown=lambda how: events.append(how))
    raw = SimpleNamespace(get_extra_info=lambda key: sock if key == 'socket' else None,
                          close=lambda: events.append('close'),
                          read=lambda *a, **kw: handle.abort('cancelled', 'stop'))
    handle.register_closer(lambda: events.append('response'))
    token = _ABORT_HANDLE_CTX.set(handle)
    try:
        _TrackedSyncStream(raw).read(1)
    finally:
        _ABORT_HANDLE_CTX.reset(token)
    assert events == [socket.SHUT_RDWR, 'close', 'response']
