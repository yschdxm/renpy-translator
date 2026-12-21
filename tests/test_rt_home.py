"""rt_home.ensure_usable_home 测试：数据根失效自愈

背景：v0.5.2 窗口版在数据根指针指向已删除路径时，启动器 mkdir(logs)
未捕获 FileNotFoundError → PyInstaller 外置错误框、完全无法启动。
自愈语义：目录在→原样；不在但可建→重建+recreated；建不了→回退+broken。
"""
import sys
from pathlib import Path

import pytest

from rt_home import ensure_usable_home


def test_existing_dir_untouched(tmp_path):
    """已是目录 → 原样返回，无旗标，不创建任何东西"""
    h = tmp_path / 'data_root'
    h.mkdir()
    eff, broken, recreated = ensure_usable_home(h, fallback=tmp_path / 'fb')
    assert eff == h
    assert broken == '' and recreated == ''
    assert not (tmp_path / 'fb').exists()


def test_missing_but_creatable_recreated(tmp_path):
    """路径不存在但盘符在 → 重建为空目录，标 recreated（不回退）"""
    h = tmp_path / 'gone' / 'nested'   # 父链也不存在
    eff, broken, recreated = ensure_usable_home(h, fallback=tmp_path / 'fb')
    assert eff == h and h.is_dir()
    assert recreated == str(h)
    assert broken == ''
    assert not (tmp_path / 'fb').exists()


def test_uncolvable_falls_back_broken(tmp_path):
    """不可创建（用文件占位模拟 OSError）→ 回退 fallback，标 broken 原路径"""
    h = tmp_path / 'imposter'
    h.write_text('i am a file, not a dir')   # is_dir()=False，mkdir 必 OSError
    fb = tmp_path / 'fb'
    eff, broken, recreated = ensure_usable_home(h, fallback=fb)
    assert eff == fb and fb.is_dir()
    assert broken == str(h)
    assert recreated == ''


@pytest.mark.skipif(sys.platform != 'win32',
                    reason='盘符缺失是 Windows 专属形态；POSIX 下 '
                           'Q:/... 是相对路径，mkdir 反而会成功')
def test_invalid_drive_falls_back(tmp_path):
    """盘符不存在（WinError 3 的真实形态）→ 回退 fallback，标 broken"""
    h = Path('Q:/rt_home_no_such_drive_xxx/data')
    eff, broken, recreated = ensure_usable_home(h, fallback=tmp_path / 'fb')
    assert eff == tmp_path / 'fb'
    assert broken == str(h)
    assert recreated == ''


def test_log_destination_falls_back_then_reports_unavailable(tmp_path, monkeypatch):
    import os
    import tempfile
    import rt_home

    broken = tmp_path / 'readonly'
    broken.write_text('unwritable directory')
    monkeypatch.setattr(tempfile, 'gettempdir', lambda: str(tmp_path))
    with rt_home.open_diagnostic_stream(broken, 'launcher.log') as stream:
        stream.write('startup failure')
    assert (tmp_path / 'renpy-translator/logs/launcher.log').read_text() == 'startup failure'
    monkeypatch.setattr(tempfile, 'gettempdir', lambda: str(broken))
    with rt_home.open_diagnostic_stream(broken, 'server.log') as stream:
        assert stream.name == os.devnull
