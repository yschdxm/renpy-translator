"""Build a neutral SDK distribution, then replace only its game directory."""
import copy
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
from zipfile import ZIP_DEFLATED, ZipFile

from sdk_manager import detect_engine_version_info

from .game_sources import safe_path
from .transfer_progress import ByteProgress, subprogress, timed_check


def files(game, mobile=False):
    for path in game.rglob('*'):
        rel = path.relative_to(game)
        if path.is_symlink() or path.is_junction():
            raise ValueError('导出目录中不能有链接')
        if not path.is_file() or rel.parts[0] in ('saves', 'cache'):
            continue
        if (path.name.lower().endswith(('.orig', '.broken', '.bak', '.jks', '.keystore',
                                        '.p12', '.pem', '.key', '.rpy~', '.save'))
                or path.name in ('.env', 'persistent', 'local.properties', '.DS_Store')):
            continue
        if mobile and path.suffix.lower() in ('.rpy', '.rpym'):
            if not path.with_suffix(path.suffix + 'c').is_file():
                raise ValueError('缺少校验后的 Android 脚本字节码')
            continue
        safe_path(rel.as_posix())
        yield path, rel.as_posix()


def repack(template, dest, game, target, check, *, prefix=None, progress=None):
    with ZipFile(template) as src:
        names = set(src.namelist())
        roots = {n.removesuffix('game/script.rpyc') for n in names if n.endswith('/game/script.rpyc')}
        if prefix is not None:
            roots = {prefix}
        if len(roots) != 1:
            raise ValueError('无法定位 SDK 发行模板')
        root, = roots
        if target == 'pc':
            launchers = [n[:-3] for n in names if n.startswith(root) and n.endswith('.sh')
                         and '/' not in n[len(root):]]
            linux = [n for n in names if re.fullmatch(re.escape(root) + r'lib/(py3-)?linux-x86_64/[^/.]+', n)]
            if (not any(n + '.exe' in names for n in launchers)
                    or not any(re.match(re.escape(root) + r'lib/(py3-)?windows-x86_64/.+\.exe$', n) for n in names)
                    or not linux or not any(src.getinfo(n).external_attr >> 16 & 0o111 for n in linux)):
                raise ValueError('SDK 缺少 Windows 或 Linux x86_64 运行库')
        else:
            contents = root.removesuffix('Resources/autorun/')
            if (not contents.endswith('.app/Contents/') or contents + 'Info.plist' not in names
                    or not any(n.startswith(contents + 'MacOS/') and not n.endswith('/')
                               and src.getinfo(n).external_attr >> 16 & 0o111 for n in names)):
                raise ValueError('SDK 缺少 macOS 应用壳或启动器')
        entries = [e for e in src.infolist()
                   if not e.filename.startswith((root + 'game/', '__MACOSX/'))
                   and not e.filename.lower().endswith(('.keystore', '.p12', '.jks', '.pem', '.key', '.env'))]
        assets = list(files(game))
        total = sum(e.file_size for e in entries) + sum(p.stat().st_size for p, _ in assets)
        meter = ByteProgress(progress, '正在打包 PC' if target == 'pc' else '正在打包 macOS', total)
        with ZipFile(dest, 'x', ZIP_DEFLATED) as out:
            for entry in entries:
                check()
                info = copy.copy(entry)
                if info.filename.endswith('.sh') or '/Contents/MacOS/' in info.filename:
                    info.create_system = 3
                    info.external_attr |= 0o755 << 16
                with src.open(entry) as f, out.open(info, 'w') as g:
                    meter.copy(f, g, check)
            for p, rel in assets:
                check()
                with p.open('rb') as f, out.open(root + 'game/' + rel, 'w',
                                                 force_zip64=p.stat().st_size >= 2**31 - 1) as g:
                    meter.copy(f, g, check)
        meter.finish()


