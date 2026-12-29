"""Optional same-release runtime or game assets, always handled in the target staging area."""
from pathlib import Path
import shutil

from .game_pipeline import resolve_game_root, find_app_root
from .game_sources import extract_game_zip
from .transfer_progress import ByteProgress, subprogress
from .platform_export import digest, files, verify_sdk


def enrich(package, target, temp, source, game, sdk, check, progress=None):
    suffixes = {'.apk', '.xapk', '.apks'} if target == 'android' else {'.zip'}
    archive = Path(package)
    if archive.suffix.lower() not in suffixes or not archive.is_file():
        raise ValueError('请提供对应平台的完整原包')
    base = temp / 'supplement'
    extract_game_zip(archive, base, check=check, byte_progress=subprogress(progress, 0., .4))
    root = resolve_game_root(base)
    if not (root / 'game').is_dir() or bool(find_app_root(root)) != (target == 'mac'):
        raise ValueError('原包目标平台或工程布局不匹配')
    verify_sdk(root, sdk)
    matches = 0
    additions = []
    common = []
    for src, name in files(root / 'game'):
        check()
        if name.startswith('tl/'):
            continue
        original = source / 'game' / name
        if src.suffix == '.rpyc' and original.with_suffix('.rpyc.orig').is_file():
            original = original.with_suffix('.rpyc.orig')
        if src.suffix in ('.rpy', '.rpyc', '.rpym', '.rpymc', '.rpa') and original.is_file():
            common.append((src, original))
        if not (game / name).exists():
            if src.suffix == '.rpy' and (game / name).with_suffix('.rpyc').exists():
                continue
            if src.suffix == '.rpyc' and (game / name).with_suffix('.rpy').exists():
                continue
            additions.append((src, name))
    size = sum(src.stat().st_size + original.stat().st_size for src, original in common)
    verify = ByteProgress(subprogress(progress, .4, .7), '正在核对原包', size)
    for src, original in common:
        if digest(src, check, verify) != digest(original, check, verify):
            raise ValueError('目标原包的同名脚本或归档与项目版本不一致')
        if src.stem not in ('options', 'gui', 'screens') and src.stat().st_size:
            matches += 1
    if not matches:
        raise ValueError('缺少可核实的共同脚本或归档，请检查游戏版本')
    verify.finish()
    merged = temp / 'merged'
    size = sum(p.stat().st_size for p in game.rglob('*') if p.is_file())
    size += sum(src.stat().st_size for src, _ in additions)
    meter = ByteProgress(subprogress(progress, .7, 1.), '正在合并原包', size)
    shutil.copytree(game, merged, copy_function=lambda src, dst: meter.copy_file(src, dst, check))
    for path, name in additions:
        check()
        dest = merged / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with path.open('rb') as src, dest.open('wb') as out:
            meter.copy(src, out, check)
    meter.finish()
    prefix = root.relative_to(base).as_posix()
    return merged, ('' if prefix == '.' else prefix + '/'), len(additions)
