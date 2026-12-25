"""Compile an inert Inno package and exercise its real uninstaller in temporary folders."""
import configparser
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import pytest


INSTALLER = Path(__file__).resolve().parents[1] / 'installer'
SCRIPT = (INSTALLER / 'renpy-translator.iss').read_text('utf-8-sig')


def read_language(locale):
    data = configparser.ConfigParser(interpolation=None)
    data.optionxform = str
    data.read(INSTALLER / 'i18n' / f'{locale}.isl', encoding='utf-8-sig')
    return data


def placeholders(messages):
    return {key: sorted(re.findall(r'%\d+|\[(?:name|name/ver|mb|gb)\]', text))
            for key, text in messages.items()}


def test_installer_languages_match_application():
    locales = {'zh-Hans'} | {f.stem for f in (INSTALLER.parent / 'web/src/i18n/locales').glob('*.json')}
    assert 'LanguageDetectionMethod=uilanguage' in SCRIPT
    assert 'ShowLanguageDialog=yes' in SCRIPT
    assert 'UsePreviousLanguage=yes' in SCRIPT
    assert "AppId=Ren'Py 翻译工具\n" in SCRIPT
    entries = re.findall(r'^Name: "(\w+)"; MessagesFile: ".*?,i18n\\([-\w]+)\.isl"', SCRIPT, re.M)
    assert entries[0] == ('en', 'en')
    assert len(entries) == len(locales) == len(set(name for name, _ in entries))
    assert {loc for _, loc in entries} == locales
    reference = placeholders(read_language('en')['CustomMessages'])
    standard = placeholders(read_language('zh-Hans')['Messages'])
    assert reference['DeleteData'] == ['%1', '%2']
    for name, loc in entries:
        assert name == loc.replace('-', '')
        data = read_language(loc)
        messages = data['CustomMessages']
        assert all(messages.values()) and placeholders(messages) == reference, loc
        if f'{name}.LanguageID=' in SCRIPT:
            assert f'{name}.LanguageName=' in SCRIPT
            assert placeholders(data['Messages']) == standard, loc
            for key in ('SelectLanguageTitle', 'ButtonNext', 'WizardInstalling', 'ConfirmUninstall', 'UninstalledAll'):
                assert data['Messages'][key], (loc, key)


def test_uninstall_requires_explicit_interactive_consent():
    assert 'if UninstallSilent then' in SCRIPT
    assert 'MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES' in SCRIPT
    assert '[UninstallDelete]' not in SCRIPT


def test_installer_points_to_localized_data_settings():
    for path in (INSTALLER.parent / 'web/src/i18n/locales').glob('*.json'):
        labels = json.loads(path.read_text('utf-8'))
        help_text = read_language(path.stem)['CustomMessages']['DataHelp']
        for key in ('路径配置', '数据目录'):
            assert labels[key] in help_text, (path.stem, key)


def run_fixture(exe, *args):
    subprocess.run([str(exe), *args], check=True, timeout=60,
                   creationflags=subprocess.CREATE_NO_WINDOW)


