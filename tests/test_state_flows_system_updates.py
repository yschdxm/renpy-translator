"""系统生命周期 API 与更新检查 API 测试。

严格隔离：不触及真实网络、真实注册表、进程退出或 SIGINT；
更新检查通过本地回环 HTTP 服务验证主接口、302 降级与异常路径。
"""
import asyncio
import json
import signal
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest
from fastapi import FastAPI

from server.api import system as system_api
from server.api import updates as updates_api
from server.errors import register_error_handlers
from server.state import AppState


@pytest.fixture
def isolated_app(tmp_path):
    app = FastAPI()
    register_error_handlers(app)
    app.state.app_state = AppState(tmp_path)
    app.include_router(system_api.router, prefix='/api')
    app.include_router(updates_api.router, prefix='/api')
    try:
        yield app, app.state.app_state
    finally:
        app.state.app_state.app_db.close()


# ---- server/api/system.py ----

def test_arm_exit_watchdog_invokes_os_exit_after_delay(monkeypatch):
    """看门狗线程在超时后调用 os._exit(0)，且以 daemon 线程启动。"""
    # 同步执行线程体，绝不让延迟退出逻辑在测试环境恢复后运行。
    from unittest.mock import Mock

    thread = Mock()
    monkeypatch.setattr(system_api, 'threading', Mock(Thread=thread))
    monkeypatch.setattr(system_api, 'time', Mock())
    exit_process = Mock()
    monkeypatch.setattr('os._exit', exit_process)
    system_api._arm_exit_watchdog(seconds=7.5)
    thread.return_value.start.assert_called_once_with()
    assert thread.call_args.kwargs['daemon'] is True
    thread.call_args.kwargs['target']()
    system_api.time.sleep.assert_called_once_with(7.5)
    exit_process.assert_called_once_with(0)


async def test_schedule_restart_publishes_event_writes_flag_and_signals(
    isolated_app, monkeypatch,
):
    """schedule_restart 依次广播 restarting、写 data/restart.flag、延迟发 SIGINT 并布防看门狗。"""
    _, state = isolated_app
    queue = state.bus.subscribe(system_api.APP_CHANNEL)
    signals = []
    watchdog_calls = []
    sig_done = threading.Event()

    async def fast_async_sleep(_seconds):
        return None

    def fake_raise(sig):
        signals.append(sig)
        sig_done.set()

    monkeypatch.setattr(system_api.asyncio, 'sleep', fast_async_sleep)
    monkeypatch.setattr(system_api.time, 'sleep', lambda _s: None)
    monkeypatch.setattr(system_api.signal, 'raise_signal', fake_raise)
    monkeypatch.setattr(
        system_api, '_arm_exit_watchdog',
        lambda seconds=25: watchdog_calls.append(seconds),
    )

    try:
        system_api.schedule_restart(state)
        event = await asyncio.wait_for(queue.get(), timeout=2.0)
        assert event['data'] == {'type': 'restarting'}

        assert await asyncio.to_thread(sig_done.wait, 2.0)
        flag = state.root / 'data' / 'restart.flag'
        assert flag.read_text(encoding='utf-8') == '1'
        assert signals == [signal.SIGINT]
        assert watchdog_calls == [25]
    finally:
        state.bus.unsubscribe(system_api.APP_CHANNEL, queue)


async def test_shutdown_endpoint_broadcasts_and_arms_exit(isolated_app, monkeypatch):
    """POST /api/shutdown 先广播 shutdown，再返回 200 并异步触发 SIGINT + 看门狗。"""
    app, state = isolated_app
    queue = state.bus.subscribe(system_api.APP_CHANNEL)
    signals = []
    watchdog_calls = []
    sig_done = threading.Event()

    async def fast_async_sleep(_seconds):
        return None

    def fake_raise(sig):
        signals.append(sig)
        sig_done.set()

    monkeypatch.setattr(system_api.asyncio, 'sleep', fast_async_sleep)
    monkeypatch.setattr(system_api.time, 'sleep', lambda _s: None)
    monkeypatch.setattr(system_api.signal, 'raise_signal', fake_raise)
    monkeypatch.setattr(
        system_api, '_arm_exit_watchdog',
        lambda seconds=25: watchdog_calls.append(seconds),
    )

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url='http://test') as client:
            resp = await client.post('/api/shutdown')
        assert resp.status_code == 200
        assert resp.json() == {'ok': True, 'message': '服务正在停止'}

        event = await asyncio.wait_for(queue.get(), timeout=2.0)
        assert event['data'] == {'type': 'shutdown'}
        assert await asyncio.to_thread(sig_done.wait, 2.0)
        assert signals == [signal.SIGINT]
        assert watchdog_calls == [25]
    finally:
        state.bus.unsubscribe(system_api.APP_CHANNEL, queue)


