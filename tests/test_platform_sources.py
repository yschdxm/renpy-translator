import io
import zipfile
from pathlib import Path

import pytest

from services.game_pipeline import resolve_game_root
from services.project_creation import extract_game_zip


def archive(**entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        for key, data in entries.items():
            z.writestr(key, data)
    return buf.getvalue()


def apk(split='', version=1, **assets):
    xml = (f'<manifest package="test.sample" versionCode="{version}" split="{split}"/>')
    return archive(**{'AndroidManifest.xml': xml, **assets})


def unpack(tmp, **files):
    for name, data in files.items():
        (tmp / name).write_bytes(data)
    paths = [tmp / name for name in files]
    return Path(extract_game_zip(paths[0] if len(paths) == 1 else paths, tmp / 'out'))


def test_mac_metadata(tmp_path):
    name = 'Demo.app/Contents/Resources/autorun/game/story.rpy'
    root = unpack(tmp_path, **{'mac.zip': archive(**{name: 'return', '__MACOSX/._Demo': ''})})
    assert (resolve_game_root(root) / 'game/story.rpy').is_file()


base = apk(**{'assets/x-game/x-script.rpyc': 'script'})
part = apk('assets', **{'assets/game/images/x-face.png': 'face'})


@pytest.mark.parametrize('files', [
    {'demo.apk': apk(**{'assets/x-game/x-script.rpyc': 'script',
                        'assets/x-game/x-images/x-x-face.png': 'face'})},
    {'demo.apk': base, 'assets.apk': part},
    {'demo.apk': base, 'main.1.test.sample.obb': archive(**{'x-game/x-images/x-x-face.png': 'face'})},
    {'game.xapk': archive(**{'base.apk': base, 'assets.apk': part, 'manifest.json': '{"package_name":"test.sample"}'})},
    {'game.apks': archive(**{'splits/base-master.apk': base, 'splits/assets-master.apk': part})},
])
def test_mobile_layout(tmp_path, files):
    root = unpack(tmp_path, **files)
    assert (root / 'game/script.rpyc').read_bytes() == b'script'
    assert (root / 'game/images/x-face.png').read_bytes() == b'face'
    assert not (root / 'AndroidManifest.xml').exists()


@pytest.mark.parametrize('files', [
    {'game.apk': apk()},
    {'base.apk': base, 'bad.apk': apk('bad', 2)},
    {'base.apk': base, 'main.1.other.game.obb': archive(**{'game/test': '0'})},
    {'base.apk': base, 'bad.apk': apk('bad', **{'assets/game/script.rpyc': 'different'})},
    {'game.zip': archive(**{'../file': 'bad'})},
    {'game.zip': archive(**{'a/b': '', 'a/B': 'bad'})},
    {'game.apk': apk(**{'assets/x-game/x-../x-file.rpyc': 'bad'})},
])
def test_reject_partial_or_unsafe(tmp_path, files):
    with pytest.raises(ValueError):
        unpack(tmp_path, **files)
    assert not (tmp_path / 'file').exists()


def test_android_utf8_filename_without_zip_flag(tmp_path):
    # AAPT can emit UTF-8 filenames without the ZIP language bit.
    import struct
    raw = bytearray(apk(**{'assets/x-game/x-script.rpyc': 'test',
                            'assets/x-game/x-fonts/x-字形.ttf': 'font'}))
    for marker, pos in [(b'PK\x03\x04', 6), (b'PK\x01\x02', 8)]:
        start = raw.rindex(marker)
        struct.pack_into('<H', raw, start + pos, 0)
    game = unpack(tmp_path, **{'test.apk': raw})
    assert (game / 'game/fonts/字形.ttf').read_bytes() == b'font'


def test_companion_requirements_and_deduplication(tmp_path):
    required = archive(**{'AndroidManifest.xml': '<manifest package="test.sample" versionCode="1">'
                          '<uses-split name="assets"/></manifest>', 'assets/x-game/x-script.rpyc': 'script'})
    with pytest.raises(ValueError, match='assets'):
        unpack(tmp_path, **{'base.apk': required})
    full = tmp_path / 'full'
    full.mkdir()
    duplicate = apk('assets', **{'assets/game/script.rpyc': 'script'})
    root = unpack(full, **{'base.apk': required, 'part.apk': duplicate})
    assert (root / 'game/script.rpyc').read_bytes() == b'script'


@pytest.mark.parametrize('files', [
    {'only.apk': part},
    {'demo.apk': base, 'main.2.test.sample.obb': b'unsupported'},
    {'demo.apk': base, 'main.2.test.sample.obb': archive(**{'unrelated': 'file'})},
    {'game.xapk': archive(**{'base.apk': base, 'manifest.json': '{"expansions":[{"file":"missing.obb"}]}'})},
    {'game.apk': archive(**{'x-game/x-test.rpyc': 'x'})},
    {'game.apk': archive(**{'AndroidManifest.xml': '<manifest/>'})},
    {'game.apk': archive(**{'AndroidManifest.xml': '<!DOCTYPE x><manifest/>'})},
    {'base.apk': base, 'unknown.zip': base},
    {'base.apk': base, 'second.apk': apk('dup', **{'assets/game/script.rpyc': 'change'})},
])
def test_reject_incomplete_mobile_groups(tmp_path, files):
    with pytest.raises(ValueError):
        unpack(tmp_path, **files)


def test_links_and_resource_limits(tmp_path):
    import stat
    from services.game_sources import Reader
    path = tmp_path / 'bad.zip'
    with zipfile.ZipFile(path, 'w') as z:
        link = zipfile.ZipInfo('game/link')
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        z.writestr(link, '../outside')
    with zipfile.ZipFile(path) as z:
        reader = Reader(tmp_path, lambda: None, None)
        with pytest.raises(ValueError, match='链接'):
            reader.entries(z)
        reader.left = 0
        with pytest.raises(ValueError, match='限额'):
            reader.entries(z)


def test_directory_and_cancellation(tmp_path):
    path = tmp_path / 'demo.zip'
    path.write_bytes(archive(**{'game/': '', 'game/story.rpy': 'test'}))
    calls = []
    game = extract_game_zip(path, tmp_path / 'game', lambda i, n: calls.append(i))
    assert calls == [1, 2]
    assert (Path(game) / 'game/story.rpy').read_text() == 'test'
    def stop():
        raise InterruptedError()
    with pytest.raises(InterruptedError):
        extract_game_zip(path, tmp_path / 'cancelled', check=stop)
    assert not list((tmp_path / 'cancelled').iterdir())


@pytest.mark.parametrize('files', [
    {'edition.zip': archive(**{'files/game.apk': base, 'data/game/pack.RPA': b'pack'})},
    {'edition.zip': archive(**{'release/app.zip': archive(**{'app.apk': base}),
                               'data.zip': archive(**{'extras/pack.rpa': b'pack'})})},
    {'edition.zip': archive(**{'release/app.xapk': archive(**{'app.apk': base}),
                               'pack.rpa': b'pack'})},
    {'pack.rpa': b'pack', 'app.apk': base},
    {'app.zip': base, 'pack.rpa': b'pack'},
])
def test_wrapped_mobile(tmp_path, files):
    root = unpack(tmp_path, **files)
    assert (root / 'game/script.rpyc').read_bytes() == b'script'
    assert (root / 'game/pack.rpa').read_bytes() == b'pack'
    assert [p.name for p in root.iterdir()] == ['game']


def test_launcher_with_only_rpa(tmp_path):
    root = unpack(tmp_path, **{'bundle.zip': archive(**{
        'app.apk': apk(), 'part1.rpa': b'one', 'assets/part2.rpa': b'two'})})
    assert (root / 'game/part1.rpa').read_bytes() == b'one'
    assert (root / 'game/part2.rpa').read_bytes() == b'two'


@pytest.mark.parametrize('root', ['PC', 'Mac/Game.app/Contents/Resources/autorun'])
def test_nested_desktop_with_extras(tmp_path, root):
    inner = archive(**{f'release/{root}/game/start.rpy': b'test',
                       'extras/manual.txt': b'text', '__MACOSX/._game': b''})
    out = unpack(tmp_path, **{'edition.zip': archive(**{
        'folder/game.zip': inner, 'bonus.zip': archive(**{'readme.txt': b''})})})
    actual = resolve_game_root(out)
    assert (actual / 'game/start.rpy').read_bytes() == b'test'
    assert actual.as_posix().endswith(root)


@pytest.mark.parametrize('entries,reason', [
    ({'A/game/a.rpy': '', 'B/game/b.rpy': ''}, '多个'),
    ({'A/game/a.rpy': '', 'app.apk': base}, '多个'),
    ({'A.zip': archive(**{'A/game/a.rpy': ''}), 'B.zip': archive(**{'B/game/b.rpy': ''})}, '多个'),
    ({'a.apk': base, 'b.apk': base}, '不匹配|重复'),
    ({'app.apk': base, 'a/foo.rpa': 'a', 'b/foo.rpa': 'b'}, '冲突'),
    ({'inner.zip': archive(**{'../escape': b'bad'})}, '路径'),
])
def test_wrapped_invalid(tmp_path, entries, reason):
    with pytest.raises(ValueError, match=reason):
        unpack(tmp_path, **{'outer.zip': archive(**entries)})


def test_nested_limit(tmp_path):
    data = base
    for _ in range(10):
        data = archive(**{'wrapper.zip': data})
    with pytest.raises(ValueError, match='嵌套'):
        unpack(tmp_path, **{'outer.zip': data})


@pytest.mark.parametrize('prefix', ['PC', 'Foo.app/Contents/Resources/autorun'])
def test_desktop_with_separate_rpa_zip(tmp_path, prefix):
    game = archive(**{prefix + '/game/main.rpy': b'script', prefix + '/renpy/version.py': b'v'})
    data = archive(**{'game/images.rpa': b'images'})
    root = unpack(tmp_path, **{'all.zip': archive(**{'one.zip': game, 'two.zip': data})})
    assert (root / 'game/main.rpy').read_bytes() == b'script'
    assert (root / 'game/images.rpa').read_bytes() == b'images'


def test_android_game_folder_in_separate_archive(tmp_path):
    data = archive(**{'game/images.rpa': b'images'})
    root = unpack(tmp_path, **{'all.zip': archive(**{'app.apk': base, 'two.zip': data})})
    assert (root / 'game/script.rpyc').read_bytes() == b'script'
    assert (root / 'game/images.rpa').read_bytes() == b'images'


def test_desktop_archive_only_and_sidecar(tmp_path):
    main = archive(**{'release/game/scripts.rpa': b'scripts', 'bonus/manual': b'manual'})
    root = unpack(tmp_path, **{'main.zip': main, 'images.rpa': b'images'})
    assert (root / 'game/scripts.rpa').read_bytes() == b'scripts'
    assert (root / 'game/images.rpa').read_bytes() == b'images'


def test_large_mobile_sidecar_streamed_once(tmp_path, monkeypatch):
    import shutil
    from types import SimpleNamespace
    pack = b'x' * 65536
    entries = {'app.apk': base, 'files/archive.rpa': pack}
    monkeypatch.setattr(shutil, 'disk_usage', lambda _: SimpleNamespace(free=len(pack) + 4096))
    root = unpack(tmp_path, **{'outer.zip': archive(**entries)})
    assert (root / 'game/archive.rpa').read_bytes() == pack


def test_desktop_excludes_extra_packaging(tmp_path):
    root = unpack(tmp_path, **{'outer.zip': archive(**{
        'game/main.rpy': b'script', 'data.zip': archive(**{'pack.rpa': b'pack'}),
        'archive.rpa': b'data', 'game/manual.zip': b'opaque', 'renpy/lib.zip': b'opaque'})})
    assert (root / 'game/pack.rpa').read_bytes() == b'pack'
    assert (root / 'game/archive.rpa').read_bytes() == b'data'
    assert not (root / 'data.zip').exists()
    assert not (root / 'archive.rpa').exists()
    assert (root / 'game/manual.zip').read_bytes() == b'opaque'
    assert (root / 'renpy/lib.zip').read_bytes() == b'opaque'


@pytest.mark.parametrize('files,reason', [
    ({'bundle.zip': archive(**{'a/game/script.rpa': b'a', 'b/game/script.rpa': b'b'})}, '多个'),
    ({'bundle.zip': archive(**{'a.xapk': archive(**{'a.apk': base}),
                                'b.xapk': archive(**{'b.apk': base})})}, '多个'),
    ({'loose.rpa': b'data'}, '主 APK'),
    ({'unrelated.rar': b'unknown'}, 'ZIP'),
])
def test_no_guessing_between_distributions(tmp_path, files, reason):
    with pytest.raises(ValueError, match=reason):
        unpack(tmp_path, **files)


def test_android_archived_splits_with_obb_and_loose_rpa(tmp_path):
    entries = {'release/base.apk': base, 'release/splits/resources.apk': part,
               'extras/main.1.test.sample.obb': archive(**{'game/voices.rpa': b'audio'}),
               'extras/voices.rpa': b'audio', '__MACOSX/._voices.rpa': b'metadata'}
    root = unpack(tmp_path, **{'bundle.zip': archive(**entries)})
    assert (root / 'game/voices.rpa').read_bytes() == b'audio'
    assert (root / 'game/images/x-face.png').read_bytes() == b'face'
    assert not (root / 'game/._voices.rpa').exists()


def test_mac_shell_is_not_a_second_package(tmp_path):
    root = unpack(tmp_path, **{'outer.zip': archive(**{
        'files/Demo.app/Contents/Resources/autorun/game/scripts.rpa': b'data',
        'files/Demo.app/Contents/Resources/stdlib.zip': b'opaque',
        'extras/readme.txt': b'readme'})})
    assert (root.parent / 'stdlib.zip').read_bytes() == b'opaque'
    assert (root / 'game/scripts.rpa').read_bytes() == b'data'


def private_runtime(data, name='renpy/vc_version.pyc'):
    import tarfile
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode='w:gz') as tar:
        entry = tarfile.TarInfo(name)
        entry.size = len(data)
        tar.addfile(entry, io.BytesIO(data))
    return out.getvalue()


