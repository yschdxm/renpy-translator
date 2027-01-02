"""Anthropic Messages SDK 协议适配的真实回环流式与异常边界测试。"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import anthropic
import httpx
import httpx2
import pytest

from anthropic_client import AnthropicAdapter, _parse_tool_input, _to_httpx2_timeout
from llm_client import FatalAPIError, OutputTruncatedError, RequestCancelledError, StreamInterruptedError


def _sse(event: str, data: dict) -> bytes:
    return f'event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n'.encode('utf-8')


class _LoopbackAnthropicServer:
    """本地回环 Anthropic Messages SSE 伪服务端。"""

    def __init__(self, handler_fn):
        self.handler_fn = handler_fn
        self.requests: list[dict] = []
        parent = self

        class _Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get('Content-Length') or 0)
                body = json.loads(self.rfile.read(length).decode('utf-8')) if length else {}
                parent.requests.append({'path': self.path, 'headers': dict(self.headers), 'body': body})
                parent.handler_fn(self, body)

            def log_message(self, format, *args):
                return

        self._server = ThreadingHTTPServer(('127.0.0.1', 0), _Handler)
        self.port = self._server.server_address[1]
        self.base_url = f'http://127.0.0.1:{self.port}'
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def close(self):
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2)


def _send_sse(handler, chunks: list[bytes], status: int = 200):
    handler.send_response(status)
    handler.send_header('Content-Type', 'text/event-stream; charset=utf-8')
    handler.send_header('Cache-Control', 'no-cache')
    handler.end_headers()
    for chunk in chunks:
        handler.wfile.write(chunk)
        handler.wfile.flush()


class _Clock:
    def __init__(self, values):
        self._values = list(values)
        self._last = self._values[-1] if self._values else 0.0

    def __call__(self):
        if self._values:
            self._last = self._values.pop(0)
        return self._last


class _FakeStream:
    def __init__(self, events, *, close_raises=False, resp_close_raises=False, final_message=None):
        self._events = events
        self.closed = False
        self.resp_closed = False
        self._close_raises = close_raises
        self._resp_close_raises = resp_close_raises
        self._final_message = final_message
        self.response = SimpleNamespace(close=self._close_resp)

    def _close_resp(self):
        self.resp_closed = True
        if self._resp_close_raises:
            raise RuntimeError('resp close error')

    def close(self):
        self.closed = True
        if self._close_raises:
            raise RuntimeError('stream close error')

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
        return False

    def __iter__(self):
        for ev in self._events:
            if isinstance(ev, Exception):
                raise ev
            yield ev

    def get_final_message(self):
        if isinstance(self._final_message, Exception):
            raise self._final_message
        return self._final_message


class _FakeClient:
    def __init__(self, stream_obj, *, models_side_effect=None):
        self.calls = []
        self._stream_obj = stream_obj
        self._models_side_effect = models_side_effect
        self.messages = SimpleNamespace(stream=self._stream)
        self.beta = SimpleNamespace(messages=SimpleNamespace(stream=self._stream))
        self.models = SimpleNamespace(list=self._list_models)

    def _stream(self, **kwargs):
        self.calls.append(kwargs)
        if callable(self._stream_obj):
            return self._stream_obj(**kwargs)
        return self._stream_obj

    def _list_models(self, **kwargs):
        if self._models_side_effect is not None:
            raise self._models_side_effect
        return SimpleNamespace(data=[SimpleNamespace(id='claude-sonnet-5-5')])


def test_helpers_timeout_and_empty_tool_input():
    assert _parse_tool_input('') == {}
    assert _parse_tool_input('   ') == {}
    assert _parse_tool_input('{"a": 1}') == {'a': 1}

    t_native = httpx2.Timeout(connect=1.0, read=2.0, write=3.0, pool=4.0)
    assert _to_httpx2_timeout(t_native) is t_native

    t_httpx = httpx.Timeout(connect=5.0, read=6.0, write=7.0, pool=8.0)
    conv = _to_httpx2_timeout(t_httpx)
    assert (conv.connect, conv.read, conv.write, conv.pool) == (5.0, 6.0, 7.0, 8.0)

    t_num = _to_httpx2_timeout(15)
    assert t_num.connect == 30.0 and t_num.read == 1800.0

    t_none = _to_httpx2_timeout(None)
    assert t_none.write == 120.0 and t_none.pool == 30.0


def test_real_sdk_loopback_sse_full_block_assembly():
    """通过真实 anthropic SDK 消费本地 SSE 流：覆盖 ping、thinking、redacted_thinking、text、tool_use 与用量。"""
    sse_events = [
        _sse('message_start', {
            'type': 'message_start',
            'message': {
                'id': 'msg_1', 'type': 'message', 'role': 'assistant',
                'content': [], 'model': 'claude-3-5-sonnet-20241022',
                'stop_reason': None, 'stop_sequence': None,
                'usage': {
                    'input_tokens': 120, 'output_tokens': 0,
                    'cache_read_input_tokens': 90, 'cache_creation_input_tokens': 10,
                },
            },
        }),
        _sse('ping', {'type': 'ping'}),
        _sse('content_block_start', {
            'type': 'content_block_start', 'index': 0,
            'content_block': {'type': 'thinking', 'thinking': '初', 'signature': ''},
        }),
        _sse('content_block_delta', {
            'type': 'content_block_delta', 'index': 0,
            'delta': {'type': 'thinking_delta', 'thinking': '步思考'},
        }),
        _sse('content_block_delta', {
            'type': 'content_block_delta', 'index': 0,
            'delta': {'type': 'signature_delta', 'signature': 'sig-xyz'},
        }),
        _sse('content_block_stop', {'type': 'content_block_stop', 'index': 0}),
        _sse('content_block_start', {
            'type': 'content_block_start', 'index': 1,
            'content_block': {'type': 'redacted_thinking', 'data': 'enc-data'},
        }),
        _sse('content_block_stop', {'type': 'content_block_stop', 'index': 1}),
        _sse('content_block_start', {
            'type': 'content_block_start', 'index': 2,
            'content_block': {'type': 'text', 'text': '你'},
        }),
        _sse('content_block_delta', {
            'type': 'content_block_delta', 'index': 2,
            'delta': {'type': 'text_delta', 'text': '好世界'},
        }),
        _sse('content_block_stop', {'type': 'content_block_stop', 'index': 2}),
        _sse('content_block_start', {
            'type': 'content_block_start', 'index': 3,
            'content_block': {'type': 'tool_use', 'id': 'tu_1', 'name': 'submit', 'input': {}},
        }),
        _sse('content_block_delta', {
            'type': 'content_block_delta', 'index': 3,
            'delta': {'type': 'input_json_delta', 'partial_json': '{"ok":'},
        }),
        _sse('content_block_delta', {
            'type': 'content_block_delta', 'index': 3,
            'delta': {'type': 'input_json_delta', 'partial_json': 'true}'},
        }),
        _sse('content_block_stop', {'type': 'content_block_stop', 'index': 3}),
        _sse('message_delta', {
            'type': 'message_delta',
            'delta': {'stop_reason': 'tool_use', 'stop_sequence': None},
            'usage': {'output_tokens': 35},
        }),
        _sse('message_stop', {'type': 'message_stop'}),
    ]

    def _handler(h, _body):
        _send_sse(h, sse_events)

    srv = _LoopbackAnthropicServer(_handler)
    activities = []
    try:
        adapter = AnthropicAdapter('test-key', base_url=srv.base_url, timeout=10)
        resp = adapter.chat.completions.create(
            model='claude-3-5-sonnet-20241022',
            messages=[
                {'role': 'system', 'content': '系统指令1'},
                SimpleNamespace(role='system', content='系统指令2'),
                {'role': 'user', 'content': '请翻译'},
                {'role': 'assistant', 'content': '收到', 'tool_calls': [
                    {'id': 'prev_1', 'function': {'name': 'lookup', 'arguments': '{"q": "a"}'}}
                ]},
                {'role': 'tool', 'tool_call_id': 'prev_1', 'content': '结果'},
                SimpleNamespace(role='user', content='继续', tool_calls=[]),
            ],
            tools=[{'type': 'function', 'function': {
                'name': 'submit', 'description': '提交', 'parameters': {'type': 'object'},
            }}],
            extra_body={'thinking': {'type': 'enabled'}},
            timeout=10,
            stream=True,
            stream_options={'include_usage': True},
            _on_activity=activities.append,
        )
    finally:
        srv.close()

    assert srv.requests[0]['path'] == '/v1/messages'
    req_body = srv.requests[0]['body']
    assert 'betas' not in req_body
    assert req_body['system'] == '系统指令1\n\n系统指令2'
    assert req_body['thinking'] == {'type': 'adaptive'}

    msg = resp.choices[0].message
    assert msg.content == '你好世界'
    assert msg.tool_calls[0].id == 'tu_1'
    assert json.loads(msg.tool_calls[0].function.arguments) == {'ok': True}
    # 原始思考块与签名完整保留供多轮回传
    assert msg._anthropic_content[0] == {'type': 'thinking', 'thinking': '初步思考', 'signature': 'sig-xyz'}
    assert msg._anthropic_content[1] == {'type': 'redacted_thinking', 'data': 'enc-data'}
    # 活动事件不含签名
    assert all('sig-xyz' not in ev.get('text', '') for ev in activities)
    kinds = {ev['kind'] for ev in activities}
    assert {'thinking', 'thinking_state', 'content', 'tool'} <= kinds
    dumped = resp.model_dump()
    assert dumped['usage']['input_tokens'] == 120
    assert dumped['usage']['output_tokens'] == 35
    assert dumped['usage']['prompt_cache_hit_tokens'] == 90


def test_real_sdk_loopback_non_fallback_pre_cancelled_and_refusal():
    adapter = AnthropicAdapter('test-key', client=_FakeClient(_FakeStream([])))
    ev = threading.Event()
    ev.set()
    with pytest.raises(RequestCancelledError):
        adapter.create(model='claude-opus-5-5', messages=[{'role': 'user', 'content': 'hi'}], _cancel_event=ev)

    # 拒答响应：content 与 tool_calls 清空
    refusal_msg = SimpleNamespace(
        content=[SimpleNamespace(type='text', text='should hide'),
                 SimpleNamespace(type='tool_use', id='t1', name='submit', input={'x': 1})],
        stop_reason='refusal',
        usage={'input_tokens': 10, 'output_tokens': 2},
    )
    ref_adapter = AnthropicAdapter('test-key', client=_FakeClient(_FakeStream([], final_message=refusal_msg)))
    resp = ref_adapter.create(model='claude-opus-5-5', messages=[{'role': 'user', 'content': 'hi'}])
    assert resp.choices[0].message.content is None
    assert resp.choices[0].message.tool_calls == []
    assert resp.choices[0].finish_reason == 'refusal'


def test_stream_submission_only_previews_partial_reason():
    parts = ['{"verdicts":[{"evidence":"private","reason":"保', '留"}]}']
    events = [
        {'type': 'content_block_start', 'index': 0, 'content_block': {
            'type': 'tool_use', 'id': 't1', 'name': 'submit_verdicts', 'input': {}}},
        *[{'type': 'content_block_delta', 'index': 0,
           'delta': {'type': 'input_json_delta', 'partial_json': part}} for part in parts],
        {'type': 'message_delta', 'delta': {'stop_reason': 'tool_use'}},
        {'type': 'message_stop'},
    ]
    seen = []
    adapter = AnthropicAdapter('test-key', client=_FakeClient(_FakeStream(events)))
    response = adapter.create(model='claude-3-5-haiku-latest', messages=[{'role': 'user', 'content': 'hi'}],
                              _on_activity=seen.append)
    assert [e['preview'] for e in seen if e.get('preview')] == ['保', '保留']
    assert 'private' not in str(seen)
    assert 'private' in response.choices[0].message.tool_calls[0].function.arguments


def test_stream_dict_events_and_activity_error_ignored():
    """dict 事件流（无 content_block_start 的增量容错）与活动回调异常不影响主流程。"""
    events = [
        {'type': 'ping'},
        {'type': 'message_start', 'message': {'usage': {'input_tokens': 50, 'cache_read_input_tokens': 0}}},
        {'type': 'content_block_delta', 'index': 0, 'delta': {'type': 'thinking_delta', 'thinking': '想'}},
        {'type': 'content_block_delta', 'index': 1, 'delta': {'type': 'signature_delta', 'signature': 's1'}},
        {'type': 'content_block_delta', 'index': 2, 'delta': {'type': 'text_delta', 'text': '答'}},
        {'type': 'content_block_start', 'index': 3, 'content_block': {
            'type': 'tool_use', 'id': 't2', 'name': 'f', 'input': {'k': 'v'},
        }},
        {'type': 'message_delta', 'delta': {'stop_reason': 'end_turn'}, 'usage': {'output_tokens': 8}},
        {'type': 'message_stop'},
    ]
    stream = _FakeStream(events, close_raises=True, resp_close_raises=True)
    adapter = AnthropicAdapter('test-key', client=_FakeClient(stream))

    def _boom(_ev):
        raise RuntimeError('ui error')

    resp = adapter.create(
        model='claude-3-5-haiku-latest',
        messages=[{'role': 'user', 'content': 'hi'}],
        _on_activity=_boom,
    )
    assert resp.choices[0].message.content == '答'
    assert json.loads(resp.choices[0].message.tool_calls[0].function.arguments) == {'k': 'v'}
    assert stream.closed


def test_batch_anthropic_recovers_after_disconnect_and_early_eof(monkeypatch):
    from llm_client import LLMClient, bind_request_context
    from translator import TranslationConfig

    events = [
        {'type': 'content_block_delta', 'index': 0, 'delta': {'type': 'text_delta', 'text': '完整译文'}},
        {'type': 'message_delta', 'delta': {'stop_reason': 'end_turn'}},
    ]
    streams = iter([_FakeStream([httpx2.RemoteProtocolError('closed')]),
                    _FakeStream(events), _FakeStream(events + [{'type': 'message_stop'}])])
    sdk = _FakeClient(lambda **kw: next(streams))
    llm = LLMClient(TranslationConfig(
        api_key='test-key', provider='anthropic', model='claude-sonnet-4-5',
        api_base='https://api.anthropic.com'))
    llm.client = AnthropicAdapter('test-key', client=sdk)
    monkeypatch.setattr(time, 'sleep', lambda seconds: None)
    with bind_request_context(extra={'retry_stream_disconnect': True}):
        result = llm.chat_completion([{'role': 'user', 'content': 'hi'}], task_type='ui')
    assert result == '完整译文'
    assert len(sdk.calls) == 3


def test_stream_premature_eof_and_broken_tool_json_vs_max_tokens():
    # 缺少 message_stop
    stream_eof = _FakeStream([
        {'type': 'content_block_delta', 'index': 0, 'delta': {'type': 'text_delta', 'text': '半'}},
    ])
    adapter_eof = AnthropicAdapter('test-key', client=_FakeClient(stream_eof))
    with pytest.raises(StreamInterruptedError) as exc_info:
        adapter_eof.create(model='claude-3-5-haiku-latest', messages=[{'role': 'user', 'content': 'hi'}])
    assert exc_info.value.phase == 'eof'
    assert exc_info.value.partial_received is True

    # 工具 JSON 不完整且非 max_tokens -> StreamInterruptedError
    bad_json_events = [
        {'type': 'content_block_start', 'index': 0, 'content_block': {
            'type': 'tool_use', 'id': 't3', 'name': 'submit', 'input': {},
        }},
        {'type': 'content_block_delta', 'index': 0, 'delta': {'type': 'input_json_delta', 'partial_json': '{"a":'}},
        {'type': 'message_delta', 'delta': {'stop_reason': 'tool_use'}},
        {'type': 'message_stop'},
    ]
    adapter_bad = AnthropicAdapter('test-key', client=_FakeClient(_FakeStream(bad_json_events)))
    with pytest.raises(StreamInterruptedError) as exc_bad:
        adapter_bad.create(model='claude-3-5-haiku-latest', messages=[{'role': 'user', 'content': 'hi'}])
    assert exc_bad.value.phase == 'tool_json'
    assert not exc_bad.value.stream_disconnected

    # 工具 JSON 不完整但 stop_reason='max_tokens' -> OutputTruncatedError（不崩在 json.loads）
    trunc_events = [
        {'type': 'content_block_start', 'index': 0, 'content_block': {
            'type': 'tool_use', 'id': 't4', 'name': 'submit', 'input': {},
        }},
        {'type': 'content_block_delta', 'index': 0, 'delta': {'type': 'input_json_delta', 'partial_json': '{"a":'}},
        {'type': 'message_delta', 'delta': {'stop_reason': 'max_tokens'}},
        {'type': 'message_stop'},
    ]
    adapter_trunc = AnthropicAdapter('test-key', client=_FakeClient(_FakeStream(trunc_events)))
    with pytest.raises(OutputTruncatedError) as exc_trunc:
        adapter_trunc.create(model='claude-3-5-haiku-latest', messages=[{'role': 'user', 'content': 'hi'}])
    assert exc_trunc.value.finish_reason == 'max_tokens'
    assert json.loads(exc_trunc.value.partial_message.tool_calls[0].function.arguments) == {}


def test_stream_first_token_timeout_idle_timeout_and_cancel_mid_stream():
    # 首包超时
    adapter_ft = AnthropicAdapter('test-key', client=_FakeClient(_FakeStream([{'type': 'ping'}])))
    with pytest.raises(StreamInterruptedError) as exc_ft:
        adapter_ft.create(
            model='claude-3-5-haiku-latest',
            messages=[{'role': 'user', 'content': 'hi'}],
            _clock=_Clock([0.0, 10.0, 10.0]),
            _first_token_timeout=5.0,
            _idle_timeout=10.0,
        )
    assert exc_ft.value.phase == 'first_token'

    # 空闲超时：ping 不刷新空闲时间
    adapter_idle = AnthropicAdapter('test-key', client=_FakeClient(_FakeStream([
        {'type': 'content_block_delta', 'index': 0, 'delta': {'type': 'text_delta', 'text': 'a'}},
        {'type': 'ping'},
        {'type': 'ping'},
    ])))
    with pytest.raises(StreamInterruptedError) as exc_idle:
        adapter_idle.create(
            model='claude-3-5-haiku-latest',
            messages=[{'role': 'user', 'content': 'hi'}],
            _clock=_Clock([0.0, 1.0, 2.0, 3.0, 20.0]),
            _first_token_timeout=10.0,
            _idle_timeout=5.0,
        )
    assert exc_idle.value.phase == 'idle'
    assert exc_idle.value.partial_received is True

    # 流消费中途取消
    ev = threading.Event()

    def _cancel_gen():
        yield {'type': 'content_block_delta', 'index': 0, 'delta': {'type': 'text_delta', 'text': 'a'}}
        ev.set()
        yield {'type': 'content_block_delta', 'index': 0, 'delta': {'type': 'text_delta', 'text': 'b'}}

    adapter_c = AnthropicAdapter('test-key', client=_FakeClient(_FakeStream(_cancel_gen())))
    with pytest.raises(RequestCancelledError):
        adapter_c.create(
            model='claude-3-5-haiku-latest',
            messages=[{'role': 'user', 'content': 'hi'}],
            _cancel_event=ev,
        )


def test_stream_errors_classification_and_list_models():
    req = httpx.Request('POST', 'https://api.anthropic.com/v1/messages')

    # APITimeoutError -> StreamInterruptedError（无法确认未送达）
    timeout_err = anthropic.APITimeoutError(request=req)
    adapter_to = AnthropicAdapter('test-key', client=_FakeClient(_FakeStream([timeout_err])))
    with pytest.raises(StreamInterruptedError):
        adapter_to.create(model='claude-3-5-haiku-latest', messages=[{'role': 'user', 'content': 'hi'}])

    # APIConnectionError -> StreamInterruptedError
    conn_err = anthropic.APIConnectionError(message='reset', request=req)
    adapter_conn = AnthropicAdapter('test-key', client=_FakeClient(_FakeStream([conn_err])))
    with pytest.raises(StreamInterruptedError):
        adapter_conn.create(model='claude-3-5-haiku-latest', messages=[{'role': 'user', 'content': 'hi'}])

    # 已进入流后的普通异常 -> StreamInterruptedError
    adapter_mid = AnthropicAdapter('test-key', client=_FakeClient(_FakeStream([RuntimeError('broken pipe')])))
    with pytest.raises(StreamInterruptedError):
        adapter_mid.create(model='claude-3-5-haiku-latest', messages=[{'role': 'user', 'content': 'hi'}])

    # FatalAPIError 直接透传
    adapter_fatal = AnthropicAdapter('test-key', client=_FakeClient(_FakeStream([FatalAPIError(401, 'bad key')])))
    with pytest.raises(FatalAPIError):
        adapter_fatal.create(model='claude-3-5-haiku-latest', messages=[{'role': 'user', 'content': 'hi'}])

    # list_models 超时与连接异常
    with pytest.raises(TimeoutError):
        AnthropicAdapter(
            'test-key',
            client=_FakeClient(_FakeStream([]), models_side_effect=anthropic.APITimeoutError(request=req)),
        ).list_models()

    with pytest.raises(ConnectionError):
        AnthropicAdapter(
            'test-key',
            client=_FakeClient(_FakeStream([]), models_side_effect=anthropic.APIConnectionError(message='down', request=req)),
        ).list_models()


def test_abort_cancel_and_pre_send_network_classification():
    """补齐取消后关闭流与响应、进入流后立即取消、预发送建连/超时分类分支。"""
    req = httpx.Request('POST', 'https://api.anthropic.com/v1/messages')

    # 1) 取消时 _close_stream 同时关闭 stream.close() 与 stream.response.close() 并吞掉异常
    ev = threading.Event()
    stream_cancel = _FakeStream(
        [{'type': 'content_block_delta', 'index': 0, 'delta': {'type': 'text_delta', 'text': 'a'}}],
        close_raises=True, resp_close_raises=True,
    )

    def _enter_then_cancel(**_kw):
        ev.set()
        return stream_cancel

    adapter_c = AnthropicAdapter('test-key', client=_FakeClient(_enter_then_cancel))
    with pytest.raises(RequestCancelledError):
        adapter_c.create(
            model='claude-3-5-haiku-latest',
            messages=[{'role': 'user', 'content': 'hi'}],
            _cancel_event=ev,
        )
    assert stream_cancel.closed and stream_cancel.resp_closed

    # 2) APITimeoutError / APIConnectionError 预发送分类 -> TimeoutError / ConnectionError
    ct = anthropic.APITimeoutError(request=req)
    ct.__cause__ = httpx.ConnectTimeout('connect timeout')
    adapter_ct = AnthropicAdapter('test-key', client=_FakeClient(_FakeStream([ct])))
    with pytest.raises(TimeoutError):
        adapter_ct.create(model='claude-3-5-haiku-latest', messages=[{'role': 'user', 'content': 'hi'}])

    ce = anthropic.APIConnectionError(message='refused', request=req)
    ce.__cause__ = httpx.ConnectError('refused')
    adapter_ce = AnthropicAdapter('test-key', client=_FakeClient(_FakeStream([ce])))
    with pytest.raises(ConnectionError):
        adapter_ce.create(model='claude-3-5-haiku-latest', messages=[{'role': 'user', 'content': 'hi'}])

    # 3) 取消标志已置位时遇到 APITimeoutError / APIConnectionError / 普通异常均映射为 RequestCancelledError
    for err in (
        anthropic.APITimeoutError(request=req),
        anthropic.APIConnectionError(message='drop', request=req),
        RuntimeError('aborted'),
    ):
        ev_err = threading.Event()

        def _gen(e=err, event=ev_err):
            event.set()
            raise e
            yield

        adapter_e = AnthropicAdapter('test-key', client=_FakeClient(_FakeStream(_gen())))
        with pytest.raises(RequestCancelledError):
            adapter_e.create(
                model='claude-3-5-haiku-latest',
                messages=[{'role': 'user', 'content': 'hi'}],
                _cancel_event=ev_err,
            )

    # 4) message_start 无 usage、message_delta 无 stop_reason/usage
    minimal_events = [
        {'type': 'message_start', 'message': {}},
        {'type': 'content_block_delta', 'index': 0, 'delta': {'type': 'text_delta', 'text': 'ok'}},
        {'type': 'message_delta', 'delta': {}},
        {'type': 'message_delta', 'delta': {'stop_reason': 'end_turn'}},
        {'type': 'message_stop'},
    ]
    adapter_min = AnthropicAdapter('test-key', client=_FakeClient(_FakeStream(minimal_events)))
    resp = adapter_min.create(model='claude-3-5-haiku-latest', messages=[{'role': 'user', 'content': 'hi'}])
    assert resp.choices[0].message.content == 'ok'
    assert resp.model_dump()['usage'] == {}
