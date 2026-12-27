from zipfile import ZipFile, ZipInfo
import pytest


@pytest.mark.parametrize('target', ['pc', 'mac'])
def test_rebuild_template(tmp_path, target):
    from services.platform_export import repack
    template = tmp_path / 'sdk.zip'
    dest = tmp_path / 'result.zip'
    game = tmp_path / 'game'
    game.mkdir()
    for name in ('tl.rpyc', 'script.rpyc.orig', 'bad.jks', 'save.rpy.broken', 'images.rpa'):
        (game / name).write_bytes(b'actual')
    prefix = 'Test-pc/' if target == 'pc' else 'Test.app/Contents/Resources/autorun/'
    binary = ('Test-pc/lib/py3-linux-x86_64/Test' if target == 'pc'
              else 'Test.app/Contents/MacOS/Test')
    with ZipFile(template, 'w') as z:
        z.writestr(prefix + 'game/script.rpyc', b'template')
        if target == 'pc':
            z.writestr(prefix + 'Test.exe', b'MZ')
            z.writestr(prefix + 'lib/py3-windows-x86_64/Test.exe', b'MZ')
            z.writestr(prefix + 'Test.sh', b'#!')
        else:
            z.writestr('Test.app/Contents/Info.plist', b'plist')
        entry = ZipInfo(binary)
        entry.create_system = 3
        entry.external_attr = 0o100755 << 16
        z.writestr(entry, b'bin')
    repack(template, dest, game, target, lambda: None)
    with ZipFile(dest) as z:
        assert z.read(prefix + 'game/tl.rpyc') == b'actual'
        assert z.read(prefix + 'game/images.rpa') == b'actual'
        assert z.getinfo(binary).external_attr >> 16 & 0o111
        assert not any(n.endswith(('script.rpyc', '.jks', '.broken', '.orig')) for n in z.namelist())


def test_missing_runtime(tmp_path):
    from services.platform_export import repack
    template = tmp_path / 'sdk.zip'
    with ZipFile(template, 'w') as z:
        z.writestr('Test-pc/game/script.rpyc', 'script')
    with pytest.raises(ValueError):
        repack(template, tmp_path / 'bad.zip', tmp_path, 'pc', lambda: None)
