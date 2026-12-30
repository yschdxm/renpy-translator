"""WinForms 无边框窗口。仅在创建 HWND 的 STA 线程安装和卸载子类。"""
import ctypes as ct
from ctypes import wintypes as wt

from gui_native import edge_hit
from gui_layout import fit, minimum

_user = ct.WinDLL('user32', use_last_error=True)
_com = ct.WinDLL('comctl32', use_last_error=True)
_proc = ct.WINFUNCTYPE(ct.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM, ct.c_size_t, ct.c_size_t)
_com.SetWindowSubclass.argtypes = [wt.HWND, _proc, ct.c_size_t, ct.c_size_t]
_com.RemoveWindowSubclass.argtypes = [wt.HWND, _proc, ct.c_size_t]
_com.DefSubclassProc.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
_com.DefSubclassProc.restype = ct.c_ssize_t
_user.GetWindowLongW.argtypes = [wt.HWND, ct.c_int]
_user.SetWindowLongW.argtypes = [wt.HWND, ct.c_int, wt.LONG]
_user.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ct.c_int, ct.c_int, ct.c_int, ct.c_int, wt.UINT]
_user.GetWindowRect.argtypes = [wt.HWND, ct.POINTER(wt.RECT)]
_user.GetClientRect.argtypes = [wt.HWND, ct.POINTER(wt.RECT)]
_user.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
                                ct.c_int, ct.c_int, ct.c_int, ct.c_int,
                                wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]
_user.CreateWindowExW.restype = wt.HWND
_user.DestroyWindow.argtypes = [wt.HWND]
_user.SetLayeredWindowAttributes.argtypes = [wt.HWND, wt.DWORD, wt.BYTE, wt.DWORD]
_user.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
_user.SendMessageW.restype = ct.c_ssize_t
_user.IsZoomed.argtypes = [wt.HWND]
_user.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
_user.GetDpiForWindow.argtypes = [wt.HWND]
_callbacks = {}
# WS_THICKFRAME | WS_SYSMENU | WS_MAXIMIZEBOX | WS_MINIMIZEBOX
_FRAME_STYLE = 0x000F0000


def user_key() -> str:
    """按 Windows 登录 SID 隔离共用数据根中的桌面状态。"""
    import hashlib
    info = ct.create_string_buffer(256)
    size = wt.DWORD()
    adv = ct.windll.advapi32
    # GetCurrentProcessToken 伪句柄，TokenUser 的首字段为 PSID。
    if not adv.GetTokenInformation(wt.HANDLE(-4), 1, info, len(info), ct.byref(size)):
        raise ct.WinError()
    sid = ct.c_void_p.from_buffer(info)
    return hashlib.sha256(ct.string_at(sid, adv.GetLengthSid(sid))).hexdigest()[:24]


def protect(data: bytes, *, decrypt=False) -> bytes:
    """DPAPI 当前用户作用域，不依赖便携目录是否继承私有 ACL。"""
    class Blob(ct.Structure):
        _fields_ = [('size', wt.DWORD), ('ptr', ct.c_void_p)]

    buf = ct.create_string_buffer(data)
    source, result = Blob(len(data), ct.addressof(buf)), Blob()
    crypt = ct.windll.crypt32
    operation = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    if not operation(ct.byref(source), None, None, None, None, 1, ct.byref(result)):
        raise ct.WinError()
    try:
        return ct.string_at(result.ptr, result.size)
    finally:
        ct.windll.kernel32.LocalFree(ct.c_void_p(result.ptr))


def drag(form) -> None:
    """旧版 WebView2 的系统拖动回退，不接受网页提供的坐标。"""
    pos = wt.POINT()
    if _user.GetCursorPos(ct.byref(pos)) and _user.GetAsyncKeyState(1) & 0x8000:
        _user.PostMessageW(form.Handle.ToInt64(), 0xA1, 2, (pos.y << 16) | (pos.x & 0xffff))