def run_command(args, cwd, env, check, timeout=600, stdin=None):
    check()
    with subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.PIPE if stdin else subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as proc:
        try:
            if stdin:
                proc.stdin.write(stdin)
                proc.stdin.close()
            limit = time.monotonic() + timeout
            while proc.poll() is None:
                check()
                if time.monotonic() >= limit:
                    raise RuntimeError('构建工具执行超时')
                time.sleep(.2)
            if proc.returncode:
                raise RuntimeError(f'构建工具 {Path(args[0]).name} 失败，退出码 {proc.returncode}')
        finally:
            if proc.poll() is None:
                proc.kill()


def launcher(sdk, temp, check, arguments, extra=None):
    sdk = Path(sdk).resolve()
    if os.name == 'nt':
        python = next((sdk / 'lib').glob('*windows-x86_64/python.exe'), None)
        cmd = [python, sdk / 'renpy.py'] if python else [sdk / 'renpy.exe']
    else:
        cmd = ['sh', sdk / 'renpy.sh']
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(('PYTHON', 'RENPY_', 'RAPT_', 'RT_ANDROID_'))}
    env.update(APPDATA=str(temp), HOME=str(temp), RENPY_PATH_TO_SAVES=str(temp / 'saves'))
    env.update(extra or {})
    run_command([*cmd, 'launcher', *arguments], sdk, env, check, 1800 if extra else 600)


def make_stub(temp, name):
    slug = re.sub('[^a-zA-Z0-9]', '', name)[:36] or hashlib.sha256(name.encode()).hexdigest()[:12]
    slug = 'RT' + slug
    project = temp / 'stub'
    (project / 'game').mkdir(parents=True)
    (project / 'game/script.rpy').write_text(
        f'define config.name = "{slug}"\ndefine config.version = "1.0"\n'
        f'define build.name = "{slug}"\ndefine config.save_directory = "{slug}"\n'
        'label start:\n    "Build"\n    return\n', encoding='ascii')
    return project


def verify_sdk(source, sdk):
    version, exact = detect_engine_version_info(source)
    installed, known = detect_engine_version_info(sdk)
    if not exact or not known or installed != version:
        raise ValueError('缺少原游戏确切版本或对应 SDK，无法自动生成目标运行库')
    return '.'.join(map(str, version))


def desktop(temp, sdk, game, name, dest, target, check, progress=None):
    project = make_stub(temp, name)
    out = temp / 'packages'
    label = '正在生成 PC 模板' if target == 'pc' else '正在生成 macOS 模板'
    launcher(sdk, temp, timed_check(check, progress, 0., label), ['distribute', project, '--destination', out,
                                '--no-update', '--package', target])
    template = next(out.glob(f'*-{target}.zip'), None)
    if not template:
        raise ValueError('SDK 未生成所需平台的发行模板')
    repack(template, dest, game, target, check, progress=subprogress(progress, .1, 1.))


def digest(path, check=lambda: None, meter=None):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(1 << 20):
            check()
            result.update(chunk)
            if meter:
                meter.advance(len(chunk))
    return result.hexdigest()


def changed_bytecode(source, work, dest, check=lambda: None, progress=None):
    """Save validated bytecode for retained edits before restoring desktop originals."""
    scripts = list(work.rglob('*.rpy'))
    for i, path in enumerate(scripts):
        check()
        if progress and i % 20 == 0:
            progress(i / len(scripts), f'正在核对脚本... ({i}/{len(scripts)})')
        relative = path.relative_to(work)
        old = source / relative
        if old.exists() and digest(old, check) == digest(path, check):
            continue
        compiled = path.with_suffix('.rpyc')
        if not compiled.exists():
            raise ValueError('脚本改写后缺少编译产物')
        output = dest / relative.with_suffix('.rpyc')
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(compiled, output)
    if progress and scripts:
        progress(1., f'正在核对脚本... ({len(scripts)}/{len(scripts)})')
