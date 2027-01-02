import hashlib
import io
from pathlib import Path
from struct import pack
from zipfile import ZipFile

import pytest

from services import android_tools as tools
from services.android_build import signing_key, verify_apk
from services.android_manifest import bundle_paths, manifest
from services.target_package import enrich


def binary_manifest(utf8):
    strings = ['manifest', 'package', 'test.package', 'versionCode']
    enc = 'utf8' if utf8 else 'utf-16-le'
    blob = b''
    offsets = []
    for s in strings:
        offsets.append(len(blob))
        blob += (bytes([len(s)] * 2) if utf8 else pack('<H', len(s))) + (s + '\0').encode(enc)
    pool = pack('<HHI5I4I', 1, 28, 44 + len(blob), 4, 0, 256 if utf8 else 0, 44, 0, *offsets) + blob
    tag = pack('<HHI4I6H', 0x102, 16, 76, 0, 0, 0, 0, 20, 20, 2, 0, 0, 0)
    tag += pack('<IIIHBBI', 0, 1, 2, 8, 0, 3, 2)
    tag += pack('<IIIHBBI', 0, 3, 0xffffffff, 8, 0, 16, 23)
    return pack('<HHI', 3, 8, 8 + len(pool + tag)) + pool + tag


@pytest.mark.parametrize('utf8', [True, False])
def test_apk_check(utf8, tmp_path):
    data = binary_manifest(utf8)
    assert manifest(data)['versionCode'] == '23'
    with pytest.raises(ValueError):
        manifest(data[:-1])
    archive = tmp_path / 'app.apk'
    with ZipFile(archive, 'w') as z:
        z.writestr('AndroidManifest.xml', data)
        z.writestr('lib/arm64-v8a/test.so', b'bin')
        z.writestr('assets/x-game/x-script.rpyc', b'test')
    source = tmp_path / 'script.rpyc'
    source.write_bytes(b'test')
    verify_apk(archive, 'test.package', 23, [(source, source.name)], lambda: None)
    for wrong in (b'wrong', b'test-extra'):
        source.write_bytes(wrong)
        with pytest.raises(ValueError):
            verify_apk(archive, 'test.package', 23, [(source, source.name)], lambda: None)


def test_apk_verification_counts_only_compared_bytes(tmp_path):
    source = tmp_path / 'private.bin'
    source.write_bytes(b'a' * (3 << 20))
    apk = tmp_path / 'app.apk'
    with ZipFile(apk, 'w') as z:
        z.writestr('AndroidManifest.xml', binary_manifest(True))
        z.writestr('lib/x86_64/test.so', b'lib')
        z.write(source, 'assets/x-game/x-private.bin')
    events = []

    def verify():
        verify_apk(apk, 'test.package', 1, [(source, source.name)], lambda: None,
                   progress=lambda p, text: events.append((p, text)))

    verify()
    assert (1 / 3, '正在校验 APK... (1/3 MiB)') in events
    assert events[-1] == (1, '正在校验 APK... (3/3 MiB)')
    assert 'private' not in str(events)
    events.clear()
    with source.open('r+b') as stream:
        stream.seek(2 << 20)
        stream.write(b'x')
    with pytest.raises(ValueError, match='资源校验失败'):
        verify()
    assert events[-1] == (2 / 3, '正在校验 APK... (2/3 MiB)')


def test_toc_one_variant_and_assets():
    def field(index, blob):
        return bytes([index * 8 + 2, len(blob)]) + blob
    def apk(name, kind):
        return field(2, field(2, name) + field(kind, b''))
    variant = field(1, field(2, apk(b'base.apk', 3)))
    standalone = field(1, field(2, apk(b'standalone.apk', 4)))
    toc = variant + standalone + field(3, apk(b'assets.apk', 7)) + field(4, b'test.package')
    assert bundle_paths(toc) == ({'base.apk', 'assets.apk'}, 'test.package')
    for bad in [toc[:-1], toc + variant, b'\x80', b'\xff' * 11, b'']:
        with pytest.raises(ValueError):
            bundle_paths(bad)


