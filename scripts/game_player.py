"""Run a trusted synthetic release in an isolated directory, without an SDK."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import plistlib
import stat
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from PIL import Image, ImageChops


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def inspect_zip(path):
    with ZipFile(path) as z:
        for item in z.infolist():
            name = item.filename
            p = PureWindowsPath(name)
            if (p.anchor or '..' in p.parts or '\\' in name or ':' in name or
                    stat.S_ISLNK(item.external_attr >> 16) or
                    p.name.lower().endswith(('.env', '.db', '.sqlite', '.jks', '.keystore', '.pem', '.p12'))):
                raise ValueError('unsafe archive member')
        if not z.namelist() or z.testzip():
            raise ValueError('invalid game ZIP')


def seal(root, host, sdk, sha):
    hashes = {}
    for target in ('pc', 'mac'):
        archive = root / f'{target}.zip'
        inspect_zip(archive)
        hashes[target] = digest(archive)
    manifest = dict(host=host, sdk=sdk, sha=sha, hashes=hashes)
    (root / 'batch.json').write_text(json.dumps(manifest), encoding='utf-8')


def verify(root, host, sdk, sha, target):
    data = json.loads((root / 'batch.json').read_text(encoding='utf-8'))
    archive = root / f'{target}.zip'
    if ((data['host'], data['sdk'], data['sha']) != (host, sdk, sha)
            or data['hashes'][target] != digest(archive)):
        raise ValueError('wrong game batch or digest')
    inspect_zip(archive)
    return archive


def check_frames(directory):
    previous = None
    for stage in ('menu', 'first', 'second'):
        with Image.open(directory / f'{stage}.png') as image:
            frame = image.convert('RGB')
        low, high = frame.convert('L').getextrema()
        if frame.width < 320 or frame.height < 200 or high - low < 20:
            raise ValueError(f'blank or invalid frame: {stage}')
        if previous is not None and not ImageChops.difference(frame, previous).getbbox():
            raise ValueError(f'stalled frame: {stage}')
        previous = frame


def unpack(archive, work):
    if sys.platform == 'win32':
        with ZipFile(archive) as z:
            z.extractall(work)
        exe, = work.glob('**/RTprobe.exe')
    elif sys.platform == 'darwin':
        subprocess.run(['ditto', '-x', '-k', archive, work], check=True)
        contents, = work.glob('**/*.app/Contents')
        info = plistlib.loads((contents / 'Info.plist').read_bytes())
        exe = contents / 'MacOS' / info['CFBundleExecutable']
    else:
        subprocess.run(['unzip', '-q', archive, '-d', work], check=True)
        exe, = work.glob('**/RTprobe.sh')
    if not exe.resolve().is_relative_to(work.resolve()) or not os.access(exe, os.X_OK):
        raise ValueError('missing executable or lost execute bits')
    return exe


def run_game(command, work, expected):
    evidence = work / 'evidence'
    evidence.mkdir()
    env = dict(os.environ, RT_VISUAL_PROBE=str(evidence), RENPY_DISABLE_SOUND='1',
               RENPY_PATH_TO_SAVES=str(work / 'saves'), SDL_AUDIODRIVER='dummy',
               HOME=str(work), APPDATA=str(work))
    env.pop('SDL_VIDEODRIVER', None)
    for phase in ('play', 'reload'):
        env['RT_VISUAL_PHASE'] = phase
        subprocess.run(command, cwd=work, env=env, check=True, timeout=90,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if phase == 'play':
            check_frames(evidence)
            if (evidence / 'lines.txt').read_text('utf-8').splitlines() != expected:
                raise ValueError('wrong displayed dialogue')
            if (evidence / 'loaded').exists():
                raise ValueError('premature load')
    if (evidence / 'loaded').read_text('utf-8') != 'branch-2':
        raise ValueError('save did not restore chosen branch')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('--host', choices=['win', 'linux', 'mac', 'arm'], required=True)
    parser.add_argument('--sdk', choices=['7.4.11', '8.5.3'], required=True)
    parser.add_argument('--sha', default=os.environ.get('GITHUB_SHA', 'local'))
    parser.add_argument('--receipts', type=Path)
    args = parser.parse_args()
    target = 'mac' if sys.platform == 'darwin' else 'pc'
    archive = verify(args.batch.resolve(), args.host, args.sdk, args.sha, target)
    with tempfile.TemporaryDirectory(prefix='rt-player-') as tmp:
        work = Path(tmp)
        run_game([unpack(archive, work)], work, ['港口一', '手动校对'])
    value = digest(archive)
    if args.receipts:
        args.receipts.mkdir(exist_ok=True)
        system = {'win32': 'win', 'linux': 'linux', 'darwin': 'mac'}[sys.platform]
        receipt = args.receipts / f'{args.host}-{args.sdk}-{system}.json'
        with receipt.open('x', encoding='utf-8') as f:
            json.dump(dict(host=args.host, sdk=args.sdk, target=system, sha=args.sha, digest=value), f)
    print('visual play + reload passed', args.host, args.sdk, sys.platform, value)


if __name__ == '__main__':
    main()