def install_window(form, state):
    from System import Action
    from System.Drawing import Size
    from System.Windows.Forms import FormWindowState, Screen

    handle = form.Handle.ToInt64()
    changing = False
    initial = state.saved
    ready = False

    def area(screen):
        r = screen.WorkingArea
        return r.Left, r.Top, r.Width, r.Height

    def capture(*_):
        if not ready or changing or form.IsDisposed or form.WindowState == FormWindowState.Minimized:
            return
        maximized = form.WindowState == FormWindowState.Maximized
        r = form.RestoreBounds if maximized else form.Bounds
        state.record((r.Left, r.Top, r.Width, r.Height), area(Screen.FromControl(form)),
                     _user.GetDpiForWindow(handle) or 96, maximized, bool(form.is_fullscreen))

    def visible(restore=False):
        nonlocal changing, ready
        if restore:
            ready = True
        if changing or form.IsDisposed or form.WindowState == FormWindowState.Minimized:
            return
        changing = True
        try:
            if form.is_fullscreen:
                form.Bounds = Screen.FromControl(form).Bounds
                return
            saved = initial if restore else None
            areas = [area(Screen.FromControl(form))] + [area(s) for s in Screen.AllScreens]
            if saved:
                # 先移到目标屏幕，再用该 HWND 的实际 DPI 换算。
                form.SetBounds(*saved.restore(areas, saved.dpi))
            work = area(Screen.FromControl(form))
            dpi = _user.GetDpiForWindow(handle) or 96
            form.MinimumSize = Size(*minimum(work, dpi))
            if form.WindowState == FormWindowState.Normal:
                current = form.Left, form.Top, form.Width, form.Height
                bounds = saved.restore(areas, dpi) if saved else fit(current, work, dpi)
                if bounds != current:
                    form.SetBounds(*bounds)
                if saved and saved.maximized:
                    form.WindowState = FormWindowState.Maximized
        finally:
            changing = False
        capture()

    form.Activated += lambda *_: state._active()
    position_grips = install_frame(form, state, visible) if state.frameless else None
    if form.IsHandleCreated and form.shown.is_set():
        visible(True)
    else:
        form.Shown += lambda *_: visible(True)
    form.Move += capture
    form.Resize += capture
    form.ResizeEnd += lambda *_: visible()
    if hasattr(form, 'DpiChanged'):
        form.DpiChanged += lambda *_: form.BeginInvoke(Action(visible))

    def fullscreen():
        nonlocal changing
        changing = True
        try:
            was_max = state.maximized
            if not form.is_fullscreen and was_max:
                form.WindowState = FormWindowState.Normal
            form.toggle_fullscreen()
            if not form.is_fullscreen and was_max:
                form.WindowState = FormWindowState.Maximized
        finally:
            changing = False
        # pywebview 在 WM_SIZE 返回之后才修改 is_fullscreen。
        if position_grips:
            position_grips()
        if form.is_fullscreen:
            state.fullscreen = True
            state._changed()
        else:
            visible()

    state._toggle_fullscreen = lambda: form.Invoke(Action(fullscreen))