def test_sdk_explicit_consent_and_checksums(tmp_path, monkeypatch):
    root = tmp_path / 'root'
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    for name in ['ANDROID_HOME', 'ANDROID_SDK_ROOT']:
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(ValueError, match='许可'):
        tools.sdk_home(root, '36', '35.0.0', False, lambda: None)
    buf = io.BytesIO()
    with ZipFile(buf, 'w') as z:
        z.writestr('tools/bin/demo', 'test')
    blob = buf.getvalue()
    monkeypatch.setattr(tools, 'urlopen', lambda *args, **kw: io.BytesIO(blob))
    dest = root / 'kit'
    with pytest.raises(ValueError, match='校验'):
        tools.install('https://example.invalid/test.zip', '0' * 64, dest, lambda: None)
    assert not dest.exists()
    tools.install('https://example.invalid/test.zip', hashlib.sha256(blob).hexdigest(),
                  dest, lambda: None)
    assert (dest / 'bin/demo').read_bytes() == b'test'


def test_identity_cannot_be_silently_replaced(tmp_path, monkeypatch):
    def generate(args, cwd, *a, **kw):
        (cwd / 'release.p12').write_bytes(b'synthetic')

    monkeypatch.setattr('services.android_build.run_command', generate)
    def reserve(package='a.b'):
        return signing_key(tmp_path, 'probe', package, tmp_path, {}, lambda: None)
    key, code = reserve()
    assert reserve() == (key, code + 1)
    with pytest.raises(ValueError):
        reserve('b.c')
    (key / 'release.p12').unlink()
    with pytest.raises(ValueError):
        reserve()


def test_supplement_protects_original_and_translation(tmp_path):
    sdk = tmp_path / 'renpy-8.5.3-sdk'
    source = tmp_path / 'source'
    (source / 'game').mkdir(parents=True)
    (source / 'game/script.rpyc.orig').write_bytes(b'original')
    game = tmp_path / 'work/game'
    game.mkdir(parents=True)
    (game / 'script.rpyc').write_bytes(b'edited')
    archive = tmp_path / 'demo.zip'
    for data in (b'original', b'different'):
        temp = tmp_path / data.decode()
        temp.mkdir()
        with ZipFile(archive, 'w') as z:
            z.writestr('game/script_version.txt', '(8, 5, 3)')
            z.writestr('game/script.rpyc', data)
            z.writestr('game/image.png', b'x' * (2 << 20))
            z.writestr('game/tl/fr/script.rpyc', b'unwanted')
        args = (archive, 'pc', temp, source, game, sdk, lambda: None)
        if data == b'different':
            with pytest.raises(ValueError, match='版本'):
                enrich(*args)
        else:
            events = []
            merged, prefix, count = enrich(*args, progress=lambda v, t: events.append((v, t)))
            assert any(0 < v < .4 and t == '正在解压原包... (1/2 MiB)' for v, t in events)
            assert (.7, '正在核对原包... (16/16 B)') in events
            assert events[-1] == (1., '正在合并原包... (2/2 MiB)')
            assert [v for v, _ in events] == sorted(v for v, _ in events)
            assert prefix == '' and count == 2
            assert (merged / 'script.rpyc').read_bytes() == b'edited'
            assert (merged / 'image.png').exists()
            assert not (merged / 'tl').exists()
            assert not (game / 'image.png').exists()


@pytest.mark.parametrize('fields', [
    {16: 100000},  # excessive pool count
    {12: 0},       # zero-length chunk
    {28: 4096},    # out-of-range offset
])
def test_corrupt_binary_xml_bounds(fields):
    from struct import pack_into
    data = bytearray(binary_manifest(True))
    for position, value in fields.items():
        pack_into('<I', data, position, value)
    with pytest.raises(ValueError):
        manifest(data)


@pytest.mark.parametrize('missing', ['abi', 'package', 'asset'])
def test_incomplete_artifact_not_published(tmp_path, missing):
    apk = tmp_path / 'incomplete.apk'
    with ZipFile(apk, 'w') as z:
        z.writestr('AndroidManifest.xml', binary_manifest(True))
        if missing != 'abi':
            z.writestr('lib/x86_64/native.so', b'bin')
    expected = 'org.unrelated' if missing == 'package' else 'test.package'
    with pytest.raises(ValueError):
        verify_apk(apk, expected, 1, [(tmp_path / 'text', 'text')], lambda: None)


