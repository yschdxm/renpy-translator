"""桌面适配器的故障恢复。使用现有窗口事件模型，替换系统调用和 UI 调度器。"""
import ctypes as ct
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import Mock, call

import pytest

import gui_native
import gui_unix
import gui_windows
from gui_layout import Placement
from test_gui_windows import Signal, Window, desktop  # noqa: F401


def _native(form, saved=None, *, frameless=True):
    window = Window(js_api=None)
    window.native = form
    window.toggle_fullscreen = Mock()
    layout = Obj(slots={1: saved}, update=Mock())
    return gui_native.NativeWindow(window, frameless, Mock(), layout, 1, Mock())


def _platform(monkeypatch, name):
    for module in (gui_native, gui_unix, gui_windows):
        monkeypatch.setattr(module, 'sys', Obj(platform=name))


@pytest.fixture
def win(monkeypatch):
    """保留 ctypes 的指针和回调转换，绝不向真实 HWND 投递模拟消息。"""
    _platform(monkeypatch, 'win32')
    user, com = Mock(), Mock()
    user.GetDpiForWindow.return_value = 144
    user.GetWindowLongW.return_value = 0x10000000
    user.IsZoomed.return_value = False
    user.CreateWindowExW.side_effect = [201, 202, 203, 204]
    user.SetLayeredWindowAttributes.return_value = True
    com.SetWindowSubclass.return_value = True
    com.DefSubclassProc.return_value = 42
    # 私有模块实例，避免修改同一进程已加载的 WinDLL 函数原型。
    spec = importlib.util.spec_from_file_location(
        'gui_win32', Path(gui_native.__file__).with_name('gui_win32.py'))
    adapter = importlib.util.module_from_spec(spec)
    with monkeypatch.context() as shim:
        shim.setattr(ct, 'WinDLL', Mock(side_effect=[user, com]), raising=False)
        shim.setattr(ct, 'WINFUNCTYPE', getattr(ct, 'WINFUNCTYPE', ct.CFUNCTYPE), raising=False)
        spec.loader.exec_module(adapter)
    monkeypatch.setitem(sys.modules, 'gui_win32', adapter)
    monkeypatch.setattr(ct, 'WinError', lambda *args: OSError('native failure'), raising=False)
    monkeypatch.setattr(ct, 'get_last_error', lambda: 5, raising=False)
    area = Obj(Left=-1920, Top=40, Width=1920, Height=1040)
    display = Obj(WorkingArea=area, Bounds=Obj(Left=-1920, Top=0, Width=1920, Height=1080))
    screen = Obj(FromControl=lambda _: display, FromHandle=lambda _: display, AllScreens=[display])
    forms = Obj(Screen=screen, FormWindowState=Obj(Normal=0, Minimized=1, Maximized=2),
                FormBorderStyle=Obj(Sizable='system'))
    monkeypatch.setitem(sys.modules, 'System', Obj(Action=lambda fn: fn))
    monkeypatch.setitem(sys.modules, 'System.Drawing', Obj(Size=lambda w, h: (w, h)))
    monkeypatch.setitem(sys.modules, 'System.Windows.Forms', forms)

    form = Obj(Handle=Obj(ToInt64=lambda: 123), WindowState=0, InvokeRequired=True,
               Invoke=Mock(side_effect=lambda fn: fn()), BeginInvoke=Mock(side_effect=lambda fn: fn()),
               IsDisposed=False, Disposing=False, IsHandleCreated=True, is_fullscreen=False,
               webview=Obj(CoreWebView2=Obj(Settings=Obj(), ExecuteScriptAsync=Mock())))
    for name in 'Activated Shown Move Resize ResizeEnd DpiChanged shown'.split():
        setattr(form, name, Signal())

    def set_bounds(x, y, w, h):
        form.Left, form.Top, form.Width, form.Height = x, y, w, h
        form.Bounds = form.RestoreBounds = Obj(Left=x, Top=y, Width=w, Height=h)
        form.Move.fire()

    set_bounds(-1500, 100, 1200, 800)

    def client_rect(handle, ptr):
        ptr._obj.right, ptr._obj.bottom = form.Width, form.Height
        return True

    user.GetClientRect.side_effect = client_rect
    form.SetBounds = Mock(side_effect=set_bounds)
    form.toggle_fullscreen = lambda: setattr(form, 'is_fullscreen', not form.is_fullscreen)
    return Obj(api=adapter, user=user, com=com, form=form, display=display)


