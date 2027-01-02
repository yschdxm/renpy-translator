"""Loopback browser file chooser. [] means cancelled, None means use the browser."""
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

_active = threading.Lock()
_GAME = '*.zip;*.apk;*.xapk;*.apks;*.obb;*.rpa'


def available() -> bool:
    if sys.platform == 'win32':
        return os.environ.get('SESSIONNAME', '').lower() != 'services'
    if sys.platform == 'darwin':
        return Path('/usr/bin/osascript').is_file()
    return bool((os.getenv('DISPLAY') or os.getenv('WAYLAND_DISPLAY')) and shutil.which('zenity'))


def _windows(project):
    import ctypes as ct
    from ctypes import wintypes as w

    class OpenFileName(ct.Structure):
        _fields_ = [
            ('size', w.DWORD), ('owner', w.HWND), ('instance', w.HINSTANCE),
            ('filter', w.LPCWSTR), ('custom', w.LPWSTR), ('max_custom', w.DWORD),
            ('index', w.DWORD), ('file', w.LPWSTR), ('capacity', w.DWORD),
            ('title_buf', w.LPWSTR), ('title_size', w.DWORD), ('initial', w.LPCWSTR),
            ('title', w.LPCWSTR), ('flags', w.DWORD), ('offset', w.WORD),
            ('ext_offset', w.WORD), ('extension', w.LPCWSTR), ('data', w.LPARAM),
            ('hook', w.LPVOID), ('template', w.LPCWSTR), ('reserved', w.LPVOID),
            ('reserved_int', w.DWORD), ('flags_ex', w.DWORD),
        ]

    dialog = ct.windll.comdlg32
    buf = ct.create_unicode_buffer(65536)
    options = OpenFileName()
    options.size = ct.sizeof(options)
    options.filter = 'ZIP\0*.zip\0\0' if project else f'Game ({_GAME})\0{_GAME}\0\0'
    options.file = ct.cast(buf, w.LPWSTR)
    options.capacity = len(buf)
    # EXPLORER | FILEMUSTEXIST | PATHMUSTEXIST | NOCHANGEDIR | HIDEREADONLY
    options.flags = 0x8180C | (0 if project else 0x200)
    if not dialog.GetOpenFileNameW(ct.byref(options)):
        return None if dialog.CommDlgExtendedError() else []
    return _unpack(buf[:])


def _unpack(value):
    first, *names = value.partition('\0\0')[0].split('\0')
    return [str(Path(first) / name) for name in names] if names else [first]


def _unix(project):
    if sys.platform == 'darwin':
        types = '"zip"' if project else '"zip","apk","xapk","apks","obb","rpa"'
        multi = 'false' if project else 'true'
        script = f'''set selectedFiles to (choose file of type {{{types}}} multiple selections allowed {multi}) as list
set paths to ""
repeat with selectedFile in selectedFiles
    set filePath to POSIX path of selectedFile
    if filePath contains linefeed then error "Unsupported filename"
    if paths is not "" then set paths to paths & linefeed
    set paths to paths & filePath
end repeat
return paths'''
        command = ['/usr/bin/osascript', '-e', script]
    else:
        command = ['zenity', '--file-selection', '--file-filter=' + (
            '*.zip' if project else _GAME.replace(';', ' '))]
        if not project:
            command += ['--multiple', '--separator=\n']
    result = subprocess.run(command, capture_output=True, timeout=600)
    if result.returncode:
        if sys.platform == 'darwin':
            return [] if b'-128' in result.stderr else None
        return [] if result.returncode == 1 and not result.stderr else None
    paths = result.stdout.decode('utf-8').removesuffix('\n')
    return paths.split('\n') if paths else []


def choose(project: bool) -> list[str] | None:
    if not available():
        return None
    if not _active.acquire(blocking=False):
        return []
    try:
        paths = _windows(project) if sys.platform == 'win32' else _unix(project)
        if paths and not all(Path(p).is_absolute() and Path(p).is_file() for p in paths):
            return None
        return paths
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None
    finally:
        _active.release()
