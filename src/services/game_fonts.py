"""游戏字体检测与读取（导出与字体配置页共用）。

字体有三个来源：引擎内置的 DejaVuSans 系列、游戏目录里的散字体文件、
rpa 包里的字体条目。导出生成的字体替换表和字体配置页都基于这里的检测结果。
"""
import unicodedata
from dataclasses import dataclass
from pathlib import Path

ENGINE_FONTS = ('DejaVuSans.ttf', 'DejaVuSans-Bold.ttf',
                'DejaVuSans-Oblique.ttf', 'DejaVuSans-BoldOblique.ttf')
FONT_SUFFIXES = ('.ttf', '.ttc', '.otf')


@dataclass(frozen=True)
class DetectedFont:
    """检测到的一个字体。

    id: 稳定标识，形如 engine:<文件名>、file:<游戏内相对路径>、
        rpa:<包名>:<包内路径>；项目的字体配置按它记录替换关系。
    name: 文件名。
    path: 游戏内相对路径（引擎内置字体就是文件名）。
    source: engine | file | rpa。
    archive: rpa 包名，其余来源为 None。
    """
    id: str
    name: str
    path: str
    source: str
    archive: str | None = None


def normalize_font_name(name: str) -> str:
    """把字体引用规范成同一个写法：大小写、前导斜杠、./、game/ 前缀、
    重复斜杠、反斜杠、Unicode 组合形式都不影响结果。"""
    n = unicodedata.normalize('NFC', str(name)).replace('\\', '/')
    while '//' in n:
        n = n.replace('//', '/')
    n = n.lstrip('/')
    while n.startswith('./'):
        n = n[2:]
    if n.startswith('game/'):
        n = n[len('game/'):]
    return n.lower()


def detect_game_fonts(game_root: Path) -> list[DetectedFont]:
    """检测 game_root（Ren'Py 工程根，含 game/ 与 renpy/）里的全部字体。

    散文件与包内条目同名时只留散文件（引擎优先加载散文件）。
    """
    game_root = Path(game_root)
    game_dir = game_root / 'game'
    fonts = [DetectedFont(id=f'engine:{n}', name=n, path=n, source='engine')
             for n in ENGINE_FONTS]
    if not game_dir.is_dir():
        return fonts

    seen = set()
    for f in sorted(game_dir.rglob('*')):
        if not f.is_file() or f.suffix.lower() not in FONT_SUFFIXES:
            continue
        rel = f.relative_to(game_dir).as_posix()
        if rel.startswith('tl/'):
            continue
        seen.add(rel.lower())
        fonts.append(DetectedFont(id=f'file:{rel}', name=f.name, path=rel,
                                  source='file'))

    from rpa_extractor import RPAExtractor
    extractor = RPAExtractor()
    for rpa in sorted(game_dir.glob('*.rpa')):
        try:
            entries = extractor.list_files(str(rpa), data_only=True)
        except Exception:
            continue
        for entry in entries:
            path = str(entry).replace('\\', '/')
            if not path.lower().endswith(FONT_SUFFIXES):
                continue
            if path.lower() in seen:
                continue
            fonts.append(DetectedFont(
                id=f'rpa:{rpa.name}:{path}', name=path.rsplit('/', 1)[-1],
                path=path, source='rpa', archive=rpa.name))
    return fonts


def read_font_bytes(game_root: Path, font: DetectedFont) -> bytes | None:
    """读取检测到的字体的原始字节，供预览用；读不到返回 None。"""
    game_root = Path(game_root)
    try:
        if font.source == 'engine':
            p = game_root / 'renpy' / 'common' / font.name
            return p.read_bytes() if p.is_file() else None
        if font.source == 'file':
            p = game_root / 'game' / font.path
            return p.read_bytes() if p.is_file() else None
        if font.source == 'rpa':
            from rpa_extractor import RPAExtractor
            return RPAExtractor().read_entry(
                str(game_root / 'game' / font.archive), font.path)
    except (OSError, ValueError):
        return None
    return None


def list_software_fonts() -> list[Path]:
    """软件内的中文字体文件：数据根 fonts/ 在前，exe 旁 fonts/ 在后，同名只留前者。"""
    from rt_home import exe_dir, home

    out, seen = [], set()
    for base in (home(), exe_dir()):
        d = Path(base) / 'fonts'
        if not d.is_dir():
            continue
        for f in sorted(d.iterdir()):
            if not f.is_file() or f.suffix.lower() not in FONT_SUFFIXES:
                continue
            if f.name in seen:
                continue
            seen.add(f.name)
            out.append(f)
    return out


def font_manifest(check=lambda: None) -> dict[str, str]:
    """Include content, not just names and lengths. Order determines the fallback font."""
    from .platform_export import digest
    return {path.name: digest(path, check) for path in list_software_fonts()}


def freeze_fonts(folder: Path, check) -> tuple[list[Path], dict[str, str]]:
    """Export and any automatic reassembly must use exactly the same private copies."""
    import shutil
    from .platform_export import digest
    from .resource_locks import exclusive
    from rt_home import home
    folder.mkdir(mode=0o700)
    with exclusive(Path(home()) / 'fonts', check):
        before = font_manifest(check)
        items = []
        for path in list_software_fonts():
            check()
            copy = folder / path.name
            shutil.copyfile(path, copy)
            items.append(copy)
        if list(before.items()) != [(item.name, digest(item, check)) for item in items]:
            raise ValueError('字体文件已变化，请重新导出')
        return items, before
