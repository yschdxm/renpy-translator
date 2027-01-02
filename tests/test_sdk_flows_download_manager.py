"""真实生产边界下的 SDK 下载与 SDKManager 流程测试。

覆盖 server/sdk_download.py 与 src/sdk_manager.py 的关键路径：
- 本地回环 HTTP 服务器提供真实 zip / tar.bz2 归档与异常响应
- 取消、损坏包、Content-Length 缺失、原子替换与失败回滚
- 平台包选择、错误分类、ScopedJob 进度映射、ensure_sdk 重试与兜底
- SDKManager 版本探测、.macho 还原、子进程运行/取消/超时/崩溃重试/后代等待
"""
from __future__ import annotations

import asyncio
import http.server
import io
import os
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

import sdk_manager
from sdk_manager import (
    SDKManager,
    _kill_descendants,
    _posix_group_alive,
    _runtime_python_major,
    _script_version,
    detect_engine_version_info,
    find_installed_sdks,
    unmangle_mac_binaries,
)
from server import sdk_download as sd
from server.jobs import JobCancelled


class _FakeLogger:
    def __init__(self):
        self.infos = []
        self.warnings = []

    def info(self, msg, **kwargs):
        self.infos.append(msg)

    def warning(self, msg, **kwargs):
        self.warnings.append(msg)


class _FakeJob:
    def __init__(self):
        self.cancel_event = threading.Event()
        self.logs = []
        self.progress = []

    def emit_log(self, msg):
        self.logs.append(msg)

    def emit_progress(self, value, text=''):
        self.progress.append((value, text))

    def check_cancelled(self):
        if self.cancel_event.is_set():
            raise JobCancelled()


class _FakeState:
    def __init__(self, sdk_mgr=None):
        self.logger = _FakeLogger()
        self.sdk_manager = sdk_mgr or SDKManager()

    async def run_sync(self, fn, *args, **kwargs):
        return fn(*args, **kwargs)


def _exe_name() -> str:
    return 'renpy.exe' if sys.platform == 'win32' else 'renpy.sh'


def _make_zip_bytes(sdk_name: str, *, valid: bool = True, extra_files: int = 0) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as zf:
        if valid:
            zf.writestr(f'{sdk_name}/{_exe_name()}', b'#!/bin/sh\n')
            zf.writestr(f'{sdk_name}/renpy/__init__.py', 'version_tuple = (8, 5, 3, 0)\n')
        else:
            zf.writestr(f'{sdk_name}/README.txt', b'not an sdk')
        for i in range(extra_files):
            zf.writestr(f'{sdk_name}/data/f{i}.txt', f'item-{i}')
    return buf.getvalue()


def _make_tarbz2_bytes(sdk_name: str, *, valid: bool = True, extra_files: int = 0) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w:bz2') as tf:
        def _add(arcname: str, data: bytes):
            info = tarfile.TarInfo(arcname)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))

        if valid:
            _add(f'{sdk_name}/{_exe_name()}', b'#!/bin/sh\n')
        else:
            _add(f'{sdk_name}/README.txt', b'not an sdk')
        for i in range(extra_files):
            _add(f'{sdk_name}/data/f{i}.txt', f'item-{i}'.encode())
    return buf.getvalue()


def _start_local_server(payload: bytes, *, omit_content_length: bool = False):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            if not omit_content_length:
                self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format, *args):
            pass

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f'http://127.0.0.1:{port}'


# ---------------- server/sdk_download.py ----------------

@pytest.mark.parametrize('plat,mach,expected', [
    ('win32', 'AMD64', ('renpy-8.5.3-sdk.zip', 'zip')),
    ('darwin', 'arm64', ('renpy-8.5.3-sdk.dmg', 'dmg')),
    ('linux', 'aarch64', ('renpy-8.5.3-sdkarm.tar.bz2', 'tarbz2')),
    ('linux', 'arm64', ('renpy-8.5.3-sdkarm.tar.bz2', 'tarbz2')),
    ('linux', 'x86_64', ('renpy-8.5.3-sdk.tar.bz2', 'tarbz2')),
])
def test_sdk_package_selects_by_platform_and_arch(monkeypatch, plat, mach, expected):
    monkeypatch.setattr(sys, 'platform', plat)
    monkeypatch.setattr('platform.machine', lambda: mach)
    assert sd.sdk_package('8.5.3') == expected


