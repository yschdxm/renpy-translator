from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

from gui_launcher import GuiLauncher


def test_repeated_tray_clicks_reuse_process_and_reopen_after_close():
    spawned, focused = [], []

    def spawn():
        process = SimpleNamespace(pid=len(spawned) + 1, returncode=None)
        process.poll = lambda: process.returncode
        spawned.append(process)
        return process

    launcher = GuiLauncher(spawn, focused.append)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: launcher.open(), range(20)))
    assert len(spawned) == 1
    assert all(p is spawned[0] for p in results)
    assert focused == [1] * 19
    spawned[0].returncode = 0
    assert launcher.open() is spawned[1]
    assert len(spawned) == 2


def test_tray_commands_go_to_gui_and_veto_keeps_service_alive():
    from io import BytesIO
    from subprocess import TimeoutExpired
    from unittest.mock import Mock

    gui = SimpleNamespace(stdin=BytesIO(), pid=1234, poll=lambda: None,
                          wait=Mock(side_effect=TimeoutExpired('gui', 1)))
    launcher = GuiLauncher(lambda: gui)
    launcher.open()
    launcher.open()
    assert gui.stdin.getvalue() == b'focus\n'
    assert not launcher.close_windows(timeout=1)
    assert gui.stdin.getvalue().endswith(b'close\n')
    gui.poll = lambda: 0
    assert launcher.close_windows()
