import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import local_service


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
