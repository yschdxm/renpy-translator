"""统一 AI 请求层（OpenAI 兼容 + Anthropic 协议适配）

职责：
- 两条路径均默认流式消费，向上返回完整文本或完整 message
- 独立连接 / 写入 / 首次有效响应 / 空闲超时（单调时钟），不设固定总时长上限
- 区分传输心跳与模型有效进展，向上发射隔离的实时活动事件（思考文本严禁进入正文/JSON/工具参数）
- 响应 cancel_event：中止排队、退避、工具循环，并主动关闭底层响应流
- 统一重试预算（最多 3 次，遵从 Retry-After），收到部分输出后禁止无条件整批重发
- 仅在接口明确不支持流式且请求尚未产生输出时回退非流式并缓存兼容状态
"""

import contextvars
import email.utils
import json
import re
import socket
import threading
import time
import uuid
from contextlib import contextmanager
from copy import copy
from datetime import datetime
from functools import partial
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Callable, Optional

from provider_presets import cache_provider, resolve_provider, thinking_extra_body

if TYPE_CHECKING:
    from openai import OpenAI


# ---- 超时默认常量（秒，单调时钟） ----
CONNECT_TIMEOUT = 30.0
WRITE_TIMEOUT = 120.0
FIRST_TOKEN_TIMEOUT = 1800.0   # 30 分钟等待首次有效响应
IDLE_TIMEOUT = 900.0           # 15 分钟后续空闲超时
TEST_CONNECTION_TIMEOUT = 60.0
MODEL_LIST_TIMEOUT = 30.0
POOL_TIMEOUT = 30.0


# ---- 异常体系 ----

class FatalAPIError(Exception):
    """不可按网络瞬断重试的 API 错误（认证失败、余额不足、参数无效等）"""

    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        super().__init__(message)


class ContextLengthError(FatalAPIError):
    """输入/上下文超出模型窗口上限，批次层可据此检查配置或二分拆批"""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(status_code, message)


class OutputTruncatedError(FatalAPIError):
    """输出达到 max_tokens 截断，携带部分响应以便上层保留可验证条目并拆批"""

    def __init__(self, message: str, *, partial_message=None,
                 finish_reason: str = 'length', usage: Optional[dict] = None,
                 status_code: int = 400):
        self.partial_message = partial_message
        self.finish_reason = finish_reason
        self.usage = usage or {}
        super().__init__(status_code, message)


class StreamInterruptedError(Exception):
    """请求发出后首包超时、空闲超时或流中断（服务端状态未知）"""

    def __init__(self, message: str, *, partial_received: bool = False,
                 server_state_unknown: bool = True, phase: str = 'stream',
                 stream_disconnected: bool = False,
                 partial_message=None, salvaged: Optional[dict] = None,
                 terms: Optional[list] = None,
                 remaining_indices: Optional[list] = None):
        self.partial_received = partial_received
        self.server_state_unknown = server_state_unknown
        self.phase = phase
        self.stream_disconnected = stream_disconnected
        self.partial_message = partial_message
        self.salvaged = dict(salvaged) if salvaged else {}
        self.terms = list(terms) if terms else []
        self.remaining_indices = list(remaining_indices) if remaining_indices is not None else []
        super().__init__(message)


class RequestCancelledError(Exception):
    """用户取消了当前 AI 请求或所属任务"""

    def __init__(self, message: str = '请求已取消', *,
                 salvaged: Optional[dict] = None,
                 terms: Optional[list] = None,
                 remaining_indices: Optional[list] = None):
        self.salvaged = dict(salvaged) if salvaged else {}
        self.terms = list(terms) if terms else []
        self.remaining_indices = list(remaining_indices) if remaining_indices is not None else []
        super().__init__(message)


class RetryExhaustedError(Exception):
    """底层 API 重试预算（限流/5xx/建连失败/批翻断流）已耗尽，上层不再叠加重试。"""

    def __init__(self, message: str, *, attempts: int = 0, reason: str = '',
                 retry_reasons: Optional[list] = None,
                 salvaged: Optional[dict] = None,
                 terms: Optional[list] = None,
                 remaining_indices: Optional[list] = None):
        self.attempts = attempts
        self.reason = reason
        self.retry_reasons = list(retry_reasons) if retry_reasons else []
        self.salvaged = dict(salvaged) if salvaged else {}
        self.terms = list(terms) if terms else []
        self.remaining_indices = list(remaining_indices) if remaining_indices is not None else []
        super().__init__(message)


# ---- 请求上下文传播（纯 ContextVar，异步任务与线程池完全隔离，避免共用客户端串流） ----

_REQUEST_CTX: contextvars.ContextVar[Optional[dict]] = contextvars.ContextVar(
    'llm_request_ctx', default=None)


def get_request_context() -> dict:
    ctx = _REQUEST_CTX.get()
    return ctx if ctx is not None else {}


@contextmanager
def bind_request_context(*, cancel_event: Optional[threading.Event] = None,
                         on_activity: Optional[Callable[[dict], None]] = None,
                         job_id: str = '', stage: str = '',
                         batch_size: Optional[int] = None,
                         tool_rounds: Optional[int] = None,
                         extra: Optional[dict] = None):
    """在当前协程/线程绑定请求级取消信号、活动回调与诊断元数据。"""
    parent = dict(get_request_context())
    if cancel_event is not None:
        parent['cancel_event'] = cancel_event
    if on_activity is not None:
        parent['on_activity'] = on_activity
    if job_id:
        parent['job_id'] = job_id
    if stage:
        parent['stage'] = stage
    if batch_size is not None:
        parent['batch_size'] = batch_size
    if tool_rounds is not None:
        parent['tool_rounds'] = tool_rounds
    if extra:
        parent.update(extra)
    token = _REQUEST_CTX.set(parent)
    try:
        yield parent
    finally:
        _REQUEST_CTX.reset(token)


def run_with_request_context(ctx: Optional[dict], fn: Callable, *args, **kwargs):
    """在线程池工作线程中恢复调用方绑定的请求上下文并执行 fn（空上下文显式清空防复用串流）。"""
    token = _REQUEST_CTX.set(dict(ctx) if ctx else None)
    try:
        return fn(*args, **kwargs)
    finally:
        _REQUEST_CTX.reset(token)


def run_in_executor_with_context(loop, executor, fn: Callable, *args,
                                 extra_ctx: Optional[dict] = None, **kwargs):
    """统一的带 ContextVar 上下文透传的线程池调度封装。"""
    ctx = dict(get_request_context())
    if extra_ctx:
        ctx.update(extra_ctx)
    return loop.run_in_executor(
        executor,
        partial(contextvars.copy_context().run, run_with_request_context, ctx, fn, *args, **kwargs),
    )


# ---- 请求生命周期监控与单请求套接字中断（解决阻塞读取与首包等待期间无法及时取消/超时） ----

class _RequestAbortHandle:
    """单次请求尝试的中止句柄：支持注册当前连接套接字/流并在取消或超时时精确关闭。"""

    def __init__(self, attempt_started: float):
        self._lock = threading.Lock()
        self._closers: list[Callable[[], None]] = []
        self.aborted = False
        self.abort_kind: Optional[str] = None
        self.abort_message: str = ''
        self.received_meaningful: bool = False
        self.first_meaningful_at: Optional[float] = None
        self.last_meaningful_at: float = attempt_started
        self.request_sent: bool = False
        self.admitted: Optional[bool] = None
        self.late_usage: Optional[dict] = None

    def mark_request_sent(self) -> None:
        with self._lock:
            self.request_sent = True

    def register_closer(self, closer: Callable[[], None]) -> None:
        already = False
        with self._lock:
            if self.aborted:
                already = True
            else:
                self._closers.append(closer)
        if already:
            try:
                closer()
            except Exception:
                pass

    def unregister_closer(self, closer: Callable[[], None]) -> None:
        with self._lock:
            try:
                self._closers.remove(closer)
            except ValueError:
                pass

    def mark_meaningful(self, now: float) -> None:
        with self._lock:
            if not self.received_meaningful:
                self.received_meaningful = True
                self.first_meaningful_at = now
            self.last_meaningful_at = now

    def snapshot_progress(self) -> tuple[bool, float]:
        with self._lock:
            return self.received_meaningful, self.last_meaningful_at

    def abort(self, kind: str, message: str) -> None:
        with self._lock:
            if self.aborted:
                return
            self.aborted = True
            self.abort_kind = kind
            self.abort_message = message
            # 先唤醒当前网络读写，再关闭上层响应，避免套接字先被释放。
            closers = list(reversed(self._closers))
        for closer in closers:
            try:
                closer()
            except Exception:
                pass

    def raise_if_aborted(self) -> None:
        with self._lock:
            if not self.aborted:
                return
            kind = self.abort_kind
            msg = self.abort_message
        if kind == 'cancelled':
            raise RequestCancelledError(msg or '请求已取消')
        if kind == 'first_token':
            raise StreamInterruptedError(
                msg or '等待模型首次响应超时（服务端状态未知）',
                partial_received=False, server_state_unknown=True, phase='first_token',
            )
        raise StreamInterruptedError(
            msg or '模型流式响应空闲超时（已收到部分输出）',
            partial_received=True, server_state_unknown=True, phase='idle',
        )