@pytest.mark.parametrize('private,expected', [
    (private_runtime(b'\xcb\r\r\n' + bytes(12) + b'\xfa\x0e8.5.3.26051504\x01'), (8, 5, 3)),
    (private_runtime(b"version = '8.5.3.26051504'\n", './renpy/vc_version.py'), (8, 5, 3)),
    (private_runtime(b"version = '8.5.3.26051504'\n", 'other/vc_version.py'), (8, 3, 4)),
    (private_runtime(b'not a pyc 8.5.3.26051504'), (8, 3, 4)),
    (b'not gzip', (8, 3, 4)),
], ids=['pyc', 'source', 'other', 'invalid-pyc', 'not-gzip'])
def test_android_runtime_beats_stale_script_version(tmp_path, private, expected):
    from sdk_manager import detect_engine_version_info
    main = apk(**{'assets/private.mp3': private,
                  'assets/x-game/x-script_version.txt': '(8, 3, 4)',
                  'assets/x-game/x-script.rpyc': 'compiled'})
    root = unpack(tmp_path, **{'release.zip': archive(**{'app.apk': main})})
    assert detect_engine_version_info(root) == (expected, True)
    assert (root / 'game/script_version.txt').read_bytes() == b'(8, 3, 4)'
    assert not (root / 'assets').exists()