def test_classify_download_error():
    err404 = urllib.error.HTTPError('u', 404, 'Not Found', None, None)
    err429 = urllib.error.HTTPError('u', 429, 'Too Many', None, None)
    err503 = urllib.error.HTTPError('u', 503, 'Unavailable', None, None)
    err403 = urllib.error.HTTPError('u', 403, 'Forbidden', None, None)
    assert sd._classify_download_error(err404) == 'missing'
    assert sd._classify_download_error(err429) == 'transient'
    assert sd._classify_download_error(err503) == 'transient'
    assert sd._classify_download_error(err403) == 'fatal'
    assert sd._classify_download_error(urllib.error.URLError('dns')) == 'transient'
    assert sd._classify_download_error(OSError('reset')) == 'transient'
    assert sd._classify_download_error(RuntimeError('bad content')) == 'fatal'


def test_scoped_job_forwards_without_callback():
    job = _FakeJob()
    scoped = sd.ScopedJob(job)
    assert scoped.cancel_event is job.cancel_event
    scoped.emit_log('hi')
    scoped.emit_progress(0.5, 'half')
    assert job.logs == ['hi']
    assert job.progress == [(0.5, 'half')]


def test_download_zip_installs_and_replaces_existing_sdk(tmp_path, monkeypatch):
    version = '8.5.3'
    sdk_name = f'renpy-{version}-sdk'
    old_sdk = tmp_path / 'tools' / sdk_name
    old_sdk.mkdir(parents=True)
    (old_sdk / 'stale.txt').write_text('old', encoding='utf-8')

    payload = _make_zip_bytes(sdk_name, valid=True, extra_files=2)
    server, base_url = _start_local_server(payload)
    try:
        import urllib.request
        orig_open = urllib.request.urlopen
        monkeypatch.setattr(sd, 'sdk_package', lambda v: (f'renpy-{v}-sdk.zip', 'zip'))
        monkeypatch.setattr(
            urllib.request, 'urlopen',
            lambda url, timeout=60: orig_open(f'{base_url}/pkg.zip', timeout=timeout),
        )
        state = _FakeState()
        job = _FakeJob()
        res = asyncio.run(sd.make_download_body(state, version, locked=False)(job))
    finally:
        server.shutdown()
        server.server_close()

    installed = Path(res['sdk_path'])
    assert installed == old_sdk
    assert (installed / _exe_name()).is_file()
    assert not (installed / 'stale.txt').exists()
    assert not list((tmp_path / 'tools').glob('*.bak'))
    assert not list((tmp_path / 'tools').glob('*.part'))
    assert job.progress[-1] == (1.0, 'SDK 就绪')


def test_download_missing_content_length_cleans_part(tmp_path, monkeypatch):
    payload = _make_zip_bytes('renpy-8.5.3-sdk', valid=True)
    server, base_url = _start_local_server(payload, omit_content_length=True)
    try:
        import urllib.request
        orig_open = urllib.request.urlopen
        monkeypatch.setattr(sd, 'sdk_package', lambda v: (f'renpy-{v}-sdk.zip', 'zip'))
        monkeypatch.setattr(
            urllib.request, 'urlopen',
            lambda url, timeout=60: orig_open(f'{base_url}/pkg.zip', timeout=timeout),
        )
        state = _FakeState()
        job = _FakeJob()
        with pytest.raises(RuntimeError, match='未返回文件大小'):
            asyncio.run(sd.make_download_body(state, '8.5.3', locked=True)(job))
    finally:
        server.shutdown()
        server.server_close()
    assert not list((tmp_path / 'tools').glob('*.part'))


