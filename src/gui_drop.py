"""桌面拖出时的坐标换算与同组窗口命中。JS 端不接触原生句柄。"""
from __future__ import annotations

import base64
import binascii
import ctypes as ct
import io
import struct
from ctypes import wintypes as wt
from dataclasses import dataclass
import sys

from gui_layout import Rect, distance


@dataclass(frozen=True)
class Monitor:
    bounds: Rect
    work: Rect
    dpi: int


def _offset(delta, length, extent, parent, child):
    """沿公共边对齐。副屏伸出上沿或左沿时，按另一端的相交点换算。"""
    end = delta + extent
    if delta and end == length:
        return round(length * 96 / parent) - round(extent * 96 / child)
    if delta >= 0:
        return round(delta * 96 / parent)
    if end < length:
        return round(end * 96 / parent) - round(extent * 96 / child)
    return round(delta * 96 / child)


def _logical_screens(screens: list[Monitor]):
    """从主屏沿相邻边展开 WebView 的逻辑桌面，不能用目标屏缩放整个虚拟桌面。"""
    pending = list(screens)
    placed = []
    while pending:
        for screen in pending:
            x, y, w, h = screen.bounds
            sw, sh = round(w * 96 / screen.dpi), round(h * 96 / screen.dpi)
            for parent, (px, py, pw, ph) in placed:
                left, top, width, height = parent.bounds
                if (x == left + width or x + w == left) and y < top + height and y + h > top:
                    dx = px + pw if x > left else px - sw
                    dy = py + _offset(y - top, height, h, parent.dpi, screen.dpi)
                    break
                if (y == top + height or y + h == top) and x < left + width and x + w > left:
                    dx = px + _offset(x - left, width, w, parent.dpi, screen.dpi)
                    dy = py + ph if y > top else py - sh
                    break
            else:
                if placed and screen != pending[-1]:
                    continue
                dx, dy = round(x * 96 / screen.dpi), round(y * 96 / screen.dpi)
            placed.append((screen, (dx, dy, sw, sh)))
            pending.remove(screen)
            break
    return placed


def _from_css(css, screens, cursor):
    """CSS 松手点优先。原生光标只消除取整误差和异缩放屏幕边缘的歧义。"""
    screens = sorted(screens, key=lambda s: s.bounds[:2] != (0, 0))
    candidates = []
    for screen, logical in _logical_screens(screens):
        point = tuple(origin + round((v - start) * screen.dpi / 96)
                      for v, start, origin in zip(css, logical, screen.bounds))
        if cursor and not distance(cursor, screen.bounds) and max(
                abs(a - b) for a, b in zip(cursor, point)) <= max(1, screen.dpi / 96):
            return cursor, screen.work, screen.dpi, screens[0].dpi
        candidates.append((distance(css, logical), point, screen))
    _, point, screen = min(candidates, key=lambda item: item[0])
    return point, screen.work, screen.dpi, screens[0].dpi


def _monitors(user):
    class Info(ct.Structure):
        _fields_ = [('size', wt.DWORD), ('bounds', wt.RECT), ('work', wt.RECT), ('flags', wt.DWORD)]

    def rect(r):
        return r.left, r.top, r.right - r.left, r.bottom - r.top

    screens = []
    shcore = ct.WinDLL('shcore')
    callback = ct.WINFUNCTYPE(wt.BOOL, wt.HANDLE, wt.HDC, ct.POINTER(wt.RECT), wt.LPARAM)

    @callback
    def collect(handle, _dc, _rect, _data):
        info = Info(ct.sizeof(Info))
        monitor = wt.HANDLE(handle)
        if user.GetMonitorInfoW(monitor, ct.byref(info)):
            dx, dy = wt.UINT(), wt.UINT()
            shcore.GetDpiForMonitor(monitor, 0, ct.byref(dx), ct.byref(dy))
            screens.append(Monitor(rect(info.bounds), rect(info.work), dx.value or 96))
        return True

    user.EnumDisplayMonitors(None, None, collect, 0)
    return screens


