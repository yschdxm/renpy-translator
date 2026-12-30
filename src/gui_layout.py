"""仅保存本机用户的桌面几何和草稿主体。窗口槽号不代表会话或写权。"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
import threading

from rt_home import home

Rect = tuple[int, int, int, int]  # x, y, width, height，平台原生坐标
MIN_SIZE = (720, 480)


def minimum(area: Rect, dpi: int) -> tuple[int, int]:
    # 在 1920 物理像素、高缩放的桌面也允许左右平铺。
    return (min(round(720 * dpi / 96), max(720, min(960, area[2] // 2)), area[2]),
            min(round(480 * dpi / 96), area[3]))


def fit(rect: Rect, area: Rect, dpi: int = 96) -> Rect:
    x, y, w, h = rect
    left, top, width, height = area
    mw, mh = minimum(area, dpi)
    w, h = min(width, max(w, mw)), min(height, max(h, mh))
    return min(max(left, x), left + width - w), min(max(top, y), top + height - h), w, h


def _rect(value):
    return (isinstance(value, (list, tuple)) and len(value) == 4
            and all(type(n) is int and abs(n) <= 1000000 for n in value)
            and 0 < value[2] <= 65536 and 0 < value[3] <= 65536)


@dataclass(frozen=True)
class Placement:
    normal: Rect
    area: Rect
    dpi: int
    maximized: bool

    def restore(self, areas: list[Rect], dpi: int = 96) -> Rect:
        area = self.area if self.area in areas else next(
            (a for a in areas if a[:2] == self.area[:2]), areas[0])
        x, y, w, h = self.normal
        scale = dpi / self.dpi
        return fit((area[0] + round((x - self.area[0]) * scale),
                    area[1] + round((y - self.area[1]) * scale),
                    round(w * scale), round(h * scale)), area, dpi)


def distance(point: tuple[float, float], area: Rect) -> float:
    """到矩形内最近一点的距离平方，屏幕之间的空隙也能选出最近的工作区。"""
    x, y = point
    left, top, w, h = area
    return max(left - x, 0, x - (left + w - 1)) ** 2 + max(top - y, 0, y - (top + h - 1)) ** 2


@dataclass(frozen=True)
class DropPlacement:
    """仅用于首次显示。松手点已在桌面坐标系中，二次校正 DPI 只缩放尺寸和标签偏移。"""
    point: tuple[int, int]
    size: tuple[int, int]
    dpi: int
    frameless: bool
    work: Rect | None = None
    maximized: bool = False

    def restore(self, areas: list[Rect], dpi: int = 96) -> Rect:
        x, y = self.point
        cocoa = sys.platform == 'darwin'
        if cocoa:
            # Cocoa 的桌面原点在主屏左下，WebKit 的 screenY 从主屏顶部算起。
            from AppKit import NSScreen
            y = round(NSScreen.screens()[0].frame().size.height) - y
        # 任务栏可能正好夹在两块屏幕之间；仅在原工作区消失时按距离选择。
        area = self.work if self.work in areas else min(areas, key=lambda a: distance((x, y), a))
        left, top, width, height = area
        scale = dpi / 96
        w, h = (round(n * scale) for n in self.size)
        # 将首个项目标签对准松手点。右侧和底部空间不足时先缩小，达到最小尺寸后由 fit 移动。
        x -= round(160 * scale)
        w = min(w, left + width - x)
        inset = round((25 if self.frameless else 50) * scale)
        if cocoa:
            h = max(minimum(area, dpi)[1], min(h, y + inset - top))
            y += inset - h
        else:
            y -= inset
            h = min(h, top + height - y)
        return fit((x, y, w, h), area, dpi)


def _directory() -> Path:
    data = home() / 'data'
    if sys.platform == 'win32':
        from gui_win32 import user_key
        user = user_key()
    else:
        user = str(os.getuid())
    directory = data / ('.desktop-' + user)
    if directory.is_symlink() or directory.is_junction():
        raise ValueError
    if os.name != 'nt' and directory.exists():
        info = directory.stat()
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError
    return directory


def _read(path: Path, limit: int) -> bytes:
    if path.is_symlink() or path.is_junction():
        raise ValueError
    if os.name != 'nt':
        info = path.stat()
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError
    with path.open('rb') as stream:
        value = stream.read(limit + 1)
    if len(value) > limit:
        raise ValueError
    return value


def _publish(path: Path, data: bytes, *, exclusive=False):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.parent.is_symlink() or path.parent.is_junction():
        raise ValueError
    fd, name = tempfile.mkstemp(dir=path.parent)
    pending = Path(name)
    try:
        with os.fdopen(fd, 'wb') as temp:
            temp.write(data)
        if not exclusive:
            pending.replace(path)
        elif os.name == 'nt':
            pending.rename(path)  # Windows 上目标已存在时必定失败
        else:
            os.link(pending, path)
    finally:
        pending.unlink(missing_ok=True)


def draft_profile() -> str | None:
    """冲突时读胜出文件。损坏或无法解密时禁止悄悄替换原身份。"""
    try:
        path = _directory() / 'draft-profile'
        if not path.exists():
            raw = secrets.token_bytes(32)
            if sys.platform == 'win32':
                from gui_win32 import protect
                raw = protect(raw)
            try:
                _publish(path, raw, exclusive=True)
            except FileExistsError:
                pass
        raw = _read(path, 4096)
        if sys.platform == 'win32':
            from gui_win32 import protect
            raw = protect(raw, decrypt=True)
        return raw.hex() if len(raw) == 32 else None
    except (OSError, ValueError):
        return None


class Layout:
    """移动时合并写入。关闭时由 closed 工作线程提交最后的几何快照。"""
    def __init__(self):
        self.lock = threading.Lock()
        self.writer = threading.Lock()
        self.timer = None
        self.path = None
        self.recent = 0
        self.slots: dict[int, Placement] = {}
        try:
            self.path = _directory() / 'windows.json'
            data = json.loads(_read(self.path, 65536))
            if data['platform'] != sys.platform:
                return
            for row in data['windows']:
                slot, dpi = row['slot'], row['dpi']
                if (type(slot) is int and 0 <= slot < 64 and type(dpi) is int and 48 <= dpi <= 768
                        and _rect(row['normal']) and _rect(row['area']) and type(row['maximized']) is bool):
                    self.slots[slot] = Placement(tuple(row['normal']), tuple(row['area']), dpi, row['maximized'])
            if type(data['recent']) is int and data['recent'] in self.slots:
                self.recent = data['recent']
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            pass

    def update(self, slot: int, placement: Placement | None = None):
        if isinstance(placement, DropPlacement):
            return  # 在收到真实普通窗口尺寸前，不将一次性松手点写入布局。
        with self.lock:
            if placement:
                if self.slots.get(slot) == placement:
                    return
                self.slots[slot] = placement
            else:
                self.recent = slot
            if self.timer is None and self.slots and self.path:
                self.timer = threading.Timer(.5, self.flush)
                self.timer.daemon = True
                self.timer.start()

    def flush(self):
        with self.writer:
            with self.lock:
                if self.timer:
                    self.timer.cancel()
                    self.timer = None
                if not self.slots or not self.path:
                    return
                data = dict(platform=sys.platform, recent=self.recent,
                            windows=[dict(slot=k, **asdict(v)) for k, v in self.slots.items() if k < 64])
            try:
                if self.path.parent == _directory():
                    _publish(self.path, json.dumps(data).encode())
            except (OSError, ValueError):
                pass  # 无法保存尺寸不阻塞退出