def test_unknown_protobuf_fields_and_missing_path():
    def field(index, blob):
        return bytes([index * 8 + 2, len(blob)]) + blob
    variant = field(1, field(2, field(2, field(3, b''))))
    with pytest.raises(ValueError, match='路径'):
        bundle_paths(b'\x08\x01\x15abcd\x19abcdefgh' + variant)
    with pytest.raises(ValueError, match='类型'):
        bundle_paths(b'\x0f')
    with pytest.raises(ValueError, match='数字'):
        bundle_paths(b'\x08')


def test_offline_empty_and_malformed_launcher(tmp_path):
    from services.android_offline import split, prepare
    empty = tmp_path / 'a'
    empty.write_bytes(b'')
    with pytest.raises(ValueError, match='没有离线'):
        split(tmp_path, [(empty, 'empty')], lambda: None)
    game = tmp_path / 'b'
    game.write_bytes(b'b' * (2 << 20))
    manifest = tmp_path / 'rapt/templates/app-AndroidManifest.xml'
    manifest.parent.mkdir(parents=True)
    manifest.write_text('<manifest/>')
    with pytest.raises(ValueError, match='启动入口'):
        prepare(tmp_path, tmp_path, [(empty, 'a'), (game, 'b')], lambda: None)
    assert (tmp_path / 'game-0001.rtdata').read_bytes() == game.read_bytes()


def test_offline_import_selection(tmp_path):
    """Run the same selection loop as the APK without an Android SDK."""
    import shutil
    import subprocess
    from services.android_offline import SELECTION

    if not shutil.which('javac') or not shutil.which('java'):
        pytest.skip('Android 分卷选择测试需要 JDK')
    source = tmp_path / 'Check.java'
    source.write_text('import java.io.*; import java.util.*;\n' + SELECTION + """
class Check {
    public static void main(String[] args) throws Exception {
        Selection<String> files = new Selection<>();
        files.add("game-0003.rtdata", "C");
        files.add("README.txt", "ignored");
        files.add("game-0001.rtdata", "A");
        StringBuilder seen = new StringBuilder();
        Selection.Reader<String> read = (part, item) -> seen.append(part).append(item);
        files.importFrom(0, 3, read);
        assert seen.toString().equals("0A");  // gap
        files.add("game-0002.rtdata", "B");
        try {
            files.importFrom(1, 3, (part, item) -> {
                if (item.equals("B")) throw new IOException();
                read.read(part, item);
            });
            throw new AssertionError();
        } catch (IOException expected) {}
        assert seen.toString().equals("0A");
        files.importFrom(1, 3, read);
        assert seen.toString().equals("0A1B2C");
        try {
            files.add("game-0002.rtdata", "duplicate");
            throw new AssertionError();
        } catch (IOException expected) {}
    }
}
""", encoding='ascii')
    subprocess.run(['javac', source.name], cwd=tmp_path, check=True, timeout=60)
    subprocess.run(['java', '-ea', '-cp', '.', 'Check'], cwd=tmp_path, check=True, timeout=30)


def test_sdk_invalid_catalog_and_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, 'urlopen', lambda *a, **kw: io.BytesIO(b'12345'))
    with pytest.raises(ValueError, match='清单'):
        tools._fetch('https://example.invalid', limit=3)
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.delenv('ANDROID_SDK_ROOT', raising=False)
    monkeypatch.delenv('ANDROID_HOME', raising=False)
    for url in ['../path.zip', 'bad']:
        xml = (f'<repo><remotePackage path="platforms;android-36"><uses-license ref="android-sdk-license"/>'
               f'<archives><archive><complete><url>{url}</url></complete></archive></archives>'
               '</remotePackage></repo>')
        monkeypatch.setattr(tools, '_fetch', lambda *a: xml.encode())
        with pytest.raises(ValueError, match='无效'):
            tools.sdk_home(tmp_path, '36', '35.0.0', True, lambda: None)
    monkeypatch.setattr(tools, '_fetch', lambda *a: b'<repo/>')
    with pytest.raises(ValueError, match='授权'):
        tools.sdk_home(tmp_path, '36', '35.0.0', True, lambda: None)