_ABORT_HANDLE_CTX: contextvars.ContextVar[Optional[_RequestAbortHandle]] = contextvars.ContextVar(
    'llm_abort_handle', default=None)


def check_generation_request(request) -> None:
    """自建 SDK 的最后一道校验。仅允许独立客户端在回环地址运行离线传输测试。"""
    if request.method != 'POST':
        return
    handle = _ABORT_HANDLE_CTX.get()
    if handle is not None:
        handle.raise_if_aborted()
        if handle.admitted or (handle.admitted is None and request.url.host in ('127.0.0.1', '::1')):
            handle.admitted = False
            return
    raise FatalAPIError(409, '缺少模型发送许可，已停止发送')


class _TrackedSyncStream:
    """包装 httpcore/httpcore2 SyncStream，使单次请求在阻塞 read/write/TLS 期间可被精确关闭。"""

    def __init__(self, inner):
        self._inner = inner

    def _run_tracked(self, method_name: str, *args, **kwargs):
        handle = _ABORT_HANDLE_CTX.get()
        if handle is None:
            return getattr(self._inner, method_name)(*args, **kwargs)
        if handle.aborted:
            self.close()
            raise OSError('request aborted')
        handle.register_closer(self._interrupt)
        try:
            return getattr(self._inner, method_name)(*args, **kwargs)
        finally:
            handle.unregister_closer(self._interrupt)

    def _interrupt(self) -> None:
        # Linux 上仅从另一线程 close 不一定会唤醒阻塞中的 recv。
        try:
            sock = self.get_extra_info('socket')
            if sock is not None:
                sock.shutdown(socket.SHUT_RDWR)
        except (AttributeError, OSError, NotImplementedError):
            pass
        finally:
            self.close()

    def read(self, max_bytes: int, timeout: Optional[float] = None) -> bytes:
        return self._run_tracked('read', max_bytes, timeout=timeout)

    def write(self, buffer: bytes, timeout: Optional[float] = None) -> None:
        handle = _ABORT_HANDLE_CTX.get()
        if handle is not None and buffer:
            handle.mark_request_sent()
        return self._run_tracked('write', buffer, timeout=timeout)

    def start_tls(self, *args, **kwargs):
        res = self._run_tracked('start_tls', *args, **kwargs)
        return _TrackedSyncStream(res) if res is not self._inner else self

    def close(self) -> None:
        try:
            self._inner.close()
        except Exception:
            pass

    def get_extra_info(self, info: str) -> Any:
        return self._inner.get_extra_info(info)


class _CancelableNetworkBackend:
    """包装 httpcore/httpcore2 SyncBackend，为每次建连返回的流附加请求级中止追踪。"""

    def __init__(self, inner):
        self._inner = inner

    def connect_tcp(self, *args, **kwargs):
        handle = _ABORT_HANDLE_CTX.get()
        if handle is not None and handle.aborted:
            raise OSError('request aborted')
        stream = self._inner.connect_tcp(*args, **kwargs)
        return _TrackedSyncStream(stream)

    def connect_unix_socket(self, *args, **kwargs):
        handle = _ABORT_HANDLE_CTX.get()
        if handle is not None and handle.aborted:
            raise OSError('request aborted')
        stream = self._inner.connect_unix_socket(*args, **kwargs)
        return _TrackedSyncStream(stream)

    def sleep(self, seconds: float) -> None:
        return self._inner.sleep(seconds)


def install_cancelable_backend(http_client) -> None:
    """安全挂接 httpx / httpx2 客户端的底层网络后端，不影响同客户端其他并发请求。"""
    if http_client is None:
        return
    transports = []
    main_t = getattr(http_client, '_transport', None)
    if main_t is not None:
        transports.append(main_t)
    mounts = getattr(http_client, '_mounts', None)
    if isinstance(mounts, dict):
        transports.extend(t for t in mounts.values() if t is not None)
    for transport in transports:
        try:
            pool = getattr(transport, '_pool', None)
            backend = getattr(pool, '_network_backend', None)
            if backend is not None and not isinstance(backend, _CancelableNetworkBackend):
                pool._network_backend = _CancelableNetworkBackend(backend)
        except Exception:
            pass


def _start_lifecycle_monitor(handle: _RequestAbortHandle, *,
                             cancel_event: Optional[threading.Event],
                             clock: Callable[[], float],
                             attempt_started: float,
                             first_timeout: float,
                             idle_timeout: float) -> threading.Event:
    """启动独立请求生命周期监控线程：持续监测取消信号、首包超时与后续空闲超时。"""
    stop_event = threading.Event()
    intervals = [0.05]
    if first_timeout and first_timeout > 0:
        intervals.append(max(0.005, first_timeout / 4.0))
    if idle_timeout and idle_timeout > 0:
        intervals.append(max(0.005, idle_timeout / 4.0))
    poll_interval = min(intervals)

    def _watch():
        while not stop_event.is_set():
            if cancel_event is not None and cancel_event.is_set():
                handle.abort('cancelled', '请求已取消')
                return
            now = clock()
            received, last_at = handle.snapshot_progress()
            if not received:
                if first_timeout and (now - attempt_started) > first_timeout:
                    handle.abort(
                        'first_token',
                        f'等待模型首次响应超时（已等待 {int(now - attempt_started)} 秒，服务端状态未知）',
                    )
                    return
            else:
                if idle_timeout and (now - last_at) > idle_timeout:
                    handle.abort(
                        'idle',
                        f'模型流式响应空闲超时（已空闲 {int(now - last_at)} 秒，已收到部分输出）',
                    )
                    return
            stop_event.wait(poll_interval)

    threading.Thread(target=_watch, daemon=True).start()
    return stop_event


def _call_with_abort_monitor(fn: Callable, handle: _RequestAbortHandle, *,
                             cancel_event: Optional[threading.Event],
                             clock: Callable[[], float],
                             attempt_started: float,
                             first_timeout: float,
                             defer_finish: Optional[Callable[[_RequestAbortHandle], Callable]] = None,
                             monitored: bool = False):
    """在同一个可移交的工作线程中建立请求、读完流并清理响应。"""
    done = threading.Event()
    box: dict[str, Any] = {}
    handoff = threading.Event()
    abandoned = False
    finish_late = None
    poll_interval = min(0.05, max(0.005, first_timeout / 4.0)) if (first_timeout and first_timeout > 0) else 0.05

    def discard_response():
        response = box.pop('res', None)
        try:
            _close_stream_obj(response)
        finally:
            if finish_late:
                finish_late(response, box.get('err'))

    def _runner():
        token = _ABORT_HANDLE_CTX.set(handle)
        try:
            box['res'] = fn()
        except BaseException as exc:
            box['err'] = exc
        finally:
            _ABORT_HANDLE_CTX.reset(token)
        done.set()
        # 即使响应恰好在中止时返回，也由原工作线程负责关闭和唯一一次结算。
        handoff.wait()
        if abandoned:
            discard_response()

    # 消费流也需要批译的工具分片回调，才能在中止时保留已核验的子集。
    threading.Thread(target=contextvars.copy_context().run, args=(_runner,), daemon=True).start()
    try:
        while not done.wait(poll_interval):
            # 已有生命周期监控时由它判定首片和空闲超时，避免关闭 SDK 阻塞前台。
            if not monitored:
                if cancel_event is not None and cancel_event.is_set():
                    handle.abort('cancelled', '请求已取消')
                elif first_timeout and (clock() - attempt_started) > first_timeout:
                    handle.abort(
                        'first_token',
                        f'等待模型首次响应超时（已等待 {int(clock() - attempt_started)} 秒，服务端状态未知）',
                    )
            if handle.aborted:
                break
        handle.raise_if_aborted()
    except BaseException:
        abandoned = True
        if defer_finish:
            finish_late = defer_finish(handle)
        raise
    finally:
        handoff.set()
    if 'err' in box:
        raise box['err']
    return box.get('res')


_POST_SEND_NET_ERRORS = frozenset({
    'ReadTimeout', 'WriteTimeout', 'ReadError', 'WriteError',
    'RemoteProtocolError', 'LocalProtocolError', 'ProtocolError',
    'ConnectionResetError', 'BrokenPipeError', 'ConnectionAbortedError',
})
_PRE_SEND_TIMEOUT_ERRORS = frozenset({'ConnectTimeout', 'PoolTimeout'})
_PRE_SEND_CONNECT_ERRORS = frozenset({
    'ConnectError', 'ProxyError', 'gaierror', 'ConnectionRefusedError',
})


