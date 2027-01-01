"""Local only. Install a fresh synthetic APK pair on an explicitly named test device."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from zipfile import ZipFile

from game_player import digest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from services.android_manifest import manifest


def inspect_pair(root):
    data = json.loads((root / 'android.json').read_text('utf-8'))
    package = data['package']
    if not re.fullmatch(r'org\.rtprobe\.g[0-9a-f]{32}', package):
        raise ValueError('not a synthetic package')
    previous = 0
    for name in ('first.apk', 'upgrade.apk'):
        file = root / name
        if data['hashes'][name] != digest(file):
            raise ValueError('APK changed')
        with ZipFile(file) as apk:
            entry = manifest(apk.read('AndroidManifest.xml'))
        if entry['package'] != package or int(entry['versionCode']) <= previous:
            raise ValueError('APK identity or version mismatch')
        previous = int(entry['versionCode'])
    return package


def exercise(root, adb):
    package = inspect_pair(root)
    installed = adb('shell', 'pm', 'list', 'packages', package)
    if installed.strip():
        raise RuntimeError('test package already installed; refusing to replace it')
    for name, flags in [('first.apk', ['-R']), ('upgrade.apk', ['-r'])]:
        if inspect_pair(root) != package:
            raise RuntimeError('test identity changed')
        if 'Success' not in adb('install', *flags, str(root / name)):
            raise RuntimeError('APK install failed')
        adb('shell', 'monkey', '-p', package, '-c', 'android.intent.category.LAUNCHER', '1')
        deadline = time.monotonic() + 45
        since = None
        while True:
            now = time.monotonic()
            state = adb('shell', 'dumpsys', 'activity', 'activities')
            if any('ResumedActivity' in line and package + '/' in line for line in state.splitlines()):
                since = since or now
                if now - since >= 5:
                    break
            else:
                since = None
            if now > deadline:
                raise TimeoutError('synthetic activity did not remain in foreground')
            time.sleep(.5)
        print(name, 'foreground passed')
    print('Test package retained for manual checks:', package)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--serial', required=True)
    args = parser.parse_args()
    if os.getenv('CI') or not args.serial.strip():
        parser.error('requires a local test device')

    def adb(*cmd):
        result = subprocess.run(['adb', '-s', args.serial, *cmd], capture_output=True, timeout=180)
        if result.returncode:
            raise RuntimeError('adb command failed: ' + cmd[0])
        return result.stdout.decode(errors='replace')

    exercise(args.root, adb)