@pytest.fixture(scope='module')
def setup_exe(tmp_path_factory):
    if sys.platform != 'win32':
        pytest.skip('Windows uninstaller')
    iscc = shutil.which('ISCC') or next((
        path for folder in ('LOCALAPPDATA', 'ProgramFiles(x86)', 'ProgramFiles')
        if (base := os.getenv(folder))
        for path in (Path(base) / 'Programs/Inno Setup 6/ISCC.exe', Path(base) / 'Inno Setup 6/ISCC.exe')
        if path.is_file()), None)
    if not iscc:
        pytest.skip('Inno Setup 6 unavailable')
    root = tmp_path_factory.mktemp('inno').resolve()
    source = root / 'installer'
    source.mkdir()
    shutil.copy2(INSTALLER / 'icon.ico', source)
    shutil.copytree(INSTALLER / 'i18n', source / 'i18n')
    package = root / 'dist/renpy-translator'
    package.mkdir(parents=True)
    (package / 'sample.txt').write_bytes(b'fixture')
    name = 'fixture-' + uuid.uuid4().hex
    raw = SCRIPT.replace("Ren'Py 翻译工具", name).replace("Ren''Py 翻译工具", name)
    assert f'AppId={name}\n' in raw
    raw = raw.replace('[Setup]', '[Setup]\nCreateUninstallRegKey=no\nUsePreviousAppDir=no')
    raw = re.sub(r'(?s)\[Icons\].*?(?=\[Code\])', '', raw)
    raw = re.sub(r'(?s)function PrepareToInstall.*?(?=procedure CurStepChanged)', '', raw)
    raw = raw.replace(r'{userpf}\renpy-translator', str(root / 'app'))
    raw = raw.replace(r'{localappdata}\renpy-translator', str(root / 'empty'))
    raw = raw.replace(r'{userappdata}\renpy-translator\.rt_home', r'{app}\platform.ptr')
    assert not any(s in raw for s in ('Exec(', 'taskkill', '[Icons]', '[Run]', r'{userappdata}\renpy-translator'))
    # Only this copy simulates the UI. Run the normal path resolution and deletion code.
    raw = raw.replace('if UninstallSilent then',
                      r"if UninstallSilent and FileExists(ExpandConstant('{app}\silent')) then")
    raw = raw.replace('if CurStep = ssPostInstall then', r"""
  if CurStep = ssPostInstall then ForceDirectories(ExpandConstant('{app}\setup-{language}'));
  if CurStep = ssPostInstall then""")
    raw = raw.replace('if CurUninstallStep <> usPostUninstall then Exit;', r"""
  if CurUninstallStep = usPostUninstall then ForceDirectories(ExpandConstant('{app}\remove-{language}'));
  if CurUninstallStep = usDone then ForceDirectories(ExpandConstant('{app}\done'));
  if CurUninstallStep <> usPostUninstall then Exit;""")
    # Report the last reached guard on CI without weakening any uninstall checks.
    for index, guard in enumerate(('if UninstallSilent and FileExists', "if GetEnv('RT_HOME')",
                                   'PointerFile := ActivePointer();', 'if not SafeDataDir(Folder) then Exit;',
                                   'if not (SuppressibleMsgBox(')):
        assert raw.count(guard) == 1
        marker = "ForceDirectories(ExpandConstant('{app}\\guard-" + str(index) + "'));"
        raw = raw.replace(guard, marker + '\n  ' + guard)
    raw = raw.replace('SuppressibleMsgBox(', 'FixtureDialog(')
    start = raw.index('function SafeDataDir(')
    end = raw.index('function ProcessTree(', start)
    guards = iter(range(1, 20))
    traced = re.sub(r'then Exit;', lambda _: (
        r"then begin ForceDirectories(ExpandConstant('{app}\reject-" +
        str(next(guards)) + "')); Exit; end;"
    ), raw[start:end])
    raw = raw[:start] + traced + raw[end:]
    raw = raw.replace('if not SafeDataDir(Folder) then Exit;', r"""
  if not SafeDataDir(Folder) then begin
    SaveStringToFile(ExpandConstant('{app}\rejected'), UTF8Encode(
      'path=' + Folder + ' expanded=' + ExpandFileName(Folder) +
      ' exists=' + IntToStr(Ord(DirExists(Folder))) +
      ' attrs=' + IntToStr(GetFileAttributesW(Folder)) +
      ' parent=' + IntToStr(GetFileAttributesW(ExtractFileDir(Folder))) +
      ' app=' + ExpandConstant('{app}') +
      ' marker=' + IntToStr(Ord(FileExists(AddBackslash(Folder) + 'data\app.db')))), False);
    Exit;
  end;""")
    raw = raw.replace('[Code]', r"""[Code]
function FixtureDialog(Text: String; Kind: TMsgBoxType; Buttons, Default: Integer): Integer;
var
  Lines: TArrayOfString;
begin
  Result := Default;
  if (Kind = mbConfirmation) and (Pos('项目数据', Text) > 0)
     and (Pos('projects,config', Text) > 0) and (Pos('%n', Text) = 0) then
  begin
    SetArrayLength(Lines, 1);
    Lines[0] := Text;
    SaveStringsToUTF8FileWithoutBOM(ExpandConstant('{app}\asked'), Lines, False);
    if FileExists(ExpandConstant('{app}\changed')) then
      RenameFile(ExpandConstant('{app}\changed'), ExpandConstant('{app}\platform.ptr'));
    if FileExists(ExpandConstant('{app}\yes')) then Result := IDYES;
  end;
end;
""")
    script = source / 'fixture.iss'
    script.write_text(raw, 'utf-8-sig')
    run_fixture(iscc, '/Q', str(script))
    return next((root / 'dist/installer').glob('*.exe'))