def test_win32_restore_dpi_minimize_and_fullscreen(win):
    saved = Placement((40, 40, 800, 500), (0, 0, 1280, 720), 96, True)
    form = win.form
    state = _native(form, saved)
    form.Invoke.assert_called_once()
    state.window.events.before_show.fire()
    assert [c.args[0] for c in win.com.SetWindowSubclass.call_args_list] == [201, 202, 203, 204, 123]
    form.Move.fire()
    state.layout.update.assert_not_called()
    form.Shown.fire()
    assert form.SetBounds.call_args_list == [call(-1880, 80, 800, 500), call(-1860, 100, 1200, 750)]
    assert form.MinimumSize == (960, 720)
    assert form.WindowState == 2 and state.maximized
    assert state.saved == saved
    form.Activated.fire()
    state._active.assert_called_once()
    form.WindowState = 1
    state.layout.update.reset_mock()
    form.Resize.fire()
    form.ResizeEnd.fire()
    state.layout.update.assert_not_called()
    form.WindowState = 2
    state.toggle_fullscreen()
    assert state.fullscreen and form.WindowState == 0
    form.ResizeEnd.fire()
    assert form.Bounds is win.display.Bounds
    state.layout.update.assert_not_called()
    state.toggle_maximize()
    assert not state.fullscreen and state.maximized and form.WindowState == 2
    state.window.events.restored.fire()
    assert state.maximized  # 已安装后，以原生窗口为准
    form.WindowState = 0
    win.display.WorkingArea = Obj(Left=0, Top=0, Width=850, Height=600)
    win.user.GetDpiForWindow.return_value = 0
    form.DpiChanged.fire()
    assert state.saved == Placement((0, 0, 850, 600), (0, 0, 850, 600), 96, False)
    state.window.events.maximized.fire()
    assert not state.maximized


def test_win32_subclass_hit_targets_work_area_and_release(win):
    win.form.shown.set()
    win.form.InvokeRequired = False
    state = _native(win.form)
    win.user.SetWindowLongW.assert_called_once_with(123, -16, 0x100F0000)
    callback, grip = win.api._callbacks[123]

    def send(message, w=0, l=0):
        return callback(123, message, w, l, 1, 0)

    def get_rect(_, ptr):
        r = ptr._obj
        r.left, r.top, r.right, r.bottom = -1500, 100, -300, 900
        return True

    def hit(x, y):
        return send(0x84, 0, (y << 16) | (x & 0xffff))

    win.user.GetWindowRect.side_effect = get_rect
    state.regions([[10, 0, 500, 36], [510, 0, 560, 36]])
    state.regions('stale')
    assert hit(-1499, 101) == 13
    assert hit(-1460, 120) == 2
    assert hit(-990, 120) == 9  # 贴靠区域相对网页原点，不再减去旧的 9px 内边距。
    assert hit(-940, 120) == 1
    assert hit(-800, 400) == 1
    assert send(0xA1, 9) == 0
    win.user.PostMessageW.assert_called_once_with(123, 0x112, 0xF030, 0)
    win.user.IsZoomed.return_value = True
    assert send(5) == 42
    assert all(c.args[-1] & 0x80 for c in win.user.SetWindowPos.call_args_list[-4:])
    assert hit(-1499, 101) == 1
    assert send(0xA1, 9) == 0
    win.user.PostMessageW.assert_called_with(123, 0x112, 0xF120, 0)
    win.user.GetWindowRect.side_effect = None
    win.user.GetWindowRect.return_value = False
    assert hit(-970, 120) == 1
    styles = (win.api.wt.DWORD * 2)(0, 0x10000000)
    assert send(0x7C, -16, ct.addressof(styles)) == 42
    assert styles[1] == 0x100F0000
    assert send(0x83) == 0
    points = (win.api.wt.POINT * 5)()
    points[3].x = 720
    assert send(0x24, 0, ct.addressof(points)) == 42
    assert (points[1].x, points[1].y, points[2].x, points[2].y) == (1920, 1040, 0, 40)
    assert points[3].x == 720
    assert send(0x7E) == 42
    win.form.BeginInvoke.assert_called_once()
    assert send(0x85) == 42  # WM_NCPAINT 仍交给系统
    win.user.SendMessageW.return_value = 1
    assert grip(201, 0x20, 201, 13, 1, 0) == 1
    win.user.SendMessageW.assert_called_once_with(123, 0x20, 123, 13)
    assert grip(201, 0xF, 0, 0, 1, 0) == 42
    assert send(0x82) == 42
    win.com.RemoveWindowSubclass.assert_called_once_with(123, callback, 1)
    assert not win.api._callbacks