@pytest.mark.parametrize('size', [3, 10])
def test_inconsistent_download_size_is_not_reported_complete(tmp_path, monkeypatch, size):
    from io import BytesIO
    import urllib.request
    resp = BytesIO(b'data')
    resp.headers = {'Content-Length': str(size)}
    monkeypatch.setattr(urllib.request, 'urlopen', lambda *a, **kw: resp)
    job = _FakeJob()
    with pytest.raises(RuntimeError, match='大小不符'):
        asyncio.run(sd.make_download_body(_FakeState(), '8.5.3', locked=True)(job))
    assert not list((tmp_path / 'tools').glob('*.part'))
    assert all('下载完成' not in line for line in job.logs)


def test_download_cancel_during_stream_and_extract(tmp_path, monkeypatch):
    import urllib.request
    orig_open = urllib.request.urlopen

    # 1) 流式下载中取消
    class _CancelResp:
        def __init__(self, job):
            self.headers = {'Content-Length': '1024'}
            self._job = job

        def read(self, n):
            self._job.cancel_event.set()
            return b'x' * 16

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    job1 = _FakeJob()
    monkeypatch.setattr(sd, 'sdk_package', lambda v: (f'renpy-{v}-sdk.zip', 'zip'))
    monkeypatch.setattr(urllib.request, 'urlopen', lambda url, timeout=60: _CancelResp(job1))
    with pytest.raises(JobCancelled):
        asyncio.run(sd.make_download_body(_FakeState(), '8.5.3', locked=True)(job1))
    assert not list((tmp_path / 'tools').glob('*.part'))

    # 2) zip 开始按字节解压时取消
    payload = _make_zip_bytes('renpy-8.5.3-sdk', valid=True, extra_files=30)
    server, base_url = _start_local_server(payload)
    try:
        monkeypatch.setattr(
            urllib.request, 'urlopen',
            lambda url, timeout=60: orig_open(f'{base_url}/pkg.zip', timeout=timeout),
        )
        job2 = _FakeJob()
        orig_emit = job2.emit_progress

        def _emit_and_cancel(v, text=''):
            orig_emit(v, text)
            if '正在解压 SDK... (0/' in text:
                job2.cancel_event.set()

        job2.emit_progress = _emit_and_cancel
        with pytest.raises(JobCancelled):
            asyncio.run(sd.make_download_body(_FakeState(), '8.5.3', locked=True)(job2))
        assert any('正在解压' in text for _, text in job2.progress)
    finally:
        server.shutdown()
        server.server_close()
    assert not list((tmp_path / 'tools').glob('*.tmp'))


def test_download_invalid_zip_and_move_rollback(tmp_path, monkeypatch):
    import shutil
    import urllib.request

    # 无效包（缺少可执行文件）
    bad_payload = _make_zip_bytes('renpy-8.5.3-sdk', valid=False)
    server, base_url = _start_local_server(bad_payload)
    try:
        orig_open = urllib.request.urlopen
        monkeypatch.setattr(sd, 'sdk_package', lambda v: (f'renpy-{v}-sdk.zip', 'zip'))
        monkeypatch.setattr(
            urllib.request, 'urlopen',
            lambda url, timeout=60: orig_open(f'{base_url}/bad.zip', timeout=timeout),
        )
        with pytest.raises(RuntimeError, match='未找到可用的 Ren\'Py SDK'):
            asyncio.run(sd.make_download_body(_FakeState(), '8.5.3', locked=True)(_FakeJob()))
    finally:
        server.shutdown()
        server.server_close()

    # 替换旧目录时 move 失败必须恢复旧目录
    sdk_dir = tmp_path / 'tools' / 'renpy-8.5.3-sdk'
    sdk_dir.mkdir(parents=True, exist_ok=True)
    marker = sdk_dir / 'keep_me.txt'
    marker.write_text('precious', encoding='utf-8')
    good_payload = _make_zip_bytes('renpy-8.5.3-sdk', valid=True)
    server2, base_url2 = _start_local_server(good_payload)
    try:
        monkeypatch.setattr(
            urllib.request, 'urlopen',
            lambda url, timeout=60: orig_open(f'{base_url2}/good.zip', timeout=timeout),
        )
        monkeypatch.setattr(shutil, 'move', lambda s, d: (_ for _ in ()).throw(OSError('disk full')))
        with pytest.raises(OSError, match='disk full'):
            asyncio.run(sd.make_download_body(_FakeState(), '8.5.3', locked=True)(_FakeJob()))
    finally:
        server2.shutdown()
        server2.server_close()
    assert marker.read_text(encoding='utf-8') == 'precious'