async def test_app_events_sse_streams_restarting_then_closes_on_shutdown(isolated_app):
    """GET /api/events 顺序推送非终态与 shutdown 事件，并在关闭后取消订阅。"""
    app, state = isolated_app
    received = []

    async def _publish_later():
        # 等待订阅者注册完成
        for _ in range(50):
            if state.bus._subs.get(system_api.APP_CHANNEL):
                break
            await asyncio.sleep(0.01)
        state.bus.publish(system_api.APP_CHANNEL, {
            'seq': 0, 'kind': 'app', 'data': {'type': 'restarting'},
        })
        state.bus.publish(system_api.APP_CHANNEL, {
            'seq': 0, 'kind': 'app', 'data': {'type': 'shutdown'},
        })

    publisher = asyncio.create_task(_publish_later())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url='http://test') as client:
        async with client.stream('GET', '/api/events') as resp:
            assert resp.status_code == 200
            async for line in resp.aiter_lines():
                if line.startswith('data:'):
                    received.append(json.loads(line[5:].strip()))
    await publisher

    assert received == [{'type': 'restarting'}, {'type': 'shutdown'}]
    assert not state.bus._subs.get(system_api.APP_CHANNEL)


# ---- server/api/updates.py ----

@pytest.fixture
def loopback_release_server():
    """本地回环 HTTP 服务模拟 GitHub API 与 releases/latest 302 降级。"""
    behavior = {
        'api_status': 200,
        'api_body': {},
        'page_status': 302,
        'page_location': 'https://example.invalid/releases/tag/v9.9.9',
    }

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == '/api/latest':
                body = json.dumps(behavior['api_body']).encode('utf-8')
                self.send_response(behavior['api_status'])
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path == '/page/latest':
                self.send_response(behavior['page_status'])
                if behavior['page_location'] is not None:
                    self.send_header('Location', behavior['page_location'])
                self.end_headers()
                return
            self.send_response(404)
            self.end_headers()

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f'http://127.0.0.1:{server.server_address[1]}'
    try:
        yield base, behavior
    finally:
        server.shutdown()
        server.server_close()


async def test_check_update_primary_api_truncates_notes_and_detects_upgrade(
    isolated_app, loopback_release_server, monkeypatch,
):
    """GitHub API 主路径正常返回时截断超长说明并正确判断是否可升级。"""
    app, _ = isolated_app
    base, behavior = loopback_release_server
    behavior['api_status'] = 200
    behavior['api_body'] = {
        'tag_name': 'v2.5.0',
        'html_url': f'{base}/releases/v2.5.0',
        'body': 'N' * 2500,
        'published_at': '2026-12-01T00:00:00Z',
    }
    monkeypatch.setattr(updates_api, 'RELEASES_LATEST', f'{base}/api/latest')
    monkeypatch.setattr(updates_api, 'RELEASES_PAGE', f'{base}/page/latest')
    monkeypatch.setattr(updates_api, 'app_version', lambda: 'v2.4.0')

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url='http://test') as client:
        resp = await client.get('/api/updates/check')
    assert resp.status_code == 200
    data = resp.json()
    assert data['current'] == 'v2.4.0'
    assert data['latest'] == 'v2.5.0'
    assert data['has_update'] is True
    assert data['url'] == f'{base}/releases/v2.5.0'
    assert len(data['notes']) == 2000
    assert data['published_at'] == '2026-12-01T00:00:00Z'