def test_win32_install_failure_returns_to_system_frame(win):
    win.com.SetWindowSubclass.side_effect = [True, True, True, True, False]
    state = _native(win.form)
    assert not state.frameless and win.form.FormBorderStyle == 'system'
    state._changed.assert_called_once()
    assert not win.api._callbacks
    assert win.user.DestroyWindow.call_args_list == [call(i) for i in range(201, 205)]
    state.document(1, 'http://127.0.0.1:5000', {})
    script = win.form.webview.CoreWebView2.ExecuteScriptAsync.call_args.args[0]
    assert 'rt-frame' in script and 'remove()' in script
    state.toggle_fullscreen()
    state.window.toggle_fullscreen.assert_called_once()


@pytest.mark.parametrize('failure', ['create', 'alpha', 'subclass'])
def test_win32_partial_grip_failure_removes_children_before_fallback(win, failure):
    if failure == 'create':
        win.user.CreateWindowExW.side_effect = [201, 0]
    elif failure == 'alpha':
        win.user.SetLayeredWindowAttributes.side_effect = [True, False]
    else:
        win.com.SetWindowSubclass.side_effect = [True, False]
    state = _native(win.form)
    assert not state.frameless and win.form.FormBorderStyle == 'system'
    assert win.user.DestroyWindow.call_args_list == ([call(201)] if failure == 'create'
                                                    else [call(201), call(202)])
    win.user.SetWindowLongW.assert_not_called()
    assert not win.api._callbacks


def test_win32_grips_scale_without_padding_and_hide_in_fullscreen(win):
    state = _native(win.form)
    assert not hasattr(win.form, 'Padding')
    assert win.user.SetLayeredWindowAttributes.call_args_list == [
        call(i, 0, 1, 2) for i in range(201, 205)]
    assert win.user.SetWindowPos.call_args_list[-4:] == [
        call(201, None, 0, 0, 1200, 9, 0x50), call(202, None, 0, 791, 1200, 9, 0x50),
        call(203, None, 0, 9, 9, 782, 0x50), call(204, None, 1191, 9, 9, 782, 0x50)]
    handler, _ = win.api._callbacks[123]
    win.user.GetDpiForWindow.return_value = 192
    handler(123, 0x2E0, 0, 0, 1, 0)
    win.user.SetWindowPos.assert_called_with(204, None, 1188, 12, 12, 776, 0x50)
    state.toggle_fullscreen()
    assert all(c.args[-1] & 0x80 for c in win.user.SetWindowPos.call_args_list[-4:])
    state.toggle_fullscreen()
    assert all(c.args[-1] & 0x40 for c in win.user.SetWindowPos.call_args_list[-4:])
    win.user.GetClientRect.side_effect = None
    win.user.GetClientRect.return_value = False
    win.user.SetWindowPos.reset_mock()
    handler(123, 5, 0, 0, 1, 0)
    win.user.SetWindowPos.assert_not_called()


def test_webview2_drag_support_and_legacy_mouse_guard(win):
    state = _native(win.form)
    core = win.form.webview.CoreWebView2
    origin = 'http://127.0.0.1:8132'
    state.document(3, origin, {'close_window': 'Close "X"'})
    assert core.Settings.IsNonClientRegionSupportEnabled
    observer, css = (c.args[0] for c in core.ExecuteScriptAsync.call_args_list)
    assert 'rtFrame = [3,' in observer and origin in observer and 'rect(drag, devicePixelRatio)' in observer
    assert '&quot;X&quot;' in observer and 'app-region:drag' in css
    state.window.dom.document.on.assert_not_called()
    core.Settings = None
    state.document(4, origin, {})
    signal, drag = state.window.dom.document.on.call_args.args
    assert signal == 'rt-native-drag'
    assert 'toggle_maximize' in state.window.run_js.call_args.args[0]

    def position(ptr):
        ptr._obj.x, ptr._obj.y = -42, 180
        return True

    win.user.GetCursorPos.side_effect = position
    win.user.GetAsyncKeyState.return_value = 0
    drag({'x': 500})
    win.user.PostMessageW.assert_not_called()
    win.user.GetAsyncKeyState.return_value = 0x8000
    drag({'x': 500})
    win.user.PostMessageW.assert_called_once_with(123, 0xA1, 2, (180 << 16) | 0xffd6)
    win.form.IsDisposed = True
    state.document(5, origin, {})
    state.window.dom.document.on.assert_called_once()