def test_download_tarbz2_and_cancel(tmp_path, monkeypatch):
    import urllib.request

    payload = _make_tarbz2_bytes('renpy-8.5.3-sdk', valid=True, extra_files=28)
    server, base_url = _start_local_server(payload)
    try:
        orig_open = urllib.request.urlopen
        monkeypatch.setattr(sd, 'sdk_package', lambda v: (f'renpy-{v}-sdk.tar.bz2', 'tarbz2'))
        monkeypatch.setattr(
            urllib.request, 'urlopen',
            lambda url, timeout=60: orig_open(f'{base_url}/pkg.tar.bz2', timeout=timeout),
        )
        job = _FakeJob()
        res = asyncio.run(sd.make_download_body(_FakeState(), '8.5.3', locked=True)(job))
        assert any('正在读取 SDK 归档... (' in t for _, t in job.progress)
        assert any('正在解压 SDK... (1/' in t for _, t in job.progress)
        assert [p for p, _ in job.progress] == sorted(p for p, _ in job.progress)
        assert (Path(res['sdk_path']) / _exe_name()).is_file()

        job_cancel = _FakeJob()
        orig_emit = job_cancel.emit_progress

        def _cancel_early(v, text=''):
            orig_emit(v, text)
            if '(1/' in text:
                job_cancel.cancel_event.set()

        job_cancel.emit_progress = _cancel_early
        with pytest.raises(JobCancelled):
            asyncio.run(sd.make_download_body(_FakeState(), '8.5.3', locked=True)(job_cancel))
    finally:
        server.shutdown()
        server.server_close()


def test_download_dmg_success_and_missing_root(tmp_path, monkeypatch):
    import shutil
    import subprocess
    import urllib.request

    fake_dmg = b'fake-dmg-bytes'
    server, base_url = _start_local_server(fake_dmg)
    orig_open = urllib.request.urlopen
    monkeypatch.setattr(sd, 'sdk_package', lambda v: (f'renpy-{v}-sdk.dmg', 'dmg'))
    monkeypatch.setattr(
        urllib.request, 'urlopen',
        lambda url, timeout=60: orig_open(f'{base_url}/pkg.dmg', timeout=timeout),
    )

    populate = {'with_sdk': True}

    def fake_run(cmd, check=False, capture_output=False):
        if cmd[:2] == ['hdiutil', 'attach']:
            mp = Path(cmd[cmd.index('-mountpoint') + 1])
            if populate['with_sdk']:
                inner = mp / 'renpy-8.5.3-sdk'
                inner.mkdir(parents=True, exist_ok=True)
                (inner / 'renpy.sh').write_text('#!/bin/sh\n', encoding='utf-8')
                (inner / _exe_name()).write_text('bin', encoding='utf-8')
                (inner / '.HFS+Private').write_text('skip', encoding='utf-8')
        elif cmd[:2] == ['cp', '-a']:
            src = Path(cmd[2])
            dst = Path(cmd[3])
            dst.mkdir(parents=True, exist_ok=True)
            if src.is_file():
                shutil.copy2(src, dst / src.name)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(subprocess, 'run', fake_run)
    try:
        res = asyncio.run(sd.make_download_body(_FakeState(), '8.5.3', locked=True)(_FakeJob()))
        assert (Path(res['sdk_path']) / 'renpy.sh').is_file()
        assert not (Path(res['sdk_path']) / '.HFS+Private').exists()

        populate['with_sdk'] = False
        with pytest.raises(RuntimeError, match='未找到 Ren\'Py SDK'):
            asyncio.run(sd.make_download_body(_FakeState(), '8.5.3', locked=True)(_FakeJob()))
    finally:
        server.shutdown()
        server.server_close()