def test_android_conflicting_runtimes(tmp_path):
    def variant(version, split):
        raw = private_runtime(f"version = '{version}.26051504'".encode(), 'renpy/vc_version.py')
        return apk(split, **{'assets/private.mp3': raw, 'assets/game/test.rpyc': b'test'})

    with pytest.raises(ValueError, match='运行库版本不一致'):
        unpack(tmp_path, **{'base.apk': variant('8.5.3', ''), 'assets.apk': variant('8.3.4', 'assets')})


def test_private_runtime_limits_and_cancellation(tmp_path, monkeypatch):
    from services import android_runtime as runtime
    raw = private_runtime(b"version = '8.5.3.26051504'", 'renpy/vc_version.py')
    with zipfile.ZipFile(io.BytesIO(apk(**{'assets/private.mp3': raw}))) as package:
        def stop():
            raise InterruptedError()
        with pytest.raises(InterruptedError):
            runtime.apk_runtime(package, stop)
        monkeypatch.setattr(runtime, '_MAX_PRIVATE', 256)
        assert runtime.apk_runtime(package, lambda: None) is None
    marker = tmp_path / runtime.MARKER
    for data in (b'8.3.4.12345', b'8.5.invalid', b'8.4.1' * 9):
        marker.write_bytes(data)
        assert runtime.detected_runtime(tmp_path) is None


def test_nested_package_and_sidecar_contribute_to_progress(tmp_path):
    package = tmp_path / 'game.zip'
    package.write_bytes(archive(**{'app.apk': base, 'extra.rpa': b'pack'}))
    events = []
    root = Path(extract_game_zip(package, tmp_path / 'out',
                                 byte_progress=lambda p, text: events.append((p, text))))
    assert (root / 'game/extra.rpa').read_bytes() == b'pack'
    assert any('正在读取嵌套包...' in text and 0 < p < 1 for p, text in events)
    assert events[-1] == (1., '正在复制附加资源... (4/4 B)')
    assert [p for p, _ in events] == sorted(p for p, _ in events)