def _exception_names(exc: Optional[BaseException]) -> set[str]:
    """兼容两个 SDK 及其不同版本的 HTTP 客户端。"""
    seen: set[int] = set()
    names: set[str] = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        names.add(type(exc).__name__)
        exc = exc.__cause__ or exc.__context__
    return names


def _is_stream_disconnect(exc: BaseException) -> bool:
    """只在进入响应流后调用。排除 SDK 包装的超时和本地解析异常。"""
    names = _exception_names(exc)
    if any('Timeout' in name for name in names):
        return False
    return bool(names & {
        'RemoteProtocolError', 'ReadError', 'ConnectionError', 'APIConnectionError',
        'ConnectionResetError', 'ConnectionAbortedError', 'BrokenPipeError',
        'IncompleteRead', 'EOFError', 'EndOfStream',
    })


def _classify_network_error(exc: BaseException, *, request_sent: bool = False) -> tuple[bool, str]:
    """统一判定网络/超时异常是否确认发生于请求送达前。

    返回 (can_retry, reason_cn)：
    - 仅确认建连前失败（DNS 失败 / TCP 建连失败 / ConnectTimeout / PoolTimeout / ProxyError
      且尚未向套接字写入请求字节）允许自动重试；
    - 请求已发出、读取超时、连接重置、服务端提前断开或无法确认是否送达，一律禁止自动重发。
    """
    if request_sent:
        return False, '请求发送后连接中断或超时（服务端状态未知）'

    chain_names = _exception_names(exc)
    for name in chain_names:
        if name in _POST_SEND_NET_ERRORS:
            return False, '请求发送后连接重置或服务端提前断开（服务端状态未知）'
    for name in chain_names:
        if name in _PRE_SEND_TIMEOUT_ERRORS:
            return True, '连接建立超时'
    for name in chain_names:
        if name in _PRE_SEND_CONNECT_ERRORS:
            return True, '网络连接失败（请求尚未送达）'
    return False, '连接中断且无法确认请求是否送达服务端（服务端状态未知）'


def _is_pre_send_timeout(exc: BaseException) -> bool:
    """兼容辅助：仅连接建立超时 / 连接池等待超时允许自动重试。"""
    can_retry, reason = _classify_network_error(exc, request_sent=False)
    return can_retry and reason == '连接建立超时'


_ABNORMAL_FINISH_REASONS = frozenset({'error', 'incomplete', 'cancelled', 'canceled', 'aborted'})


# ---- 错误分类与解析 ----

_FATAL_REASONS = {
    400: '请求格式错误（请检查模型名称是否正确、参数是否合法、消息格式是否符合接口要求）',
    401: 'API Key 无效或认证失败（请检查 API Key 与 Base URL 是否匹配、请求头格式是否正确）',
    402: '账户余额不足，请及时充值',
    403: '拒绝访问（服务暂不支持当前地区，或 API Key 被风控，请尝试新建 API Key）',
    404: '接口或模型不存在（请检查模型名称与 Base URL 是否正确）',
}

_RETRYABLE_REASONS = {
    421: '内容审核拦截',
    429: '请求频率超限',
    500: '服务器内部故障',
    502: '网关错误',
    503: '服务器负载过高',
    504: '网关超时',
}

_CONTEXT_OVERFLOW_RE = re.compile(
    r'context_length_exceeded|maximum context length|context window|'
    r'prompt is too long|too many tokens|input is too long|'
    r'max_prompt_tokens|exceeds the context|token limit',
    re.I,
)

_STREAM_OPTIONS_UNSUPPORTED_RE = re.compile(
    r'stream_options|include_usage', re.I)

_STREAM_UNSUPPORTED_RE = re.compile(
    r'stream(?:ing)?\s+(?:is\s+)?(?:not\s+supported|unsupported|disabled)|'
    r'does not support stream|cannot stream|unsupported.*stream',
    re.I,
)


def _upstream_error(error: Exception) -> tuple[Optional[dict], str]:
    """提取服务端原始错误响应，以及供列表和任务错误展示的摘要。"""
    response = getattr(error, 'response', None)
    payload = None
    if response is not None:
        try:
            payload = response.json()
        except Exception:
            try:
                text = response.text.strip()
            except Exception:
                text = ''
            if text:
                return {'raw_response': text}, text
    if payload is None:
        payload = getattr(error, 'body', None)
    if not isinstance(payload, dict):
        return None, str(error) if str(error) else ''

    details = payload.get('error', payload)
    if not isinstance(details, dict):
        return payload, str(details) if details else ''

    identifiers = []
    for value in (details.get('code'), details.get('type')):
        if value and str(value) not in identifiers:
            identifiers.append(str(value))
    message = details.get('message')
    if message:
        identifiers.append(str(message))
    return payload, '：'.join(identifiers)


def _parse_retry_after(error: Exception, max_wait: float = 120.0) -> Optional[float]:
    """解析 HTTP 响应头中的 Retry-After（秒数或 HTTP 日期）。"""
    response = getattr(error, 'response', None)
    headers = getattr(response, 'headers', None)
    if not headers:
        return None
    raw = headers.get('retry-after') or headers.get('Retry-After')
    if not raw:
        return None
    raw = str(raw).strip()
    try:
        secs = float(raw)
        if secs >= 0:
            return min(secs, max_wait)
    except ValueError:
        pass
    try:
        dt = email.utils.parsedate_to_datetime(raw)
        if dt is not None:
            delta = dt.timestamp() - time.time()
            return min(max(0.0, delta), max_wait)
    except Exception:
        pass
    return None


def _needs_opencode_session(api_base: str) -> bool:
    return 'opencode.ai' in (api_base or '').lower()


def _usage_snapshot(config, model: str) -> dict:
    """在缓存准备与取消检查之后、每次调用 SDK 之前读取单价，失败时保留未知。"""
    name = getattr(config, 'config_name', '')
    provider, base = getattr(config, 'provider', ''), getattr(config, 'api_base', '')
    snapshot = dict(config=name, project=getattr(config, 'cache_project', ''),
                    project_id=getattr(config, 'usage_project_id', 'none'),
                    started_at=datetime.now().astimezone().isoformat(),
                    provider=(resolve_provider(provider, base) or {}).get('id', 'custom'),
                    read_only_cache=cache_provider(provider, base, model) in ('openai', 'deepseek'))
    lookup = getattr(config, 'usage_snapshot', None)
    if name and lookup:
        try:
            snapshot.update(lookup(name, model))
        except Exception:
            pass  # 计价不可用不能改变发送或重试行为
    return snapshot


def _extract_cache_info(response) -> Optional[tuple[int, int]]:
    """从响应 usage 提取 prompt 缓存命中信息，返回 (命中 tokens, 总输入 tokens)。"""
    try:
        usage = response.model_dump().get('usage') or {}
    except Exception:
        return None
    from usage_accounting import normalized
    counts = normalized(usage)
    return None if counts['hit'] is None else (counts['hit'], counts['input'])


def _extract_usage_dict(obj) -> Optional[dict]:
    """从流式尾包或响应对象中稳健提取 usage 字典。"""
    if obj is None:
        return None
    usage = getattr(obj, 'usage', None)
    if usage is None and isinstance(obj, dict):
        usage = obj.get('usage')
    if usage is None:
        return None
    if isinstance(usage, dict):
        return dict(usage)
    dump = getattr(usage, 'model_dump', None)
    if callable(dump):
        try:
            d = dump()
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    out = {}
    for k in ('prompt_tokens', 'completion_tokens', 'total_tokens', 'input_tokens', 'output_tokens',
              'prompt_cache_hit_tokens', 'prompt_cache_miss_tokens',
              'cache_creation_input_tokens', 'cache_read_input_tokens', 'reasoning_tokens'):
        v = getattr(usage, k, None)
        if v is not None:
            out[k] = v
    details = getattr(usage, 'prompt_tokens_details', None)
    if details is not None:
        fields = ('cached_tokens', 'cache_creation_input_tokens', 'cache_write_tokens')
        values = {key: _get_field(details, key) for key in fields if _get_field(details, key) is not None}
        if values:
            out['prompt_tokens_details'] = values
    comp_details = getattr(usage, 'completion_tokens_details', None)
    if comp_details is not None:
        rt = _get_field(comp_details, 'reasoning_tokens')
        if rt is not None:
            out['completion_tokens_details'] = {'reasoning_tokens': rt}
    return out or None


