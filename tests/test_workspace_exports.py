"""Concurrency and frozen, versioned inputs for multiple projects."""
from concurrent.futures import ThreadPoolExecutor
import time
from zipfile import ZipFile

import pytest


def test_parallel_signing_identity_and_package(tmp_path, monkeypatch):
    from services import android_build as android
    created = []
    def generate(args, cwd, *a, **kw):
        created.append(1)
        time.sleep(.02)
        (cwd / 'release.p12').write_bytes(b'synthetic')
    monkeypatch.setattr(android, 'run_command', generate)
    def issue(index):
        return android.signing_key(tmp_path, 'probe' + str(index % 2), 'org.demo',
                                   tmp_path, {}, lambda: None, 2060000000)[1]
    with ThreadPoolExecutor(6) as pool:
        codes = list(pool.map(issue, range(6)))
    assert len(created) == 2
    assert sorted(codes) == list(range(2060000001, 2060000007))
    assert android.package_version(tmp_path, 'org.demo', 0) == 2060000007
    with pytest.raises(ValueError, match='版本号'):
        android.package_version(tmp_path, 'org.demo', 2100000000)


def test_parallel_tool_install(tmp_path, monkeypatch):
    from services import android_tools
    downloads = []
    def download(url, archive, *args):
        downloads.append(url)
        time.sleep(.04)
        with ZipFile(archive, 'w') as z:
            z.writestr('tool/ready', b'complete')
    monkeypatch.setattr(android_tools, 'download', download)
    def install(_):
        android_tools.install('tool.zip', 'unused', tmp_path / 'kit', lambda: None)
        return (tmp_path / 'kit/ready').read_bytes()
    with ThreadPoolExecutor(4) as pool:
        assert list(pool.map(install, range(4))) == [b'complete'] * 4
    assert len(downloads) == 1


def test_software_font_copy_is_fixed(tmp_path, monkeypatch):
    from services import game_fonts
    src = tmp_path / 'A.ttf'
    src.write_bytes(b'one')
    monkeypatch.setattr(game_fonts, 'list_software_fonts', lambda: [src])
    work = tmp_path / 'work'
    fonts, manifest = game_fonts.freeze_fonts(work, lambda: None)
    assert [p.name for p in fonts] == ['A.ttf']
    assert manifest == game_fonts.font_manifest()
    src.write_bytes(b'two')
    assert manifest != game_fonts.font_manifest()
    assert fonts[0].read_bytes() == b'one'


def test_package_provenance_tracks_tools_and_extra_input(tmp_path):
    from server.tasks.platforms import build_inputs
    sdk = tmp_path / 'sdk'
    sdk.mkdir()
    (sdk / 'renpy.py').write_bytes(b'one')
    package = tmp_path / 'test.zip'
    package.write_bytes(b'source')
    info = dict(sdk=str(sdk), supplements={'mac': str(package)}, android={})
    first = build_inputs(info, lambda: None)
    (sdk / 'renpy.py').write_bytes(b'two')
    second = build_inputs(info, lambda: None)
    assert first != second
    package.write_bytes(b'edited')
    assert second != build_inputs(info, lambda: None)
