"""Anthropic 官方 SDK 与现有多供应商调用链之间的协议适配（支持流式、超时、取消与活动事件）。"""
import json
import threading
import time
from types import SimpleNamespace
from typing import Callable, Optional

import anthropic


def _parse_tool_input(raw_json: str):
    if not raw_json or not raw_json.strip():
        return {}
    return json.loads(raw_json)


def _to_httpx2_timeout(timeout):
    import httpx2
    if isinstance(timeout, httpx2.Timeout):
        return timeout
    if timeout is not None and all(
        hasattr(timeout, k) for k in ('connect', 'read', 'write', 'pool')
    ):
        return httpx2.Timeout(
            connect=timeout.connect, read=timeout.read,
            write=timeout.write, pool=timeout.pool,
        )
    if isinstance(timeout, (int, float)):
        return httpx2.Timeout(connect=30.0, write=120.0, read=1800.0, pool=30.0)
    return httpx2.Timeout(connect=30.0, write=120.0, read=1800.0, pool=30.0)


class AnthropicAdapter:
    """把 OpenAI 风格请求/响应映射到 Anthropic Messages SDK（流式消费）。"""

    def __init__(self, api_key: str, base_url='https://api.anthropic.com',
                 timeout=20, client=None):
        self._models_timeout = timeout if isinstance(timeout, (int, float)) else 30.0
        http_timeout = _to_httpx2_timeout(timeout)
        from llm_client import check_generation_request, install_cancelable_backend
        self._client = client or anthropic.Anthropic(
            api_key=api_key, base_url=base_url, max_retries=0,
            timeout=http_timeout,
            http_client=anthropic.DefaultHttpxClient(follow_redirects=False,
                event_hooks={'request': [check_generation_request]}))
        install_cancelable_backend(getattr(self._client, '_client', None))
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        from llm_client import (
            _RequestAbortHandle, _call_with_abort_monitor,
            _classify_network_error, _is_stream_disconnect, _start_lifecycle_monitor,
            FIRST_TOKEN_TIMEOUT, IDLE_TIMEOUT, RequestCancelledError,
            StreamInterruptedError,
        )

        cancel_event: Optional[threading.Event] = kwargs.pop('_cancel_event', None)
        on_activity: Optional[Callable[[dict], None]] = kwargs.pop('_on_activity', None)
        measurement = kwargs.pop('_measurement', {})
        before_transport = kwargs.pop('_before_transport', None)
        defer_finish = kwargs.pop('_defer_finish', None)
        clock: Callable[[], float] = kwargs.pop('_clock', time.monotonic)
        first_timeout: float = kwargs.pop('_first_token_timeout', FIRST_TOKEN_TIMEOUT)
        idle_timeout: float = kwargs.pop('_idle_timeout', IDLE_TIMEOUT)
        # 内部控制参数不透传给 SDK
        kwargs.pop('stream', None)
        kwargs.pop('stream_options', None)

        if cancel_event is not None and cancel_event.is_set():
            raise RequestCancelledError('请求已取消')

        model = kwargs.get('model') or 'claude-opus-5-5'
        params = self._request_params(kwargs)
        # Opus/Sonnet 5.5 使用官方服务端拒答回退；其他模型走普通流式接口。
        use_fallback = model in ('claude-opus-5-5', 'claude-sonnet-5-5')
        messages_api = self._client.beta.messages if use_fallback else self._client.messages
        if use_fallback:
            params['betas'] = ['server-side-fallback-2026-07-01']
            params['fallbacks'] = 'default'

        attempt_started = clock()
        first_meaningful_at = None
        received_meaningful = False
        active_stream = None

        def _close_stream():
            s = active_stream
            if s is None:
                return
            for method_name in ('close',):
                fn = getattr(s, method_name, None)
                if callable(fn):
                    try:
                        fn()
                    except Exception:
                        pass
            resp = getattr(s, 'response', None)
            if resp is not None:
                close_resp = getattr(resp, 'close', None)
                if callable(close_resp):
                    try:
                        close_resp()
                    except Exception:
                        pass

        def _emit(kind: str, text: str = '', **extra):
            if handle.aborted or not on_activity:
                return
            try:
                payload = {'kind': kind, 'text': text, **extra}
                on_activity(payload)
            except Exception:
                pass

        handle = _RequestAbortHandle(attempt_started)
        handle.register_closer(_close_stream)
        monitor_stop = _start_lifecycle_monitor(
            handle, cancel_event=cancel_event, clock=clock,
            attempt_started=attempt_started,
            first_timeout=first_timeout, idle_timeout=idle_timeout,
        )

        entered = False

        def exchange():
            nonlocal entered, active_stream, first_meaningful_at, received_meaningful
            cm = messages_api.stream(**params)
            handle.raise_if_aborted()
            if before_transport:
                before_transport()
            stream = cm.__enter__()
            entered = True
            active_stream = stream
            try:
                measurement['status'] = getattr(getattr(stream, 'response', None), 'status_code', 200)
                handle.raise_if_aborted()
                if cancel_event is not None and cancel_event.is_set():
                    handle.abort('cancelled', '请求已取消')
                    handle.raise_if_aborted()
                if hasattr(stream, '__iter__'):
                    message, received_meaningful, first_meaningful_at = self._consume_stream(
                        stream, cancel_event=cancel_event, clock=clock,
                        attempt_started=attempt_started,
                        first_timeout=first_timeout, idle_timeout=idle_timeout,
                        on_emit=_emit, close_stream=_close_stream,
                        abort_handle=handle, measurement=measurement,
                    )
                else:
                    message = stream.get_final_message()
                    first_meaningful_at = clock()
                return message
            finally:
                try:
                    cm.__exit__(None, None, None)
                except Exception:
                    pass
                active_stream = None

        try:
            message = _call_with_abort_monitor(
                exchange, handle, defer_finish=defer_finish, monitored=True,
                cancel_event=cancel_event, clock=clock,
                attempt_started=attempt_started, first_timeout=first_timeout,
            )
            if cancel_event is not None and cancel_event.is_set():
                raise RequestCancelledError('请求已取消')
        except RequestCancelledError:
            raise
        except StreamInterruptedError:
            raise
        except anthropic.APITimeoutError as e:
            handle.raise_if_aborted()
            if cancel_event is not None and cancel_event.is_set():
                raise RequestCancelledError('请求已取消') from e
            can_retry, cls_reason = _classify_network_error(
                e, request_sent=handle.request_sent)
            if can_retry and not (received_meaningful or handle.received_meaningful):
                raise TimeoutError(str(e)) from e
            raise StreamInterruptedError(
                f'{cls_reason}，已停止自动重试：{e}',
                partial_received=received_meaningful or handle.received_meaningful,
                server_state_unknown=True,
                phase='idle' if (received_meaningful or handle.received_meaningful) else 'first_token',
            ) from e
        except anthropic.APIConnectionError as e:
            handle.raise_if_aborted()
            if cancel_event is not None and cancel_event.is_set():
                raise RequestCancelledError('请求已取消') from e
            can_retry, cls_reason = _classify_network_error(
                e, request_sent=handle.request_sent)
            if can_retry and not (received_meaningful or handle.received_meaningful):
                raise ConnectionError(str(e)) from e
            raise StreamInterruptedError(
                f'{cls_reason}：{e}',
                stream_disconnected=entered and _is_stream_disconnect(e),
                partial_received=received_meaningful or handle.received_meaningful,
                server_state_unknown=True,
                phase='stream' if (received_meaningful or handle.received_meaningful) else 'connection',
            ) from e
        except Exception as e:
            handle.raise_if_aborted()
            if cancel_event is not None and cancel_event.is_set():
                raise RequestCancelledError('请求已取消') from e
            from llm_client import FatalAPIError
            if entered and not isinstance(e, FatalAPIError):
                got_partial = received_meaningful or handle.received_meaningful
                raise StreamInterruptedError(
                    f'流式响应中断：{e}',
                    stream_disconnected=_is_stream_disconnect(e),
                    partial_received=got_partial,
                    server_state_unknown=True,
                    phase='stream' if got_partial else 'first_token',
                ) from e
            raise
        finally:
            monitor_stop.set()
            handle.unregister_closer(_close_stream)

        ttfb_ms = (
            int((first_meaningful_at - attempt_started) * 1000)
            if first_meaningful_at is not None else None
        )
        return self._response(message, ttfb_ms=ttfb_ms)

    def _consume_stream(self, stream, *, cancel_event, clock, attempt_started,
                        first_timeout, idle_timeout, on_emit, close_stream,
                        abort_handle=None, measurement=None):
        """逐事件消费 Anthropic SSE 流，组装文本/思考/签名/工具调用与用量。"""
        from llm_client import (RequestCancelledError, StreamInterruptedError,
                                _get_field, get_request_context, stream_tool_preview)

        if measurement is None:
            measurement = {}
        blocks: dict[int, dict] = {}
        if partial_tools := get_request_context().get('capture_tools'):
            partial_tools(blocks)
        stop_reason = None
        saw_message_stop = False
        usage_in = None
        usage_out = None
        cache_read = None
        cache_create = None

        first_meaningful_at = None
        last_meaningful_at = attempt_started
        received_meaningful = False

        def _check_deadlines():
            nonlocal last_meaningful_at
            if abort_handle is not None:
                abort_handle.raise_if_aborted()
            now = clock()
            if cancel_event is not None and cancel_event.is_set():
                close_stream()
                raise RequestCancelledError('请求已取消')
            if not received_meaningful:
                if first_timeout and (now - attempt_started) > first_timeout:
                    close_stream()
                    raise StreamInterruptedError(
                        f'等待模型首次响应超时（已等待 {int(now - attempt_started)} 秒，服务端状态未知）',
                        partial_received=False, server_state_unknown=True, phase='first_token',
                    )
            else:
                if idle_timeout and (now - last_meaningful_at) > idle_timeout:
                    close_stream()
                    raise StreamInterruptedError(
                        f'模型流式响应空闲超时（已空闲 {int(now - last_meaningful_at)} 秒，已收到部分输出）',
                        partial_received=True, server_state_unknown=True, phase='idle',
                    )

        def _mark_meaningful():
            nonlocal received_meaningful, first_meaningful_at, last_meaningful_at
            now = clock()
            if not received_meaningful:
                received_meaningful = True
                first_meaningful_at = now
                measurement['ttfb_ms'] = int((now - attempt_started) * 1000)
            last_meaningful_at = now
            if abort_handle is not None:
                abort_handle.mark_meaningful(now)

        for event in stream:
            ev_type = _get_field(event, 'type', '')
            if (abort_handle is not None and ev_type == 'message_delta'
                    and _get_field(_get_field(event, 'delta'), 'stop_reason')):
                # 末片补齐起始事件中的计量。已中止时不处理译文，也不再读取下一片。
                abort_handle.late_usage = dict(
                    input_tokens=usage_in, cache_read_input_tokens=cache_read,
                    cache_creation_input_tokens=cache_create,
                    output_tokens=_get_field(_get_field(event, 'usage'), 'output_tokens'))
            _check_deadlines()

            if ev_type == 'error':
                raise StreamInterruptedError('Anthropic 响应流返回错误，服务端状态未知',
                                             partial_received=received_meaningful)

            if ev_type == 'ping':
                # 心跳不刷新有效内容空闲计时，仅维持连接状态
                on_emit('heartbeat', '')
                continue

            if ev_type == 'message_start':
                msg = getattr(event, 'message', None) or (
                    event.get('message') if isinstance(event, dict) else None)
                u = getattr(msg, 'usage', None) or (
                    msg.get('usage') if isinstance(msg, dict) else None)
                if u is not None:
                    def value(key):
                        return u.get(key) if isinstance(u, dict) else getattr(u, key, None)
                    usage_in = value('input_tokens')
                    cache_read = value('cache_read_input_tokens')
                    cache_create = value('cache_creation_input_tokens')
                    measurement['usage'] = dict(input_tokens=usage_in, cache_read_input_tokens=cache_read,
                                                cache_creation_input_tokens=cache_create)
                continue

            if ev_type == 'content_block_start':
                idx = getattr(event, 'index', None)
                if idx is None and isinstance(event, dict):
                    idx = event.get('index', len(blocks))
                cb = getattr(event, 'content_block', None) or (
                    event.get('content_block') if isinstance(event, dict) else None)
                cb_type = getattr(cb, 'type', None) or (
                    cb.get('type') if isinstance(cb, dict) else '')
                if cb_type == 'text':
                    initial = getattr(cb, 'text', '') or (cb.get('text', '') if isinstance(cb, dict) else '')
                    blocks[idx] = {'type': 'text', 'text': initial}
                    if initial:
                        _mark_meaningful()
                        if initial.strip():
                            measurement.setdefault('first_text_ms', int((last_meaningful_at - attempt_started) * 1000))
                        on_emit('content', initial)
                elif cb_type == 'thinking':
                    initial = getattr(cb, 'thinking', '') or (cb.get('thinking', '') if isinstance(cb, dict) else '')
                    sig = getattr(cb, 'signature', '') or (cb.get('signature', '') if isinstance(cb, dict) else '')
                    blocks[idx] = {'type': 'thinking', 'thinking': initial, 'signature': sig}
                    if initial:
                        _mark_meaningful()
                        on_emit('thinking', initial)
                elif cb_type == 'redacted_thinking':
                    data = getattr(cb, 'data', '') or (cb.get('data', '') if isinstance(cb, dict) else '')
                    blocks[idx] = {'type': 'redacted_thinking', 'data': data}
                    _mark_meaningful()
                    on_emit('thinking_state', '')
                elif cb_type == 'tool_use':
                    tid = getattr(cb, 'id', '') or (cb.get('id', '') if isinstance(cb, dict) else '')
                    tname = getattr(cb, 'name', '') or (cb.get('name', '') if isinstance(cb, dict) else '')
                    tinput = getattr(cb, 'input', None) if not isinstance(cb, dict) else cb.get('input')
                    blocks[idx] = {
                        'type': 'tool_use', 'id': tid, 'name': tname,
                        'input': tinput if isinstance(tinput, dict) and tinput else None,
                        'partial_json': '',
                    }
                    _mark_meaningful()
                    on_emit('tool', tname, tool_name=tname)
                continue

            if ev_type == 'content_block_delta':
                idx = getattr(event, 'index', None)
                if idx is None and isinstance(event, dict):
                    idx = event.get('index', 0)
                delta = getattr(event, 'delta', None) or (
                    event.get('delta') if isinstance(event, dict) else None)
                d_type = getattr(delta, 'type', None) or (
                    delta.get('type') if isinstance(delta, dict) else '')
                blk = blocks.get(idx)
                if d_type == 'text_delta':
                    piece = getattr(delta, 'text', '') or (delta.get('text', '') if isinstance(delta, dict) else '')
                    if blk is None:
                        blk = blocks[idx] = {'type': 'text', 'text': ''}
                    blk['text'] += piece
                    if piece:
                        _mark_meaningful()
                        if piece.strip():
                            measurement.setdefault('first_text_ms', int((last_meaningful_at - attempt_started) * 1000))
                        on_emit('content', piece)
                elif d_type == 'thinking_delta':
                    piece = getattr(delta, 'thinking', '') or (delta.get('thinking', '') if isinstance(delta, dict) else '')
                    if blk is None:
                        blk = blocks[idx] = {'type': 'thinking', 'thinking': '', 'signature': ''}
                    blk['thinking'] += piece
                    if piece:
                        _mark_meaningful()
                        on_emit('thinking', piece)
                elif d_type == 'signature_delta':
                    sig = getattr(delta, 'signature', '') or (delta.get('signature', '') if isinstance(delta, dict) else '')
                    if blk is None:
                        blk = blocks[idx] = {'type': 'thinking', 'thinking': '', 'signature': ''}
                    blk['signature'] = (blk.get('signature') or '') + sig
                    # 签名属于协议校验字段，严禁输出到活动预览
                elif d_type == 'input_json_delta':
                    piece = getattr(delta, 'partial_json', '') or (delta.get('partial_json', '') if isinstance(delta, dict) else '')
                    if blk is not None:
                        blk['partial_json'] = blk.get('partial_json', '') + piece
                        if piece:
                            _mark_meaningful()
                            name = blk.get('name', '')
                            on_emit('tool', name, tool_name=name,
                                    preview=stream_tool_preview(name, blk['partial_json']))
                continue

            if ev_type == 'message_delta':
                delta = getattr(event, 'delta', None) or (
                    event.get('delta') if isinstance(event, dict) else None)
                sr = getattr(delta, 'stop_reason', None) or (
                    delta.get('stop_reason') if isinstance(delta, dict) else None)
                if sr:
                    stop_reason = sr
                    measurement['finish_reason'] = sr
                u = getattr(event, 'usage', None) or (
                    event.get('usage') if isinstance(event, dict) else None)
                if u is not None:
                    out_val = getattr(u, 'output_tokens', None)
                    if out_val is None and isinstance(u, dict):
                        out_val = u.get('output_tokens')
                    if out_val is not None:
                        usage_out = int(out_val)
                        measurement.setdefault('usage', {})['output_tokens'] = usage_out
                continue

            if ev_type == 'message_stop':
                saw_message_stop = True
                continue

        _check_deadlines()

        # 若 SDK 流本身可提供 get_final_message 且事件流为空（仅测试桩），使用 SDK 完整消息对象
        if hasattr(stream, 'get_final_message') and not blocks and not saw_message_stop and not stop_reason:
            return stream.get_final_message(), received_meaningful, first_meaningful_at

        # 严格校验 Anthropic SSE 正常结束事件（message_stop 与 stop_reason）
        if not saw_message_stop or not stop_reason:
            raise StreamInterruptedError(
                f'Anthropic 流式响应提前结束（message_stop={saw_message_stop}, stop_reason={stop_reason!r}，服务端状态未知）',
                stream_disconnected=not saw_message_stop,
                partial_received=received_meaningful, server_state_unknown=True, phase='eof',
            )

        # 组装最终消息对象（保留 thinking + signature + redacted_thinking 供多轮回传）
        assembled_blocks = []
        raw_anthropic_blocks = []
        for idx in sorted(blocks):
            blk = blocks[idx]
            btype = blk['type']
            if btype == 'text':
                assembled_blocks.append(SimpleNamespace(type='text', text=blk['text']))
                raw_anthropic_blocks.append({'type': 'text', 'text': blk['text']})
            elif btype == 'thinking':
                assembled_blocks.append(SimpleNamespace(
                    type='thinking', thinking=blk['thinking'], signature=blk.get('signature', '')))
                raw_blk = {'type': 'thinking', 'thinking': blk['thinking']}
                if blk.get('signature'):
                    raw_blk['signature'] = blk['signature']
                raw_anthropic_blocks.append(raw_blk)
            elif btype == 'redacted_thinking':
                assembled_blocks.append(SimpleNamespace(
                    type='redacted_thinking', data=blk.get('data', '')))
                raw_anthropic_blocks.append({
                    'type': 'redacted_thinking', 'data': blk.get('data', '')})
            elif btype == 'tool_use':
                if blk.get('partial_json'):
                    try:
                        parsed_input = _parse_tool_input(blk['partial_json'])
                    except json.JSONDecodeError as e:
                        if stop_reason == 'max_tokens':
                            parsed_input = {}
                        else:
                            raise StreamInterruptedError(
                                f'工具 {blk.get("name", "")} 参数 JSON 在流式传输中不完整：{e}',
                                partial_received=True, server_state_unknown=True, phase='tool_json',
                            ) from e
                else:
                    parsed_input = blk.get('input') or {}
                assembled_blocks.append(SimpleNamespace(
                    type='tool_use', id=blk['id'], name=blk['name'], input=parsed_input))
                raw_anthropic_blocks.append({
                    'type': 'tool_use', 'id': blk['id'], 'name': blk['name'],
                    'input': parsed_input,
                })

        usage_obj = SimpleNamespace(
            input_tokens=usage_in,
            output_tokens=usage_out,
            cache_read_input_tokens=cache_read,
            cache_creation_input_tokens=cache_create,
        )
        msg_obj = SimpleNamespace(
            content=assembled_blocks,
            _raw_blocks=raw_anthropic_blocks,
            stop_reason=stop_reason,
            usage=usage_obj,
        )
        return msg_obj, received_meaningful, first_meaningful_at

    def list_models(self) -> list[str]:
        try:
            result = self._client.models.list(
                lifecycle=['active'], limit=1000,
                timeout=self._models_timeout)
        except anthropic.APITimeoutError as e:
            raise TimeoutError(str(e)) from e
        except anthropic.APIConnectionError as e:
            raise ConnectionError(str(e)) from e
        return sorted({m.id for m in result.data if getattr(m, 'id', '')})

    def _request_params(self, kwargs: dict) -> dict:
        system_parts = []
        messages = []
        for message in kwargs.get('messages') or []:
            role = message.get('role') if isinstance(message, dict) else getattr(message, 'role', '')
            if role == 'system':
                content = message.get('content') if isinstance(message, dict) else getattr(message, 'content', '')
                if content:
                    system_parts.append(str(content))
            else:
                messages.append(self._convert_message(message))

        params = {
            'model': kwargs.get('model') or 'claude-opus-5-5',
            'max_tokens': kwargs.get('max_tokens') or 16000,
            'messages': messages,
        }
        if system_parts:
            params['system'] = '\n\n'.join(system_parts)
            if kwargs.get('_cache_prefix'):
                blocks = list(kwargs['_cache_prefix'])
                if len(system_parts) > 1:
                    blocks.append({'type': 'text', 'text': '\n\n' + '\n\n'.join(system_parts[1:])})
                params['system'] = blocks
        if kwargs.get('timeout') is not None:
            params['timeout'] = _to_httpx2_timeout(kwargs['timeout'])
        tools = []
        for item in kwargs.get('tools') or []:
            function = item.get('function', {})
            tools.append({
                'name': function.get('name', ''),
                'description': function.get('description', ''),
                'input_schema': function.get('parameters', {}),
                'eager_input_streaming': True,
            })
        if tools:
            params['tools'] = tools
            # 当前 Claude 模型不强制调用工具，由提示词与 schema 引导。
            params['tool_choice'] = {'type': 'auto'}
        thinking = (kwargs.get('extra_body') or {}).get('thinking')
        if isinstance(thinking, dict) and thinking.get('type') == 'enabled':
            params['thinking'] = {'type': 'adaptive'}
        # temperature/top_p/top_k 在当前 Messages API 上会被拒绝，不转发。
        return params

    def _convert_message(self, message) -> dict:
        if not isinstance(message, dict):
            raw = getattr(message, '_anthropic_content', None)
            if raw is not None:
                return {'role': 'assistant', 'content': raw}
            message = {
                'role': getattr(message, 'role', 'user'),
                'content': getattr(message, 'content', ''),
                'tool_calls': getattr(message, 'tool_calls', []),
            }

        role = message.get('role', 'user')
        if role == 'tool':
            return {
                'role': 'user',
                'content': [{
                    'type': 'tool_result',
                    'tool_use_id': message.get('tool_call_id', ''),
                    'content': message.get('content', ''),
                }],
            }
        if role == 'assistant' and message.get('tool_calls'):
            blocks = []
            if message.get('content'):
                blocks.append({'type': 'text', 'text': message['content']})
            for call in message['tool_calls']:
                function = call.get('function', {})
                arguments = function.get('arguments', '{}')
                blocks.append({
                    'type': 'tool_use', 'id': call.get('id', ''),
                    'name': function.get('name', ''),
                    'input': json.loads(arguments) if isinstance(arguments, str) else arguments,
                })
            return {'role': 'assistant', 'content': blocks}
        return {'role': role, 'content': message.get('content', '')}

    def _response(self, message, *, ttfb_ms: Optional[int] = None):
        stop_reason = getattr(message, 'stop_reason', None)
        refused = stop_reason == 'refusal'
        text = None if refused else ''.join(
            block.text for block in message.content
            if getattr(block, 'type', '') == 'text')
        calls = []
        if not refused:
            for block in message.content:
                if getattr(block, 'type', '') != 'tool_use':
                    continue
                calls.append(SimpleNamespace(
                    id=block.id, type='function',
                    function=SimpleNamespace(
                        name=block.name,
                        arguments=json.dumps(block.input, ensure_ascii=False),
                    )))
        raw_content = getattr(message, '_raw_blocks', None)
        if raw_content is None:
            raw_content = message.content
        view = SimpleNamespace(
            role='assistant', content=text, tool_calls=calls,
            _anthropic_content=raw_content,
            finish_reason=stop_reason,
        )
        usage = getattr(message, 'usage', None)
        counts = {
            key: getattr(usage, key, None) if not isinstance(usage, dict) else usage.get(key)
            for key in ('input_tokens', 'output_tokens', 'cache_read_input_tokens',
                        'cache_creation_input_tokens')
        }
        usage_dict = {key: value for key, value in counts.items() if value is not None}
        from usage_accounting import normalized
        tokens = normalized(usage_dict)
        for field, key in [('prompt_tokens', 'input'), ('completion_tokens', 'output'),
                           ('prompt_cache_hit_tokens', 'hit'), ('prompt_cache_miss_tokens', 'miss')]:
            if tokens[key] is not None:
                usage_dict[field] = tokens[key]

        if stop_reason == 'max_tokens':
            from llm_client import OutputTruncatedError
            raise OutputTruncatedError(
                'Claude 输出达到 max_tokens，工具调用可能被截断，请调大该值或拆小批次后重试',
                partial_message=view, finish_reason='max_tokens', usage=usage_dict,
            )

        def model_dump():
            serialized_calls = []
            for call in calls:
                serialized_calls.append({
                    'id': call.id, 'type': 'function',
                    'function': {
                        'name': call.function.name,
                        'arguments': call.function.arguments,
                    },
                })
            message_payload = {
                'role': 'assistant', 'content': text,
                'tool_calls': serialized_calls,
            }
            return {
                'choices': [{'message': message_payload, 'finish_reason': stop_reason}],
                'usage': dict(usage_dict),
            }

        return SimpleNamespace(
            choices=[SimpleNamespace(message=view, finish_reason=stop_reason)],
            model_dump=model_dump,
            _ttfb_ms=ttfb_ms,
        )
