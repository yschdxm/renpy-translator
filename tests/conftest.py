"""测试公共配置：把 src/ 与仓库根加入 sys.path

- src/：业务模块以扁平方式互相 import（translator/database/... 无包前缀）
- 仓库根：server 包（server.state 等）与 rt_home 的资源解析基准
"""
import sys
from collections import deque

import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    """实际的便携项目、日志与配置不参与测试。"""
    monkeypatch.setenv('RT_HOME', str(tmp_path))
    monkeypatch.delenv('API_LOG', raising=False)
    for key in ('OPENAI_API_KEY', 'ANTHROPIC_API_KEY', 'DEEPSEEK_API_KEY'):
        monkeypatch.delenv(key, raising=False)


@pytest.fixture
def sample_project(tmp_path):
    from db import ProjectDatabase

    db = ProjectDatabase(tmp_path / 'fixture.db')
    db.connect()
    try:
        db.set_meta('tl_target_language', 'chinese')
        db.insert_characters([dict(variable='a', display_name='Anna', cn_name='安娜')])
        db.add_glossary_term('Harbor', '港口')
        db.insert_dialogues([
            dict(file_path='game/start.rpy', label='start', line_number=i,
                 character='a' if i <= 100 else 'b',
                 original_text=f'Welcome to Harbor, [name]! {i}' if i <= 100 else f'Hola {i}')
            for i in range(1, 106)
        ])
        db.insert_ui_texts([dict(file_path='game/ui.rpy', label='', line_number=1,
                                 original_text='{b}Start{/b}')])
        yield db
    finally:
        db.close()


@pytest.fixture
def model_script():
    """队列中放入 SDK 返回值、异常或模拟慢响应的回调。禁止意外的额外请求。"""
    from unittest.mock import Mock
    queue = deque()

    def send(**kwargs):
        assert queue, '意外的模型请求'
        step = queue.popleft()
        if isinstance(step, Exception):
            raise step
        return step(**kwargs) if callable(step) else step

    return queue, Mock(side_effect=send)


@pytest.fixture
def chinese_desktop(monkeypatch):
    """旧版中文提示词和语言层的用例显式指定系统语言。"""
    monkeypatch.setattr('server.api.preferences._system_locale', lambda: 'zh-Hans')