def test_async_dispatch_during_destruction(win):
    state = _native(win.form, frameless=False)
    win.com.SetWindowSubclass.assert_not_called()
    execute = win.form.webview.CoreWebView2.ExecuteScriptAsync
    execute.side_effect = RuntimeError('renderer gone')
    state.dispatch('before')
    execute.assert_called_once_with('before')
    win.form.BeginInvoke.side_effect = RuntimeError('handle gone')
    state.dispatch('during')
    state.window.events.closed.set()
    state.dispatch('after')
    assert win.form.BeginInvoke.call_count == 2
    execute.assert_called_once()


def test_windows_identity_failure_does_not_publish_profile(win, monkeypatch):
    monkeypatch.setattr('gui_layout.sys', Obj(platform='win32'))
    adv = Mock()
    adv.GetTokenInformation.return_value = False
    monkeypatch.setattr(ct, 'windll', Obj(advapi32=adv), raising=False)
    with pytest.raises(OSError):
        win.api.user_key()
    assert gui_windows.draft_profile() is None
    assert adv.GetTokenInformation.call_count == 2


def test_webkit_shared_private_store_and_quit_on_start_failure(monkeypatch):
    class Delegate:
        @classmethod
        def alloc(cls):
            return cls()

        def init(self):
            return self

    kit = Mock()
    store = kit.WKWebsiteDataStore.nonPersistentDataStore.return_value
    backend = Obj(WebKit=kit, BrowserView=Obj(AppDelegate=Delegate))
    monkeypatch.setitem(sys.modules, 'webview.platforms', Obj(cocoa=backend))
    _platform(monkeypatch, 'darwin')
    protected, ready = Mock(), Mock()
    protected.events.closing.set.return_value = True
    ready.events.closing.set.return_value = False

    def start(connect, **options):
        assert options == {'gui': 'cocoa', 'private_mode': False}
        assert backend.WebKit.WKWebView is kit.WKWebView
        assert backend.WebKit.WKWebsiteDataStore.defaultDataStore() is store
        for _ in range(2):
            config = backend.WebKit.WKWebViewConfiguration.alloc().init()
            config.setWebsiteDataStore_.assert_called_with(store)
        assert kit.WKWebViewConfiguration.alloc.return_value.init.call_count == 2
        kit.WKWebsiteDataStore.nonPersistentDataStore.assert_called_once()
        delegate = backend.BrowserView._shared_app_delegate
        assert delegate.applicationShouldTerminate_(None) == 0
        raise RuntimeError('startup failed')

    view = Obj(start=start, windows=[protected, ready], guilib=None)
    with monkeypatch.context() as patch:
        patch.setattr(sys, 'platform', 'darwin')
        with pytest.raises(RuntimeError, match='startup failed'):
            gui_windows.start_desktop(view, None)
    protected.destroy.assert_not_called()
    ready.destroy.assert_called_once()
    assert backend.WebKit is kit and backend.BrowserView._shared_app_delegate is None


def _mac(monkeypatch):
    _platform(monkeypatch, 'darwin')
    kit, center = Mock(), Mock()
    monkeypatch.setitem(sys.modules, 'AppKit', kit)
    monkeypatch.setitem(sys.modules, 'Foundation', Obj(
        NSNotificationCenter=Obj(defaultCenter=lambda: center), NSUserDefaults=Mock()))
    monkeypatch.setitem(sys.modules, 'PyObjCTools', Obj(
        AppHelper=Obj(callAfter=lambda fn, *args: fn(*args))))
    return kit, center


