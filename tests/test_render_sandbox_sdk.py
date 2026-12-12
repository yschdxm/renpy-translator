"""渲染沙盒按项目引擎版本选已安装的 SDK（不下载）"""
from pathlib import Path

import pytest

import sdk_manager
from render_sandbox import _sdk_root

INSTALLED = [
    ((8, 2, 3), '/sdks/renpy-8.2.3-sdk'),
    ((8, 5, 3), '/sdks/renpy-8.5.3-sdk'),
    ((7, 4, 11), '/sdks/renpy-7.4.11-sdk'),
]


def _source_root(tmp_path):
    """源码根（项目根/game）：_project_dir 取其父目录做版本探测"""
    return tmp_path / 'proj' / 'game'


def test_exact_project_version_wins(tmp_path, monkeypatch):
    monkeypatch.setattr(sdk_manager, 'find_installed_sdks', lambda: list(INSTALLED))
    monkeypatch.setattr(sdk_manager, 'detect_engine_version', lambda base: (8, 2, 3))

    assert _sdk_root(_source_root(tmp_path)) == Path('/sdks/renpy-8.2.3-sdk')


def test_unknown_version_takes_newest_eight(tmp_path, monkeypatch):
    monkeypatch.setattr(sdk_manager, 'find_installed_sdks', lambda: list(INSTALLED))
    monkeypatch.setattr(sdk_manager, 'detect_engine_version', lambda base: None)

    assert _sdk_root(_source_root(tmp_path)) == Path('/sdks/renpy-8.5.3-sdk')


def test_no_sdk_installed_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(sdk_manager, 'find_installed_sdks', lambda: [])
    monkeypatch.setattr(sdk_manager, 'detect_engine_version', lambda base: (8, 2, 3))

    with pytest.raises(RuntimeError, match='路径配置页'):
        _sdk_root(_source_root(tmp_path))
