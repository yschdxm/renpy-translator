"""用原生事件形状验证操作边界。真机贴靠、菜单、合成器仍需分别验收。"""
import sys
from types import SimpleNamespace as Obj
from unittest.mock import Mock

import pytest

import gui_unix
from gui_layout import Placement


def test_gtk_move_resize_and_no_tab_drag():
    gdk = Obj(WindowEdge=Obj(NORTH_WEST=7), EventType=Obj(DOUBLE_BUTTON_PRESS=2))
    form = Mock()
    form.is_maximized.return_value = False
    form.get_size.return_value = (900, 600)
    state = Obj(frameless=True, fullscreen=False, _drag_rect=(500, 0, 730, 40))
    event = Obj(x=10, y=20, button=1, x_root=-1200, y_root=30, time=120, type=1)
    assert not gui_unix.gtk_press(state, form, event, gdk)
    event.x = 600
    assert gui_unix.gtk_press(state, form, event, gdk)
    form.begin_move_drag.assert_called_once_with(1, -1200, 30, 120)
    event.type = 2
    assert gui_unix.gtk_press(state, form, event, gdk)
    form.maximize.assert_called_once()
    event.x, event.y = 2, 3
    assert gui_unix.gtk_press(state, form, event, gdk)
    form.begin_resize_drag.assert_called_once_with(7, 1, -1200, 30, 120)
    form.is_maximized.return_value = True
    assert not gui_unix.gtk_press(state, form, event, gdk)
    state.fullscreen = True
    assert not gui_unix.gtk_press(state, form, event, gdk)


@pytest.mark.parametrize('wayland', [True, False])
def test_gtk_screen_change_and_cleanup(monkeypatch, wayland):
    form, view = Mock(), Mock()
    gdk = Obj(WindowState=Obj(ICONIFIED=1, MAXIMIZED=2, FULLSCREEN=4))
    monkeypatch.setitem(sys.modules, 'gi.repository', Obj(Gdk=gdk))
    display = type('GdkWaylandDisplay' if wayland else 'GdkX11Display', (), {})()
    area = Obj(x=-1600, y=0, width=1600, height=900)
    monitor = Obj(get_workarea=lambda: area)
    display.get_monitor_at_window = lambda w: monitor
    display.get_n_monitors = lambda: 1
    display.get_monitor = lambda i: monitor
    form.get_display.return_value = display
    form.get_window.return_value.get_state.return_value = 0
    form.is_maximized.return_value = False
    form.get_position.return_value = (-1500, 42)
    form.get_size.return_value = (1000, 800)
    browser = Obj(instances={'test': Obj(webview=view)})
    window = Obj(native=form, uid='test', gui=Obj(BrowserView=browser))
    state = Obj(window=window, frameless=True, fullscreen=False, _active=Mock(), record=Mock(),
                saved=Placement((-1500, 42, 1000, 800), (-1600, 0, 1600, 900), 96, False))
    signals = {}
    form.connect.side_effect = form.get_screen.return_value.connect.side_effect = signals.__setitem__
    gui_unix.install(state)
    signals['configure-event']()
    assert state.record.call_args.args[0] == ((0, 0, 1000, 800) if wayland else (-1500, 42, 1000, 800))
    area.x, area.width, area.height = 0, 800, 600
    signals['monitors-changed']()
    form.resize.assert_called_with(800, 600)
    if wayland:
        form.get_position.assert_not_called()
        form.move.assert_not_called()
    else:
        form.move.assert_called_with(0, 0)
    signals['destroy']()
    assert form.get_screen.return_value.disconnect.call_count == 2


def test_gtk_degrades_to_frame(monkeypatch):
    monkeypatch.setattr(gui_unix, 'sys', Obj(platform='linux'))
    monkeypatch.setattr(gui_unix, '_gtk', Mock(side_effect=RuntimeError))
    form = Mock()
    state = Obj(window=Obj(native=form), frameless=True, _changed=Mock())
    gui_unix.install(state)
    form.set_decorated.assert_called_once_with(True)
    assert not state.frameless
    state._changed.assert_called_once()