def install_frame(form, state, visible):
    """WebView 铺满客户区，四条窄子窗口在其上方将边缘输入交给原生窗框。"""
    from System.Windows.Forms import Screen

    handle = form.Handle.ToInt64()
    grips = []

    def position_grips():
        rect = wt.RECT()
        if not _user.GetClientRect(handle, ct.byref(rect)):
            return
        w, h = rect.right, rect.bottom
        edge = round(6 * (_user.GetDpiForWindow(handle) or 96) / 96)
        show = not (_user.IsZoomed(handle) or form.is_fullscreen) and min(w, h) > 2 * edge
        bounds = ((0, 0, w, edge), (0, h - edge, w, edge),
                  (0, edge, edge, h - 2 * edge), (w - edge, edge, edge, h - 2 * edge))
        # HWND_TOP，禁止激活。最大化与全屏时网页可使用所有边缘。
        flags = 0x50 if show else 0x97  # SHOWWINDOW | NOACTIVATE，或隐藏并保持位置
        for grip, box in zip(grips, bounds):
            _user.SetWindowPos(grip, None, *box, flags)

    @_proc
    def grip_proc(hwnd, msg, w, l, ident, data):
        if msg in (0x84, 0x20, 0xA1):  # WM_NCHITTEST / WM_SETCURSOR / WM_NCLBUTTONDOWN
            return _user.SendMessageW(handle, msg, handle if msg == 0x20 else w, l)
        return _com.DefSubclassProc(hwnd, msg, w, l)

    @_proc
    def handler(hwnd, msg, w, l, ident, data):
        if msg == 0x82:  # WM_NCDESTROY
            _com.RemoveWindowSubclass(hwnd, handler, ident)
            _callbacks.pop(hwnd, None)
        elif msg == 0x7C and ct.c_int(w).value == -16 and l:  # WM_STYLECHANGING
            # WinForms 在 Show / 切换最大化时会重新应用 FormBorderStyle.None。
            styles = ct.cast(l, ct.POINTER(wt.DWORD))
            styles[1] |= _FRAME_STYLE
        elif msg == 0x83:  # WM_NCCALCSIZE
            return 0
        elif msg == 0x84:  # WM_NCHITTEST
            rect = wt.RECT()
            if _user.GetWindowRect(hwnd, ct.byref(rect)):
                x, y = ct.c_short(l).value, ct.c_short(l >> 16).value
                dpi = _user.GetDpiForWindow(hwnd) or 96
                if not _user.IsZoomed(hwnd) and not form.is_fullscreen:
                    hit = edge_hit((x, y), (rect.left, rect.top, rect.right, rect.bottom), dpi)
                    if hit != 1:
                        return hit
                bx, by = x - rect.left, y - rect.top
                for code, region in ((9, state._max_button), (2, state._drag_rect)):
                    if region and region[0] <= bx < region[2] and region[1] <= by < region[3]:
                        return code  # HTMAXBUTTON / HTCAPTION
            return 1
        elif msg == 0xA1 and w == 9:  # WM_NCLBUTTONDOWN
            _user.PostMessageW(hwnd, 0x112, 0xF120 if _user.IsZoomed(hwnd) else 0xF030, 0)
            return 0
        elif msg == 0x24 and l:  # WM_GETMINMAXINFO，保留 WinForms 的最小尺寸
            result = _com.DefSubclassProc(hwnd, msg, w, l)
            screen = Screen.FromHandle(form.Handle)
            work, bounds = screen.WorkingArea, screen.Bounds
            points = ct.cast(l, ct.POINTER(wt.POINT))
            points[1] = wt.POINT(work.Width, work.Height)
            points[2] = wt.POINT(work.Left - bounds.Left, work.Top - bounds.Top)
            return result
        elif msg in (0x7E, 0x1A):  # WM_DISPLAYCHANGE / WM_SETTINGCHANGE
            from System import Action
            form.BeginInvoke(Action(visible))
        elif msg in (0x05, 0x2E0):  # WM_SIZE / WM_DPICHANGED
            result = _com.DefSubclassProc(hwnd, msg, w, l)
            position_grips()
            return result
        return _com.DefSubclassProc(hwnd, msg, w, l)

    try:
        for _ in range(4):
            # WS_EX_LAYERED / WS_CHILD | SS_NOTIFY | SS_BLACKRECT。
            # 透明度取最小非零值 1/255。完全透明会让鼠标穿透到 WebView。
            grip = _user.CreateWindowExW(0x80000, 'STATIC', None, 0x40000104,
                                         0, 0, 0, 0, handle, None, None, None)
            if not grip:
                raise ct.WinError(ct.get_last_error())
            grips.append(grip)
            if not (_user.SetLayeredWindowAttributes(grip, 0, 1, 2)
                    and _com.SetWindowSubclass(grip, grip_proc, 1, 0)):
                raise ct.WinError(ct.get_last_error())
        if not _com.SetWindowSubclass(handle, handler, 1, 0):
            raise ct.WinError(ct.get_last_error())
    except Exception:
        for grip in grips:
            _user.DestroyWindow(grip)
        raise
    _callbacks[handle] = (handler, grip_proc)  # 子窗口先于父窗口的 WM_NCDESTROY 销毁
    style = _user.GetWindowLongW(handle, -16)
    _user.SetWindowLongW(handle, -16, style | _FRAME_STYLE)
    _user.SetWindowPos(handle, None, 0, 0, 0, 0, 0x37)  # SWP_FRAMECHANGED
    position_grips()
    return position_grips
