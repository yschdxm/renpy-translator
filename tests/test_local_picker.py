import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from server import local_picker as picker


def test_picker_cancel_fallback_busy_and_multi(tmp_path, monkeypatch):
    files = [tmp_path / 'demo.apk', tmp_path / '附加.rpa']
    for file in files:
        file.touch()
    assert picker._unpack(str(files[0]) + '\0\0') == [str(files[0])]
    paths = picker._unpack('\0'.join([str(tmp_path), *(f.name for f in files)]) + '\0\0')
    assert paths == list(map(str, files))
    native = Mock(side_effect=[paths, [], OSError(), ['missing.apk'], None])
    monkeypatch.setattr(picker, '_windows', native)
    monkeypatch.setattr(picker, '_unix', native)
    monkeypatch.setattr(picker, 'available', lambda: False)
    assert picker.choose(False) is None
    monkeypatch.setattr(picker, 'available', lambda: True)
    with picker._active:
        assert picker.choose(True) == []
    assert picker.choose(False) == paths
    assert picker.choose(True) == []
    assert picker.choose(False) is None
    assert picker.choose(False) is None
    assert picker.choose(False) is None


@pytest.mark.parametrize('os_name', ['darwin', 'linux'])
def test_unix_dialog(os_name, monkeypatch):
    monkeypatch.setattr(sys, 'platform', os_name)
    monkeypatch.setenv('DISPLAY', ':0')
    monkeypatch.setattr(picker.shutil, 'which', lambda _: '/usr/bin/zenity')
    monkeypatch.setattr(Path, 'is_file', lambda _: True)
    assert picker.available()
    response = SimpleNamespace(returncode=0, stdout=b'/a.zip\n', stderr=b'')
    run = Mock(return_value=response)
    monkeypatch.setattr(picker.subprocess, 'run', run)
    assert picker._unix(True) == ['/a.zip']
    response.stdout = b'/a.apk\n/b.rpa\n'
    assert picker._unix(False) == ['/a.apk', '/b.rpa']
    response.returncode = 1
    response.stderr = b'(-128)' if os_name == 'darwin' else b''
    assert picker._unix(False) == []
    response.stderr = b'error'
    assert picker._unix(True) is None


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows common dialogs')
def test_windows_dialog(monkeypatch):
    import ctypes as ct
    def select(arg):
        dialog = arg._obj
        assert dialog.flags & 0x200 and dialog.size == ct.sizeof(dialog)
        value = ct.create_unicode_buffer('D:\\test\0a.apk\0b.rpa\0\0')
        ptr = ct.c_void_p.from_address(ct.addressof(dialog) + type(dialog).file.offset).value
        ct.memmove(ptr, value, ct.sizeof(value))
        return 1
    dialog = Mock()
    monkeypatch.setattr(ct.windll, 'comdlg32', dialog)
    dialog.GetOpenFileNameW.side_effect = select
    assert picker._windows(False) == ['D:\\test\\a.apk', 'D:\\test\\b.rpa']
    dialog.GetOpenFileNameW.side_effect = None
    dialog.GetOpenFileNameW.return_value = 0
    dialog.CommDlgExtendedError.return_value = 0
    assert picker._windows(True) == []
    dialog.CommDlgExtendedError.return_value = 1
    assert picker._windows(True) is None
