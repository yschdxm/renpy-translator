"""SDK 进程退出后还要等它的后代：游戏脚本可能 renpy.quit(relaunch=True) 自我重启

被等待的 launcher 退出（返回码 0）不代表工作结束：有的游戏在首次运行时
清理文件后请求引擎自我重启，launcher 先退出，重启出来的进程继续生成模板。
只看 launcher 的退出时刻会把"还没写出来"误判成"SDK 没生成任何模板"。
"""
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from sdk_manager import (
    SDKManager, _posix_group_alive, _win_sdk_pids, _win_stray_pids,
)

_LAUNCHER = (
    "import os, pathlib, subprocess, sys; "
    "pathlib.Path({pidfile!r}).write_text(str(os.getpid())); "
    "subprocess.Popen([sys.executable, '-c', {child!r}]); "
    "sys.exit(0)"
)


# 假 SDK 目录：解释器所在目录，这样测试进程链的镜像都"在 SDK 目录下"
_SDK_ROOT = Path(sys.executable).parent


def _strays(launcher_pid, since):
    if sys.platform == 'win32':
        return _win_stray_pids(_SDK_ROOT, since, launcher_pid)
    return [launcher_pid] if _posix_group_alive(launcher_pid) else []


def test_run_once_waits_for_relaunched_child(tmp_path):
    marker = tmp_path / 'child-done.txt'
    child = ("import pathlib, time; time.sleep(1.5); "
             f"pathlib.Path({str(marker)!r}).write_text('done')")
    cmd = [sys.executable, '-c', _LAUNCHER.format(
        pidfile=str(tmp_path / 'pid.txt'), child=child)]

    t0 = time.monotonic()
    result = SDKManager(str(_SDK_ROOT))._run_once(cmd, 'chinese')
    elapsed = time.monotonic() - t0

    assert result['success'] is True, result
    assert marker.exists(), '返回时重启出来的子进程还没干完活'
    assert elapsed >= 1.4


def test_run_once_cancel_kills_relaunched_child(tmp_path):
    pidfile = tmp_path / 'pid.txt'
    child = "import time; time.sleep(60)"
    cmd = [sys.executable, '-c', _LAUNCHER.format(
        pidfile=str(pidfile), child=child)]
    cancel = threading.Event()
    timer = threading.Timer(1.0, cancel.set)
    timer.daemon = True
    timer.start()

    since = time.time()
    t0 = time.monotonic()
    result = SDKManager(str(_SDK_ROOT))._run_once(cmd, 'chinese', cancel)
    elapsed = time.monotonic() - t0
    timer.cancel()

    assert result.get('cancelled') is True, result
    assert elapsed < 15
    launcher_pid = int(pidfile.read_text())
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and _strays(launcher_pid, since):
        time.sleep(0.2)
    assert not _strays(launcher_pid, since), '取消后重启出来的子进程仍在运行'


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows 专用')
def test_win_sdk_pids_sees_child_of_exited_launcher():
    since = time.time()
    proc = subprocess.Popen([
        sys.executable, '-c',
        "import subprocess, sys; "
        "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(2)']); "
        "sys.exit(0)"])
    proc.wait()

    assert _win_sdk_pids(_SDK_ROOT, since), 'launcher 退出后应仍能看到它派生的进程'
    assert not _win_sdk_pids(_SDK_ROOT, time.time() + 3600), '创建时间早于 since 的不算'

    time.sleep(3)
    assert _win_sdk_pids(_SDK_ROOT, since) == []


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows 专用')
def test_win_stray_pids_ignores_other_live_trees():
    """同一个 SDK 目录下别的运行（父进程还活着）不算我们的后续进程"""
    since = time.time()
    ours = subprocess.Popen([
        sys.executable, '-c',
        "import subprocess, sys; "
        "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(3)']); "
        "sys.exit(0)"])
    other = subprocess.Popen([
        sys.executable, '-c',
        "import subprocess, sys, time; "
        "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(3)']); "
        "time.sleep(3)"])
    try:
        ours.wait()
        strays = _win_stray_pids(_SDK_ROOT, since, ours.pid)
        assert strays, '自己的后续进程应被认领'
        assert other.pid not in strays, '别的运行被误认领'
    finally:
        other.kill()
        other.wait()