def test_ensure_sdk_missing_cancel_and_exhaustion(monkeypatch):
    state = _FakeState()
    installed = []
    version = ((8, 2, 3), True)
    attempts = []

    monkeypatch.setattr(sdk_manager, 'find_installed_sdks', lambda: list(installed))
    monkeypatch.setattr(sdk_manager, 'detect_engine_version_info', lambda base: version)

    def fake_make(s, ver, **kwargs):
        async def body(job):
            attempts.append(ver)
            if ver == '8.2.3':
                raise urllib.error.HTTPError('u', 404, 'Not Found', None, None)
            raise urllib.error.URLError('temporary network down')
        return body

    monkeypatch.setattr(sd, 'make_download_body', fake_make)
    job = _FakeJob()
    with pytest.raises(RuntimeError, match="自动下载未能取得"):
        asyncio.run(sd.ensure_sdk(state, '/game', job, retry_delays=(0.0,)))
    assert attempts == ['8.2.3', '8.5.3', '8.5.3']
    assert any('官网没有' in m for m in job.logs)

    # 非精确计划直接失败时不再二次兜底
    version = ((8, 0, 0), False)
    attempts.clear()
    with pytest.raises(RuntimeError, match="自动下载未能取得"):
        asyncio.run(sd.ensure_sdk(state, '/game', _FakeJob(), retry_delays=()))
    assert attempts == ['8.5.3']

    # 重试等待期间取消
    cancel_job = _FakeJob()

    def _wait_and_cancel(delay):
        cancel_job.cancel_event.set()
        return True

    cancel_job.cancel_event.wait = _wait_and_cancel
    with pytest.raises(JobCancelled):
        asyncio.run(sd.ensure_sdk(state, '/game', cancel_job, retry_delays=(5.0,)))


# ---------------- src/sdk_manager.py ----------------

def test_script_version_and_runtime_python_major_via_sh(tmp_path):
    game = tmp_path / 'game'
    game.mkdir()
    (game / 'script_version.txt').write_text('(8, 2)\n', encoding='utf-8')
    assert _script_version(tmp_path) is None

    (tmp_path / 'launch.sh').write_text('#!/bin/sh\nPYTHON="py3"\n', encoding='utf-8')
    assert _runtime_python_major(tmp_path) == 3
    ver, exact = detect_engine_version_info(tmp_path)
    assert ver == (8, 0, 0) and exact is False


def test_unmangle_mac_binaries_handles_oserror(tmp_path, monkeypatch):
    macho = tmp_path / 'lib' / 'renpy.macho'
    macho.parent.mkdir(parents=True)
    macho.write_bytes(b'RENPYbinary')

    orig_read = Path.read_bytes
    monkeypatch.setattr(Path, 'read_bytes', lambda self: (_ for _ in ()).throw(OSError('perm')))
    assert unmangle_mac_binaries(tmp_path) == 0

    monkeypatch.setattr(Path, 'read_bytes', orig_read)
    monkeypatch.setattr(Path, 'write_bytes', lambda self, data: (_ for _ in ()).throw(OSError('ro')))
    assert unmangle_mac_binaries(tmp_path) == 0
    assert macho.exists()


