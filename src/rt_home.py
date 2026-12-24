"""用户数据根目录（projects/config/logs/data/exports 等的基准）

解析顺序（home()）：
1. 环境变量 RT_HOME（开发/调试覆盖）
2. 平台配置目录指针文件（只读安装后自定义）
3. exe 旁指针文件 .rt_home（便携模式自定义 / 安装程序写入）
4. 冻结 & exe 目录可写 → exe 目录（便携）
5. 冻结 & 不可写 → 平台数据目录（%APPDATA%/... 等）
6. 开发态 → 仓库根

资源（tools/unrpyc、tools/python-embed、fonts）用 resources() 搜索序：
数据根 → exe 目录 → 仓库根（开发）。安装包把 tools 装在 exe 旁（只读），
用户在数据根的同名目录可覆盖。

平台目录：
- Windows: %APPDATA%/renpy-translator
- macOS:   ~/Library/Application Support/renpy-translator
- Linux:   ~/.local/share/renpy-translator
"""
import codecs
import locale
import os
import sys
import tempfile
from pathlib import Path

POINTER_NAME = '.rt_home'
APP_DIR_NAME = 'renpy-translator'


def exe_dir() -> Path:
    """程序所在目录（冻结=exe 目录，开发=仓库根）"""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def platform_dir() -> Path:
    """平台默认数据目录（始终可写）"""
    if sys.platform == 'win32':
        base = Path(os.environ.get('APPDATA', Path.home() / 'AppData' / 'Roaming'))
    elif sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    else:
        base = Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local' / 'share'))
    return base / APP_DIR_NAME


def _writable(d: Path) -> bool:
    try:
        d.mkdir(parents=True, exist_ok=True)
        probe = d / '.write_test'
        probe.write_text('x')
        probe.unlink()
        return True
    except OSError:
        return False


def _read_pointer(p: Path) -> Path | None:
    try:
        raw = p.read_bytes()
    except OSError:
        return None
    try:
        if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
            text = raw.decode('utf-16')
        else:
            try:
                text = raw.decode('utf-8-sig')
            except UnicodeDecodeError:
                if sys.platform != 'win32' or raw.startswith(codecs.BOM_UTF8):
                    return None
                # 旧 Windows 安装器按系统 ANSI 代码页写入。
                text = raw.decode(locale.getencoding())
    except UnicodeDecodeError:
        return None
    text = text.strip()
    return Path(text) if text and '\0' not in text else None


def ensure_usable_home(h: Path, fallback: Path | None = None
                       ) -> tuple[Path, str, str]:
    """数据根可用性自愈（启动器在任何模块使用 home() 前调用）

    指针指向的路径已失效（卸载残留、外接盘离线）时不得让启动崩在 mkdir
    （v0.5.2 窗口版曾弹 PyInstaller 未处理异常框直接无法启动）：
    - 是目录 → 原样返回
    - 不存在但可创建（盘符还在）→ 创建为空数据根，标记 recreated
    - 不可创建（盘符缺失/无权限/是个文件）→ 回退 fallback
      （默认 platform_dir()），标记 broken
    返回 (生效路径, broken 时的原路径或 '', recreated 路径或 '')。
    调用方据旗标设 RT_HOME（保证后续 home() 一致）与 UI 警告环境变量。
    """
    if h.is_dir():
        return h, '', ''
    try:
        h.mkdir(parents=True, exist_ok=True)
        return h, '', str(h)
    except OSError:
        fb = fallback if fallback is not None else platform_dir()
        try:
            fb.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass  # 平台目录也建不了就留给后续环节报错，此处只求不崩
        return fb, str(h), ''


def home() -> Path:
    """当前数据根目录

    平台指针优先于 exe 旁指针：只读安装（Program Files）时安装程序会写
    exe 旁指针，应用内迁移只能写平台指针——平台指针必须赢，否则迁移失效。
    set_home 若发现平台指针，会直接更新该指针。
    """
    rt = os.environ.get('RT_HOME')
    if rt:
        return Path(rt)
    p = _read_pointer(platform_dir() / POINTER_NAME)
    if p:
        return p
    p = _read_pointer(exe_dir() / POINTER_NAME)
    if p:
        return p
    if getattr(sys, 'frozen', False):
        if _writable(exe_dir()):
            return exe_dir()
        return platform_dir()
    return exe_dir()


def set_home(new_home: Path) -> None:
    """以 UTF-8 原子替换数据根指针。写入失败时保留旧指针并抛出异常。"""
    platform_pointer = platform_dir() / POINTER_NAME
    install_dir = exe_dir()
    # 已有平台指针时原地更新，整个切换只需一次替换。
    target = platform_pointer
    if not platform_pointer.exists() and _writable(install_dir):
        target = install_dir / POINTER_NAME
    target.parent.mkdir(parents=True, exist_ok=True)
    pending = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', delete=False,
                                         dir=target.parent) as stream:
            pending = Path(stream.name)
            stream.write(str(new_home))
        os.replace(pending, target)
        pending = None
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)


def resources() -> list[Path]:
    """资源搜索路径（tools/fonts 等）：数据根 → exe 目录 → 去重"""
    seen, out = [], []
    for p in (home(), exe_dir()):
        rp = str(p.resolve())
        if rp not in seen:
            seen.append(rp)
            out.append(p)
    return out


def find_resource(rel: str) -> Path | None:
    """在资源搜索序中找第一个存在的 rel 路径"""
    for base in resources():
        p = base / rel
        if p.exists():
            return p
    return None


def temp_root() -> Path:
    """临时文件根（数据根/temp）

    所有临时文件统一落这里：避免删除失败时系统 TEMP 目录被撑爆。
    服务启动时会清空该目录（见 AppState.startup）。
    """
    p = home() / 'temp'
    p.mkdir(parents=True, exist_ok=True)
    return p


def log_directories(root: Path):
    """所有进程按相同顺序尝试。不要因首选位置不可写阻止应用启动。"""
    import tempfile
    yield Path(root) / 'logs'
    try:
        yield Path(tempfile.gettempdir()) / 'renpy-translator' / 'logs'
    except OSError:
        return


def open_diagnostic_stream(root: Path, filename: str):
    for folder in log_directories(root):
        try:
            folder.mkdir(parents=True, exist_ok=True)
            return (folder / filename).open('a', encoding='utf-8')
        except OSError:
            continue
    return open(os.devnull, 'a', encoding='utf-8')
