"""Gemini OpenAI 兼容接口显式缓存资源管理模块。

职责：
- 仅面向明确支持的 ``gemini-2.5-flash`` 模型，管理固定 ``system`` 指令的
  Google Generative Language REST ``cachedContents`` 资源生命周期（可含固定工具定义）。
- 实例归属单一 ``LLMClient``，禁止任何模块级/全局密钥或缓存状态。
- 缓存键使用调用方传入的不透明 ``scope`` 哈希以及密钥、模型、内容的 SHA-256 摘要，
  不保留原始 ``system`` 正文。
- 提供同键并发去重、到期前刷新、条数上限 LRU 淘汰、取消/关闭尽力清理。
- 状态不明（超时、断连、5xx 或无效响应）禁止自动补发 POST；错误消息一律脱敏。
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from collections import OrderedDict
from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Optional

import httpx

from logger import redact

SUPPORTED_MODEL = "gemini-2.5-flash"
SUPPORTED_MODELS = frozenset({SUPPORTED_MODEL})

API_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
CACHED_CONTENTS_URL = f"{API_BASE_URL}/cachedContents"

DEFAULT_TTL_SECONDS = 300
DEFAULT_MAX_ENTRIES = 8
DEFAULT_REFRESH_MARGIN_SECONDS = 30.0
DEFAULT_TIMEOUT_SECONDS = 15.0
DELETE_TIMEOUT_SECONDS = 5.0

_RESOURCE_NAME_RE = re.compile(r"^cachedContents/[A-Za-z0-9._-]+$")
_GOOGLE_API_KEY_RE = re.compile(r"\bAIza[0-9A-Za-z_\-]{10,}\b")
_GOOG_KEY_HEADER_RE = re.compile(
    r"(?i)([\"']?x-goog-api-key[\"']?\s*[:=]\s*)(?:\"[^\"]*\"|'[^']*'|[^\s&,;]+)"
)
_WAIT_SLICE_SECONDS = 0.05
_MAX_ERROR_LENGTH = 300

CacheKey = tuple[str, str, str, str]


class GeminiCacheError(RuntimeError):
    """Gemini 显式缓存操作失败（消息已脱敏）。"""

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        server_state_unknown: bool = False,
    ) -> None:
        self.status_code = status_code
        self.server_state_unknown = server_state_unknown
        super().__init__(message)


class GeminiCacheCancelledError(GeminiCacheError):
    """缓存获取被取消或缓存管理器已关闭。"""


@dataclass(repr=False)
class _CacheEntry:
    name: str
    expires_at: float
    last_used_at: float
    api_key: str

    def clear_secret(self) -> str:
        key = self.api_key
        self.api_key = ""
        return key


@dataclass
class _Inflight:
    event: threading.Event = field(default_factory=threading.Event)
    result: Optional[str] = None
    error: Optional[BaseException] = None
    waiters: int = 1


def _sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _normalize_model(model: str) -> str:
    if not isinstance(model, str):
        raise GeminiCacheError("不支持的 Gemini 缓存模型")
    stripped = model.strip()
    name = stripped.removeprefix("models/")
    if name not in SUPPORTED_MODELS:
        raise GeminiCacheError(f"Gemini 显式缓存仅支持 {SUPPORTED_MODEL}")
    return name


def _sanitize_error(message: str, api_key: str = "") -> str:
    text = str(message)
    if api_key:
        text = text.replace(api_key, "[已过滤]")
    text = _GOOGLE_API_KEY_RE.sub("[已过滤]", text)
    text = _GOOG_KEY_HEADER_RE.sub(r"\1[已过滤]", text)
    text = redact(text)
    if len(text) > _MAX_ERROR_LENGTH:
        text = text[:_MAX_ERROR_LENGTH] + "..."
    return text


def _validate_resource_name(raw: object, *, status_code: Optional[int] = None) -> str:
    if (not isinstance(raw, str) or not _RESOURCE_NAME_RE.fullmatch(raw)
            or raw.rsplit('/', 1)[-1] in ('.', '..')):
        raise GeminiCacheError(
            "Gemini 缓存接口返回了无效的资源名称",
            status_code=status_code,
            server_state_unknown=True,
        )
    return raw


def _parse_expire_time(
    raw: object,
    now_wall: float,
    now_mono: float,
    fallback_ttl: int,
) -> float:
    if not isinstance(raw, str) or not raw.strip():
        return now_mono + fallback_ttl
    candidate = raw.strip()
    if candidate.endswith("Z"):
        candidate = candidate[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(candidate)
    except ValueError:
        return now_mono + fallback_ttl
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    remaining = dt.timestamp() - now_wall
    return now_mono + remaining


def _extract_error_detail(response: httpx.Response, api_key: str) -> str:
    detail = ""
    try:
        payload = response.json()
        if isinstance(payload, dict):
            err = payload.get("error")
            if isinstance(err, dict):
                detail = str(err.get("message") or "")
            elif isinstance(err, str):
                detail = err
    except ValueError:
        detail = response.text or ""
    if not detail:
        detail = f"HTTP {response.status_code}"
    return _sanitize_error(detail, api_key)


class GeminiCache:
    """单一 ``LLMClient`` 持有的 Gemini ``cachedContents`` 资源管理器。

    Args:
        max_entries: 最大并发保留的缓存条目数（>=1），超出按 LRU 淘汰并尽力 DELETE。
        ttl_seconds: 创建缓存时请求的 TTL（秒，>=1），默认 300s。
        refresh_margin_seconds: 距过期不足该秒数时触发刷新（>=0）。
        timeout_seconds: POST 请求超时时间（秒，>0）。
        delete_timeout_seconds: 尽力 DELETE 请求超时时间（秒，>0）。
        client: 可选外部 ``httpx.Client``（主要供测试注入 MockTransport）；
            若传入则 ``close()`` 不关闭该外部 client。
        clock: 可选单调时钟回调（秒）。
        wall_clock: 可选墙上时钟回调（秒，用于解析服务端 ``expireTime``）。
    """

    def __init__(
        self,
        *,
        max_entries: int = DEFAULT_MAX_ENTRIES,
        ttl_seconds: int = DEFAULT_TTL_SECONDS,
        refresh_margin_seconds: float = DEFAULT_REFRESH_MARGIN_SECONDS,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        delete_timeout_seconds: float = DELETE_TIMEOUT_SECONDS,
        client: Optional[httpx.Client] = None,
        clock: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], float] = time.time,
        management: Callable = nullcontext,
    ) -> None:
        if max_entries < 1:
            raise ValueError("max_entries 必须 >= 1")
        if ttl_seconds < 1:
            raise ValueError("ttl_seconds 必须 >= 1")
        if refresh_margin_seconds < 0:
            raise ValueError("refresh_margin_seconds 必须 >= 0")

        self._max_entries = max_entries
        self._ttl_seconds = ttl_seconds
        self._refresh_margin_seconds = float(refresh_margin_seconds)
        self._timeout_seconds = float(timeout_seconds)
        self._delete_timeout_seconds = float(delete_timeout_seconds)
        self._clock = clock
        self._wall_clock = wall_clock
        self._management = management

        self._owns_client = client is None
        self._client = (
            client
            if client is not None
            else httpx.Client(timeout=self._timeout_seconds, follow_redirects=False)
        )
        self._client_closed = False
        self._active_ops = 0

        self._lock = threading.Lock()
        self._entries: OrderedDict[CacheKey, _CacheEntry] = OrderedDict()
        self._inflight: dict[CacheKey, _Inflight] = {}
        self._closed = False

    def __repr__(self) -> str:
        with self._lock:
            return (
                f"<GeminiCache entries={len(self._entries)}/{self._max_entries} "
                f"closed={self._closed}>"
            )

    def acquire(
        self,
        scope: str,
        api_key: str,
        model: str,
        system: str,
        cancel_event: Optional[threading.Event] = None,
        *, declarations: Optional[list] = None, reserve: Optional[Callable] = None,
    ) -> str:
        """获取或创建固定 ``system`` 对应的 Gemini 缓存资源名（``cachedContents/...``）。

        Args:
            scope: 调用方传入的不透明范围哈希（如项目/语言/版本摘要）。
            api_key: Google API 密钥（仅用于请求头与实例内清理，不写入全局状态或日志）。
            model: 模型名称，仅支持 ``gemini-2.5-flash``（或 ``models/gemini-2.5-flash``）。
            system: 固定 system 指令正文（实例仅存储其 SHA-256 摘要）。
            declarations: 固定的函数定义，变更后必须重建资源。
            reserve: 仅创建者在 POST 前取得的出站许可，本地命中与等待者不调用。
            cancel_event: 可选取消信号；取消后停止等待并在无其他等待者时尽力清理新资源。

        Returns:
            ``cachedContents/...`` 资源名。

        Raises:
            GeminiCacheCancelledError: 已被取消或管理器已关闭。
            GeminiCacheError: 参数不支持、服务端报错或传输状态不明（不自动补发）。
        """
        if not isinstance(scope, str) or not scope:
            raise GeminiCacheError("scope 不能为空")
        if not isinstance(api_key, str) or not api_key:
            raise GeminiCacheError("api_key 不能为空")
        if not isinstance(system, str) or not system:
            raise GeminiCacheError("system 不能为空")
        normalized_model = _normalize_model(model)

        if cancel_event is not None and cancel_event.is_set():
            raise GeminiCacheCancelledError("请求已取消")

        cache_key: CacheKey = (
            scope,
            _sha256_hex(api_key),
            normalized_model,
            _sha256_hex(json.dumps([system, declarations], ensure_ascii=False)),
        )

        to_delete: list[tuple[str, str]] = []
        inflight: Optional[_Inflight] = None
        is_leader = False

        with self._lock:
            if self._closed:
                raise GeminiCacheCancelledError("Gemini 缓存已关闭")

            now = self._clock()
            existing = self._entries.get(cache_key)
            if existing is not None:
                if now < existing.expires_at - self._refresh_margin_seconds:
                    existing.last_used_at = now
                    self._entries.move_to_end(cache_key)
                    return existing.name
                expired = self._entries.pop(cache_key)
                old_key = expired.clear_secret()
                if old_key:
                    to_delete.append((expired.name, old_key))

            inflight = self._inflight.get(cache_key)
            if inflight is not None:
                inflight.waiters += 1
            else:
                inflight = _Inflight()
                self._inflight[cache_key] = inflight
                self._active_ops += 1
                is_leader = True

        # 若淘汰了即将过期的旧条目，在锁外尽力删除。
        for old_name, old_key in to_delete:
            self._best_effort_delete(old_name, old_key)

        if not is_leader:
            return self._wait_inflight(cache_key, inflight, cancel_event)

        return self._create_and_publish(
            cache_key=cache_key,
            inflight=inflight,
            api_key=api_key,
            normalized_model=normalized_model,
            system=system, declarations=declarations,
            cancel_event=cancel_event, reserve=reserve,
        )

    def _wait_inflight(
        self,
        cache_key: CacheKey,
        inflight: _Inflight,
        cancel_event: Optional[threading.Event],
    ) -> str:
        while not inflight.event.wait(timeout=_WAIT_SLICE_SECONDS):
            with self._lock:
                closed = self._closed
            if closed:
                self._release_waiter(cache_key, inflight)
                raise GeminiCacheCancelledError("Gemini 缓存已关闭")
            if cancel_event is not None and cancel_event.is_set():
                self._release_waiter(cache_key, inflight)
                raise GeminiCacheCancelledError("请求已取消")

        if inflight.error is not None:
            raise inflight.error
        assert inflight.result is not None
        return inflight.result

    def _release_waiter(self, cache_key: CacheKey, inflight: _Inflight) -> None:
        with self._lock:
            if self._inflight.get(cache_key) is inflight and inflight.waiters > 0:
                inflight.waiters -= 1

    def _create_and_publish(
        self,
        *,
        cache_key: CacheKey,
        inflight: _Inflight,
        api_key: str,
        normalized_model: str,
        system: str,
        declarations: Optional[list],
        cancel_event: Optional[threading.Event],
        reserve: Optional[Callable],
    ) -> str:
        created_name: Optional[str] = None
        cleanup_items: list[tuple[str, str]] = []
        error_to_raise: Optional[BaseException] = None
        should_close_client = False

        try:
            with self._lock:
                if self._closed:
                    raise GeminiCacheCancelledError("Gemini 缓存已关闭")
            if cancel_event is not None and cancel_event.is_set():
                raise GeminiCacheCancelledError("请求已取消")

            permit = reserve() if reserve else None
            if self._owns_client and permit is None:
                raise GeminiCacheError('缺少远端缓存发送许可，已停止创建')
            cooldown = 0
            try:
                if permit:
                    permit.mark_sent()
                created_name, expires_at = self._post_cached_content(
                    api_key=api_key,
                    normalized_model=normalized_model,
                    system=system, declarations=declarations,
                )
            except GeminiCacheError as exc:
                if exc.status_code == 429:
                    cooldown = getattr(exc, 'retry_after', 2)
                raise
            finally:
                if permit:
                    permit.finish(cooldown=cooldown)

            with self._lock:
                leader_cancelled = cancel_event is not None and cancel_event.is_set()
                if self._closed:
                    cleanup_items.append((created_name, api_key))
                    created_name = None
                    error_to_raise = GeminiCacheCancelledError("Gemini 缓存已关闭")
                elif leader_cancelled and inflight.waiters <= 1:
                    cleanup_items.append((created_name, api_key))
                    created_name = None
                    error_to_raise = GeminiCacheCancelledError("请求已取消")
                else:
                    now = self._clock()
                    prev = self._entries.pop(cache_key, None)
                    if prev is not None:
                        prev_key = prev.clear_secret()
                        if prev_key and prev.name != created_name:
                            cleanup_items.append((prev.name, prev_key))

                    self._entries[cache_key] = _CacheEntry(
                        name=created_name,
                        expires_at=expires_at,
                        last_used_at=now,
                        api_key=api_key,
                    )
                    self._entries.move_to_end(cache_key)

                    while len(self._entries) > self._max_entries:
                        _, evicted = self._entries.popitem(last=False)
                        evicted_key = evicted.clear_secret()
                        if evicted_key:
                            cleanup_items.append((evicted.name, evicted_key))

                    inflight.result = created_name
                    if leader_cancelled:
                        error_to_raise = GeminiCacheCancelledError("请求已取消")

        except BaseException as exc:
            error_to_raise = exc
        finally:
            with self._lock:
                if self._inflight.get(cache_key) is inflight:
                    del self._inflight[cache_key]
                if inflight.result is None and inflight.error is None:
                    inflight.error = error_to_raise
                inflight.event.set()

        try:
            for res_name, res_key in cleanup_items:
                self._best_effort_delete(res_name, res_key)
        finally:
            with self._lock:
                self._active_ops -= 1
                if self._closed and self._active_ops == 0 and self._owns_client and not self._client_closed:
                    self._client_closed = True
                    should_close_client = True
            if should_close_client:
                self._safe_close_client()

        if error_to_raise is not None:
            raise error_to_raise
        assert created_name is not None
        return created_name

    def _post_cached_content(
        self,
        *,
        api_key: str,
        normalized_model: str,
        system: str,
        declarations: Optional[list],
    ) -> tuple[str, float]:
        payload = {
            "model": f"models/{normalized_model}",
            "systemInstruction": {"parts": [{"text": system}]},
            "ttl": f"{self._ttl_seconds}s",
        }
        if declarations:
            payload["tools"] = [{"functionDeclarations": declarations}]
        headers = {
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
        }
        try:
            response = self._client.post(
                CACHED_CONTENTS_URL,
                headers=headers,
                json=payload,
                timeout=self._timeout_seconds,
                follow_redirects=False,
            )
        except httpx.TimeoutException as exc:
            raise GeminiCacheError(
                f"创建 Gemini 缓存超时（状态不明，不自动补发）: {_sanitize_error(str(exc), api_key)}",
                server_state_unknown=True,
            ) from exc
        except httpx.RequestError as exc:
            raise GeminiCacheError(
                f"创建 Gemini 缓存网络失败（状态不明，不自动补发）: {_sanitize_error(str(exc), api_key)}",
                server_state_unknown=True,
            ) from exc

        if 300 <= response.status_code < 400 or response.status_code >= 500:
            detail = _extract_error_detail(response, api_key)
            raise GeminiCacheError(
                f"创建 Gemini 缓存服务端错误（HTTP {response.status_code}，状态不明，不自动补发）: {detail}",
                status_code=response.status_code,
                server_state_unknown=True,
            )
        if response.status_code >= 400:
            detail = _extract_error_detail(response, api_key)
            error = GeminiCacheError(
                f"创建 Gemini 缓存被拒绝（HTTP {response.status_code}）: {detail}",
                status_code=response.status_code,
                server_state_unknown=False,
            )
            if response.status_code == 429:
                from llm_client import _parse_retry_after
                error.retry_after = _parse_retry_after(httpx.HTTPStatusError(
                    'busy', request=response.request, response=response)) or 2
            raise error

        try:
            data = response.json()
        except ValueError as exc:
            raise GeminiCacheError(
                "Gemini 缓存接口返回了无效 JSON（状态不明，不自动补发）",
                status_code=response.status_code,
                server_state_unknown=True,
            ) from exc

        if not isinstance(data, dict):
            raise GeminiCacheError(
                "Gemini 缓存接口返回格式异常（状态不明，不自动补发）",
                status_code=response.status_code,
                server_state_unknown=True,
            )

        name = _validate_resource_name(data.get("name"), status_code=response.status_code)
        expires_at = _parse_expire_time(
            data.get("expireTime"),
            now_wall=self._wall_clock(),
            now_mono=self._clock(),
            fallback_ttl=self._ttl_seconds,
        )
        return name, expires_at

    def _best_effort_delete(self, name: str, api_key: str) -> None:
        if not name or not api_key:
            return
        url = f"{API_BASE_URL}/{name}"
        try:
            with self._management():
                self._client.delete(
                    url,
                    headers={"x-goog-api-key": api_key},
                    timeout=self._delete_timeout_seconds,
                )
        except Exception:
            # 尽力清理：删除失败不掩盖主流程错误，也不向外泄漏密钥。
            pass

    def _safe_close_client(self) -> None:
        try:
            self._client.close()
        except Exception:
            pass

    def close(self) -> None:
        """关闭管理器并尽力 DELETE 所有已知缓存资源（幂等）。"""
        to_delete: list[tuple[str, str]] = []
        should_close_client = False

        with self._lock:
            self._closed = True
            while self._entries:
                _, entry = self._entries.popitem(last=False)
                key = entry.clear_secret()
                if key:
                    to_delete.append((entry.name, key))
            has_active = self._active_ops > 0
            if not has_active and self._owns_client and not self._client_closed:
                self._client_closed = True
                should_close_client = True

        for name, api_key in to_delete:
            self._best_effort_delete(name, api_key)

        if should_close_client:
            self._safe_close_client()
