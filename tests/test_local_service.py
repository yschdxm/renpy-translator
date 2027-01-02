import json
import errno
import socket
from unittest.mock import Mock
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import local_service
import pytest


def test_desktop_health_is_local_bounded_and_complete(tmp_path, monkeypatch):
    import asyncio
    from types import SimpleNamespace as Obj
    from server.api import health

    monkeypatch.setenv('RT_HOME', str(tmp_path))
    workspace = Obj(data_root_id='root', service_id='instance', jobs=['x' * 80000])
    request = Obj(scope={}, app=Obj(state=Obj(app_state=Obj(workspaces=workspace))))
    body = asyncio.run(health(request))
    assert (body['data_root_id'], body['service_id']) == ('root', 'instance')
    assert len(json.dumps(body)) < 4096
    fetch = Mock(return_value=json.dumps(body))
    monkeypatch.setattr(local_service, 'request_local', fetch)
    assert local_service.desktop_identity(8100, tmp_path) == ('root', 'instance')
    fetch.assert_called_once_with(8100, 'GET', '/api/health', 3)
    assert local_service.desktop_identity(8100, tmp_path / 'other') is None
    for key in ('service_id', 'data_root_id'):
        for value in ('', 42, None):
            fetch.return_value = json.dumps({**body, key: value})
            assert local_service.desktop_identity(8100, tmp_path) is None
    request.scope['rt_lan'] = True
    assert not {'service_id', 'data_root_id'} & asyncio.run(health(request)).keys()


def test_probe_ignores_proxy_retries_and_checks_response(monkeypatch):
    monkeypatch.setenv('http_proxy', 'http://127.0.0.1:1')
    monkeypatch.setenv('no_proxy', '')
    replies = [(200, {}), (503, {}), (200, dict(ok=True, version='0.5.16', home='test'))]

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            assert self.path == '/api/health'
            code, data = replies.pop(0)
            self.send_response(code)
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())

    with HTTPServer(('127.0.0.1', 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            assert not local_service.server_alive(server.server_port)
            assert local_service.wait_ready(server.server_port, timeout=3)
            assert not replies
        finally:
            server.shutdown()
            thread.join()


def test_unavailable_service_times_out(monkeypatch):
    monkeypatch.setattr(local_service, 'server_alive', lambda *args: False)
    assert not local_service.wait_ready(1, timeout=.01)


def test_occupied_port_keeps_original_listener_and_reserves_another():
    with socket.socket() as other, socket.socket() as service:
        other.bind(('127.0.0.1', 0))
        other.listen()
        desired = other.getsockname()[1]
        actual = local_service.bind_local(service, '127.0.0.1', desired)
        assert actual != desired and service.getsockname() == ('127.0.0.1', actual)
        service.listen()
        with socket.create_connection(('127.0.0.1', actual), timeout=1):
            service.accept()[0].close()
        with socket.create_connection(('127.0.0.1', desired), timeout=1):
            other.accept()[0].close()


def test_exclusion_retries_only_port_and_invalid_host_is_not_masked():
    sock = Mock()
    sock.bind.side_effect = [PermissionError(errno.EACCES, 'access denied'), None]
    sock.getsockname.return_value = ('192.168.1.10', 53333)
    assert local_service.bind_local(sock, '192.168.1.10', 7900) == 53333
    assert [c.args for c in sock.bind.call_args_list] == [
        (('192.168.1.10', 7900),), (('192.168.1.10', 0),)]
    sock.reset_mock()
    sock.bind.side_effect = OSError(errno.EADDRNOTAVAIL, 'bad host')
    with pytest.raises(OSError, match='bad host'):
        local_service.bind_local(sock, '192.168.1.10', 7900)
    sock.bind.assert_called_once()


def test_service_record_exclusion_and_unrelated_home(tmp_path, monkeypatch):
    with local_service.publish_port(tmp_path, 43210):
        assert local_service.recorded_port(tmp_path) == 43210
        with pytest.raises(BlockingIOError):
            with local_service.publish_port(tmp_path, 12345):
                pytest.fail('重复服务不能同时操作同一数据目录')
        assert local_service.recorded_port(tmp_path) == 43210
        response = json.dumps(dict(ok=True, version='1', home=str(tmp_path))).encode()
        monkeypatch.setattr(local_service, 'request_local', lambda *args: response)
        assert local_service.wait_ready(7900, home=tmp_path) == 43210
        assert not local_service.server_alive(43210, home=tmp_path / 'another')
    assert local_service.recorded_port(tmp_path) is None
