"""GeminiCache 独立行为回归测试（全部使用 httpx.MockTransport，严禁真实联网）。"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from gemini_cache import (
    CACHED_CONTENTS_URL,
    GeminiCache,
    GeminiCacheCancelledError,
    GeminiCacheError,
)


def _rfc3339(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat().replace("+00:00", "Z")


class FakeClock:
    def __init__(self, mono: float = 1000.0, wall: float = 1760000000.0) -> None:
        self.mono = mono
        self.wall = wall

    def monotonic(self) -> float:
        return self.mono

    def time(self) -> float:
        return self.wall

    def advance(self, seconds: float) -> None:
        self.mono += seconds
        self.wall += seconds


def _make_client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_acquire_posts_expected_payload_and_reuses_cache():
    requests: list[httpx.Request] = []
    clock = FakeClock()

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.method == "POST"
        assert str(request.url) == CACHED_CONTENTS_URL
        assert request.headers["x-goog-api-key"] == "AIzaSyntheticKey0000000001"
        body = json.loads(request.content.decode("utf-8"))
        assert body == {
            "model": "models/gemini-2.5-flash",
            "systemInstruction": {"parts": [{"text": "固定系统提示"}]},
            "ttl": "300s",
        }
        return httpx.Response(
            200,
            json={
                "name": "cachedContents/cache_001",
                "expireTime": _rfc3339(clock.wall + 300),
            },
        )

    cache = GeminiCache(client=_make_client(handler), clock=clock.monotonic, wall_clock=clock.time)
    try:
        name1 = cache.acquire("scope-hash-a", "AIzaSyntheticKey0000000001", "gemini-2.5-flash", "固定系统提示")
        name2 = cache.acquire("scope-hash-a", "AIzaSyntheticKey0000000001", "models/gemini-2.5-flash", "固定系统提示")
        assert name1 == "cachedContents/cache_001"
        assert name2 == "cachedContents/cache_001"
        assert len(requests) == 1
    finally:
        cache.close()


def test_isolation_and_no_raw_secrets_in_keys_or_repr():
    counter = 0
    raw_key_1 = "AIzaSyntheticSecretOne12345"
    raw_key_2 = "AIzaSyntheticSecretTwo12345"
    raw_system_1 = "绝密系统指令-ALPHA"
    raw_system_2 = "绝密系统指令-BETA"

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal counter
        counter += 1
        return httpx.Response(200, json={"name": f"cachedContents/res_{counter}"})

    cache = GeminiCache(client=_make_client(handler))
    try:
        n1 = cache.acquire("scope-1", raw_key_1, "gemini-2.5-flash", raw_system_1)
        n2 = cache.acquire("scope-2", raw_key_1, "gemini-2.5-flash", raw_system_1)
        n3 = cache.acquire("scope-1", raw_key_2, "gemini-2.5-flash", raw_system_1)
        n4 = cache.acquire("scope-1", raw_key_1, "gemini-2.5-flash", raw_system_2)

        assert {n1, n2, n3, n4} == {
            "cachedContents/res_1",
            "cachedContents/res_2",
            "cachedContents/res_3",
            "cachedContents/res_4",
        }
        assert counter == 4

        # 键元组与 repr 中不得出现原始密钥或原始 system 文本。
        for key in cache._entries.keys():
            joined = "|".join(key)
            assert raw_key_1 not in joined
            assert raw_key_2 not in joined
            assert raw_system_1 not in joined
            assert raw_system_2 not in joined
        summary = repr(cache)
        assert raw_key_1 not in summary
        assert raw_system_1 not in summary
        assert "entries=4/8" in summary
    finally:
        cache.close()


@pytest.mark.parametrize(
    "scope,api_key,model,system",
    [
        ("", "key", "gemini-2.5-flash", "sys"),
        ("scope", "", "gemini-2.5-flash", "sys"),
        ("scope", "key", "gemini-2.5-flash", ""),
        ("scope", "key", "gemini-2.5-pro", "sys"),
        ("scope", "key", "gemini-2.0-flash", "sys"),
        ("scope", "key", "gpt-4o", "sys"),
        ("scope", "key", 123, "sys"),  # type: ignore[arg-type]
    ],
)
def test_validation_rejects_unsupported_inputs_without_http(scope, api_key, model, system):
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"name": "cachedContents/unexpected"})

    cache = GeminiCache(client=_make_client(handler))
    try:
        with pytest.raises(GeminiCacheError):
            cache.acquire(scope, api_key, model, system)
        assert not called
    finally:
        cache.close()


def test_constructor_rejects_invalid_limits():
    client = _make_client(lambda req: httpx.Response(200, json={}))
    with pytest.raises(ValueError):
        GeminiCache(max_entries=0, client=client)
    with pytest.raises(ValueError):
        GeminiCache(ttl_seconds=0, client=client)
    with pytest.raises(ValueError):
        GeminiCache(refresh_margin_seconds=-1, client=client)


def test_concurrent_acquire_deduplicates_post():
    post_count = 0
    post_lock = threading.Lock()
    entered_post = threading.Event()
    allow_finish = threading.Event()

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal post_count
        with post_lock:
            post_count += 1
        entered_post.set()
        assert allow_finish.wait(timeout=3.0)
        return httpx.Response(200, json={"name": "cachedContents/shared_1"})

    cache = GeminiCache(client=_make_client(handler))
    results: list[str] = []
    errors: list[BaseException] = []

    def worker() -> None:
        try:
            results.append(cache.acquire("scope-c", "key-c", "gemini-2.5-flash", "sys-c"))
        except BaseException as exc:
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads:
        t.start()
    assert entered_post.wait(timeout=2.0)
    allow_finish.set()
    for t in threads:
        t.join(timeout=3.0)

    assert not errors
    assert results == ["cachedContents/shared_1"] * 4
    assert post_count == 1
    cache.close()


def test_expiry_refresh_and_delete_old_entry():
    clock = FakeClock()
    events: list[tuple[str, str]] = []
    seq = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal seq
        events.append((request.method, str(request.url)))
        if request.method == "POST":
            seq += 1
            return httpx.Response(
                200,
                json={
                    "name": f"cachedContents/exp_{seq}",
                    "expireTime": _rfc3339(clock.wall + 100),
                },
            )
        return httpx.Response(200, json={})

    cache = GeminiCache(
        client=_make_client(handler),
        refresh_margin_seconds=30.0,
        clock=clock.monotonic,
        wall_clock=clock.time,
    )
    try:
        n1 = cache.acquire("scope-e", "key-e", "gemini-2.5-flash", "sys-e")
        assert n1 == "cachedContents/exp_1"

        # 距过期还剩 40s，仍可命中缓存。
        clock.advance(60.0)
        assert cache.acquire("scope-e", "key-e", "gemini-2.5-flash", "sys-e") == "cachedContents/exp_1"
        assert len([e for e in events if e[0] == "POST"]) == 1

        # 再过 15s，剩余 25s < margin(30s)，触发刷新并删除旧资源。
        clock.advance(15.0)
        n2 = cache.acquire("scope-e", "key-e", "gemini-2.5-flash", "sys-e")
        assert n2 == "cachedContents/exp_2"
        assert ("DELETE", "https://generativelanguage.googleapis.com/v1beta/cachedContents/exp_1") in events
    finally:
        cache.close()


def test_unparseable_expire_time_falls_back_to_ttl():
    clock = FakeClock()
    posts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal posts
        if request.method == "POST":
            posts += 1
            return httpx.Response(
                200,
                json={
                    "name": f"cachedContents/fb_{posts}",
                    "expireTime": "not-a-timestamp",
                },
            )
        return httpx.Response(200, json={})

    cache = GeminiCache(
        client=_make_client(handler),
        ttl_seconds=120,
        refresh_margin_seconds=20,
        clock=clock.monotonic,
        wall_clock=clock.time,
    )
    try:
        assert cache.acquire("s", "k", "gemini-2.5-flash", "sys") == "cachedContents/fb_1"
        clock.advance(99)
        assert cache.acquire("s", "k", "gemini-2.5-flash", "sys") == "cachedContents/fb_1"
        clock.advance(2)
        assert cache.acquire("s", "k", "gemini-2.5-flash", "sys") == "cachedContents/fb_2"
        assert posts == 2
    finally:
        cache.close()


def test_lru_eviction_deletes_least_recently_used():
    events: list[tuple[str, str]] = []
    seq = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal seq
        events.append((request.method, str(request.url)))
        if request.method == "POST":
            seq += 1
            return httpx.Response(200, json={"name": f"cachedContents/lru_{seq}"})
        return httpx.Response(200, json={})

    cache = GeminiCache(max_entries=2, client=_make_client(handler))
    try:
        assert cache.acquire("s1", "k", "gemini-2.5-flash", "sys1") == "cachedContents/lru_1"
        assert cache.acquire("s2", "k", "gemini-2.5-flash", "sys2") == "cachedContents/lru_2"
        # 访问 s1，使 s2 成为最久未使用。
        assert cache.acquire("s1", "k", "gemini-2.5-flash", "sys1") == "cachedContents/lru_1"
        # 新增 s3，应淘汰 s2 并触发 DELETE。
        assert cache.acquire("s3", "k", "gemini-2.5-flash", "sys3") == "cachedContents/lru_3"
        assert ("DELETE", "https://generativelanguage.googleapis.com/v1beta/cachedContents/lru_2") in events
        assert ("DELETE", "https://generativelanguage.googleapis.com/v1beta/cachedContents/lru_1") not in events
    finally:
        cache.close()


def test_cancel_before_and_during_post_cleans_up():
    deletes: list[str] = []
    entered_post = threading.Event()
    allow_finish = threading.Event()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            entered_post.set()
            assert allow_finish.wait(timeout=3.0)
            return httpx.Response(200, json={"name": "cachedContents/cancel_me"})
        deletes.append(str(request.url))
        return httpx.Response(200, json={})

    cache = GeminiCache(client=_make_client(handler))
    try:
        # 预先取消：不发送 POST。
        pre = threading.Event()
        pre.set()
        with pytest.raises(GeminiCacheCancelledError):
            cache.acquire("s-pre", "k", "gemini-2.5-flash", "sys", cancel_event=pre)
        assert not entered_post.is_set()

        # POST 途中取消且无其他等待者：返回后立即 DELETE 且不入缓存。
        cancel = threading.Event()
        exc_box: list[BaseException] = []

        def run() -> None:
            try:
                cache.acquire("s-mid", "k", "gemini-2.5-flash", "sys", cancel_event=cancel)
            except BaseException as exc:
                exc_box.append(exc)

        t = threading.Thread(target=run)
        t.start()
        assert entered_post.wait(timeout=2.0)
        cancel.set()
        allow_finish.set()
        t.join(timeout=3.0)

        assert len(exc_box) == 1
        assert isinstance(exc_box[0], GeminiCacheCancelledError)
        assert deletes == ["https://generativelanguage.googleapis.com/v1beta/cachedContents/cancel_me"]
        assert len(cache._entries) == 0
    finally:
        cache.close()


def test_leader_cancel_keeps_resource_for_active_waiter():
    deletes: list[str] = []
    entered_post = threading.Event()
    allow_finish = threading.Event()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            entered_post.set()
            assert allow_finish.wait(timeout=3.0)
            return httpx.Response(200, json={"name": "cachedContents/keep_for_waiter"})
        deletes.append(str(request.url))
        return httpx.Response(200, json={})

    cache = GeminiCache(client=_make_client(handler))
    try:
        leader_cancel = threading.Event()
        waiter_cancel = threading.Event()
        leader_err: list[BaseException] = []
        waiter_res: list[str] = []

        t1 = threading.Thread(
            target=lambda: _capture(
                lambda: cache.acquire("s-lw", "k", "gemini-2.5-flash", "sys", cancel_event=leader_cancel),
                [],
                leader_err,
            )
        )
        t2 = threading.Thread(
            target=lambda: _capture(
                lambda: cache.acquire("s-lw", "k", "gemini-2.5-flash", "sys", cancel_event=waiter_cancel),
                waiter_res,
                [],
            )
        )
        t1.start()
        assert entered_post.wait(timeout=2.0)
        t2.start()
        # 给 waiter 一点时间加入 _inflight。
        threading.Event().wait(0.05)
        leader_cancel.set()
        allow_finish.set()
        t1.join(timeout=3.0)
        t2.join(timeout=3.0)

        assert len(leader_err) == 1
        assert isinstance(leader_err[0], GeminiCacheCancelledError)
        assert waiter_res == ["cachedContents/keep_for_waiter"]
        assert deletes == []
    finally:
        cache.close()


def _capture(fn, out_res, out_err) -> None:
    try:
        out_res.append(fn())
    except BaseException as exc:
        out_err.append(exc)


def test_waiter_can_cancel_while_waiting():
    entered_post = threading.Event()
    allow_finish = threading.Event()

    def handler(request: httpx.Request) -> httpx.Response:
        entered_post.set()
        assert allow_finish.wait(timeout=3.0)
        return httpx.Response(200, json={"name": "cachedContents/waiter_cancel"})

    cache = GeminiCache(client=_make_client(handler))
    try:
        leader_res: list[str] = []
        waiter_err: list[BaseException] = []
        waiter_cancel = threading.Event()

        t1 = threading.Thread(
            target=lambda: _capture(lambda: cache.acquire("sw", "k", "gemini-2.5-flash", "sys"), leader_res, [])
        )
        t2 = threading.Thread(
            target=lambda: _capture(
                lambda: cache.acquire("sw", "k", "gemini-2.5-flash", "sys", cancel_event=waiter_cancel),
                [],
                waiter_err,
            )
        )
        t1.start()
        assert entered_post.wait(timeout=2.0)
        t2.start()
        threading.Event().wait(0.05)
        waiter_cancel.set()
        t2.join(timeout=2.0)
        allow_finish.set()
        t1.join(timeout=3.0)

        assert len(waiter_err) == 1
        assert isinstance(waiter_err[0], GeminiCacheCancelledError)
        assert leader_res == ["cachedContents/waiter_cancel"]
    finally:
        cache.close()


def test_close_deletes_entries_idempotently_and_cleans_inflight():
    deletes: list[str] = []
    entered_post = threading.Event()
    allow_finish = threading.Event()
    post_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal post_count
        if request.method == "POST":
            post_count += 1
            if post_count == 1:
                return httpx.Response(200, json={"name": "cachedContents/existing_1"})
            entered_post.set()
            assert allow_finish.wait(timeout=3.0)
            return httpx.Response(200, json={"name": "cachedContents/inflight_2"})
        deletes.append(str(request.url))
        # 模拟删除异常，验证不会阻塞关闭流程。
        if "existing_1" in str(request.url):
            raise httpx.ConnectError("boom")
        return httpx.Response(200, json={})

    cache = GeminiCache(client=_make_client(handler))
    assert cache.acquire("s1", "k1", "gemini-2.5-flash", "sys1") == "cachedContents/existing_1"

    err_box: list[BaseException] = []
    t = threading.Thread(
        target=lambda: _capture(lambda: cache.acquire("s2", "k2", "gemini-2.5-flash", "sys2"), [], err_box)
    )
    t.start()
    assert entered_post.wait(timeout=2.0)

    cache.close()
    cache.close()  # 幂等
    allow_finish.set()
    t.join(timeout=3.0)

    assert len(err_box) == 1
    assert isinstance(err_box[0], GeminiCacheCancelledError)
    assert deletes == [
        "https://generativelanguage.googleapis.com/v1beta/cachedContents/existing_1",
        "https://generativelanguage.googleapis.com/v1beta/cachedContents/inflight_2",
    ]

    with pytest.raises(GeminiCacheCancelledError):
        cache.acquire("s3", "k3", "gemini-2.5-flash", "sys3")


@pytest.mark.parametrize(
    "mode,expected_unknown,expected_status",
    [
        ("timeout", True, None),
        ("connect_error", True, None),
        ("http_500", True, 500),
        ("http_400_json", False, 400),
        ("http_403_text", False, 403),
        ("bad_json", True, 200),
        ("non_dict_json", True, 200),
        ("bad_name", True, 200),
    ],
)
def test_errors_are_sanitized_and_never_retried(mode, expected_unknown, expected_status):
    secret = "AIzaLeakedSecretValue99999"
    posts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal posts
        posts += 1
        if mode == "timeout":
            raise httpx.ReadTimeout(f"timeout with x-goog-api-key={secret}")
        if mode == "connect_error":
            raise httpx.ConnectError(f"failed key={secret}")
        if mode == "http_500":
            return httpx.Response(500, json={"error": {"message": f"server boom {secret}"}})
        if mode == "http_400_json":
            return httpx.Response(400, json={"error": {"message": f"bad request x-goog-api-key: {secret}"}})
        if mode == "http_403_text":
            return httpx.Response(403, text=f"forbidden {secret}")
        if mode == "bad_json":
            return httpx.Response(200, text="<html>not json</html>")
        if mode == "non_dict_json":
            return httpx.Response(200, json=["unexpected"])
        return httpx.Response(200, json={"name": "invalid/name"})

    cache = GeminiCache(client=_make_client(handler))
    try:
        with pytest.raises(GeminiCacheError) as exc_info:
            cache.acquire("s-err", secret, "gemini-2.5-flash", "sys-err")
        err = exc_info.value
        assert posts == 1  # 状态不明或拒绝均不自动补发
        assert err.server_state_unknown is expected_unknown
        assert err.status_code == expected_status
        assert secret not in str(err)
    finally:
        cache.close()


def test_default_owned_client_closes_cleanly():
    cache = GeminiCache()
    assert cache._owns_client is True
    cache.close()
    assert cache._client_closed is True
    # 再次关闭幂等。
    cache.close()


def test_error_detail_variants_and_naive_expire_time():
    clock = FakeClock()
    responses = [
        httpx.Response(400, json={"error": "x" * 400}),
        httpx.Response(400, text=""),
        httpx.Response(
            200,
            json={
                "name": "cachedContents/naive_ts",
                "expireTime": datetime.fromtimestamp(clock.wall + 200, tz=timezone.utc).replace(tzinfo=None).isoformat(),
            },
        ),
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return responses.pop(0)

    cache = GeminiCache(client=_make_client(handler), clock=clock.monotonic, wall_clock=clock.time)
    try:
        with pytest.raises(GeminiCacheError) as e1:
            cache.acquire("s1", "k", "gemini-2.5-flash", "sys")
        assert str(e1.value).endswith("...")

        with pytest.raises(GeminiCacheError) as e2:
            cache.acquire("s2", "k", "gemini-2.5-flash", "sys")
        assert "HTTP 400" in str(e2.value)

        assert cache.acquire("s3", "k", "gemini-2.5-flash", "sys") == "cachedContents/naive_ts"
    finally:
        cache.close()


def test_waiter_receives_leader_error():
    entered_post = threading.Event()
    allow_finish = threading.Event()

    def handler(request: httpx.Request) -> httpx.Response:
        entered_post.set()
        assert allow_finish.wait(timeout=3.0)
        return httpx.Response(503, json={"error": {"message": "overloaded"}})

    cache = GeminiCache(client=_make_client(handler))
    try:
        errs1: list[BaseException] = []
        errs2: list[BaseException] = []
        t1 = threading.Thread(target=lambda: _capture(lambda: cache.acquire("se", "k", "gemini-2.5-flash", "sys"), [], errs1))
        t2 = threading.Thread(target=lambda: _capture(lambda: cache.acquire("se", "k", "gemini-2.5-flash", "sys"), [], errs2))
        t1.start()
        assert entered_post.wait(timeout=2.0)
        t2.start()
        threading.Event().wait(0.05)
        allow_finish.set()
        t1.join(timeout=3.0)
        t2.join(timeout=3.0)

        assert len(errs1) == 1 and isinstance(errs1[0], GeminiCacheError)
        assert len(errs2) == 1 and isinstance(errs2[0], GeminiCacheError)
        assert errs1[0].server_state_unknown is True
        assert errs2[0].server_state_unknown is True
    finally:
        cache.close()