def _finish_aborted(permit, attempt, measurement, handle, response, error):
    """只结算已返回的计量和明确的限流信号，不读取下一片或重发请求。"""
    usage, cooldown = None, 0
    try:
        if getattr(error, 'status_code', None) == 429 and not isinstance(error, FatalAPIError):
            delay = _parse_retry_after(error)
            cooldown = delay if delay is not None else min(2 ** attempt, 30)
        usage = handle.late_usage or _extract_usage_dict(response)
        if not usage and measurement.get('finish_reason'):
            usage = measurement.get('usage')
    except Exception:
        # 有些 SDK 对未完成的响应不提供可访问的 usage。
        pass
    finally:
        permit.finish(usage, cooldown=cooldown)


def _get_field(obj, key: str, default=None):
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(key, default)
    val = getattr(obj, key, None)
    if val is not None:
        return val
    extra = getattr(obj, 'model_extra', None)
    if isinstance(extra, dict) and key in extra:
        return extra[key]
    return default


def _close_stream_obj(stream) -> None:
    if stream is None:
        return
    for attr in ('close',):
        fn = getattr(stream, attr, None)
        if callable(fn):
            try:
                fn()
            except Exception:
                pass
    resp = getattr(stream, 'response', None)
    if resp is not None:
        close_resp = getattr(resp, 'close', None)
        if callable(close_resp):
            try:
                close_resp()
            except Exception:
                pass


def _serialize_openai_message(msg) -> dict:
    """将多轮工具循环中回传的 assistant 消息对象归一为标准 JSON 可序列化 dict。"""
    if isinstance(msg, dict):
        return msg
    dump = getattr(msg, 'model_dump', None)
    if callable(dump):
        try:
            dumped = dump(exclude_none=True)
            if isinstance(dumped, dict):
                return dumped
        except TypeError:
            try:
                dumped = dump()
                if isinstance(dumped, dict):
                    return dumped
            except Exception:
                pass
        except Exception:
            pass
    out: dict[str, Any] = {'role': getattr(msg, 'role', 'assistant')}
    content = getattr(msg, 'content', None)
    if content is not None:
        out['content'] = content
    elif not getattr(msg, 'tool_calls', None):
        out['content'] = ''
    tcs = getattr(msg, 'tool_calls', None)
    if tcs:
        serialized = []
        for tc in tcs:
            if isinstance(tc, dict):
                serialized.append(tc)
                continue
            fn = getattr(tc, 'function', None)
            serialized.append({
                'id': getattr(tc, 'id', ''),
                'type': getattr(tc, 'type', 'function') or 'function',
                'function': {
                    'name': getattr(fn, 'name', '') if fn is not None else '',
                    'arguments': getattr(fn, 'arguments', '{}') if fn is not None else '{}',
                },
            })
        out['tool_calls'] = serialized
    return out


_TOOL_PREVIEWS = {
    'submit_translations': re.compile(r'"translation"\s*:\s*"((?:[^"\\]|\\.)*)(?:"|$)'),
    'submit_verdicts': re.compile(r'"reason"\s*:\s*"((?:[^"\\]|\\.)*)(?:"|$)'),
}


def stream_tool_preview(name: str, partial: str) -> str:
    """仅提取正在生成的译文或判定理由，不传递工具参数、源码和检索条件。"""
    pattern = _TOOL_PREVIEWS.get(name)
    if not pattern:
        return ''
    matches = pattern.findall(partial[-2048:])
    if not matches:
        return ''
    try:
        return json.loads('"' + matches[-1] + '"')
    except ValueError:
        return ''  # 转义序列可能跨片，等下一片