def test_cocoa_drag_zoom_minimize_and_dispose(monkeypatch):
    form, kit, center = Mock(), Mock(), Mock()
    defaults = Mock()
    monkeypatch.setitem(sys.modules, 'AppKit', kit)
    monkeypatch.setitem(sys.modules, 'Foundation', Obj(
        NSNotificationCenter=Obj(defaultCenter=lambda: center),
        NSUserDefaults=Obj(standardUserDefaults=lambda: defaults)))
    monkeypatch.setitem(sys.modules, 'PyObjCTools', Obj(AppHelper=Obj(callAfter=lambda fn: fn())))
    form.collectionBehavior.return_value = form.styleMask.return_value = 0
    form.isMiniaturized.return_value = form.isZoomed.return_value = False

    def frame(x, y, width, height):
        return Obj(origin=Obj(x=x, y=y), size=Obj(width=width, height=height))

    form.frame.return_value = frame(10, 20, 900, 600)
    form.screen.return_value.visibleFrame.return_value = frame(0, 0, 1280, 800)
    state = Obj(saved=None, frameless=True, fullscreen=False, _drag_rect=(200, 0, 700, 40),
                _active=Mock(), record=Mock())
    gui_unix._cocoa(state, form)
    state.record.assert_called_once_with((10, 20, 900, 600), (0, 0, 1280, 800), 96, False, False)
    handler = kit.NSEvent.addLocalMonitorForEventsMatchingMask_handler_.call_args.args[1]
    event = Mock()
    event.window.return_value = form
    event.locationInWindow.return_value = Obj(x=100, y=580)
    assert handler(event) is event
    event.locationInWindow.return_value.x = 250
    assert handler(event) is None
    form.performWindowDragWithEvent_.assert_called_once_with(event)
    event.clickCount.return_value = 2
    defaults.stringForKey_.return_value = 'Minimize'
    handler(event)
    form.miniaturize_.assert_called_once()
    defaults.stringForKey_.return_value = 'Maximize'
    handler(event)
    form.zoom_.assert_called_once()
    state.dispose()
    kit.NSEvent.removeMonitor_.assert_called_once()
    assert center.removeObserver_.call_count == center.addObserverForName_object_queue_usingBlock_.call_count


def test_mac_quit_checks_every_window_without_short_circuit():
    a, b = Mock(), Mock()
    a.events.closing.set.return_value = True
    b.events.closing.set.return_value = False
    gui_unix.request_quit([a, b])
    a.events.closing.set.assert_called_once()
    a.destroy.assert_not_called()
    b.events.closing.set.assert_called_once()
    b.destroy.assert_called_once()


@pytest.mark.parametrize('platform', ['linux', 'darwin'])
@pytest.mark.parametrize('preference', ['qt', 'missing', 'kde'])
def test_qt_system_frame_on_preference_or_missing_adapter(monkeypatch, platform, preference):
    monkeypatch.setattr(gui_unix, 'sys', Obj(platform=platform))
    monkeypatch.delenv('PYWEBVIEW_GUI', raising=False)
    monkeypatch.delenv('KDE_FULL_SESSION', raising=False)
    if preference == 'qt':
        monkeypatch.setenv('PYWEBVIEW_GUI', 'QT')
    if preference == 'kde':
        monkeypatch.setenv('KDE_FULL_SESSION', 'true')
    platforms = Obj(qt=Obj())
    if preference != 'missing':
        platforms.gtk = platforms.cocoa = Mock()
    monkeypatch.setitem(sys.modules, 'webview.platforms', platforms)
    api = Obj(_group=Obj(frameless=True), _native=Obj(frameless=True))
    win = Obj(frameless=True, _js_api=api)
    view = Obj(windows=[win], start=Mock())
    gui_unix.start_webkit(view, None)
    view.start.assert_called_once_with(None, gui='qt', private_mode=True)
    assert not win.frameless and not api._native.frameless and not api._group.frameless


def test_qt_profile_shared_until_exit_and_never_restart_failed_loop(monkeypatch):
    monkeypatch.setenv('PYWEBVIEW_GUI', 'qt')
    factory = Mock()
    qt = Obj(QWebEngineProfile=factory)
    monkeypatch.setitem(sys.modules, 'webview.platforms', Obj(qt=qt))

    def start(connect, **options):
        assert qt.QWebEngineProfile() is qt.QWebEngineProfile()
        factory.assert_called_once_with()
        raise ImportError('after start')

    view = Obj(windows=[], start=Mock(side_effect=start))
    with pytest.raises(ImportError, match='after start'):
        gui_unix.start_webkit(view, None)
    view.start.assert_called_once()
    assert qt.QWebEngineProfile is factory


def test_gtk_shared_ephemeral_context_restored_after_loop(monkeypatch):
    monkeypatch.setenv('PYWEBVIEW_GUI', 'gtk')
    kit = Mock()
    backend = Obj(webkit=kit)
    monkeypatch.setitem(sys.modules, 'webview.platforms', Obj(gtk=backend))
    monkeypatch.setattr(gui_unix, 'sys', Obj(platform='linux'))

    def start(connect, **options):
        assert options == dict(gui='gtk', private_mode=True)
        context = backend.webkit.WebContext.new_ephemeral()
        assert context is backend.webkit.WebContext.new_ephemeral()
        kit.WebContext.new_ephemeral.assert_called_once()

    gui_unix.start_webkit(Obj(start=start), None)
    assert backend.webkit is kit
