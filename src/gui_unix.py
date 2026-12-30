"""Cocoa / GTK 原生事件。所有 UI 操作均在对应平台的主线程上执行。"""
from __future__ import annotations

import os
import sys
from types import SimpleNamespace

from gui_layout import fit, minimum
from gui_native import edge_hit


class _Toolkit:
    """只代理 pywebview 6.2.1 平台模块的工厂，不修改系统框架类。"""
    def __init__(self, toolkit, **factories):
        self._toolkit = toolkit
        vars(self).update(factories)

    def __getattr__(self, key):
        return getattr(self._toolkit, key)


def request_quit(windows):
    """GUI 主线程只发起请求。pywebview 的 Event.set 返回 True 表示有回调否决。"""
    for window in list(windows):
        if not window.events.closing.set():
            window.destroy()


def _start_qt(view, connect, qt):
    # 首窗已经创建，但尚未交给工具包。后续拆窗也要使用系统边框。
    for window in view.windows:
        api = window._js_api
        window.frameless = api._group.frameless = api._native.frameless = False
        if getattr(window, 'html', None):
            from launcher_locale import startup_html
            window.html = startup_html(api._group.language)
    factory = getattr(qt, 'QWebEngineProfile', None)
    profile = None

    def shared_profile():
        nonlocal profile
        if profile is None:
            profile = factory()  # 首次调用时 Qt 已启动。无名称的配置仅存在于内存。
        return profile

    if factory:
        qt.QWebEngineProfile = shared_profile
    try:
        view.start(connect, gui='qt', private_mode=True)
    finally:
        if factory:
            qt.QWebEngineProfile = factory


def start_webkit(view, connect):
    # 沿用 pywebview 的显式后端和 KDE 优先级。只在导入阶段回退，绝不重跑 GUI 循环。
    preference = os.getenv('PYWEBVIEW_GUI', '').lower()
    if preference == 'qt' or (not preference and 'KDE_FULL_SESSION' in os.environ):
        try:
            from webview.platforms import qt
        except (ImportError, OSError, ValueError):
            pass
        else:
            return _start_qt(view, connect, qt)
    try:
        if sys.platform == 'darwin':
            from webview.platforms import cocoa
        else:
            from webview.platforms import gtk
    except (ImportError, OSError, ValueError):
        from webview.platforms import qt
        return _start_qt(view, connect, qt)

    if sys.platform == 'darwin':
        kit = cocoa.WebKit
        # 默认代理在第一扇窗取消时短路，Cmd+Q 不能逐窗完成草稿保护。
        class RTDesktopDelegate(cocoa.BrowserView.AppDelegate):
            def applicationShouldTerminate_(self, app):
                request_quit(view.windows)
                return 0  # NSTerminateCancel，最后一扇窗关闭后由 pywebview 停止循环

        cocoa.BrowserView._shared_app_delegate = RTDesktopDelegate.alloc().init()
        # pywebview 私密模式在每次建窗时清空默认容器。必须在 WKWebView
        # 复制 configuration 之前注入进程内共享的非持久容器。
        store = kit.WKWebsiteDataStore.nonPersistentDataStore()

        def configuration():
            config = kit.WKWebViewConfiguration.alloc().init()
            config.setWebsiteDataStore_(store)
            return config

        cocoa.WebKit = _Toolkit(kit,
            WKWebViewConfiguration=SimpleNamespace(alloc=lambda: SimpleNamespace(init=configuration)),
            WKWebsiteDataStore=_Toolkit(kit.WKWebsiteDataStore, defaultDataStore=lambda: store))
        try:
            view.start(connect, gui='cocoa', private_mode=False)
        finally:
            cocoa.WebKit = kit
            cocoa.BrowserView._shared_app_delegate = None
    else:
        kit = gtk.webkit
        context = None

        def shared():
            nonlocal context
            if context is None:
                context = kit.WebContext.new_ephemeral()
            return context

        gtk.webkit = _Toolkit(kit, WebContext=SimpleNamespace(new_ephemeral=shared))
        try:
            view.start(connect, gui='gtk', private_mode=True)
        finally:
            gtk.webkit = kit


def install(state):
    form = state.window.native
    try:
        if sys.platform == 'darwin':
            _cocoa(state, form)
        else:
            _gtk(state, form)
    except Exception:
        state.frameless = False
        state._changed()
        if sys.platform == 'darwin':
            import AppKit as kit
            form.setStyleMask_(form.styleMask() & ~(1 << 15))
            form.setTitlebarAppearsTransparent_(False)
            form.setTitleVisibility_(0)
            for kind in (kit.NSWindowCloseButton, kit.NSWindowMiniaturizeButton, kit.NSWindowZoomButton):
                form.standardWindowButton_(kind).setHidden_(False)
        else:
            form.set_decorated(True)


def _drag(state, x, y):
    r = state._drag_rect
    return bool(state.frameless and r and r[0] <= x < r[2] and r[1] <= y < r[3])


_EDGES = {10: 'WEST', 11: 'EAST', 12: 'NORTH', 13: 'NORTH_WEST',
          14: 'NORTH_EAST', 15: 'SOUTH', 16: 'SOUTH_WEST', 17: 'SOUTH_EAST'}


def gtk_press(state, form, event, gdk):
    if not state.frameless or event.button != 1 or state.fullscreen:
        return False
    if not form.is_maximized():
        hit = edge_hit((event.x, event.y), (0, 0, *form.get_size()), 96)
        if hit in _EDGES:
            form.begin_resize_drag(getattr(gdk.WindowEdge, _EDGES[hit]), 1,
                                   int(event.x_root), int(event.y_root), event.time)
            return True
    if not _drag(state, event.x, event.y):
        return False
    if event.type == gdk.EventType.DOUBLE_BUTTON_PRESS:
        (form.unmaximize if form.is_maximized() else form.maximize)()
    else:
        # 直接转发 GDK 的按下事件与时间戳，Wayland 不计算绝对窗口位置。
        form.begin_move_drag(1, int(event.x_root), int(event.y_root), event.time)
    return True


