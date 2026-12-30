"""桌面启动器直接探测回环地址，不继承系统或模型代理，不跟随重定向。"""
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager, suppress
import errno
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import socket
import sys
import time


def bind_local(sock: socket.socket, host: str, preferred: int) -> int:
    """绑定调用方持有的 TCP 套接字，返回实际端口。仅端口冲突或拒绝时由系统分配。"""
    try:
        sock.bind((host, preferred))
    except OSError as exc:
        if (exc.errno not in (errno.EADDRINUSE, errno.EACCES)
                and getattr(exc, 'winerror', None) not in (10013, 10048)):
            raise
        sock.bind((host, 0))
    return sock.getsockname()[1]


MovePort = Callable[[Path, Callable[[Path], None]], None]


@contextmanager
def publish_port(home: Path, port: int) -> Iterator[MovePort]:
    """登记实际端口并持续持有目录锁，返回切换数据目录时提交新指针的回调。"""
    with ExitStack() as active:
        active.enter_context(_port_lock(home, port))

        def move(target: Path, commit: Callable[[Path], None]) -> None:
            with ExitStack() as pending:
                pending.enter_context(_port_lock(target, port))
                commit(target)
                previous = active.pop_all()
                active.enter_context(pending.pop_all())
                # 指针已切换，旧记录清理失败也不能再回滚已发布的数据。
                with suppress(OSError):
                    previous.close()

        yield move


@contextmanager
def _port_lock(home: Path, port: int) -> Iterator[None]:
    # 放在迁移目录之外。Windows 仅锁第一个字节，允许启动器读取后面五位端口。
    path = home / '.rt-service'
    with open(os.open(path, os.O_RDWR | os.O_CREAT, 0o600), 'r+b', buffering=0) as file:
        try:
            if sys.platform == 'win32':
                import msvcrt
                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                raise
            raise BlockingIOError('本数据目录已有服务运行') from exc
        file.seek(1)
        file.write(f'{port:05d}'.encode('ascii'))
        try:
            yield
        finally:
            file.seek(1)
            file.write(b'00000')


def recorded_port(home: Path) -> int | None:
    """读取最近登记的端口。无记录、启动中或内容损坏时返回 None。"""
    try:
        with (home / '.rt-service').open('rb', buffering=0) as file:
            file.seek(1)
            port = int(file.read(5))
            return port if 0 < port <= 65535 else None
    except (OSError, ValueError):
        return None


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


def _health(port: int, timeout: float, home: Path | None) -> dict | None:
    try:
        data = json.loads(request_local(port, 'GET', '/api/health', timeout))
        if (isinstance(data, dict) and data.get('ok') is True
                and isinstance(data.get('version'), str) and isinstance(data.get('home'), str)
                and (home is None or Path(data['home']).absolute() == home.absolute())):
            return data
    except (HTTPException, OSError, ValueError):
        pass
    return None


def server_alive(port: int, timeout: float = 3, home: Path | None = None) -> bool:
    return _health(port, timeout, home) is not None


def desktop_identity(port: int, home: Path) -> tuple[str, str] | None:
    """桌面探活只读取本机健康响应，同时核对数据目录、数据根和服务实例。"""
    data = _health(port, 3, home)
    if data:
        ids = data.get('data_root_id'), data.get('service_id')
        if all(isinstance(item, str) and item.strip() for item in ids):
            return ids
    return None


def wait_ready(port: int, timeout: float = 60, *, home: Path | None = None,
               process=None) -> int | None:
    """等待目标数据目录的实际监听端口，服务进程提前退出且无接管者时停止等待。"""
    deadline = time.monotonic() + timeout
    while (remaining := deadline - time.monotonic()) > 0:
        actual = recorded_port(home) if home else port
        if actual and server_alive(actual, min(remaining, 2), home):
            return actual
        if not actual and process is not None and process.poll() is not None:
            return None
        time.sleep(min(.2, max(0, deadline - time.monotonic())))
    return None
