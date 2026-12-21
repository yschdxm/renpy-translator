"""桌面启动器直接探测回环地址，不继承系统或模型代理，不跟随重定向。"""
from http.client import HTTPConnection, HTTPException
import json
import time


def request_local(port: int, method: str, path: str, timeout: float):
    conn = HTTPConnection('127.0.0.1', port, timeout=timeout)
    try:
        conn.request(method, path, headers={'Connection': 'close'})
        response = conn.getresponse()
        if response.status != 200:
            raise HTTPException(f'HTTP {response.status}')
        return response.read(65536)
    finally:
        conn.close()


def server_alive(port: int, timeout: float = 3) -> bool:
    try:
        data = json.loads(request_local(port, 'GET', '/api/health', timeout))
        return (isinstance(data, dict) and data.get('ok') is True
                and isinstance(data.get('version'), str) and isinstance(data.get('home'), str))
    except (HTTPException, OSError, ValueError):
        return False


def wait_ready(port: int, timeout: float = 60) -> bool:
    deadline = time.monotonic() + timeout
    while (remaining := deadline - time.monotonic()) > 0:
        if server_alive(port, min(remaining, 2)):
            return True
        time.sleep(min(.2, max(0, deadline - time.monotonic())))
    return False