def test_cocoa_restore_notifications_and_keyboard_scope(monkeypatch):
    kit, center = _mac(monkeypatch)
    form = Mock()
    form.collectionBehavior.return_value = form.styleMask.return_value = 0
    form.isMiniaturized.return_value = form.isZoomed.return_value = False
    kit.NSMakeRect.side_effect = lambda *args: args
    form.frame.return_value = Obj(origin=Obj(x=0, y=0), size=Obj(width=900, height=600))
    form.screen.return_value = None
    screen = kit.NSScreen.mainScreen.return_value
    screen.visibleFrame.return_value = Obj(origin=Obj(x=0, y=20), size=Obj(width=1280, height=780))
    kit.NSScreen.screens.return_value = [screen]
    state = _native(form, Placement((-1850, 20, 1400, 850), (-1920, 0, 1920, 1080), 96, True))
    form.setFrame_display_.assert_called_once_with((0, 20, 1280, 780), True)
    form.zoom_.assert_called_once_with(None)
    observe = center.addObserverForName_object_queue_usingBlock_
    handlers = {item.args[0]: item.args[-1] for item in observe.call_args_list}
    handlers[kit.NSWindowDidBecomeKeyNotification](None)
    state._active.assert_called_once()
    form.isMiniaturized.return_value = True
    state.layout.update.reset_mock()
    handlers[kit.NSWindowDidResizeNotification](None)
    handlers[kit.NSApplicationDidChangeScreenParametersNotification](None)
    state.layout.update.assert_not_called()
    state.window.events.minimized.fire()
    state.focus()
    assert not state._minimized
    state.window.show.assert_called_once()
    state.toggle_maximize()
    assert form.zoom_.call_count == 2
    handle = kit.NSEvent.addLocalMonitorForEventsMatchingMask_handler_.call_args.args[-1]
    event = Mock()
    event.type.return_value = 10
    event.modifierFlags.return_value = 1 << 20
    event.charactersIgnoringModifiers.return_value = 'q'
    assert handle(event) is event  # 来自另一扇窗口
    event.window.return_value = form
    event.modifierFlags.return_value = 0
    assert handle(event) is event
    event.modifierFlags.return_value = 1 << 20
    assert handle(event) is None
    kit.NSApplication.sharedApplication.return_value.terminate_.assert_called_once_with(None)
    state.fullscreen = True
    event.type.return_value = 1
    assert handle(event) is event
    state.dispatch = Mock()
    state.document(8, 'http://127.0.0.1:8101', {})
    observer, css = (item.args[0] for item in state.dispatch.call_args_list)
    assert 'rect(drag, 1)' in observer and 'direction:ltr' in observer
    assert 'button.quit' in css and 'order:-3' in css
    state.dispose()
    assert center.removeObserver_.call_count == len(handlers)


def test_cocoa_install_failure_restores_title_and_buttons(monkeypatch):
    kit, _ = _mac(monkeypatch)
    form = Mock()
    form.setCollectionBehavior_.side_effect = RuntimeError('unsupported')
    form.collectionBehavior.return_value = 0
    form.styleMask.return_value = (1 << 15) | 5
    state = _native(form)
    assert not state.frameless
    state._changed.assert_called_once()
    form.setStyleMask_.assert_called_once_with(5)
    form.setTitlebarAppearsTransparent_.assert_called_once_with(False)
    form.setTitleVisibility_.assert_called_once_with(0)
    assert form.standardWindowButton_.call_args_list == [
        call(kit.NSWindowCloseButton), call(kit.NSWindowMiniaturizeButton), call(kit.NSWindowZoomButton)]
    assert form.standardWindowButton_.return_value.setHidden_.call_args_list == [call(False)] * 3