async def test_check_update_falls_back_to_302_redirect_location(
    isolated_app, loopback_release_server, monkeypatch,
):
    """主 API 返回 403 限流时自动降级读取 releases/latest 的 302 Location tag。"""
    app, _ = isolated_app
    base, behavior = loopback_release_server
    behavior['api_status'] = 403
    behavior['api_body'] = {'message': 'rate limit exceeded'}
    behavior['page_status'] = 302
    behavior['page_location'] = f'{base}/releases/tag/v3.0.0'
    monkeypatch.setattr(updates_api, 'RELEASES_LATEST', f'{base}/api/latest')
    monkeypatch.setattr(updates_api, 'RELEASES_PAGE', f'{base}/page/latest')
    monkeypatch.setattr(updates_api, 'app_version', lambda: 'v3.0.0')

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url='http://test') as client:
        resp = await client.get('/api/updates/check')
    assert resp.status_code == 200
    data = resp.json()
    assert data['latest'] == 'v3.0.0'
    assert data['has_update'] is False
    assert data['url'] == f'{base}/releases/tag/v3.0.0'
    assert data['notes'] == ''
    assert data['published_at'] == ''


@pytest.mark.parametrize('page_status,page_location', [
    (200, None),             # 未按预期重定向 → RuntimeError
    (302, ''),               # 重定向缺少 Location/tag → 重抛 HTTPError
    (500, None),             # 非重定向 HTTP 错误 → 重抛 HTTPError
])
async def test_check_update_returns_502_when_primary_and_fallback_fail(
    isolated_app, loopback_release_server, monkeypatch, page_status, page_location,
):
    """主接口与 302 降级均失败时返回 502 UPDATE_CHECK_FAILED 并写入错误日志。"""
    app, state = isolated_app
    base, behavior = loopback_release_server
    behavior['api_status'] = 403
    behavior['page_status'] = page_status
    behavior['page_location'] = page_location
    monkeypatch.setattr(updates_api, 'RELEASES_LATEST', f'{base}/api/latest')
    monkeypatch.setattr(updates_api, 'RELEASES_PAGE', f'{base}/page/latest')

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url='http://test') as client:
        resp = await client.get('/api/updates/check')
    assert resp.status_code == 502
    assert resp.json()['error']['code'] == 'UPDATE_CHECK_FAILED'
    assert any(entry['panel'] == 'settings' and '检查更新失败' in entry['message']
               for entry in state.log_buffer)


async def test_check_update_dev_version_reports_no_update(
    isolated_app, loopback_release_server, monkeypatch,
):
    """本地 dev 版本无法解析时不误报升级。"""
    app, _ = isolated_app
    base, behavior = loopback_release_server
    behavior['api_status'] = 200
    behavior['api_body'] = {'tag_name': 'v9.0.0', 'html_url': f'{base}/v9'}
    monkeypatch.setattr(updates_api, 'RELEASES_LATEST', f'{base}/api/latest')
    monkeypatch.setattr(updates_api, 'RELEASES_PAGE', f'{base}/page/latest')
    monkeypatch.setattr(updates_api, 'app_version', lambda: 'dev-local')

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url='http://test') as client:
        resp = await client.get('/api/updates/check')
    assert resp.status_code == 200
    assert resp.json()['has_update'] is False


async def test_auto_check_and_changelog_shown_settings_roundtrip(isolated_app):
    """自动更新检查开关与已展示更新日志版本读写持久化到 app.db。"""
    app, state = isolated_app
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url='http://test') as client:
        # 缺省开启自动检查
        assert (await client.get('/api/updates/auto-check')).json() == {'enabled': True}
        assert (await client.put('/api/updates/auto-check', json={'enabled': False})).json() == {'ok': True}
        assert state.app_db.get_setting('auto_update_check') == '0'
        assert (await client.get('/api/updates/auto-check')).json() == {'enabled': False}
        assert (await client.put('/api/updates/auto-check', json={'enabled': True})).json() == {'ok': True}
        assert state.app_db.get_setting('auto_update_check') == '1'

        # 更新日志版本记录
        assert (await client.get('/api/updates/changelog-shown')).json() == {'version': ''}
        assert (await client.put('/api/updates/changelog-shown', json={'version': 'v2.4.0'})).json() == {'ok': True}
        assert state.app_db.get_setting('changelog_shown_version') == 'v2.4.0'
        assert (await client.get('/api/updates/changelog-shown')).json() == {'version': 'v2.4.0'}