def test_find_installed_sdks_dedups_and_skips_invalid(tmp_path, monkeypatch):
    import rt_home
    tools = tmp_path / 'tools'
    valid = tools / 'renpy-8.5.3-sdk'
    valid.mkdir(parents=True)
    (valid / _exe_name()).write_text('x', encoding='utf-8')
    invalid = tools / 'renpy-8.4.0-sdk'
    invalid.mkdir(parents=True)
    no_ver = tools / 'renpy-custom-sdk'
    no_ver.mkdir(parents=True)
    (no_ver / _exe_name()).write_text('x', encoding='utf-8')
    repo_sdk = tmp_path / 'renpy-7.4.11-sdk'
    repo_sdk.mkdir()
    (repo_sdk / _exe_name()).write_text('x', encoding='utf-8')

    monkeypatch.setattr(rt_home, 'resources', lambda: [tmp_path, tmp_path])
    found = find_installed_sdks()
    versions = sorted(v for v, _ in found)
    assert versions == [(7, 4, 11), (8, 5, 3)]


def test_get_renpy_exe_non_win32_candidates(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, 'platform', 'darwin')
    mgr = SDKManager(str(tmp_path))
    assert mgr.get_renpy_exe() == tmp_path / 'renpy.sh'

    app_bin = tmp_path / 'renpy.app' / 'Contents' / 'MacOS' / 'renpy'
    app_bin.parent.mkdir(parents=True)
    app_bin.write_text('bin', encoding='utf-8')
    assert mgr.get_renpy_exe() == app_bin

    app_sh = app_bin.with_name('renpy.sh')
    app_sh.write_text('#!/bin/sh\n', encoding='utf-8')
    assert mgr.get_renpy_exe() == app_sh

    root_sh = tmp_path / 'renpy.sh'
    root_sh.write_text('#!/bin/sh\n', encoding='utf-8')
    assert mgr.get_renpy_exe() == root_sh


def test_generate_translations_no_sdk_missing_exe_and_crash_retries(tmp_path, monkeypatch):
    assert not SDKManager('').generate_translations(str(tmp_path))['success']
    assert not SDKManager(str(tmp_path / 'missing')).generate_translations(str(tmp_path))['success']

    sdk = tmp_path / 'sdk'
    sdk.mkdir()
    (sdk / _exe_name()).write_text('x', encoding='utf-8')
    mgr = SDKManager(str(sdk))

    # 1) 首次 0xC0000005，第二次成功
    seq = [
        {'success': False, 'message': 'crash', 'output': '', 'returncode': 0xC0000005},
        {'success': True, 'message': 'ok', 'output': 'done', 'returncode': 0},
    ]
    monkeypatch.setattr(mgr, '_run_once', lambda cmd, lang, ce: seq.pop(0))
    ev = threading.Event()
    ev.wait = lambda t: False
    res = mgr.generate_translations(str(tmp_path), 'chinese', cancel_event=ev)
    assert res['success'] is True and 'returncode' not in res

    # 2) 重试等待期间取消
    seq2 = [{'success': False, 'message': 'crash', 'output': '', 'returncode': 0xC0000005}]
    monkeypatch.setattr(mgr, '_run_once', lambda cmd, lang, ce: seq2.pop(0))
    ev_cancel = threading.Event()
    ev_cancel.wait = lambda t: True
    res2 = mgr.generate_translations(str(tmp_path), 'chinese', cancel_event=ev_cancel)
    assert res2['cancelled'] is True

    # 3) 重试耗尽
    monkeypatch.setattr(
        mgr, '_run_once',
        lambda cmd, lang, ce: {'success': False, 'message': 'boom', 'output': '', 'returncode': 0xC0000005},
    )
    res3 = mgr.generate_translations(str(tmp_path), 'chinese', cancel_event=ev)
    assert not res3['success'] and '0xC0000005' in res3['message']


