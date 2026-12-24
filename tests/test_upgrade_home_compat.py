import codecs
import locale
import sys
import tempfile
from pathlib import Path

import pytest

import rt_home


@pytest.fixture
def pointers(tmp_path, monkeypatch):
    platform = tmp_path / 'platform'
    exe = tmp_path / 'exe'
    for folder in (platform, exe):
        folder.mkdir()
    monkeypatch.setattr(rt_home, 'platform_dir', lambda: platform)
    monkeypatch.setattr(rt_home, 'exe_dir', lambda: exe)
    monkeypatch.delenv('RT_HOME', raising=False)
    return platform / rt_home.POINTER_NAME, exe / rt_home.POINTER_NAME


@pytest.mark.parametrize('encoding', ['utf-8', 'utf-8-sig', 'utf-16', 'cp936'])
def test_legacy_pointer_resolves(encoding, pointers, tmp_path, monkeypatch):
    platform, exe = pointers
    expected = tmp_path / '旧数据'
    if encoding == 'cp936':
        monkeypatch.setattr(sys, 'platform', 'win32')
        # Simulate the ANSI code page of the machine that wrote the pointer.
        monkeypatch.setattr(locale, 'getencoding', lambda: 'cp936')
    platform.write_bytes(str(expected).encode(encoding))
    exe.write_text(str(tmp_path / 'other'), encoding='utf-8')
    assert rt_home.home() == expected
    monkeypatch.setenv('RT_HOME', str(tmp_path / 'override'))
    assert rt_home.home() == tmp_path / 'override'


def test_invalid_pointer_uses_next_candidate(pointers, tmp_path):
    platform, exe = pointers
    platform.write_bytes(codecs.BOM_UTF8 + b'\xff')
    expected = tmp_path / 'exe-data'
    exe.write_text(str(expected), encoding='utf-8')
    assert rt_home.home() == expected


@pytest.mark.parametrize('where', ['exe', 'platform', 'shared'])
@pytest.mark.parametrize('fail', ['write', 'replace', None])
def test_set_home_commits_pointer_atomically(where, fail, pointers, tmp_path, monkeypatch):
    platform, exe = pointers
    if where == 'shared':
        monkeypatch.setattr(rt_home, 'platform_dir', lambda: exe.parent)
    target = platform if where == 'platform' else exe
    old = tmp_path / '旧数据'
    new = tmp_path / '新数据'
    original = str(old).encode('utf-8')
    target.write_bytes(original)
    before = set(target.parent.iterdir())
    if fail == 'write':
        open_temp = tempfile.NamedTemporaryFile

        def open_with_failed_write(*args, **kwargs):
            stream = open_temp(*args, **kwargs)
            write = stream.write

            def fail_during_write(value):
                write(value[:5])
                raise OSError('injected')

            stream.write = fail_during_write
            return stream

        monkeypatch.setattr(tempfile, 'NamedTemporaryFile', open_with_failed_write)
    elif fail == 'replace':
        def fail_during_replace(source, destination):
            assert source.parent == target.parent
            assert source.read_bytes() == str(new).encode('utf-8')
            assert destination == target
            raise OSError('injected')

        monkeypatch.setattr(rt_home.os, 'replace', fail_during_replace)

    if fail:
        with pytest.raises(OSError, match='injected'):
            rt_home.set_home(new)
        assert target.read_bytes() == original
        assert rt_home.home() == old
    else:
        rt_home.set_home(new)
        assert target.read_bytes() == str(new).encode('utf-8')
        assert rt_home.home() == new
    assert set(target.parent.iterdir()) == before


def test_installer_discards_legacy_uninstall_rules():
    script = (Path(__file__).resolve().parents[1] / 'installer/renpy-translator.iss'
              ).read_text(encoding='utf-8-sig')
    assert 'UninstallLogMode=overwrite' in script
    assert '[UninstallDelete]' not in script


def test_installer_writes_utf8_pointer():
    script = (Path(__file__).resolve().parents[1] / 'installer/renpy-translator.iss'
              ).read_text(encoding='utf-8-sig')
    assert 'SaveStringsToUTF8FileWithoutBOM(' in script
    assert 'SaveStringToFile(' not in script