@pytest.mark.parametrize('frameless', [True, False])
def test_gtk_before_realization_and_minimized_state(monkeypatch, frameless):
    _platform(monkeypatch, 'linux')
    queue = []
    gdk = Obj(WindowState=Obj(ICONIFIED=1, MAXIMIZED=2, FULLSCREEN=4))
    monkeypatch.setitem(sys.modules, 'gi.repository', Obj(Gdk=gdk, GLib=Obj(idle_add=queue.append)))
    form, view = Mock(), Mock()
    form.get_window.return_value = None
    form.is_maximized.return_value = False
    display = form.get_display.return_value
    display.get_primary_monitor.return_value = None
    monitor = display.get_monitor.return_value
    display.get_monitor_at_window.return_value = monitor
    monitor.get_workarea.return_value = Obj(x=10, y=20, width=900, height=600)
    display.get_n_monitors.return_value = 1
    signals = {}
    form.connect.side_effect = form.get_screen.return_value.connect.side_effect = signals.__setitem__
    state = _native(form, Placement((0, 0, 1440, 900), (0, 0, 1920, 1080), 96, True), frameless=frameless)
    state.window.uid = 'w'
    state.window.gui = Obj(BrowserView=Obj(instances={'w': Obj(webview=view)}))
    assert not state._installed
    queue.pop()()
    form.resize.assert_called_once_with(900, 600)
    form.maximize.assert_called_once()
    if frameless:
        assert view.connect.call_args.args[0] == 'button-press-event'
    else:
        view.connect.assert_not_called()
    signals['configure-event']()
    surface = Mock()
    form.get_window.return_value = surface
    surface.get_state.return_value = 1
    signals['window-state-event']()
    state.layout.update.assert_not_called()
    form.get_size.return_value = (900, 600)
    surface.get_state.return_value = 4
    signals['window-state-event']()
    assert state.fullscreen
    signals['monitors-changed']()
    state.layout.update.assert_not_called()
    surface.get_state.return_value = 2
    form.is_maximized.return_value = True
    signals['window-state-event']()
    signals['size-changed']()
    assert not state.fullscreen and state.maximized and state.saved.normal[2:] == (1440, 900)
    form.resize.assert_called_once()
    state.toggle_maximize()
    state.focus()
    assert queue == [form.unmaximize, form.present]
    state._active.assert_called_once()
    state.dispatch = Mock()
    state.document(1, 'http://127.0.0.1:8199', {'close_window': '关闭窗口'})
    state.dispatch.assert_called_once()
    if frameless:
        script = state.dispatch.call_args.args[0]
        assert 'rect(drag, 1)' in script and 'rtFrameObserver' in script
        assert len(script.encode('utf-8')) == len(script)
    else:
        assert 'remove()' in state.dispatch.call_args.args[0]


def test_unix_dispatch_does_not_block_on_destroyed_webview(monkeypatch):
    state = _native(None)
    _platform(monkeypatch, 'linux')
    state.window.native = Obj()
    pending = []
    monkeypatch.setattr(gui_native, 'threading', Obj(
        Thread=lambda *, target, daemon: Obj(start=lambda: pending.append(target))))
    state.dispatch('notify()')
    state.window.run_js.assert_not_called()
    state.window.run_js.side_effect = RuntimeError('destroyed')
    pending.pop()()
    state.window.run_js.assert_called_once_with('notify()')


def test_windows_cookie_directory_is_per_run_even_on_failure(monkeypatch):
    paths = []

    def start(connect, *, private_mode, storage_path):
        assert not private_mode
        path = Path(storage_path)
        assert path.is_dir() and not list(path.iterdir())
        paths.append(path)
        (path / 'marker').write_bytes(b'isolated')
        if len(paths) == 1:
            raise RuntimeError('engine stopped')

    view = Obj(start=start)
    with monkeypatch.context() as patch:
        patch.setattr(sys, 'platform', 'win32')
        with pytest.raises(RuntimeError, match='engine stopped'):
            gui_windows.start_desktop(view, None)
        gui_windows.start_desktop(view, None)
    assert paths[0] != paths[1] and all(not p.exists() for p in paths)


def test_windows_webview_cache_unlocks_after_window_close(monkeypatch):
    import tempfile
    cleanup = tempfile.TemporaryDirectory.cleanup
    attempts = []

    def delayed(directory):
        attempts.append(directory.name)
        if len(attempts) == 1:
            raise PermissionError('WebView2 still writing its cache')
        cleanup(directory)

    with monkeypatch.context() as patch:
        patch.setattr(sys, 'platform', 'win32')
        patch.setattr(tempfile.TemporaryDirectory, 'cleanup', delayed)
        gui_windows.start_desktop(Obj(start=lambda *a, **kw: None), None)
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    assert not Path(attempts[0]).exists()


def test_creation_failures_do_not_promote_or_reuse_dead_window(desktop):
    group, (first,) = desktop
    group.view.create_window = Mock(return_value=None)
    assert not first.api.open_workspace('no-window')
    children = []

    def create(title, **options):
        child = Window(**options)
        children.append(child)
        if len(children) == 1:
            child.events.loaded.wait = Mock(return_value=False)
        else:
            child.events.closed.set()
        return child

    group.view.create_window = create
    for token in ('timeout', 'closed'):
        assert not first.api.open_workspace(token)
        child = children[-1]
        assert child.events.closed.is_set()
        child.events.loaded.fire()
        child.api._navigate(group._origin)
        assert not child.url
        assert group._snapshot() == [first.api] and not group.stopped.is_set()
    assert first.api.window_info()['primary']