def test_run_once_success_nonzero_cancel_timeout_and_exception(tmp_path, monkeypatch):
    sdk = tmp_path / 'sdk'
    sdk.mkdir()
    mgr = SDKManager(str(sdk))

    # 1) 真实子进程：大输出（>8KB UTF-8）成功
    # 重定向时 Windows 的 print 可能使用系统代码页。固定夹具协议并核对完整输出。
    ok_cmd = [sys.executable, '-c', 'import sys; sys.stdout.buffer.write(("你好" * 2000).encode("utf-8"))']
    res = mgr._run_once(ok_cmd, 'chinese')
    assert res['success'] is True and res['output'] == '你好' * 2000

    # 2) 真实子进程：非零退出
    fail_cmd = [sys.executable, '-c', 'import sys; print("err"); sys.exit(3)']
    res_fail = mgr._run_once(fail_cmd, 'chinese')
    assert res_fail['success'] is False and res_fail['returncode'] == 3

    # 3) 真实子进程：取消
    slow_cmd = [sys.executable, '-c', 'import time; time.sleep(30)']
    ev = threading.Event()
    ev.set()
    res_cancel = mgr._run_once(slow_cmd, 'chinese', cancel_event=ev)
    assert res_cancel['cancelled'] is True

    # 4) terminate 超时后强制 kill
    class _StubProc:
        pid = 99999
        returncode = -9
        stdout = None

        def __init__(self):
            self.killed = False
            self._polls = 0

        def poll(self):
            self._polls += 1
            return None if self._polls <= 2 else self.returncode

        def terminate(self):
            pass

        def wait(self, timeout=None):
            if timeout is not None:
                raise subprocess.TimeoutExpired('cmd', timeout)
            return -9

        def kill(self):
            self.killed = True

    stub = _StubProc()
    monkeypatch.setattr(subprocess, 'Popen', lambda *a, **kw: stub)
    res_tk = mgr._run_once(['fake'], 'chinese', cancel_event=ev)
    assert res_tk['cancelled'] is True and stub.killed is True

    # 5) 轮询超时
    stub2 = _StubProc()
    ticks = iter([0.0, 4000.0, 4000.0])
    monkeypatch.setattr(time, 'monotonic', lambda: next(ticks))
    monkeypatch.setattr(subprocess, 'Popen', lambda *a, **kw: stub2)
    res_to = mgr._run_once(['fake'], 'chinese')
    assert res_to['message'] == '执行超时' and stub2.killed is True

    # 6) 异常清理
    monkeypatch.setattr(subprocess, 'Popen', lambda *a, **kw: (_ for _ in ()).throw(OSError('spawn fail')))
    res_err = mgr._run_once(['fake'], 'chinese')
    assert not res_err['success'] and 'spawn fail' in res_err['message']


def test_wait_descendants_cancel_and_timeout(tmp_path, monkeypatch):
    mgr = SDKManager(str(tmp_path))
    monkeypatch.setattr(sdk_manager, '_win_stray_pids', lambda *a: [1234])
    monkeypatch.setattr(sdk_manager, '_posix_group_alive', lambda *a: True)
    killed = []
    monkeypatch.setattr(sdk_manager, '_kill_descendants', lambda *a: killed.append(a))

    ev = threading.Event()
    ev.set()
    assert mgr._wait_descendants(10, time.time(), time.monotonic() + 10, cancel_event=ev) == 'cancelled'
    assert len(killed) == 1

    assert mgr._wait_descendants(10, time.time(), time.monotonic() - 1) == 'timeout'
    assert len(killed) == 2

    # POSIX 辅助路径
    import signal
    monkeypatch.setattr(signal, 'SIGKILL', 9, raising=False)
    monkeypatch.setattr(os, 'killpg', lambda pid, sig: (_ for _ in ()).throw(PermissionError()), raising=False)
    assert _posix_group_alive(123) is True
    monkeypatch.setattr(os, 'killpg', lambda pid, sig: (_ for _ in ()).throw(ProcessLookupError()), raising=False)
    assert _posix_group_alive(123) is False
    monkeypatch.setattr(sys, 'platform', 'linux')
    _kill_descendants(123, tmp_path, time.time())
