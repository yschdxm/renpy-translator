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