def test_unprotected_window_rebinds_and_does_not_veto_tray_close(monkeypatch):
    def create(title, **options):
        child = Window(**options)
        child.state = Signal()
        return child

    monkeypatch.delenv('RT_NATIVE_FRAME', raising=False)
    view = Obj(settings={}, create_window=create)
    group = gui_windows.DesktopWindows(view, 'en', lambda port: True, identity=lambda port: None)
    child = group.create()
    with pytest.raises(RuntimeError, match='handshake'):
        group.connected(8100)
    assert child.url is None
    group._identity = lambda port: ('root', 'process')
    group.connected(8100)
    update, = child.state.callbacks
    update(None, 'rtFrame', [child.api._generation, [[20, 0, 50, 30], []]])
    assert child.api._native._drag_rect == (20, 0, 50, 30)
    group.probe(8101)
    assert child.url == 'http://127.0.0.1:8101/' and child.api._native._drag_rect is None
    child.run_js.assert_not_called()
    group.control([b'unknown\n', b'close\n'])
    assert child.events.closed.is_set() and group.stopped.is_set()


@pytest.mark.parametrize('failure', ['navigation', 'invalid', 'rejected', 'port-change'])
def test_reconnect_never_commits_unverified_drafts(desktop, failure):
    group, (window,) = desktop
    api = window.api
    group.probe(8181)
    old = window.url
    storage = {'rt.draft.example': 'kept', 'unrelated': 'forbidden'}

    def evaluate(script):
        if 'Object.fromEntries' in script:
            if failure == 'navigation':
                window.load_url(old)
            return None if failure == 'invalid' else storage
        assert 'kept' in script and 'forbidden' not in script
        if failure == 'port-change':
            group.probe(8182)
        return failure != 'rejected'

    window.evaluate_js.side_effect = evaluate
    api.close_window()
    assert api._reconnect_approved and not api._reconnecting.locked()
    assert not window.events.closed.is_set()
    if failure in ('navigation', 'invalid'):
        assert window.url == old and api._storage is None
        assert window.evaluate_js.call_count == 1
        window.evaluate_js.side_effect = [storage, True]
    else:
        assert window.url == 'http://127.0.0.1:8181/api/health'
        assert api._storage == {'rt.draft.example': 'kept'}
        window.evaluate_js.side_effect = [True]
    api._reconnect()
    port = 8182 if failure == 'port-change' else 8181
    assert window.url == f'http://127.0.0.1:{port}/'
    assert not api._reconnect_approved and api._storage is None
    assert window.evaluate_js.call_count == 3


def test_reconnect_busy_or_foreign_page_cannot_extract_or_close(desktop):
    group, (window,) = desktop
    api = window.api
    group.probe(8123)
    group.probe(8123)
    assert window.run_js.call_count == 1
    window.localization = {'global.quitConfirmation': 'confirm'}
    window.create_confirmation_dialog = Mock(return_value=False)
    with api._reconnecting:
        api.close_window()
        assert api.window_action('close')
        group.control([b'close\n'])
        window.create_confirmation_dialog.assert_not_called()
    assert api.window_action('close')
    window.create_confirmation_dialog.assert_called_once()
    assert not window.events.closed.is_set()
    window.url = 'https://example.invalid/'
    api._reconnect()
    window.evaluate_js.assert_not_called()
    assert not api._reconnecting.locked()
    assert not api._current()


@pytest.mark.parametrize('platform', ['darwin', 'linux'])
def test_webkit_close_does_not_wait_for_a_reply_from_destroyed_window(desktop, monkeypatch, platform):
    _, (window,) = desktop
    monkeypatch.setattr(gui_windows, 'sys', Obj(platform=platform))
    evaluate = window.evaluate_js
    destroy = window.destroy
    window.destroy = Mock(side_effect=RuntimeError('close failed'))
    with pytest.raises(RuntimeError):
        window.api.close_window('close')
    assert window.evaluate_js is evaluate
    window.destroy = destroy
    window.api.close_window('close')
    assert window.events.closed.is_set()
    # pywebview.util.js_bridge_call sends the return value after close_window returns.
    window.evaluate_js('window.pywebview._returnValuesCallbacks["close_window"]["id"]({value:"null"})')
    evaluate.assert_not_called()