@pytest.mark.parametrize('case', [
    'silent', 'default-no', 'yes', 'moved', 'invalid', 'unmarked', 'mixed', 'junction', 'empty',
    'changed', 'override',
])
def test_data_removal(setup_exe, uninstall_root, monkeypatch, case):
    base = uninstall_root
    app = base / 'app'
    home = base / '项目数据'
    monkeypatch.delenv('RT_HOME', raising=False)
    flags = ('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/SP-')
    language = {'yes': 'zhHans', 'moved': 'zhHant', 'default-no': 'ar',
                'mixed': 'fr', 'changed': 'my', 'empty': 'ja'}.get(case, 'en')
    run_fixture(setup_exe, *flags, f'/DIR={app}', f'/LANG={language}')
    assert (app / f'setup-{language}').is_dir()
    assert (app / 'sample.txt').read_bytes() == b'fixture'
    for folder in (home, base / 'old'):
        if case == 'empty' and folder == home:
            home.mkdir()
            continue
        for sub in ('data', 'projects', 'config', 'backups'):
            (folder / sub).mkdir(parents=True)
            (folder / sub / 'sample.txt').write_bytes(b'keep')
        if case != 'unmarked':
            (folder / 'data/app.db').touch()
    (app / '.rt_home').write_text(str(home) + '\n', 'utf-8')
    if case == 'override':
        monkeypatch.setenv('RT_HOME', str(base / 'old'))
    if case == 'changed':
        (app / 'changed').write_text(str(base / 'old'), 'utf-8')
    if case == 'moved':
        (app / '.rt_home').write_text(str(base / 'old'), 'utf-8')
        (app / 'platform.ptr').write_text(str(home), 'utf-16')
    if case == 'invalid':
        (app / 'platform.ptr').write_text('..\\项目数据', 'utf-8')
    if case == 'mixed':
        (home / 'keep.txt').write_bytes(b'unrelated')
    if case != 'default-no':
        (app / 'yes').touch()
    if case == 'silent':
        (app / 'silent').touch()
    uninstaller, = app.glob('unins*.exe')
    assert uninstaller.resolve().parent == app and app.resolve() == base / 'app'
    assert not any(p.is_symlink() or p.is_junction() for p in base.rglob('*'))
    if case == 'junction':
        import _winapi
        _winapi.CreateJunction(str(base / 'old'), str(home / 'backups/link'))
    run_fixture(uninstaller, *flags)
    # The uninstaller finishes in a separate process after the original executable exits.
    deadline = time.monotonic() + 15
    while not (app / 'done').is_dir() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert (app / 'done').is_dir()
    assert (app / f'remove-{language}').is_dir()
    assert not (app / 'sample.txt').exists()
    assert (app / 'asked').exists() == (case not in ('silent', 'invalid', 'unmarked', 'override')), (
        sorted(p.name for p in app.glob('guard-*')),
        sorted(p.name for p in app.glob('reject-*')),
        (app / 'rejected').read_text('utf8') if (app / 'rejected').exists() else '',
        [p.name for p in home.parents if p.is_junction() or p.is_symlink()],
    )
    if (app / 'asked').exists():
        locale = {'zhHans': 'zh-Hans', 'zhHant': 'zh-Hant'}.get(language, language)
        expected = read_language(locale)['CustomMessages']['DeleteData']
        folders = re.search(r"ManagedDirs = '([^']+)'", SCRIPT)[1]
        assert (app / 'asked').read_text('utf8').strip() == (
            expected.replace('%n', '\n').replace('%1', str(home)).replace('%2', folders)
        )
    assert (base / 'old/projects/sample.txt').read_bytes() == b'keep'
    if case in ('yes', 'moved', 'mixed', 'empty'):
        if case == 'mixed':
            assert list(home.iterdir()) == [home / 'keep.txt']
        else:
            assert not home.exists()
        assert not (app / ('platform.ptr' if case == 'moved' else '.rt_home')).exists()
    else:
        assert (app / '.rt_home').exists()
        for sub in ('data', 'projects', 'config', 'backups'):
            assert (home / sub / 'sample.txt').read_bytes() == b'keep'


@pytest.fixture
def uninstall_root(tmp_path):
    # Keep the installer sandbox outside redirected user-profile folders on hosted runners.
    if root := os.getenv('RUNNER_TEMP'):
        with tempfile.TemporaryDirectory(prefix='rt-uninstall-', dir=root) as folder:
            yield Path(folder).resolve()
    else:
        yield tmp_path.resolve()