def release_position(x, y, cursor):
    """返回桌面点、目标工作区、目标 DPI 和建窗初始 DPI。GTK 和 Cocoa 已使用逻辑单位。"""
    if sys.platform == 'win32':
        try:
            user = ct.WinDLL('user32')
            screens = _monitors(user)
            if screens:
                return _from_css((x, y), screens, cursor)
        except (AttributeError, OSError):
            pass
    return cursor or (round(x), round(y)), None, 96, 96


def move_tab_window(form, x, y, grab_x, grab_y):
    """按按下时相对于视口的偏移移动原窗，位置以物理像素传给 Win32。"""
    user = ct.WinDLL('user32')
    point, _, dpi, _ = release_position(x, y, None)
    handle = wt.HWND(form.Handle.ToInt64())
    if user.IsIconic(handle):
        return False
    if user.IsZoomed(handle):
        user.ShowWindow(handle, 9)  # SW_RESTORE
    left = point[0] - round(grab_x * dpi / 96)
    top = point[1] - round(grab_y * dpi / 96)
    return bool(user.SetWindowPos(handle, None, left, top, 0, 0, 0x15))


def _hit(user, forms, pos):
    user.WindowFromPoint.argtypes = [wt.POINT]
    user.WindowFromPoint.restype = wt.HWND
    user.GetAncestor.argtypes = [wt.HWND, wt.UINT]
    user.GetAncestor.restype = wt.HWND
    child = user.WindowFromPoint(pos)
    root = child and user.GetAncestor(child, 2)  # GA_ROOT，排除其他进程及遮挡窗口
    if not root:
        return None
    for form in forms:
        if not form or form.IsDisposed or not form.IsHandleCreated or form.Handle.ToInt64() != root:
            continue
        # 以实际 WebView 客户区为准，避开系统标题栏、原生缩放边及最大化时的偏移。
        if not form.webview.IsHandleCreated:
            return None
        view = wt.HWND(form.webview.Handle.ToInt64())
        if child not in (root, view.value) and not user.IsChild(view, wt.HWND(child)):
            return None  # 独立的原生缩放边等兄弟控件
        bounds = wt.RECT()
        if not user.GetWindowRect(view, ct.byref(bounds)):
            return None
        dpi = user.GetDpiForWindow(wt.HWND(root)) or 96
        if (bounds.left <= pos.x < bounds.right
                and bounds.top <= pos.y < min(bounds.bottom, bounds.top + round(38 * dpi / 96))):
            return form
    return None


def tab_window_at_release(forms, point: tuple[int, int] | None = None):
    """按物理桌面坐标命中标签栏，仅鼠标拖动时采样系统光标。"""
    try:
        user = ct.WinDLL('user32')
        if point is None:
            pos = wt.POINT()
            if not user.GetCursorPos(ct.byref(pos)):
                return None, None
            point = pos.x, pos.y
        return point, _hit(user, forms, wt.POINT(*point))
    except Exception:
        # 光标离开时窗口可能正在销毁，禁止退回按窗口矩形猜测。
        pass
    return point, None


def preview_bounds(view, cursor, grab):
    """窗口内由 WebView 绘制。窗口外保留按下时相对于标签左上角的物理像素偏移。"""
    left, top, right, bottom = view
    x, y = cursor
    dx, dy, width, height = grab
    x, y = x - dx, y - dy
    if left <= x and x + width <= right and top <= y and y + height <= bottom:
        return None
    return x, y, width, height


def decode_tab_preview(data: str, width: int, height: int) -> bytes | None:
    """只接收本次标签尺寸的 PNG，转换为 Windows 分层窗口需要的预乘 BGRA。"""
    from PIL import Image

    prefix = 'data:image/png;base64,'
    if not data.startswith(prefix) or len(data) > 4 * width * height * 2 + 2048:
        return None
    try:
        raw = base64.b64decode(data[len(prefix):], validate=True)
        with Image.open(io.BytesIO(raw), formats=['PNG']) as image:
            if image.size != (width, height):
                return None
            return image.convert('RGBA').convert('RGBa').tobytes('raw', 'BGRa')
    except (ValueError, OSError, binascii.Error, Image.DecompressionBombError):
        return None


