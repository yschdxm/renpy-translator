"""仅在一次发布期间共享文件清单。重试从磁盘重新计算摘要，不信任旧文件属性。"""
from dataclasses import dataclass
import os
from pathlib import Path
import stat
from typing import Callable

from services import platform_export
from ..version import app_version

if os.name == 'nt':
    import ctypes
    import msvcrt

    _file_info = ctypes.WinDLL('kernel32', use_last_error=True).GetFileInformationByHandleEx
    _file_info.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32)
    _file_info.restype = ctypes.c_int


def _stamp(path: Path) -> tuple | None:
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    changed = info.st_ctime_ns
    if os.name == 'nt' and stat.S_ISREG(info.st_mode):
        # Windows st_ctime 是创建时间。FileBasicInfo 第四项为 NTFS ChangeTime，
        # 即使同长度覆盖后还原了 LastWriteTime，也必须重新计算内容摘要。
        basic = (ctypes.c_int64 * 5)()
        with path.open('rb') as stream:
            handle = msvcrt.get_osfhandle(stream.fileno())
            if not _file_info(handle, 0, basic, ctypes.sizeof(basic)):
                raise ctypes.WinError(ctypes.get_last_error())
        changed = basic[3]
    return info.st_mode, info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, changed


@dataclass(frozen=True)
class _Group:
    files: tuple[tuple[str, str], ...]
    stamps: tuple[tuple[Path, tuple | None], ...]

    def unchanged(self, check):
        for path, saved in self.stamps:
            check()
            if _stamp(path) != saved:
                return False
        return True


def _capture(root, names, check, *, archive=False):
    files, stamps = [], []

    def visit(path):
        check()
        before = _stamp(path)
        stamps.append((path, before))
        if before is None:
            return
        if stat.S_ISDIR(before[0]) and not archive:
            if path.is_symlink() or path.is_junction():
                raise ValueError('导出目录中不能有链接')
            for item in sorted(path.iterdir()):
                if item.name != '__pycache__' and item.suffix not in ('.pyc', '.pyo', '.log'):
                    visit(item)
        elif stat.S_ISREG(before[0]):
            files.append((path.relative_to(root).as_posix(), platform_export.digest(path, check)))
        if _stamp(path) != before:
            raise ValueError('项目或导出快照已改变，请重新导出')

    for name in names:
        visit(root / name)
    return _Group(tuple(files), tuple(stamps))


def _references(info, target):
    # 仅固定非敏感的身份引用。合法性检查在各自的平台分支执行。
    refs = (info['sdk'], info['supplements'].get(target))
    if target == 'android':
        options = info.get('android') or {}
        refs += tuple(options.get(k) for k in ('project_id', 'locale', 'package', 'identity'))
    return refs


@dataclass(frozen=True)
class PlatformInputs:
    """同一批次的多个平台共享 SDK 清单，其余输入仅绑定各自的目标。"""
    groups: tuple[_Group, ...]
    version: str
    references: tuple
    error: Exception | None = None
    content: _Group | None = None

    def unchanged(self, info: dict, target: str, check: Callable[[], None]) -> bool:
        """重查引用和文件状态。有变化时由调用者重新计算该平台的内容摘要。"""
        return (self.references == _references(info, target) and self.version == app_version()
                and all(group.unchanged(check) for group in self.groups))


def capture_inputs(info: dict, targets: set[str], check: Callable[[], None]) -> dict[str, PlatformInputs]:
    """同步只读采集各平台依赖，缺失文件也纳入变化检查。签名引用不包含密钥或口令。"""
    sdk = Path(info['sdk'])
    common = _capture(sdk, ('renpy.py', 'renpy.sh', 'renpy.exe', 'renpy', 'lib',
                            'launcher/game/distribute.rpy', 'sdk-fonts'), check)
    version = app_version()
    result = {}
    for target in targets:
        groups = [common]
        refs = _references(info, target)
        try:
            if target == 'android':
                groups.append(_capture(sdk, ('rapt',), check))
            if value := info['supplements'].get(target):
                path = Path(value)
                groups.append(_capture(path.parent, (path.name,), check, archive=True))
        except (OSError, ValueError) as exc:
            check()
            # 不完整的清单不能签发产物。异常仅在本次尝试交给该平台的脱敏错误处理。
            result[target] = PlatformInputs((), version, refs, exc)
        else:
            result[target] = PlatformInputs(tuple(groups), version, refs)
    return result
