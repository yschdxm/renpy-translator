"""项目软件版本比较与会话更新状态"""
import asyncio
import json

import pytest

from database import ProjectDatabase
from server import version
from server.api import session as session_api
from server.state import AppState
from services import project_update
from project_manager import ProjectManager


@pytest.mark.parametrize(('raw', 'expected'), [
    ('v0.5.5', (0, 5, 5)),
    ('0.10.1', (0, 10, 1)),
    (' 2.0 ', (2, 0)),
    ('unknown', None),
    ('dev', None),
    ('', None),
])
def test_parse_version(raw, expected):
    assert version.parse_version(raw) == expected


@pytest.mark.parametrize(('project', 'current', 'expected'), [
    ('0.5.11', '0.5.12', True),
    ('0.5.12', '0.5.14', False),
    ('0.5.13', '0.5.14', False),
    ('0.5.15', '0.5.14', False),
    ('0.5.4', '0.5.5', False),
    ('0.5.5', '0.5.5', False),
    ('0.6.0', '0.5.5', False),
    ('', '0.5.14', True),
    ('0.5.4', 'unknown', False),
    ('dev', '0.5.5', False),
])
def test_project_update_needed(project, current, expected):
    assert version.project_update_needed(project, current) is expected


def test_finalize_update_metadata_stamps_current_version(tmp_path, monkeypatch):
    """只有成功收尾才写当前版本，并保持原有报告与派生数据失效行为。"""
    monkeypatch.setattr(project_update, 'app_version', lambda: '2.0.0')
    db_path = tmp_path / 'project.db'
    db = ProjectDatabase(str(db_path))
    db.replace_story_graph([{
        'label': 'start', 'file': 'game/a.rpy', 'line_start': 1,
        'line_end': 2, 'speakers_json': '[]', 'dialogue_count': 1,
        'first_text': 'Hello', 'first_text_cn': '', 'is_entry': True,
        'has_return': True, 'is_terminal': True,
    }], [])
    report = {'updated_at': '2026-12-05T15:00:00', 'carried': 12}

    project_update.finalize_update_metadata(db, report)

    assert db.connected is False
    stored = ProjectDatabase(str(db_path))
    assert stored.get_meta('app_version') == '2.0.0'
    assert stored.get_meta('updated_at') == '2026-12-05T15:00:00'
    assert json.loads(stored.get_meta('last_update_report')) == report
    assert stored.get_story_graph() == {'nodes': [], 'edges': []}
    stored.close()


def test_finalize_update_metadata_ignores_unknown_version(tmp_path, monkeypatch):
    """不可解析的构建版本不得持久化，否则项目以后不再收到旧版提醒。"""
    monkeypatch.setattr(project_update, 'app_version', lambda: 'unknown')
    db_path = tmp_path / 'project.db'
    db = ProjectDatabase(str(db_path))
    report = {'updated_at': '2026-12-05T15:00:00'}

    project_update.finalize_update_metadata(db, report)

    stored = ProjectDatabase(str(db_path))
    assert stored.get_meta('app_version') == ''
    stored.close()


def test_session_open_and_query_report_same_update_state(tmp_path, monkeypatch):
    """手动打开与启动恢复查询都返回项目版本及相同的更新判断。"""
    monkeypatch.setattr(session_api, 'app_version', lambda: '2.0.0')
    state = AppState(tmp_path)
    state.project_manager = ProjectManager(str(tmp_path / 'projects'))
    try:
        db = state.project_manager.create_project('old-project', '')
        db.set_meta('app_version', '0.5.11')
        db.close()

        opened = asyncio.run(session_api.open_project(
            session_api.OpenRequest(name='old-project'), state))
        queried = asyncio.run(session_api.get_session(state))

        for payload in (opened, queried):
            assert payload['project_version'] == '0.5.11'
            assert payload['project_update_needed'] is True
    finally:
        if state.db is not None:
            state.db.close()
        state.app_db.close()


def test_session_without_project_has_no_update_prompt(tmp_path):
    state = AppState(tmp_path)
    try:
        payload = asyncio.run(session_api.get_session(state))
        assert payload['project_version'] == ''
        assert payload['project_update_needed'] is False
    finally:
        state.app_db.close()