def _gtk(state, form):
    from gi.repository import Gdk
    view = state.window.gui.BrowserView.instances[state.window.uid].webview
    view.get_settings().set_property('enable-html5-local-storage', True)
    form.connect('focus-in-event', lambda *_: state._active())
    display = form.get_display()
    wayland = 'x11' not in type(display).__name__.lower()
    screen = form.get_screen()
    saved = state.saved

    def area(monitor):
        r = monitor.get_workarea()
        return (0 if wayland else r.x, 0 if wayland else r.y, r.width, r.height)

    def work():
        if form.get_window():
            monitor = display.get_monitor_at_window(form.get_window())
        else:
            monitor = display.get_primary_monitor()
        return area(monitor or display.get_monitor(0))

    def current():
        x, y = (0, 0) if wayland else form.get_position()
        return (x, y, *form.get_size())

    def capture(*_):
        if not form.get_window():
            return
        flags = form.get_window().get_state()
        if not flags & Gdk.WindowState.ICONIFIED:
            state.record(current(), work(), 96, bool(flags & Gdk.WindowState.MAXIMIZED),
                         bool(flags & Gdk.WindowState.FULLSCREEN))

    def visible(*_, initial=False):
        if state.fullscreen:
            return
        target = work()
        form.set_size_request(*minimum(target, 96))
        if form.is_maximized():
            return
        if initial and saved:
            areas = [target] + [area(display.get_monitor(i)) for i in range(display.get_n_monitors())]
            bounds = saved.restore(areas)
        else:
            bounds = fit(current(), target)
        x, y, w, h = bounds
        form.resize(w, h)
        if not wayland:
            form.move(x, y)
        if initial and saved and saved.maximized:
            form.maximize()

    visible(initial=True)
    form.connect('configure-event', capture)
    form.connect('window-state-event', capture)
    handlers = [screen.connect(name, visible) for name in ('monitors-changed', 'size-changed')]
    form.connect('destroy', lambda *_: [screen.disconnect(i) for i in handlers])
    if state.frameless:
        view.connect('button-press-event', lambda _, event: gtk_press(state, form, event, Gdk))


def _cocoa(state, form):
    import AppKit as kit
    from Foundation import NSNotificationCenter, NSUserDefaults
    from PyObjCTools import AppHelper

    center = NSNotificationCenter.defaultCenter()
    tokens = []
    monitor = None
    saved = state.saved
    form.setCollectionBehavior_(form.collectionBehavior() | (1 << 7))

    def rect(frame):
        return tuple(round(n) for n in (frame.origin.x, frame.origin.y, frame.size.width, frame.size.height))

    def work():
        return rect((form.screen() or kit.NSScreen.mainScreen()).visibleFrame())

    def capture(_=None):
        if not form.isMiniaturized():
            state.record(rect(form.frame()), work(), 96, bool(form.isZoomed()),
                         bool(form.styleMask() & (1 << 14)))

    def visible(_=None, initial=False):
        if state.fullscreen or form.isMiniaturized():
            return
        area = work()
        form.setMinSize_(kit.NSMakeSize(*minimum(area, 96)))
        if initial and saved:
            bounds = saved.restore([area] + [rect(s.visibleFrame()) for s in kit.NSScreen.screens()])
        else:
            bounds = fit(rect(form.frame()), area)
        if bounds != rect(form.frame()):
            form.setFrame_display_(kit.NSMakeRect(*bounds), True)
        if initial and saved and saved.maximized and not form.isZoomed():
            form.zoom_(None)
        capture()

    def observe(name, target, fn):
        tokens.append(center.addObserverForName_object_queue_usingBlock_(name, target, None, fn))

    def cleanup():
        for token in tokens:
            center.removeObserver_(token)
        if monitor is not None:
            kit.NSEvent.removeMonitor_(monitor)

    state.dispose = lambda: AppHelper.callAfter(cleanup)
    visible(initial=True)
    observe(kit.NSApplicationDidChangeScreenParametersNotification, None, visible)
    observe(kit.NSWindowDidBecomeKeyNotification, form, lambda _: state._active())
    for name in (kit.NSWindowDidMoveNotification, kit.NSWindowDidResizeNotification,
                 kit.NSWindowDidEnterFullScreenNotification, kit.NSWindowDidExitFullScreenNotification,
                 kit.NSWindowDidChangeScreenNotification):
        observe(name, form, capture)

    def press(event):
        if event.window() != form:
            return event
        if event.type() == 10:  # NSKeyDown，避免 WKWebView 的 Cmd+Q 直接 stop_。
            if (event.modifierFlags() & (1 << 20) and event.charactersIgnoringModifiers() == 'q'):
                kit.NSApplication.sharedApplication().terminate_(None)
                return None
            return event
        if state.fullscreen:
            return event
        p = event.locationInWindow()
        if not _drag(state, p.x, form.frame().size.height - p.y):
            return event
        if event.clickCount() == 2:
            action = NSUserDefaults.standardUserDefaults().stringForKey_('AppleActionOnDoubleClick')
            if action == 'Minimize':
                form.miniaturize_(None)
            elif action != 'None':
                form.zoom_(None)
        else:
            form.performWindowDragWithEvent_(event)
        return None

    monitor = kit.NSEvent.addLocalMonitorForEventsMatchingMask_handler_((1 << 1) | (1 << 10), press)