def test_native_close_failure_rearms_guard_and_retries(desktop):
    group, (window,) = desktop
    destroy = window.destroy
    window.destroy = Mock(side_effect=RuntimeError('handle unavailable'))
    with pytest.raises(RuntimeError, match='handle unavailable'):
        window.api.close_window()
    assert not window.api._confirmed and not group.stopped.is_set()
    destroy()
    assert not window.events.closed.is_set()
    assert 'rt-window-closing' in window.run_js.call_args.args[0]
    window.destroy = Mock(side_effect=destroy)
    window.api.close_window()
    window.api.close_window()
    window.destroy.assert_called_once()
    assert group.stopped.is_set()


def test_focus_locale_and_fullscreen_require_live_service(desktop):
    group, (window,) = desktop
    window.api.set_ui_locale('zh-Hans')
    window.set_title.assert_called_once_with(gui_windows.MESSAGES['zh-Hans']['title'])
    window.api.set_ui_locale('invalid')
    window.toggle_fullscreen = Mock()
    assert window.api.window_action('toggle_fullscreen')
    window.toggle_fullscreen.assert_called_once()
    window.maximize = Mock(wraps=window.maximize)
    window.events.maximized.fire()
    window.minimize()
    assert window.api.window_action('focus')
    window.maximize.assert_called_once()
    group.probe(None)
    assert not window.api.window_action('focus_home')
    window.api.set_ui_locale('en')
    window.set_title.assert_called_once()
    assert group.language == 'zh-Hans'


def test_package_drop_requires_consistent_metadata_and_live_ticket(desktop, tmp_path):
    group, (window,) = desktop
    path = tmp_path / 'demo.zip'
    path.write_bytes(b'abc')
    entry = dict(name=path.name, size=3, lastModified=path.stat().st_mtime_ns // 1_000_000,
                 pywebviewFullPath=str(path))
    operation = 'a' * 32
    issue = Mock(return_value='')
    for token, files in [('bad', [entry]), (operation, []), (operation, [{}]),
                         (operation, [entry, dict(entry, size=4)]), (operation, [entry])]:
        event = dict(rtPackageId=token, dataTransfer=dict(files=files))
        gui_windows._package_drop(window, group._origin, event, issue)
    issue.assert_called_once_with(operation, [str(path)])
    gui_windows._package_drop(window, 'https://example.invalid', event)
    window.run_js.assert_not_called()
    gui_windows._package_drop(window, group._origin, event)
    assert 'rt-package-drop' in window.run_js.call_args.args[0]
    window.create_file_dialog.side_effect = [None, [str(path)], [str(path)]]
    assert window.api.pick_package(operation, False) is None
    assert window.api.pick_package('invalid', False) is None
    result = window.api.pick_package(operation, False)
    assert result['paths'] == [str(path)]
    assert window.api.claim_package(result['ticket'], operation, result['paths'])


@pytest.mark.parametrize(('platform', 'opener'), [('darwin', 'open'), ('linux', 'xdg-open')])
def test_unix_folder_path_is_one_argument(desktop, tmp_path, monkeypatch, platform, opener):
    _, (window,) = desktop
    _platform(monkeypatch, platform)
    start = Mock()
    monkeypatch.setattr(gui_windows, 'subprocess', Obj(Popen=start))
    folder = tmp_path / 'test with spaces'
    folder.mkdir()
    window.api.open_folder(str(folder))
    start.assert_called_once_with([opener, str(folder)])


@pytest.mark.parametrize('platform', ['linux', 'darwin'])
def test_qt_dynamic_window_never_uses_platform_frame_hooks(monkeypatch, platform):
    _platform(monkeypatch, platform)
    window = Window(js_api=None)
    window.gui = Obj(__name__='webview.platforms.qt')
    window.native = Obj()
    active = Mock()
    state = gui_native.NativeWindow(window, False, active, Obj(slots={}), 0, Mock())
    window.events.before_show.fire()
    assert not state._installed
    state.focus()
    window.show.assert_called_once()
    active.assert_called_once()
    state.toggle_maximize()
    assert state.maximized
    state.toggle_maximize()
    assert not state.maximized


def test_desktop_selects_webkit_only_when_backend_available(monkeypatch):
    connect = Mock()
    view = Obj(start=Mock())
    start = Mock()
    monkeypatch.setattr(gui_unix, 'start_webkit', start)
    monkeypatch.setattr(sys, 'platform', 'linux')
    gui_windows.start_desktop(view, connect)
    view.start.assert_called_once_with(connect)
    start.assert_not_called()
    view.guilib = None
    gui_windows.start_desktop(view, connect)
    start.assert_called_once_with(view, connect)
    view.start.assert_called_once()
