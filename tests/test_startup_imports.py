"""在全新解释器中检查桌面启动路径，避免被其它测试已加载的模块干扰。"""
import os
from pathlib import Path
import subprocess
import sys


def test_disabled_dotenv_skips_manual_launcher_loader(tmp_path):
    root = Path(__file__).resolve().parents[1]
    (tmp_path / 'run.py').write_bytes((root / 'run.py').read_bytes())
    (tmp_path / '.env').write_text('RT_GUI_FIXTURE=not-loaded')
    subprocess.run([sys.executable, '-c', 'import os, run; assert "RT_GUI_FIXTURE" not in os.environ'],
                   cwd=tmp_path, env={**os.environ, 'RT_HOME': str(tmp_path), 'PYTHONPATH': str(root / 'src'),
                                      'PYTHON_DOTENV_DISABLED': '1'}, check=True)


def test_service_occupied_port_reuse_and_stop(tmp_path):
    """本机与 LAN 使用同一个已占用的首选端口，仍要各自保留独立监听。"""
    root = Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable, '-c', """
import json, os, socket, subprocess, sys
from unittest.mock import Mock
from local_service import request_local, recorded_port, wait_ready, server_alive

def get(port, path):
    return json.loads(request_local(port, 'GET', '/api/' + path, 4))

with socket.socket() as other:
    other.bind(('127.0.0.1', 0))
    other.listen()
    preferred = other.getsockname()[1]
    os.environ.update(PORT=str(preferred), RT_LAN_ENABLED='1', RT_LAN_HOST='127.0.0.1',
                      RT_LAN_PORT=str(preferred), RT_LAN_PASSWORD='local-fixture-only')
    import run
    proc = subprocess.Popen(run._self_cmd('server-detached'), cwd=run.HOME,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    try:
        actual = wait_ready(preferred, timeout=15, home=run.HOME, process=proc)
        assert actual and actual != preferred
        identity = run._desktop_identity(actual)
        assert identity and run._desktop_identity(actual) == identity
        changes = get(actual, 'health')['port_changes']
        assert changes['local'] == {'port': preferred, 'actual_port': actual}
        lan = get(actual, 'lan')
        assert lan['running'] and lan['port'] == preferred
        assert lan['actual_port'] not in (None, preferred, actual)
        assert changes['lan'] == {'host': '127.0.0.1', 'port': preferred, 'actual_port': lan['actual_port']}
        assert get(actual, 'settings/mcp')['endpoint'] == f'http://127.0.0.1:{actual}/mcp/'
        run._spawn_detached = Mock(side_effect=AssertionError('不能重复启动'))
        run.webbrowser.open = Mock()
        run.run_web(preferred)
        run.webbrowser.open.assert_called_once_with(f'http://127.0.0.1:{actual}')
        run.stop_server(preferred)
        assert proc.wait(timeout=10) == 0
        assert not server_alive(actual, timeout=.2)
        assert not recorded_port(run.HOME)
        assert other.getsockname()[1] == preferred
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=5)
"""], cwd=root, env={**os.environ, 'RT_HOME': str(tmp_path), 'PYTHONPATH': str(root / 'src')},
        check=True, timeout=45)


def test_startup_imports_are_scoped(tmp_path):
    subprocess.run(
        [sys.executable, '-c', """
import sys
import run
assert 'server.app' not in sys.modules
assert 'fastapi' not in sys.modules
from server.app import create_app
create_app()
assert 'anthropic' not in sys.modules
assert 'openai' not in sys.modules
"""],
        cwd=Path(__file__).resolve().parents[1],
        env={**os.environ, 'RT_HOME': str(tmp_path)},
        check=True, timeout=60,
    )


def test_native_title_follows_ui_language(tmp_path):
    root = Path(__file__).resolve().parents[1]
    (tmp_path / 'run.py').write_bytes((root / 'run.py').read_bytes())
    subprocess.run(
        [sys.executable, '-c', """
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock
from webview.event import Event
import run

titles = []
def create_window(title, **kwargs):
    titles.append(title)
    bridge.append(kwargs['js_api'])
    window = MagicMock(native=None, set_title=titles.append)
    window.events.closed = Event(window)
    window.get_current_url.return_value = 'http://127.0.0.1:8765/'
    return window

bridge = []
sys.modules['webview'] = SimpleNamespace(settings={}, create_window=create_window, start=lambda connect, **options: connect())
run.ensure_server = lambda port: port
run._desktop_identity = lambda port: ('root', 'instance')
run.threading = MagicMock()
run.startup_locale = lambda _: 'zh-Hans'
run.run_gui(8765)
for locale in ('en', 'bogus', None, 'ja'):
    bridge[0].set_ui_locale(locale)
assert titles == [run.MESSAGES[key]['title'] for key in ('zh-Hans', 'en', 'ja')]
"""],
        cwd=tmp_path,
        env={**os.environ, 'RT_HOME': str(tmp_path), 'PYTHONPATH': str(root / 'src')},
        check=True, timeout=60,
    )


def test_desktop_drop_only_returns_complete_matching_local_files(tmp_path):
    root = Path(__file__).resolve().parents[1]
    subprocess.run(
        [sys.executable, '-c', """
from unittest.mock import Mock
from pathlib import Path
import run
file = Path.cwd() / 'a.apk'
file.write_bytes(b'demo')
origin = 'http://127.0.0.1:8765'
window = Mock()
window.get_current_url.return_value = origin + '/projects'
item = dict(name=file.name, size=4, lastModified=file.stat().st_mtime_ns // 1000000,
            pywebviewFullPath=str(file))
event = dict(rtPackageId='demo', dataTransfer=dict(files=[item, {}]))
run._package_drop(window, origin, event)
event['dataTransfer']['files'].pop()
run._package_drop(window, origin, dict(event, rtPackageId=None))
run._package_drop(window, origin, dict(event, dataTransfer=dict(files=[dict(item, size=1)])))
window.get_current_url.return_value = origin + '.invalid/'
run._package_drop(window, origin, event)
window.run_js.assert_not_called()
window.get_current_url.return_value = origin + '/'
run._package_drop(window, origin, event)
window.run_js.assert_called_once()
assert 'a.apk' in window.run_js.call_args.args[0]
"""], cwd=tmp_path, env={**os.environ, 'RT_HOME': str(tmp_path), 'PYTHONPATH': str(root)},
        check=True, timeout=60,
    )
