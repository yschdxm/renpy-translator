"""在全新解释器中检查桌面启动路径，避免被其它测试已加载的模块干扰。"""
import os
from pathlib import Path
import subprocess
import sys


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
import run

titles = []
def create_window(title, **kwargs):
    titles.append(title)
    bridge.append(kwargs['js_api'])
    return SimpleNamespace(set_title=titles.append)

bridge = []
sys.modules['webview'] = SimpleNamespace(create_window=create_window, start=lambda connect: None)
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