class LLMClient:
    """统一 AI 客户端（默认流式消费、独立超时、主动取消、统一重试与兼容回退）"""

    MAX_RETRIES = 3  # 建连/限流/临时错误总尝试次数上限

    # 进程级兼容状态缓存（避免每次请求重复探测）
    _no_stream_options: set[tuple[str, str]] = set()
    _non_streaming_models: set[tuple[str, str]] = set()

    def __init__(self, config,
                 api_log_callback: Optional[Callable[[dict, dict, str, dict], None]] = None,
                 clock: Callable[[], float] = time.monotonic):
        self.config = config
        self._config_lock = threading.Lock()
        self.client: Optional[OpenAI] = None
        self.last_cache_info = None  # 最近一次调用的 (缓存命中, 总输入) tokens
        self.api_log_callback = api_log_callback
        self._clock = clock
        self._opencode_session = f'ses_{uuid.uuid4().hex[:26]}'
        from prompt_cache import PromptCache
        self.prompt_cache = PromptCache()
        self._local = threading.local()
        self._init_client()

    @property
    def last_response_meta(self) -> dict:
        """当前线程最近一次调用的元数据（usage、finish_reason、ttfb_ms、streamed 等）。"""
        return getattr(self._local, 'last_meta', None) or {}

    def _endpoint_key(self) -> tuple[str, str]:
        return (
            (getattr(self.config, 'api_base', '') or '').strip().rstrip('/').lower(),
            (getattr(self.config, 'model', '') or '').strip().lower(),
        )

    def _is_anthropic(self) -> bool:
        preset = resolve_provider(
            getattr(self.config, 'provider', ''),
            getattr(self.config, 'api_base', ''))
        return bool(preset and preset.get('protocol') == 'anthropic')

    def _http_timeout(self, *, is_test: bool = False):
        import httpx
        if is_test:
            return httpx.Timeout(
                connect=min(CONNECT_TIMEOUT, TEST_CONNECTION_TIMEOUT),
                write=min(WRITE_TIMEOUT, TEST_CONNECTION_TIMEOUT),
                read=TEST_CONNECTION_TIMEOUT,
                pool=POOL_TIMEOUT,
            )
        return httpx.Timeout(
            connect=CONNECT_TIMEOUT,
            write=WRITE_TIMEOUT,
            read=FIRST_TOKEN_TIMEOUT,
            pool=POOL_TIMEOUT,
        )

    def _init_client(self):
        if self.config.api_key:
            preset = resolve_provider(
                getattr(self.config, 'provider', ''),
                getattr(self.config, 'api_base', ''))
            if preset and preset.get('protocol') == 'anthropic':
                from anthropic_client import AnthropicAdapter
                self.client = AnthropicAdapter(
                    self.config.api_key, base_url=self.config.api_base,
                    timeout=self._http_timeout())
                return
            headers = {}
            if preset and preset.get('auth_style') == 'api-key':
                headers['api-key'] = self.config.api_key
            if _needs_opencode_session(getattr(self.config, 'api_base', '')):
                headers['x-opencode-session'] = self._opencode_session
            from openai import DefaultHttpxClient, OpenAI
            self.client = OpenAI(
                api_key=self.config.api_key,
                base_url=self.config.api_base,
                max_retries=0,  # 关闭 SDK 自带重试，由 chat_completion 统一控制
                http_client=DefaultHttpxClient(follow_redirects=False,
                                               event_hooks={'request': [check_generation_request]}),
                timeout=self._http_timeout(),
                default_headers=headers or None,
            )
            install_cancelable_backend(getattr(self.client, '_client', None))

    def update_config(self, config):
        from prompt_cache import PromptCache
        with self._config_lock:
            previous = self.prompt_cache
            self.prompt_cache = PromptCache()
            self.config = config
            self.client = None
            self._init_client()
        previous.close()

    def close(self) -> None:
        """调用完成后由独占客户端的调用方释放缓存和 SDK 连接。"""
        client, self.client = self.client, None
        try:
            self.prompt_cache.close()
        finally:
            # AnthropicAdapter 持有原生 SDK，OpenAI 客户端本身可关闭。
            if not callable(getattr(client, 'close', None)):
                client = getattr(client, '_client', None)
            _close_stream_obj(client)

    def _consume_openai_stream(self, stream, *, cancel_event: Optional[threading.Event],
                               on_activity: Optional[Callable[[dict], None]],
                               attempt_started: float,
                               first_timeout: float, idle_timeout: float,
                               abort_handle: Optional[_RequestAbortHandle] = None,
                               measurement: Optional[dict] = None):
        """流式消费 OpenAI 兼容接口分片，组装文本、工具调用、结束原因、用量与缓存统计。"""
        clock = self._clock
        if measurement is None:
            measurement = {}
        text_parts: list[str] = []
        # tool_calls 按 index 组装，支持多个工具及跨分片 JSON 参数
        tools_by_index: dict[int, dict[str, str]] = {}
        if partial_tools := get_request_context().get('capture_tools'):
            partial_tools(tools_by_index)
        finish_reason: Optional[str] = None
        usage_dict: Optional[dict] = None

        first_meaningful_at: Optional[float] = None
        last_meaningful_at = attempt_started
        received_meaningful = False

        own_handle = abort_handle is None
        handle = abort_handle or _RequestAbortHandle(attempt_started)
        close_cb = lambda: _close_stream_obj(stream)
        handle.register_closer(close_cb)
        watcher_stop = (
            _start_lifecycle_monitor(
                handle, cancel_event=cancel_event, clock=clock,
                attempt_started=attempt_started,
                first_timeout=first_timeout, idle_timeout=idle_timeout,
            )
            if own_handle else None
        )

        def _emit(kind: str, text: str = '', **extra):
            if handle.aborted or not on_activity:
                return
            try:
                on_activity({'kind': kind, 'text': text, **extra})
            except Exception:
                pass

        def _check_deadlines():
            handle.raise_if_aborted()
            now = clock()
            if cancel_event is not None and cancel_event.is_set():
                handle.abort('cancelled', '请求已取消')
                handle.raise_if_aborted()
            if not received_meaningful:
                if first_timeout and (now - attempt_started) > first_timeout:
                    handle.abort(
                        'first_token',
                        f'等待模型首次响应超时（已等待 {int(now - attempt_started)} 秒，服务端状态未知）',
                    )
                    handle.raise_if_aborted()
            else:
                if idle_timeout and (now - last_meaningful_at) > idle_timeout:
                    handle.abort(
                        'idle',
                        f'模型流式响应空闲超时（已空闲 {int(now - last_meaningful_at)} 秒，已收到部分输出）',
                    )
                    handle.raise_if_aborted()

        def _mark_meaningful():
            nonlocal received_meaningful, first_meaningful_at, last_meaningful_at
            now = clock()
            if not received_meaningful:
                received_meaningful = True
                first_meaningful_at = now
                measurement['ttfb_ms'] = int((now - attempt_started) * 1000)
            last_meaningful_at = now
            handle.mark_meaningful(now)

        abort_token = _ABORT_HANDLE_CTX.set(handle)
        try:
            for chunk in stream:
                try:
                    _check_deadlines()
                except (RequestCancelledError, StreamInterruptedError):
                    # 只接受用量尾包或带结束标记的末片，不消费文本或拉取下一片。
                    choices = _get_field(chunk, 'choices')
                    if not choices or _get_field(choices[0], 'finish_reason'):
                        handle.late_usage = _extract_usage_dict(chunk)
                    raise
                if _get_field(chunk, 'error') is not None:
                    raise StreamInterruptedError('响应流返回错误，服务端状态未知',
                                                 partial_received=received_meaningful)
                u = _extract_usage_dict(chunk)
                if u:
                    usage_dict = u
                    measurement['usage'] = u

                choices = _get_field(chunk, 'choices') or []
                if not choices:
                    # 仅心跳或尾包 usage：不刷新空闲超时计时
                    if not u:
                        _emit('heartbeat', '')
                    continue

                choice = choices[0]
                fr = _get_field(choice, 'finish_reason')
                if fr:
                    finish_reason = fr
                    measurement['finish_reason'] = fr

                delta = _get_field(choice, 'delta')
                if delta is None:
                    continue
                if _get_field(delta, 'refusal'):
                    measurement['refused'] = True

                had_progress = False

                # 公开思考/推理文本：仅用于实时展示，严禁进入正文/JSON/工具参数
                for r_key, r_kind in (
                    ('reasoning_summary', 'thinking_summary'),
                    ('reasoning_content', 'thinking'),
                    ('reasoning', 'thinking'),
                ):
                    r_val = _get_field(delta, r_key)
                    if isinstance(r_val, str) and r_val:
                        _mark_meaningful()
                        _emit(r_kind, r_val)
                        had_progress = True
                        break

                content_piece = _get_field(delta, 'content')
                if isinstance(content_piece, str) and content_piece:
                    text_parts.append(content_piece)
                    _mark_meaningful()
                    if content_piece.strip() and 'first_text_ms' not in measurement:
                        measurement['first_text_ms'] = int((last_meaningful_at - attempt_started) * 1000)
                    _emit('content', content_piece)
                    had_progress = True

                tc_deltas = _get_field(delta, 'tool_calls') or []
                for tc in tc_deltas:
                    idx = _get_field(tc, 'index')
                    if idx is None:
                        idx = len(tools_by_index)
                    slot = tools_by_index.setdefault(
                        int(idx), {'id': '', 'name': '', 'arguments': ''})
                    tc_id = _get_field(tc, 'id')
                    if tc_id:
                        slot['id'] = str(tc_id)
                    fn = _get_field(tc, 'function')
                    if fn is not None:
                        fn_name = _get_field(fn, 'name')
                        if fn_name:
                            slot['name'] += str(fn_name)
                        fn_args = _get_field(fn, 'arguments')
                        if isinstance(fn_args, str) and fn_args:
                            slot['arguments'] += fn_args
                    _mark_meaningful()
                    _emit('tool', slot['name'] or 'tool_call', tool_name=slot['name'],
                          preview=stream_tool_preview(slot['name'], slot['arguments']))
                    had_progress = True

                if not had_progress and not fr:
                    _emit('heartbeat', '')

            _check_deadlines()
        except (RequestCancelledError, StreamInterruptedError):
            raise
        except Exception as e:
            if handle.aborted and getattr(e, 'status_code', None) == 429:
                raise  # 交还原 429 供后台结算读取 Retry-After，调用方仍收到中止异常。
            handle.raise_if_aborted()
            if cancel_event is not None and cancel_event.is_set():
                raise RequestCancelledError('请求已取消') from e
            # 已进入流式响应阶段（HTTP 200 响应流已建立），任何读取/协议/断连异常均按服务端状态未知处理
            raise StreamInterruptedError(
                f'流式响应中断：{e}',
                stream_disconnected=_is_stream_disconnect(e),
                partial_received=received_meaningful,
                server_state_unknown=True,
                phase='stream' if received_meaningful else 'first_token',
            ) from e
        finally:
            _ABORT_HANDLE_CTX.reset(abort_token)
            if watcher_stop is not None:
                watcher_stop.set()
            handle.unregister_closer(close_cb)
            _close_stream_obj(stream)

        full_text = ''.join(text_parts) if text_parts else None
        tool_calls = []
        serialized_calls = []
        broken_tool_json = False
        for idx in sorted(tools_by_index):
            slot = tools_by_index[idx]
            call_id = slot['id'] or f'call_{idx}'
            args_str = slot['arguments'] or '{}'
            try:
                json.loads(args_str)
            except json.JSONDecodeError:
                broken_tool_json = True
            tool_calls.append(SimpleNamespace(
                id=call_id, type='function',
                function=SimpleNamespace(name=slot['name'], arguments=args_str),
            ))
            serialized_calls.append({
                'id': call_id, 'type': 'function',
                'function': {'name': slot['name'], 'arguments': args_str},
            })

        norm_fr = str(finish_reason).strip().lower() if finish_reason else ''
        is_length = norm_fr in ('length', 'max_tokens')

        # 严格校验流式结束标志：缺少有效 finish_reason 或工具参数损坏均视为异常断流
        if broken_tool_json and not is_length:
            raise StreamInterruptedError(
                '流式响应提前结束，工具调用参数 JSON 不完整（服务端状态未知）',
                stream_disconnected=not norm_fr,
                partial_received=True, server_state_unknown=True, phase='tool_json',
            )
        if not norm_fr or norm_fr in _ABNORMAL_FINISH_REASONS:
            raise StreamInterruptedError(
                f'流式响应提前结束，未收到正常结束标志（finish_reason={finish_reason!r}，服务端状态未知）',
                stream_disconnected=not norm_fr,
                partial_received=received_meaningful, server_state_unknown=True, phase='eof',
            )

        def _msg_model_dump(exclude_none: bool = False):
            d: dict[str, Any] = {'role': 'assistant'}
            if full_text is not None or not exclude_none:
                d['content'] = full_text
            if serialized_calls:
                d['tool_calls'] = serialized_calls
            return d

        msg = SimpleNamespace(
            role='assistant',
            content=full_text,
            tool_calls=tool_calls or None,
            finish_reason=finish_reason,
            model_dump=_msg_model_dump,
        )
        usage_payload = usage_dict or {}

        def model_dump():
            payload = {
                'choices': [{
                    'message': {
                        'role': 'assistant',
                        'content': full_text,
                        **({'tool_calls': serialized_calls} if serialized_calls else {}),
                    },
                    'finish_reason': finish_reason,
                }],
            }
            if usage_payload:
                payload['usage'] = dict(usage_payload)
            return payload

        ttfb_ms = (
            int((first_meaningful_at - attempt_started) * 1000)
            if first_meaningful_at is not None else None
        )
        return SimpleNamespace(
            choices=[SimpleNamespace(message=msg, finish_reason=finish_reason)],
            model_dump=model_dump,
            _ttfb_ms=ttfb_ms,
        )

    def chat_completion(self, messages: list, temperature: float = None,
                        max_tokens: int = None,
                        tools: list = None, tool_choice=None,
                        return_message: bool = False, task_type: str = '',
                        *, cancel_event: Optional[threading.Event] = None,
                        on_activity: Optional[Callable[[dict], None]] = None,
                        first_token_timeout: Optional[float] = None,
                        idle_timeout: Optional[float] = None,
                        stream: Optional[bool] = None):
        """统一的 API 调用：默认流式接收、独立超时、响应取消、按错误分类处理。"""
        import openai

        ctx = get_request_context()
        if cancel_event is None:
            cancel_event = ctx.get('cancel_event')
        if on_activity is None:
            on_activity = ctx.get('on_activity')

        if cancel_event is not None and cancel_event.is_set():
            raise RequestCancelledError('请求已取消')

        # 原子取得同一版本的配置、连接和缓存。仅浅拷贝配置，保留共享准入服务。
        with self._config_lock:
            attempt_config, attempt_client = copy(self.config), self.client
            prompt_cache = self.prompt_cache
            endpoint_key = self._endpoint_key()
            is_anthropic = self._is_anthropic()
        quota = getattr(attempt_config, 'quota', None)
        generation = getattr(attempt_config, 'usage_generation', None)
        if generation is not None:
            project = attempt_config.usage_project_id
            if ctx.get('generation', generation) != generation or ctx.get('project_id', project) != project:
                raise FatalAPIError(409, '请求的项目或内容代次与模型快照不符')
            # 非 HTTP 入口也使用快照原代次构造缓存键并复核目录，不能继承新代次。
            ctx = dict(ctx, project_id=project, generation=generation)
        if quota is None and (ctx.get('project_id') or getattr(attempt_config, 'quota_revision', None) is not None
                              or getattr(attempt_config, 'usage_project_id', 'none') != 'none'):
            raise FatalAPIError(409, '缺少项目模型配额服务，已停止发送')
        if temperature is None:
            temperature = attempt_config.temperature
        if max_tokens is None:
            max_tokens = attempt_config.max_tokens

        is_test = task_type == 'test'
        eff_first_timeout = (
            first_token_timeout if first_token_timeout is not None
            else (TEST_CONNECTION_TIMEOUT if is_test else FIRST_TOKEN_TIMEOUT)
        )
        eff_idle_timeout = (
            idle_timeout if idle_timeout is not None
            else (TEST_CONNECTION_TIMEOUT if is_test else IDLE_TIMEOUT)
        )

        request_id = uuid.uuid4().hex
        previous_attempts = []
        seq_counter = 0

        # 已发请求的输出和底层连接使用同一个中止信号，普通停止仅阻止新请求。
        in_flight = (ctx.get('abort_event', cancel_event)
                     if cancel_event is ctx.get('cancel_event') else cancel_event)

        def _emit_activity(event: dict):
            nonlocal seq_counter
            if not on_activity:
                return
            if in_flight is not None and in_flight.is_set():
                return
            seq_counter += 1
            enriched = dict(event)
            enriched.setdefault('request_id', request_id)
            enriched.setdefault('job_id', ctx.get('job_id', ''))
            enriched.setdefault('seq', seq_counter)
            enriched.setdefault('task_type', task_type)
            enriched.setdefault('stage', ctx.get('stage', ''))
            try:
                on_activity(enriched)
            except Exception:
                pass  # 活动展示失败绝不影响模型消费或正式结果

        started = self._clock()
        retry_reasons: list[str] = []

        def _log(req, resp, ok, attempt, error='', *, ttfb_ms=None,
                 finish_reason=None, streamed=True):
            nonlocal recorded
            if recorded or not snapshot:
                return
            recorded = True
            if not self.api_log_callback:
                return
            try:
                req_clean = {k: v for k, v in req.items() if not str(k).startswith('_')}
                if isinstance(req_clean.get('messages'), list):
                    req_clean['messages'] = [
                        _serialize_openai_message(m) for m in req_clean['messages']
                    ]
                meta = {
                    'ok': ok,
                    **snapshot,
                    **measurement,
                    'attempt': len(previous_attempts) + 1,
                    'previous_attempts': list(previous_attempts),
                    'error': error,
                    'duration_ms': int((self._clock() - attempt_started) * 1000),
                    'request_id': request_id,
                    'send_id': send_id,
                    'job_id': ctx.get('job_id', ''),
                    'batch_id': ctx.get('batch_id', ''),
                    'streamed': streamed,
                }
                partial_usage = meta.pop('usage', None)
                if partial_usage and not resp.get('usage'):
                    resp = dict(resp, usage=partial_usage)
                if ttfb_ms is not None:
                    meta['ttfb_ms'] = ttfb_ms
                if finish_reason is not None:
                    meta['finish_reason'] = finish_reason
                if retry_reasons:
                    meta['retry_reason'] = '; '.join(retry_reasons)
                if ctx.get('stage'):
                    meta['stage'] = ctx['stage']
                if ctx.get('batch_size') is not None:
                    meta['batch_size'] = ctx['batch_size']
                if ctx.get('tool_rounds') is not None:
                    meta['tool_rounds'] = ctx['tool_rounds']
                # 只保留重试前各次的小时和状态，用于筛选后按逻辑请求去重。
                previous_attempts.append((snapshot['started_at'][:13], ok, meta.get('status')))
                self.api_log_callback(req_clean, resp, task_type, meta)
            except Exception:
                pass  # 日志失败不影响翻译

        def _sleep_cancelable(seconds: float):
            if seconds <= 0:
                return
            if cancel_event is not None:
                if cancel_event.wait(seconds):
                    raise RequestCancelledError('请求已取消')
            else:
                time.sleep(seconds)

        def _check_http_outcome(code, error):
            # 受管请求只重试明确的限流或拒绝。网关、重定向和未知状态不能证明未处理。
            if quota is not None and code not in (421, 429):
                message = f'HTTP {code}，服务端状态未知，已停止自动重试'
                _log(kwargs, response_body or {'error': message}, False, attempt, message,
                     streamed=use_stream_now)
                raise StreamInterruptedError(message, phase='http') from error

        want_stream = (
            stream if stream is not None
            else (endpoint_key not in self._non_streaming_models)
        )

        reason = '未知错误'
        kwargs: dict[str, Any] = {}
        attempt = 0
        skip_cache = False
        compat_retries = 0  # 流式兼容回退不占用业务重试次数

        quality_guard = ctx.get('quality_guard')
        while attempt < self.MAX_RETRIES:
            if cancel_event is not None and cancel_event.is_set():
                raise RequestCancelledError('请求已取消')

            attempt += 1
            recorded = False
            send_id = uuid.uuid4().hex
            snapshot = {}
            measurement = {}
            response_body = None
            attempt_started = self._clock()
            _emit_activity({
                'kind': 'waiting', 'text': '', 'attempt': attempt,
                'started_at': attempt_started,
            })

            def _attempt_activity(ev: dict, _att=attempt):
                ev = dict(ev)
                ev['attempt'] = _att
                _emit_activity(ev)

            use_stream_now = want_stream and (endpoint_key not in self._non_streaming_models)
            use_stream_opts = (
                use_stream_now and not is_anthropic
                and (endpoint_key not in self._no_stream_options)
            )
            retry_after_delay: Optional[float] = None

            permit = None
            deferred = False
            billed_usage = None
            unsent = False
            attempt_request_sent = False
            cache_field = ''
            try:
                req_messages = (
                    messages if is_anthropic
                    else [_serialize_openai_message(m) for m in messages]
                )
                kwargs = dict(
                    model=attempt_config.model,
                    messages=req_messages,
                )
                if is_test:
                    kwargs['timeout'] = self._http_timeout(is_test=True)
                else:
                    kwargs['timeout'] = self._http_timeout(is_test=False)

                if max_tokens is not None:
                    from config_manager import is_independent_output_limit
                    from token_budget import compute_effective_max_tokens
                    raw_win = getattr(attempt_config, 'max_context', None)
                    win_tok = raw_win if (type(raw_win) is int and raw_win > 0) else None
                    indep = is_independent_output_limit(
                        getattr(attempt_config, 'provider', ''),
                        getattr(attempt_config, 'api_base', ''),
                    )
                    eff_max_tokens = compute_effective_max_tokens(
                        req_messages, tools,
                        window_tokens=win_tok,
                        requested_max_tokens=max_tokens,
                        independent_output=indep,
                    )
                    if eff_max_tokens is not None:
                        kwargs['max_tokens'] = eff_max_tokens
                if temperature is not None:
                    kwargs['temperature'] = temperature
                thinking = getattr(attempt_config, 'thinking', 'default')
                if thinking in ('enabled', 'disabled'):
                    extra_body = thinking_extra_body(
                        getattr(attempt_config, 'provider', ''),
                        getattr(attempt_config, 'api_base', ''),
                        attempt_config.model, thinking)
                    if extra_body is not None:
                        kwargs['extra_body'] = extra_body
                if tools:
                    kwargs['tools'] = tools
                    kwargs['tool_choice'] = tool_choice

                if not skip_cache:
                    from gemini_cache import GeminiCacheCancelledError, GeminiCacheError
                    # 分词和预算计算可能耗时，创建远端缓存前重新核对草稿。
                    if quality_guard:
                        quality_guard()
                    try:
                        cache_field = prompt_cache.prepare(
                            attempt_config, kwargs, ctx, task_type, cancel_event)
                    except GeminiCacheCancelledError as exc:
                        raise RequestCancelledError('缓存创建已取消') from exc
                    except GeminiCacheError:
                        # 资源创建异常不可作为生成请求的 HTTP 状态触发重试。
                        raise FatalAPIError(400, '远端缓存创建失败，请检查模型权限或关闭显式缓存') from None

                # 排队、缓存准备和重试都响应普通停止。只有已经发出的本次调用可收尾。
                if cancel_event is not None and cancel_event.is_set():
                    raise RequestCancelledError('请求已取消')
                create = attempt_client.chat.completions.create
                if quota is not None:
                    permit = quota.acquire(
                        attempt_config, ctx, cancel_event, send_id, 'test' if is_test else 'generation',
                        kwargs.get('max_tokens'), partial(_usage_snapshot, attempt_config, kwargs['model']))
                    pending = permit.snapshot
                    attempt_started = self._clock()
                else:
                    pending = _usage_snapshot(attempt_config, kwargs['model'])
                # 查价可能等待应用库写锁，停止期间不能越过发送边界。
                if cancel_event is not None and cancel_event.is_set():
                    raise RequestCancelledError('请求已取消')
                if not quality_guard and permit is None:
                    snapshot = pending

                def defer_finish(handle):
                    nonlocal deferred
                    deferred = True
                    return partial(_finish_aborted, permit, attempt, measurement, handle)

                def before_transport():
                    nonlocal snapshot
                    # 查价、缓存和线程调度都可能等待。在实际调用前做最后一次复核，
                    # 被拦截的草稿没有出站，不应写入模型用量。
                    if permit is not None:
                        handle = _ABORT_HANDLE_CTX.get()
                        if handle:
                            handle.raise_if_aborted()
                        permit.mark_sent()
                        if handle:
                            try:
                                handle.raise_if_aborted()
                            except (RequestCancelledError, StreamInterruptedError):
                                permit.finish(unsent=True)
                                raise
                            handle.admitted = True
                        snapshot = pending
                    elif quality_guard:
                        quality_guard()
                        if not is_anthropic:
                            abort_handle.raise_if_aborted()
                        if cancel_event is not None and cancel_event.is_set():
                            raise RequestCancelledError('请求已取消')
                        snapshot = pending

                def send():
                    before_transport()
                    return create(**call_kwargs)

                if is_anthropic:
                    # AnthropicAdapter 原生支持流式、请求生命周期监控与内部控制参数
                    call_kwargs = dict(kwargs)
                    call_kwargs['_cancel_event'] = in_flight
                    call_kwargs['_on_activity'] = _attempt_activity
                    call_kwargs['_clock'] = self._clock
                    call_kwargs['_measurement'] = measurement
                    call_kwargs['_first_token_timeout'] = eff_first_timeout
                    call_kwargs['_idle_timeout'] = eff_idle_timeout
                    if permit is not None and hasattr(attempt_client, '_request_params'):
                        call_kwargs['_before_transport'] = before_transport
                        call_kwargs['_defer_finish'] = defer_finish
                        raw_resp = create(**call_kwargs)
                    else:
                        raw_resp = send()
                    response = raw_resp
                    measurement.setdefault('status', 200)
                    streamed_used = True
                else:
                    call_kwargs = dict(kwargs)
                    if use_stream_now:
                        call_kwargs['stream'] = True
                        if use_stream_opts:
                            call_kwargs['stream_options'] = {'include_usage': True}
                    abort_handle = _RequestAbortHandle(attempt_started)
                    monitor_stop = _start_lifecycle_monitor(
                        abort_handle, cancel_event=in_flight, clock=self._clock,
                        attempt_started=attempt_started,
                        first_timeout=eff_first_timeout, idle_timeout=eff_idle_timeout,
                    )
                    def exchange():
                        nonlocal streamed_used
                        raw_resp = send()
                        measurement['status'] = getattr(getattr(raw_resp, 'response', None), 'status_code', 200)
                        if hasattr(raw_resp, 'choices') or not hasattr(raw_resp, '__iter__') or abort_handle.aborted:
                            streamed_used = False
                            return raw_resp
                        streamed_used = True
                        return self._consume_openai_stream(
                            raw_resp, cancel_event=in_flight, on_activity=_attempt_activity,
                            attempt_started=attempt_started, first_timeout=eff_first_timeout,
                            idle_timeout=eff_idle_timeout, abort_handle=abort_handle, measurement=measurement,
                        )

                    try:
                        response = _call_with_abort_monitor(
                            exchange, abort_handle, monitored=True,
                            cancel_event=in_flight, clock=self._clock, attempt_started=attempt_started,
                            first_timeout=eff_first_timeout,
                            defer_finish=defer_finish if permit is not None else None,
                        )
                    finally:
                        attempt_request_sent = abort_handle.request_sent
                        monitor_stop.set()

                if in_flight is not None and in_flight.is_set():
                    raise RequestCancelledError('请求已取消')

                self.last_cache_info = _extract_cache_info(response)
                dumped = response.model_dump()
                billed_usage = dumped.get('usage')
                measurement['usage'] = dumped.get('usage') or measurement.get('usage')
                choice0 = response.choices[0]
                message = choice0.message
                finish_reason = (
                    getattr(choice0, 'finish_reason', None)
                    or getattr(message, 'finish_reason', None)
                )
                if str(finish_reason).strip().lower() in _ABNORMAL_FINISH_REASONS:
                    raise StreamInterruptedError('模型响应异常结束，服务端状态未知', phase='response')
                if quota is not None and (measurement.get('refused') or finish_reason in ('refusal', 'content_filter')
                                          or getattr(message, 'refusal', None)):
                    raise FatalAPIError(421, '模型已明确拒绝本次请求，已停止自动重试')
                ttfb_ms = getattr(response, '_ttfb_ms', None)
                usage = dumped.get('usage') or {}
                if not streamed_used and self.api_log_callback:
                    elapsed = int((self._clock() - attempt_started) * 1000)
                    content = getattr(message, 'content', None)
                    if isinstance(content, str) and content.strip():
                        measurement['first_text_ms'] = elapsed
                    if content or getattr(message, 'tool_calls', None) or getattr(message, 'reasoning_content', None):
                        ttfb_ms = elapsed
                self._local.last_meta = {
                    'usage': usage,
                    'finish_reason': finish_reason,
                    'ttfb_ms': ttfb_ms,
                    'streamed': streamed_used,
                    'attempt': attempt,
                    'request_id': request_id,
                    'duration_ms': int((self._clock() - started) * 1000),
                }

                # 区分长度截断：
                # - 工具调用中途截断 -> OutputTruncatedError（由上层抢救有效项并拆批）
                # - 普通文本截断 -> OutputTruncatedError（禁止把残缺译文当作完整结果保存）
                is_length = str(finish_reason or '').lower() in ('length', 'max_tokens')
                if is_length and return_message:
                    tcs = getattr(message, 'tool_calls', None) or []
                    for tc in tcs:
                        try:
                            json.loads(tc.function.arguments or '')
                        except Exception:
                            raise OutputTruncatedError(
                                '模型输出达到最大输出长度被截断，工具参数不完整',
                                partial_message=message, finish_reason='length', usage=usage,
                            )
                elif is_length and not return_message:
                    raise OutputTruncatedError(
                        '模型输出达到最大输出长度被截断，文本不完整',
                        partial_message=message, finish_reason='length', usage=usage,
                    )

                empty = not return_message and message.content is None
                if empty and quota is not None and finish_reason not in ('stop', 'end_turn'):
                    raise StreamInterruptedError('模型未返回有效内容，已停止自动重试', phase='response')
                _log(kwargs, dumped, not empty, attempt, '返回空内容' if empty else '', ttfb_ms=ttfb_ms,
                     finish_reason=finish_reason, streamed=streamed_used)

                if return_message:
                    _emit_activity({'kind': 'done', 'attempt': attempt})
                    return message
                content = message.content
                if content is not None:
                    _emit_activity({'kind': 'done', 'attempt': attempt})
                    return content.strip()
                # 明确正常结束但缺少文本，保留原来的有限补试。拒答、异常结束已在上面拦截。
                reason = '模型正常结束但返回空内容' if quota is not None else '内容审核拦截（返回空内容）'
                retry_reasons.append(reason)
            except RequestCancelledError:
                _log(kwargs, {'error': '请求已取消'}, False, attempt, '请求已取消',
                     streamed=use_stream_now)
                raise
            except OutputTruncatedError as e:
                billed_usage = e.usage
                self._local.last_meta = {
                    'usage': e.usage,
                    'finish_reason': e.finish_reason,
                    'streamed': use_stream_now,
                    'attempt': attempt,
                    'request_id': request_id,
                }
                _log(kwargs, {'error': str(e), 'usage': e.usage}, False, attempt, str(e),
                     finish_reason=e.finish_reason, streamed=use_stream_now)
                raise
            except StreamInterruptedError as e:
                # 有些服务先发拒绝或中止信号，再断开而没有尾包。不能按普通断流重发。
                terminal = str(measurement.get('finish_reason') or '').strip().lower()
                if measurement.get('refused') or terminal in ('refusal', 'content_filter'):
                    reason = '模型已明确拒绝本次请求，已停止自动重试'
                    _log(kwargs, {'error': reason}, False, attempt, reason, streamed=use_stream_now)
                    raise FatalAPIError(421, reason) from e
                # 批翻只重发当前请求（可能是补译子集），与限流等共用本轮网络预算。
                _log(kwargs, {'error': str(e)}, False, attempt, str(e),
                     streamed=use_stream_now)
                if (terminal in _ABNORMAL_FINISH_REASONS
                        or not (ctx.get('retry_stream_disconnect') and e.stream_disconnected)):
                    raise
                if preserve := ctx.get('preserve_interrupted'):
                    preserve()
                reason = '响应断流，重发可能重复计费'
                retry_reasons.append(reason)
            except openai.APIStatusError as e:
                code = e.status_code
                measurement['status'] = code
                response_body, upstream = _upstream_error(e)
                if (not skip_cache and cache_field and code in (400, 422)
                        and cache_field in (upstream or '').lower()
                        and re.search(r'unsupported|not supported|unknown parameter|unrecognized|不支持',
                                      upstream, re.I)):
                    skip_cache = True
                    _log(kwargs, response_body or {'error': upstream}, False, attempt,
                         '缓存参数被拒绝', streamed=use_stream_now)
                    attempt -= 1
                    continue
                # 仅在明确不支持 stream_options 或 streaming 且尚未执行输出时回退
                if (not is_anthropic and use_stream_now and code in (400, 404, 422, 501)
                        and compat_retries < 2):
                    if use_stream_opts and _STREAM_OPTIONS_UNSUPPORTED_RE.search(upstream or ''):
                        self._no_stream_options.add(endpoint_key)
                        _log(kwargs, response_body or {'error': upstream}, False, attempt,
                             '流式兼容回退', streamed=use_stream_now)
                        compat_retries += 1
                        attempt -= 1
                        continue
                    if _STREAM_UNSUPPORTED_RE.search(upstream or ''):
                        self._non_streaming_models.add(endpoint_key)
                        want_stream = False
                        _log(kwargs, response_body or {'error': upstream}, False, attempt,
                             '流式兼容回退', streamed=use_stream_now)
                        compat_retries += 1
                        attempt -= 1
                        _emit_activity({'kind': 'stage', 'text': '接口不支持流式，已回退兼容模式'})
                        continue
                if code == 400 and _CONTEXT_OVERFLOW_RE.search(upstream or ''):
                    err = f'上下文超限（HTTP 400）：{upstream or _FATAL_REASONS[400]}'
                    _log(kwargs, response_body or {'error': err}, False, attempt, err,
                         streamed=use_stream_now)
                    raise ContextLengthError(err, 400) from e
                if code in _FATAL_REASONS:
                    err = f'API 错误 {code}：{upstream or _FATAL_REASONS[code]}'
                    _log(kwargs, response_body or {'error': err},
                         False, attempt, err, streamed=use_stream_now)
                    raise FatalAPIError(code, err) from e
                _check_http_outcome(code, e)
                reason = _RETRYABLE_REASONS.get(code, f'HTTP {code} 错误')
                retry_reasons.append(f'{reason}({code})')
                retry_after_delay = _parse_retry_after(e)
            except (openai.APITimeoutError, openai.APIConnectionError) as e:
                can_retry, cls_reason = _classify_network_error(
                    e, request_sent=attempt_request_sent)
                if can_retry:
                    unsent = True
                    reason = cls_reason
                    retry_reasons.append(reason)
                else:
                    err = f'{cls_reason}，已停止自动重试：{e}'
                    _log(kwargs, {'error': err}, False, attempt, err,
                         streamed=use_stream_now)
                    raise StreamInterruptedError(
                        err, partial_received=False, server_state_unknown=True,
                        phase='first_token' if isinstance(e, openai.APITimeoutError) else 'connection',
                    ) from e
            except Exception as e:
                if isinstance(e, FatalAPIError):
                    _log(kwargs, {'error': str(e)}, False, attempt, str(e), streamed=use_stream_now)
                    raise
                code = getattr(e, 'status_code', None)
                if code is not None:
                    measurement['status'] = code
                    response_body, upstream = _upstream_error(e)
                    if code == 400 and _CONTEXT_OVERFLOW_RE.search(upstream or ''):
                        err = f'上下文超限（HTTP 400）：{upstream or _FATAL_REASONS[400]}'
                        _log(kwargs, response_body or {'error': err}, False, attempt, err,
                             streamed=use_stream_now)
                        raise ContextLengthError(err, 400) from e
                    if code in _FATAL_REASONS:
                        err = f'API 错误 {code}：{upstream or _FATAL_REASONS[code]}'
                        _log(kwargs, response_body or {'error': err},
                             False, attempt, err, streamed=use_stream_now)
                        raise FatalAPIError(code, err) from e
                    _check_http_outcome(code, e)
                    reason = _RETRYABLE_REASONS.get(code, f'HTTP {code} 错误')
                    retry_reasons.append(f'{reason}({code})')
                    retry_after_delay = _parse_retry_after(e)
                elif (isinstance(e, (TimeoutError, ConnectionError))
                      or type(e).__name__ in ('APITimeoutError', 'APIConnectionError')):
                    can_retry, cls_reason = _classify_network_error(
                        e, request_sent=attempt_request_sent)
                    if can_retry:
                        unsent = True
                        reason = cls_reason
                        retry_reasons.append(reason)
                    else:
                        err = f'{cls_reason}，已停止自动重试：{e}'
                        _log(kwargs, {'error': err}, False, attempt, err,
                             streamed=use_stream_now)
                        raise StreamInterruptedError(
                            err, partial_received=False, server_state_unknown=True,
                            phase='first_token' if (
                                isinstance(e, TimeoutError) or type(e).__name__ == 'APITimeoutError'
                            ) else 'connection',
                        ) from e
                else:
                    _log(kwargs, {'error': str(e)}, False, attempt, str(e), streamed=use_stream_now)
                    if permit is not None and snapshot:
                        raise StreamInterruptedError('无法确认模型响应，已停止自动重试',
                                                     phase='response') from e
                    raise
            finally:
                if permit is not None and not deferred:
                    cooldown = 0
                    if response_body and 400 <= (measurement.get('status') or 0) < 500:
                        billed_usage = response_body.get('usage')
                    if measurement.get('status') == 429:
                        cooldown = retry_after_delay if retry_after_delay is not None else min(2 ** attempt, 30)
                    permit.finish(billed_usage, unsent=unsent, cooldown=cooldown)

            _log(kwargs, response_body or {'error': reason}, False, attempt, reason,
                 streamed=use_stream_now)
            if attempt < self.MAX_RETRIES:
                delay = retry_after_delay if retry_after_delay is not None else min(2 ** attempt, 30)
                _emit_activity({
                    'kind': 'retry',
                    'text': f'{reason}，{int(delay)} 秒后重试（第 {attempt + 1}/{self.MAX_RETRIES} 次）',
                    'attempt': attempt,
                })
                print(f'[API] {reason}，{delay} 秒后进行第 {attempt + 1}/{self.MAX_RETRIES} 次尝试...')
                _sleep_cancelable(delay)

        _emit_activity({'kind': 'done', 'attempt': max(1, attempt)})
        raise RetryExhaustedError(
            f'API 调用失败（已重试 {self.MAX_RETRIES} 次）：{reason}',
            attempts=self.MAX_RETRIES, reason=reason, retry_reasons=retry_reasons,
        )
