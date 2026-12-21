"""检查新增提交标题、发布版本及构建矩阵产物。只依赖 Python 3.12 标准库。"""
import argparse
from pathlib import Path
import re
import subprocess
import tomllib


SUBJECT = re.compile(
    r'(?:feat|fix|perf|refactor|test|docs|style|build|ci|chore|revert)'
    r'(?:\([a-z0-9][a-z0-9._/-]*\))?!?: \S.*'
)


def check_message(subject):
    if not SUBJECT.fullmatch(subject):
        raise ValueError('提交标题应使用 type(scope): 摘要 或 type: 摘要')


def check_commits(base, head):
    revisions = [head] if not base or not base.strip('0') else [f'{base}..{head}']
    command = ['git', 'log', '--no-merges', '--format=%h %s']
    if not base or not base.strip('0'):
        command.append('-1')
    output = subprocess.check_output(command + revisions + ['--'], encoding='utf-8')
    invalid = []
    for line in output.splitlines():
        oid, _, title = line.partition(' ')
        try:
            check_message(title)
        except ValueError as exc:
            invalid.append(f'{oid} {exc}')
    if invalid:
        raise ValueError('\n'.join(invalid))
    print(f'已检查 {len(output.splitlines())} 条非合并提交')


def release_notes(tag, version, changelog):
    if not re.fullmatch(r'v\d+\.\d+\.\d+', tag) or tag != f'v{version}':
        raise ValueError('标签与 pyproject.toml 的正式版本不一致')
    sections = re.split(r'(?m)^## +', changelog)[1:]
    released = [x for x in sections if x.startswith('[v')]
    matching = [x for x in released if x.startswith(f'[{tag}]')]
    if len(matching) != 1 or released[0] != matching[0]:
        raise ValueError('CHANGELOG.md 最新发布章节必须与标签唯一匹配')
    body = matching[0].partition('\n')[2].strip()
    if not body:
        raise ValueError('发布说明为空')
    return body


def package_names(version):
    stem = f'renpy-translator-{version}'
    names = [f'renpy-translator-setup-{version}-windows.exe',
             f'{stem}-windows-portable.zip', f'{stem}-macos.dmg']
    for arch, machine in [('amd64', 'x86_64'), ('arm64', 'aarch64')]:
        names.extend(f'{stem}-linux-{arch}.{ext}' for ext in ('tar.gz', 'rpm', 'deb'))
        names.append(f'{stem}-linux-{machine}.AppImage')
    return names


def distribution_files(folder, version):
    files = [folder / name for name in package_names(version)]
    missing = [f.name for f in files if not f.is_file() or not f.stat().st_size]
    if missing:
        raise ValueError(f'产物缺失或为空 {missing}')
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', help='新增提交范围的起点，不含该提交')
    parser.add_argument('--head', default='HEAD')
    parser.add_argument('--tag')
    parser.add_argument('--packages', type=Path)
    parser.add_argument('--notes', type=Path)
    args = parser.parse_args()
    if args.base is not None:
        check_commits(args.base, args.head)
    if args.tag:
        version = tomllib.loads(Path('pyproject.toml').read_text(encoding='utf-8'))['project']['version']
        notes = release_notes(args.tag, version, Path('CHANGELOG.md').read_text(encoding='utf-8'))
        if args.packages:
            distribution_files(args.packages, version)
        if args.notes:
            args.notes.write_text(notes + '\n', encoding='utf-8')
        print(f'{args.tag} 发行信息检查通过')
    elif args.packages or args.notes or args.base is None:
        parser.error('请提供 --base 或 --tag，检查产物时需要 --tag')


if __name__ == '__main__':
    try:
        main()
    except ValueError as error:
        raise SystemExit(str(error))
