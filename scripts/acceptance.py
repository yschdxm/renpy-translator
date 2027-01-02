"""Describe the package matrix and check receipts against the actual release bytes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re

from check_delivery import package_names

RUNNERS = {'win': 'windows-latest', 'mac': 'macos-latest',
           'linux': 'ubuntu-24.04', 'arm': 'ubuntu-24.04-arm'}
SDK = ('7.4.11', '8.5.3')
DESKTOP = ('win', 'linux', 'mac')


def verify_games(folder, sha):
    required = {(a, sdk, b) for a in DESKTOP for sdk in SDK for b in DESKTOP}
    hashes = {}
    for path in folder.glob('*.json'):
        data = json.loads(path.read_text('utf-8'))
        key = data['host'], data['sdk'], data['target']
        digest = data['digest']
        if (key not in required or data['sha'] != sha or not re.fullmatch('[0-9a-f]{64}', digest)):
            raise ValueError('游戏回执重复、目标或版本错误')
        required.remove(key)
        archive = (*key[:2], 'mac' if key[2] == 'mac' else 'pc')
        if hashes.setdefault(archive, digest) != digest:
            raise ValueError('Windows 与 Linux 使用了不同 PC ZIP')
    if required:
        raise ValueError(f'缺少游戏验收回执 {sorted(required)}')


def packages(version):
    for name in package_names(version):
        if name.endswith('.exe'):
            host, kind, artifact = 'win', 'setup', 'windows'
        elif name.endswith('.zip'):
            host, kind, artifact = 'win', 'portable', 'windows'
        elif name.endswith('.dmg'):
            host, kind, artifact = 'mac', 'dmg', 'macos'
        else:
            host = 'arm' if 'arm64' in name or 'aarch64' in name else 'linux'
            artifact = 'linux-arm64' if host == 'arm' else 'linux-amd64'
            kind = name.rsplit('.', 1)[-1]
        yield dict(host=host, os=RUNNERS[host], kind=kind, file=name,
                   artifact='renpy-translator-' + artifact,
                   producer=kind in ('portable', 'dmg', 'deb') and host != 'arm')


def record(file, sha):
    with file.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return dict(name=file.name, sha=sha, digest=digest)


def verify(directory, receipts, sha, version):
    expected = {name: record(directory / name, sha) for name in package_names(version)}
    seen = set()
    for path in receipts.glob('*.json'):
        receipt = json.loads(path.read_text('utf-8'))
        name = receipt['name']
        if name in seen or receipt != expected.get(name):
            raise ValueError('重复回执、提交或包摘要不符')
        seen.add(name)
    if seen != expected.keys():
        raise ValueError('缺少最终包验收回执')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['matrix', 'record', 'verify'])
    parser.add_argument('--file', type=Path)
    parser.add_argument('--dir', type=Path, default=Path('packages'))
    parser.add_argument('--receipts', type=Path, default=Path('receipts'))
    parser.add_argument('--games', type=Path)
    args = parser.parse_args()
    version = os.environ['GITHUB_REF_NAME'][1:] if os.environ['GITHUB_REF_TYPE'] == 'tag' else 'dev'
    sha = os.environ['GITHUB_SHA']
    if args.command == 'matrix':
        print(json.dumps({'include': list(packages(version))}))
    elif args.command == 'record':
        if not args.file or args.file.name not in package_names(version):
            parser.error('需要本轮安装包')
        args.receipts.mkdir(exist_ok=True)
        path = args.receipts / (args.file.name + '.json')
        path.write_text(json.dumps(record(args.file, sha)), encoding='utf-8')
    else:
        verify(args.dir, args.receipts, sha, version)
        print('11 final packages match tested bytes')
        if args.games:
            verify_games(args.games, sha)
            print('18 visual runs verified, same PC archive on both systems')


if __name__ == '__main__':
    main()