def _paint_tab(user, window, pixels, bounds):
    """一次提交透明位图。后续只移动窗口，不逐帧跨进程传图。"""
    x, y, width, height = bounds
    gdi = ct.WinDLL('gdi32')
    gdi.CreateCompatibleDC.restype = wt.HDC
    gdi.CreateDIBSection.restype = wt.HBITMAP
    gdi.SelectObject.restype = wt.HANDLE
    dc = wt.HDC(gdi.CreateCompatibleDC(None))
    if not dc:
        return False
    bitmap = old = None
    try:
        # BITMAPINFOHEADER 负高度表示像素从上到下排列。
        header = struct.pack('<IiiHHIIiiII', 40, width, -height, 1, 32, 0, 0, 0, 0, 0, 0)
        bits = ct.c_void_p()
        bitmap = wt.HBITMAP(gdi.CreateDIBSection(dc, header, 0, ct.byref(bits), None, 0))
        if not bitmap or not bits.value:
            return False
        old = wt.HANDLE(gdi.SelectObject(dc, bitmap))
        if not old:
            return False
        ct.memmove(bits, pixels, len(pixels))
        # AC_SRC_OVER, SourceConstantAlpha=255, AC_SRC_ALPHA, ULW_ALPHA
        return user.UpdateLayeredWindow(window, None, ct.byref(wt.POINT(x, y)),
                                        ct.byref(wt.SIZE(width, height)), dc, ct.byref(wt.POINT()),
                                        0, bytes((0, 0, 255, 1)), 2)
    finally:
        if old:
            gdi.SelectObject(dc, old)
        if bitmap:
            gdi.DeleteObject(bitmap)
        gdi.DeleteDC(dc)


def show_tab_preview(form, pixels, grab, active, *, token, contact=None):
    """窗口外的只读浮标。只在原生 UI 线程上创建、定位和销毁，不抢焦点或接收点击。"""
    from System import Action
    from System.Windows.Forms import Timer

    def start():
        if not active() or form.IsDisposed:
            return
        user = ct.WinDLL('user32')
        user.CreateWindowExW.restype = wt.HWND
        host = wt.HWND(form.webview.Handle.ToInt64())
        preview = None
        last_bounds = None
        timer = Timer()
        timer.Interval = 10

        def stop():
            timer.Stop()
            timer.Tick -= tick
            timer.Dispose()
            if preview:
                user.DestroyWindow(preview)

        def tick(*_):
            nonlocal preview, last_bounds
            pos, rect = wt.POINT(), wt.RECT()
            if not active() or form.IsDisposed or not user.GetWindowRect(host, ct.byref(rect)):
                stop()
                return
            if contact:
                x, y = contact()
                pos.x, pos.y = rect.left + x, rect.top + y
            elif not (user.GetAsyncKeyState(1) & 0x8000) or not user.GetCursorPos(ct.byref(pos)):
                stop()
                return
            bounds = preview_bounds((rect.left, rect.top, rect.right, rect.bottom), (pos.x, pos.y), grab)
            if bounds == last_bounds:
                return
            moving = last_bounds is not None
            last_bounds = bounds
            if not bounds:
                if preview:
                    user.ShowWindow(preview, 0)
                return
            if not preview:
                # NOACTIVATE | LAYERED | TOOLWINDOW | TRANSPARENT。窗口只承载位图。
                handle = user.CreateWindowExW(0x080800A0, 'STATIC', 'rt-preview-' + token, 0x80000000,
                                              0, 0, 0, 0, None, None, None, None)
                if not handle:
                    stop()
                    return
                preview = wt.HWND(handle)
                if not _paint_tab(user, preview, pixels, bounds):
                    stop()
                    return
            # 仅首次显示或从窗口内再次拖出时置顶。跟随鼠标只改位置。
            flags = 0x0015 if moving else 0x0050  # NOACTIVATE | (NOSIZE | NOZORDER 或 SHOWWINDOW)
            user.SetWindowPos(preview, wt.HWND(-1), *bounds, flags)

        timer.Tick += tick
        timer.Start()
        tick()

    form.BeginInvoke(Action(start))
