"""同一 GUI 循环中模拟 pywebview，各窗口分别导航和确认关闭。"""
from types import SimpleNamespace
from threading import Event
from unittest.mock import Mock

import pytest

from gui_windows import DesktopWindows
from gui_native import edge_hit


def test_localized_startup_and_failure_controls_match_workspace():
    from html import escape
    import json
    from pathlib import Path
    from gui_native import framed_html
    from launcher_locale import MESSAGES, startup_html, failure_html

    locales = Path(__file__).resolve().parents[1] / 'web/src/i18n/locales'
    assert set(MESSAGES) == {'zh-Hans'} | {path.stem for path in locales.glob('*.json')}
    for code, labels in MESSAGES.items():
        source = ({} if code == 'zh-Hans' else
                  json.loads((locales / f'{code}.json').read_text('utf8')))
        def translated(key):
            return key if code == 'zh-Hans' else source[key]
        expected = {'minimize': translated('最小化'), 'close_window': translated('关闭窗口'),
                    'maximize_restore': translated('最大化') + ' / ' + translated('还原窗口')}
        for key, value in expected.items():
            assert labels.get(key) == value, (code, key)
        for html in (startup_html(code), failure_html(code, 'fixture', 'fixture')):
            framed = framed_html(html, True, labels)
            for value in expected.values():
                assert f'aria-label="{escape(value)}"' in framed, code
            assert framed_html(html, False, labels) == html


class Signal(Event):
    def __init__(self):
        super().__init__()
        self.callbacks = []

    def __iadd__(self, callback):
        self.callbacks.append(callback)
        return self

    def __isub__(self, callback):
        self.callbacks.remove(callback)
        return self

    def fire(self):
        self.set()
        return all(cb() is not False for cb in self.callbacks)


class Window:
    native = None

    def __init__(self, **options):
        self.options = options
        self.api = options['js_api']
        self.events = SimpleNamespace(**{key: Signal() for key in
            'before_load loaded closing closed maximized restored minimized shown before_show'.split()})
        self.events.loaded.set()
        self.events.shown.set()
        self.url = None
        self.dom = Mock()
        self.run_js = Mock()
        self.evaluate_js = Mock(return_value={})
        self.create_file_dialog = Mock()
        self.set_title = Mock()
        self.show = Mock()

    def get_current_url(self):
        return self.url

    def load_url(self, url):
        self.url = url
        self.events.before_load.fire()
        self.events.loaded.fire()

    def minimize(self):
        self.events.minimized.fire()

    def maximize(self):
        self.events.maximized.fire()

    def restore(self):
        self.events.restored.fire()

    def destroy(self):
        if self.events.closing.fire():
            self.events.closed.fire()


@pytest.fixture
def desktop(monkeypatch):
    monkeypatch.delenv('RT_NATIVE_FRAME', raising=False)
    made = []

    def create_window(title, **options):
        made.append(Window(**options))
        return made[-1]

    view = SimpleNamespace(create_window=create_window, OPEN_DIALOG=1, FOLDER_DIALOG=2, settings={})
    group = DesktopWindows(view, 'en', lambda port: True)
    first = group.create()
    group.connected(8790)
    first.api.window_info()
    return group, made


def test_split_close_first_then_split_again(desktop):
    group, made = desktop
    first, = made
    assert first.options['frameless'] and not first.options['easy_drag']
    assert first.options['text_select'] and first.options['min_size'][0] <= 900
    assert first.api.open_workspace('Ab_-12')
    child = made[1]
    assert child.url == 'http://127.0.0.1:8790/#transfer=Ab_-12'
    info = child.api.window_info()
    assert info['frameless'] and not info['maximized'] and not info['primary']
    assert isinstance(info['id'], str) and info['id'] != first.api.window_info()['id']
    child.api.window_action('toggle_maximize')
    assert child.api.window_info()['maximized'] and not first.api.window_info()['maximized']
    child.api.window_action('toggle_maximize')
    assert not child.api.window_info()['maximized']
    child.api.window_action('minimize')
    assert child.events.minimized.is_set()
    child.api.window_action('focus')
    child.show.assert_called_once()
    assert not child.api.window_action('destroy')
    first.destroy()
    assert not first.events.closed.is_set()
    assert any('rt-window-closing' in call.args[0] for call in first.run_js.call_args_list)
    first.api.close_window()
    assert first.events.closed.is_set() and not child.events.closed.is_set()
    assert not first.api.open_workspace('old')
    assert child.api.open_workspace('again')
    assert made[2].url.endswith('/#transfer=again')
    child.api.window_action('close')
    assert not child.events.closed.is_set()
    child.api.close_window()
    made[2].destroy()
    assert group.stopped.is_set()


def test_native_picker_reports_identity_failure_and_rejects_network_path(desktop, tmp_path):
    group, (first,) = desktop
    group.probe(None)
    key = 'b' * 32
    assert first.api.pick_package(key, True) == {'error': 'unavailable'}
    first.create_file_dialog.assert_not_called()
    group.probe(8790)
    path = tmp_path / 'package.zip'
    path.write_bytes(b'demo')
    first.create_file_dialog.side_effect = [None, ['//remote/test.zip'], [str(path)]]
    assert first.api.pick_package(key, False) is None
    assert first.api.pick_package(key, False) == {'error': 'invalid'}
    result = first.api.pick_package(key, False)
    assert first.api.claim_package(result['ticket'], key, result['paths'])


def test_no_process_wide_drop_listener(desktop):
    group, (first,) = desktop
    second = group.create('other')
    for win in (first, second):
        win.api.enable_package_drop()
        win.dom.document.on.assert_not_called()


def test_reconnect_busy_retries_cancel_waits_and_manual_close_is_distinct(desktop):
    group, (first,) = desktop
    api = first.api
    group.probe(9001)
    token = api._reconnect_token
    assert token and api.reconnect_reply(token, 'busy')
    group.probe(9001)
    assert first.run_js.call_count == 2
    assert not api.reconnect_reply(token, 'confirm')
    assert api.reconnect_reply(api._reconnect_token, 'cancel')
    for _ in range(15):
        group.probe(9001)
    assert first.run_js.call_count == 2 and not api._current()
    assert api.window_action('close')
    assert '"reason": "close"' in first.run_js.call_args.args[0]
    api.close_window('close')
    assert first.events.closed.is_set() and '8790' in first.url


def test_reconnect_retry_after_cancellation_rechecks_destination(desktop):
    group, (first,) = desktop
    api = first.api
    group.probe(9001)
    token = api._reconnect_token
    assert api.reconnect_reply(token, 'cancel')
    assert api.reconnect_reply(token, 'retry')
    assert first.run_js.call_count == 2
    token = api._reconnect_token
    group.probe(9002)
    assert not api.reconnect_reply(token, 'confirm')
    assert api.reconnect_reply(api._reconnect_token, 'confirm')
    assert api._current() and first.url.endswith(':9002/')


@pytest.mark.parametrize('failure', ['identity', 'snapshot'])
def test_reconnect_reauthorizes_after_failure_before_snapshot(desktop, failure):
    group, (first,) = desktop
    api = first.api
    group.probe(9011)
    first_token = api._reconnect_token
    group.verify = lambda port: failure != 'identity'
    first.evaluate_js.return_value = None
    assert api.reconnect_reply(first_token, 'confirm') is False
    assert not api._reconnect_approved and api._storage is None
    assert first.url.endswith(':8790/')
    group.verify = lambda port: True
    first.evaluate_js.side_effect = [{'rt.draft.example':'new edit'}, True]
    group.probe(9011)
    assert first.run_js.call_count == 2 and first.url.endswith(':8790/')
    assert api._reconnect_token and api._reconnect_token != first_token
    assert not api.reconnect_reply(first_token, 'confirm')
    assert api.reconnect_reply(api._reconnect_token, 'confirm')
    assert 'new edit' in first.evaluate_js.call_args.args[0]
    assert first.url.endswith(':9011/')


def test_reconnect_lost_event_gets_new_token_but_cancel_stays_cancelled(desktop, monkeypatch):
    import gui_windows
    now = 1.
    monkeypatch.setattr(gui_windows, 'monotonic', lambda: now)
    group, (first,) = desktop
    api = first.api
    group.probe(9011)
    lost = api._reconnect_token
    now += 2
    group.probe(9011)
    assert first.run_js.call_count == 1
    now += 31
    group.probe(9011)
    assert first.run_js.call_count == 2
    assert lost != api._reconnect_token and not api.reconnect_reply(lost, 'confirm')
    assert api.reconnect_reply(api._reconnect_token, 'cancel')
    now += 600
    group.probe(9011)
    assert first.run_js.call_count == 2
    assert not api._current() and first.url.endswith(':8790/')


def test_same_port_newer_process_rejects_stale_approval(desktop):
    group, (first,) = desktop
    group._instance = first.api._instance = ('root', 'old')
    group._identity = Mock(return_value=('root', 'new'))
    group.probe(8790)
    token = first.api._reconnect_token
    group._identity.return_value = ('root', 'newer')
    group.probe(8790)
    assert not first.api.reconnect_reply(token, 'confirm')
    assert first.api._instance == ('root', 'old')
    assert first.api.reconnect_reply(first.api._reconnect_token, 'confirm')
    assert first.api._instance == ('root', 'newer')


@pytest.fixture
def native_drop(monkeypatch):
    import json
    import gui_packages
    import gui_windows

    monkeypatch.setattr(gui_packages, 'sys', SimpleNamespace(platform='win32'))
    class CoreWebView2File:
        def __init__(self, path):
            self.Path = path

    class Worker:
        def __init__(self, *, target, daemon):
            self.start = target

    monkeypatch.setattr(gui_windows, 'threading', SimpleNamespace(
        Thread=Worker, Lock=gui_windows.threading.Lock, Event=Event))

    def attach(win):
        signal = Signal()
        # 此模拟仅提供 WebMessageReceived，重载时不安装 WinForms 标题栏。
        monkeypatch.setattr(win.api._native, 'document', Mock())
        win.native = SimpleNamespace(webview=SimpleNamespace(WebMessageReceived=signal))
        channel = win.api.enable_package_drop()
        assert channel and win.api.enable_package_drop() == channel
        callback, = signal.callbacks

        def send(event, paths=(), source=None, node=channel):
            payload = json.dumps(dict(nodeId=node, event=event))
            args = SimpleNamespace(Source=source or win.url,
                get_WebMessageAsJson=lambda: json.dumps(['pywebviewEventHandler', payload, 'rt-package-drop']),
                get_AdditionalObjects=lambda: [CoreWebView2File(p) for p in paths])
            callback(None, args)

        return send

    return attach


def test_identical_metadata_uses_only_files_attached_to_that_window_event(desktop, tmp_path, native_drop):
    import os
    import re
    group, (first,) = desktop
    second = group.create('other')
    native_drop(first)
    receive = native_drop(second)
    a, b = [tmp_path / folder / 'same.zip' for folder in ('a', 'b')]
    for path in (a, b):
        path.parent.mkdir()
        path.write_bytes(path.parent.name.encode())
        os.utime(path, (1700000000, 1700000000))
    item = dict(name=a.name, size=1, lastModified=1700000000000, pywebviewFullPath=str(a))
    event = dict(rtPackageId='d' * 32, dataTransfer=dict(files=[item]))
    receive(event)
    receive(event, [a, b])
    receive(event, [a], node=first.api.enable_package_drop())
    receive(event, [a], source='http://127.0.0.1:8790.invalid/')
    second.run_js.assert_not_called()
    receive(event, [b])
    ticket = re.search(r'"ticket": "([a-f0-9]{64})"', second.run_js.call_args.args[0])[1]
    assert not first.api.claim_package(ticket, 'd' * 32, [str(b)])
    assert second.api.claim_package(ticket, 'd' * 32, [str(b)])
    second.destroy()
    assert not second.native.webview.WebMessageReceived.callbacks


def test_isolated_file_selection_and_drop(desktop, native_drop):
    _, (first,) = desktop
    receive = native_drop(first)
    first.create_file_dialog.return_value = ('demo.zip',)
    assert first.api.pick_directory() == 'demo.zip'
    assert first.api.pick_zip() == 'demo.zip'
    assert first.api.pick_game_files() == ['demo.zip']

    def reload(*args, **kwargs):
        first.load_url(first.url)
        return ['stale.zip']

    first.create_file_dialog.side_effect = reload
    assert first.api.pick_game_files() == []
    receive({'rtPackageId': 'demo'})
    first.load_url('http://127.0.0.1:8790.invalid/')
    first.create_file_dialog.reset_mock()
    assert first.api.pick_zip() is None
    first.create_file_dialog.assert_not_called()
    assert not first.api.open_workspace('demo')


def test_port_migration_needs_individual_confirmation(desktop):
    group, made = desktop
    first, = made
    assert first.api.open_workspace('secret')
    child = made[1]
    child.api.window_info()
    for _ in range(4):
        group.probe(None)
    for win in made:
        assert sum('rt-server-lost' in c.args[0] for c in win.run_js.call_args_list) == 1
    group.probe(9031)
    assert not child.api.open_workspace('stale')
    assert all('8790' in win.url for win in made)
    first.api.close_window()
    assert first.url == 'http://127.0.0.1:9031/' and '8790' in child.url
    child.api.close_window()
    assert child.url == first.url
    assert all(not win.events.closed.is_set() for win in made)


def test_invalid_transfer_or_creation_failure_keeps_source(desktop):
    group, (first,) = desktop
    for invalid in ('', None, 'a&b', '#other', '../', 'https://other', 'x' * 5000):
        assert not first.api.open_workspace(invalid)
    group.view.create_window = Mock(side_effect=RuntimeError('failed'))
    assert not first.api.open_workspace('valid')
    assert not first.events.closed.is_set()


def test_frame_escape_hatch(monkeypatch, desktop):
    group, made = desktop
    monkeypatch.setenv('RT_NATIVE_FRAME', '1')
    window = DesktopWindows(group.view, 'en', lambda port: True).create()
    assert not window.options['frameless']
    window.destroy()
    assert window.events.closed.is_set()


@pytest.mark.parametrize('x,y,expected', [
    (-1920, -100, 13), (-1000, -100, 12), (-1, -100, 14), (-1, 20, 11),
    (-1, 899, 17), (-900, 899, 15), (-1920, 899, 16), (-1920, 0, 10),
    (-100, 1, 1), (-1912, 0, 10),
])
def test_resize_hit_negative_screen_and_dpi(x, y, expected):
    assert edge_hit((x, y), (-1920, -100, 0, 900), 144) == expected


def test_tray_targets_last_active_and_protects_both_windows(desktop):
    group, made = desktop
    first, = made
    first.api.open_workspace('new')
    second = made[1]
    second.api.window_info()
    first.api.window_action('focus')
    group.control([b'focus\n', b'close\n'])
    assert first.show.call_count == 2
    second.show.assert_not_called()
    for win in made:
        assert not win.events.closed.is_set()
        assert 'rt-window-closing' in win.run_js.call_args.args[0]


def test_reconnect_carries_only_window_local_layout_and_drafts(desktop):
    group, (first,) = desktop
    first.evaluate_js = Mock(side_effect=[
        {'rt.workspace.layout': '[]', 'rt.draft.demo.page': 'sample', 'unrelated': 'skip',
         'rt.workspace.incoming': 'pending', 'rt.workspace.group': 'current',
         'rt.workspace.unknown': 'ignore'}, True,
    ])
    group.probe(9055)
    first.api.close_window()
    assert first.url == 'http://127.0.0.1:9055/'
    restore = first.evaluate_js.call_args.args[0]
    assert 'sample' in restore and 'skip' not in restore and '9055' in restore
    assert 'pending' in restore and 'current' in restore and 'ignore' not in restore


def test_lost_service_never_bypasses_close_guard(desktop):
    group, (first,) = desktop
    for _ in range(31):
        group.probe(None)
    assert not first.events.closed.is_set() and not first.api.open_workspace('lost')
    assert 'rt-window-closing' in first.run_js.call_args.args[0]
    group.probe(8790)
    assert 'rt-server-restored' in first.run_js.call_args.args[0]
    assert first.api.open_workspace('back')


def test_reconnect_rechecks_service_before_injecting_and_retries(desktop):
    group, (first,) = desktop
    first.evaluate_js = Mock(side_effect=[{'rt.draft.demo.page': 'sample'}, True])
    group.verify = Mock(side_effect=[True, False, True, True])
    group.probe(9055)
    first.api.close_window()
    assert first.evaluate_js.call_count == 1
    recovered = Event()
    first.events.loaded += lambda: recovered.set() if first.url == 'http://127.0.0.1:9055/' else None
    group.probe(9055)
    assert recovered.wait(2)
    assert 'sample' in first.evaluate_js.call_args.args[0]


def test_failed_migration_allows_explicit_native_close(desktop):
    group, (first,) = desktop
    group.verify = lambda port: False
    first.localization = {'global.quitConfirmation': 'quit?'}
    first.create_confirmation_dialog = Mock(return_value=True)
    group.probe(9055)
    first.api.close_window()
    assert not first.events.closed.is_set()
    first.destroy()
    assert first.events.closed.wait(2)
    first.create_confirmation_dialog.assert_called_once()


def test_drop_callback_expires_on_reload_even_at_same_origin(desktop, tmp_path, native_drop):
    _, (first,) = desktop
    file = tmp_path / 'demo.apk'
    file.write_bytes(b'demo')
    event = dict(rtPackageId='d' * 32, dataTransfer=dict(files=[dict(
        name=file.name, size=4, lastModified=file.stat().st_mtime_ns // 1_000_000,
        pywebviewFullPath=str(file))]))
    receive = native_drop(first)
    receive(event, [file])
    assert 'rt-package-drop' in first.run_js.call_args.args[0]
    import re
    ticket = re.search(r'"ticket": "([a-f0-9]{64})"', first.run_js.call_args.args[0])[1]
    assert first.api.claim_package(ticket, 'd' * 32, [str(file)])
    assert not first.api.claim_package(ticket, 'd' * 32, [str(file)])
    receive(event, [file])
    old = re.search(r'"ticket": "([a-f0-9]{64})"', first.run_js.call_args.args[0])[1]
    first.load_url(first.url)
    assert first.api.enable_package_drop()
    assert not first.api.claim_package(old, 'd' * 32, [str(file)])
    first.run_js.reset_mock()
    receive(event, [file])
    first.run_js.assert_not_called()


def test_external_openers_only_for_local_page(desktop, monkeypatch, tmp_path):
    import gui_windows
    _, (first,) = desktop
    browser = Mock()
    folder = Mock()
    monkeypatch.setattr(gui_windows.webbrowser, 'open', browser)
    monkeypatch.setattr(gui_windows.os, 'startfile', folder, raising=False)
    monkeypatch.setattr(gui_windows.subprocess, 'Popen', folder)
    first.api.open_url('file:///invalid')
    first.api.open_folder('//invalid/path')
    first.api.open_folder(str(tmp_path / 'missing'))
    first.api.open_url('https://example.invalid')
    first.api.open_folder(str(tmp_path))
    first.load_url('https://example.invalid/')
    first.api.open_url('https://other.invalid')
    first.api.open_folder(str(tmp_path))
    browser.assert_called_once_with('https://example.invalid')
    assert folder.call_count == 1


def test_native_home_follows_focus_not_creation_order(desktop):
    group, made = desktop
    first, = made
    assert first.api.open_workspace('b') and first.api.open_workspace('c')
    _, b, c = made
    b.api.window_info()
    c.api.window_info()
    b.api.window_action('focus')
    first.destroy()
    assert first.api.window_info()['primary']
    first.api.close_window()
    assert b.api.window_info()['primary']
    assert not c.api.window_info()['primary']
    assert c.api.window_info()['homeSlot'] == b.api.window_info()['slot']
    assert 'rt-window-state' in c.run_js.call_args.args[0]
    assert c.api.window_action('focus_home')
    assert b.show.call_count == 2
    c.load_url('https://example.invalid/')
    assert not c.api.window_action('focus_home')
    assert not group.stopped.is_set()


def test_draft_profile_is_local_private_and_port_independent(desktop, tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import re
    group, (first,) = desktop
    with ThreadPoolExecutor(8) as pool:
        keys = list(pool.map(lambda _: first.api.draft_profile(), range(24)))
    assert re.fullmatch('[a-f0-9]{64}', keys[0]) and len(set(keys)) == 1
    assert list((tmp_path / 'data').rglob('draft-profile'))
    group.probe(9000)
    assert first.api.draft_profile() is None
    other = DesktopWindows(group.view, 'en', lambda port: True)
    child = other.create()
    assert child.api.draft_profile() is None
    other.connected(9090)
    assert child.api.draft_profile() == keys[0]
    child.load_url('http://127.0.0.1:9090.invalid/')
    assert child.api.draft_profile() is None
    monkeypatch.setenv('RT_HOME', str(tmp_path / 'different'))
    another = DesktopWindows(group.view, 'en', lambda port: True)
    new = another.create()
    another.connected(9090)
    assert new.api.draft_profile() != keys[0]


def test_geometry_survives_close_without_storing_tickets(desktop, tmp_path):
    group, made = desktop
    first, = made
    first.api.open_workspace('secret_handoff_key')
    second = made[1]
    second.api.window_info()
    first.api._native.record((50, 10, 960, 800), (0, 0, 1920, 1080), 96, False)
    second.api._native.record((-1100, 20, 880, 620), (-1920, 0, 1920, 1080), 96, False)
    second.api._native.record((-1920, 0, 1920, 1080), (-1920, 0, 1920, 1080), 96, True)
    first.api.close_window()
    second.api.close_window()
    assert group.stopped.is_set()
    other = DesktopWindows(group.view, 'en', lambda port: True)
    restored = other.create()
    assert restored.options['width'] == 880 and restored.options['height'] == 620
    assert restored.api.window_info()['maximized']
    assert restored.api.window_info()['slot'] == second.api.window_info()['slot']
    layout, = (tmp_path / 'data').rglob('windows.json')
    assert 'secret_handoff_key' not in layout.read_text()
    layout.write_text('bad json')
    assert DesktopWindows(group.view, 'en', lambda port: True).create().options['width'] == 1440


def test_resize_and_clamp_monitor_change():
    from gui_layout import fit
    assert fit((-1920, -90, 960, 700), (-1920, -90, 1920, 1080)) == (-1920, -90, 960, 700)
    assert fit((-1920, -90, 1800, 900), (0, 40, 1024, 700)) == (0, 40, 1024, 700)
    assert fit((4000, 0, 100, 100), (0, 0, 1920, 1080)) == (1200, 0, 720, 480)
    assert fit((0, 0, 960, 800), (0, 0, 1920, 1080), 144) == (0, 0, 960, 800)


def test_same_port_restart_requires_confirmation_and_refuses_wrong_root(desktop):
    base, _ = desktop
    identity = Mock(return_value=('root', 'first'))
    group = DesktopWindows(base.view, 'en', lambda p: True, identity=identity)
    first = group.create()
    group.connected(8790)
    first.api.window_info()
    identity.return_value = ('wrong', 'second')
    group.probe(9010)
    assert not first.api.open_workspace('reject')
    rejected = first.api.draft_profile() is None
    assert rejected and first.api.pick_directory() is None
    first.create_file_dialog.assert_not_called()
    first.run_js.assert_not_called()
    identity.return_value = ('root', 'second')
    group.probe(8790)
    assert 'reconnect' in first.run_js.call_args.args[0]
    assert not first.api.draft_profile()
    identity.return_value = ('wrong', 'second')
    first.api.close_window()
    first.evaluate_js.assert_not_called()
    assert not first.events.closed.is_set()
    identity.return_value = ('root', 'second')
    first.api._reconnect()
    assert first.api.draft_profile()
    first.run_js.reset_mock()
    group.probe(8790)
    first.run_js.assert_not_called()


def test_damaged_subject_is_not_replaced(desktop, tmp_path):
    _, (first,) = desktop
    assert first.api.draft_profile()
    path, = (tmp_path / 'data').rglob('draft-profile')
    path.write_bytes(b'damaged')
    assert first.api.draft_profile() is None
    assert path.read_bytes() == b'damaged'


def test_drag_excludes_stale_and_out_of_bounds_regions(desktop):
    _, (win,) = desktop
    api = win.api
    generation = api._generation
    box = [100, 1, 200, 30]
    api._frame_regions(None, 'rtFrame', [generation, [box, [42, 0, 90, 4000]]])
    assert api._native._drag_rect == tuple(box) and api._native._max_button is None
    win.load_url(win.url)
    api._frame_regions(None, 'rtFrame', [generation, [box, box]])
    assert api._native._drag_rect is None and api._native._max_button is None


def test_native_package_ticket_is_one_use_and_bound_to_document_and_operation(desktop, tmp_path):
    group, (first,) = desktop
    package = tmp_path / 'fixture.zip'
    package.write_bytes(b'abc')
    first.create_file_dialog = Mock(return_value=[str(package)])
    key = 'a' * 32
    paths = [str(package)]

    def issue():
        return first.api.pick_package(key, True)['ticket']

    ticket = issue()
    assert not first.api.claim_package(ticket, 'b' * 32, paths)
    assert not first.api.claim_package(ticket, key, paths)
    ticket = issue()
    assert first.api.claim_package(ticket, key, paths)
    assert not first.api.claim_package(ticket, key, paths)
    ticket = issue()
    package.write_bytes(b'changed')
    assert not first.api.claim_package(ticket, key, paths)
    ticket = issue()
    first.load_url(first.url)
    assert not first.api.claim_package(ticket, key, paths)

def test_package_claim_rejects_other_windows_substitution_and_expiry(desktop, tmp_path, monkeypatch):
    import gui_packages

    _, made = desktop
    first, = made
    assert first.api.open_workspace('other')
    second = made[1]
    second.api.window_info()
    primary = tmp_path / 'main.apk'
    companion = tmp_path / 'asset.rpa'
    primary.write_bytes(b'primary')
    companion.write_bytes(b'companion')
    paths = [str(primary), str(companion)]
    first.create_file_dialog = Mock(return_value=paths)
    key = 'c' * 32

    def issue():
        return first.api.pick_package(key, True)['ticket']

    ticket = issue()
    assert not second.api.claim_package(ticket, key, paths)
    assert first.api.claim_package(ticket, key, paths[:1])
    assert not first.api.claim_package(issue(), key, paths[::-1])
    clock = Mock(monotonic=Mock(return_value=100))
    monkeypatch.setattr(gui_packages, 'time', clock)
    ticket = issue()
    clock.monotonic.return_value = 400
    assert not first.api.claim_package(ticket, key, paths)
    ticket = issue()
    monkeypatch.setattr(gui_packages, '_snapshot', Mock(side_effect=AssertionError('unselected path read')))
    assert not first.api.claim_package(ticket, key, [str(tmp_path / 'other.apk')])


def test_detach_release_overrides_saved_maximized_slot_for_this_open_only(desktop, monkeypatch):
    import gui_windows
    from gui_layout import Placement

    group, made = desktop
    first, = made
    old = Placement((100, 90, 920, 600), (0, 0, 1920, 1080), 96, True)
    group.layout.slots[1] = old
    area = (-2560, -600, 2560, 1380)
    sample = Mock(return_value=((-1720, -300), area, 144, 96))
    monkeypatch.setattr(gui_windows, 'release_position', sample, raising=False)
    assert first.api.open_workspace('release', -1147, -200)
    sample.assert_called_once_with(-1147, -200, None)
    child = made[-1]
    assert not child.api.window_info()['maximized']
    initial = child.api._native.saved
    x, y, w, h = initial.restore([old.area, area], 144)
    assert x < -1720 < x + 400 and y < -300 < y + 65
    assert (w, h) == (1380, 900)
    assert (child.options['x'], child.options['y']) == (x, y)
    assert group.layout.slots[1] == old
    child.api.close_window()
    assert first.api.open_workspace('button')
    assert made[-1].api.window_info()['maximized']
    assert 'x' not in made[-1].options and 'y' not in made[-1].options
    assert sample.call_count == 1


def test_tab_preview_lifetime_and_position(desktop, monkeypatch):
    import gui_windows
    from gui_drop import preview_bounds

    group, made = desktop
    first, = made
    show = Mock()
    monkeypatch.setattr(gui_windows, 'show_tab_preview', show)
    monkeypatch.setattr(gui_windows, 'sys', SimpleNamespace(platform='win32'))
    api = first.api
    import base64
    import io
    from PIL import Image

    buf = io.BytesIO()
    image = Image.new('RGBA', (156, 38), (42, 76, 242, 255))
    image.putpixel((0, 0), (255, 128, 0, 128))
    image.save(buf, format='PNG')
    png = 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()
    for bad in ('sample', png[:34], png + '!', 'data:image/png;base64,AAAA'):
        api.tab_preview('bad', bad, [28, 11, 156, 38])
    api.tab_preview('wrong', png, [28, 11, 155, 38])
    show.assert_not_called()
    api.tab_preview('a', png, [28, 11, 156, 38])
    assert show.call_args.args[1][:8] == bytes([0, 64, 128, 128, 242, 76, 42, 255])
    active = show.call_args.args[-1]
    assert active()
    assert preview_bounds((50, 10, 1100, 800), (78, 100), [28, 11, 156, 38]) is None
    assert preview_bounds((50, 10, 1100, 800), (-992, 101), [28, 11, 156, 38]) == (-1020, 90, 156, 38)
    api.tab_preview('old', '', [])
    assert active()
    api.tab_preview('a', '', [])
    assert not active()
    api.tab_preview('b', png, [0, 0, 156, 38])
    active = show.call_args.args[-1]
    assert active()
    api._before_load()
    assert not active()
    for dims in ([28, 12, 20000, 31], [1], ['a'] * 4, [False, 3, 100, 20], [40, 1, 30, 20]):
        api.tab_preview('c', png, dims)
    first.url = 'https://example.invalid/'
    api.tab_preview('d', png, [18, 12, 156, 38])
    assert show.call_count == 2
    api._window.url = group._origin + '/'
    api.tab_preview('touch', png, [28, 11, 156, 38], [-60, 120])
    position = show.call_args.kwargs['contact']
    assert position() == (-60, 120)
    api.tab_preview_move('touch', -120, 10)
    api.tab_preview_move('other', 11, 22)
    api.tab_preview_move('touch', float('nan'), 11)
    assert position() == (-120, 10)
    api.tab_preview('touch', '', [])
    assert not show.call_args.args[-1]()


def test_preview_shows_immediately_and_moves_only_on_change(monkeypatch):
    import gui_drop
    import sys

    user = Mock()
    user.GetAsyncKeyState.return_value = 0x8000
    user.CreateWindowExW.return_value = 42
    pos = [800, 90]

    def cursor(ptr):
        ptr._obj.x, ptr._obj.y = pos
        return True

    def bounds(_, ptr):
        ptr._obj.right, ptr._obj.bottom = 600, 400
        return True

    user.GetCursorPos.side_effect = cursor
    user.GetWindowRect.side_effect = bounds
    timer = Mock(Tick=Signal())
    monkeypatch.setitem(sys.modules, 'System', SimpleNamespace(Action=lambda f: f))
    monkeypatch.setitem(sys.modules, 'System.Windows.Forms', SimpleNamespace(Timer=lambda: timer))
    monkeypatch.setattr(gui_drop.ct, 'WinDLL', lambda _: user, raising=False)
    paint = Mock(return_value=True)
    monkeypatch.setattr(gui_drop, '_paint_tab', paint)
    form = SimpleNamespace(BeginInvoke=lambda f: f(), IsDisposed=False, webview=Mock())
    form.webview.Handle.ToInt64.return_value = 101
    gui_drop.show_tab_preview(form, b'', [20, 10, 100, 30], lambda: True, token='example')
    assert user.SetWindowPos.call_args.args[2:] == (780, 80, 100, 30, 0x50)
    timer.Tick.fire()
    user.SetWindowPos.assert_called_once()
    pos[0] += 10
    timer.Tick.fire()
    assert user.SetWindowPos.call_args.args[2:] == (790, 80, 100, 30, 0x15)
    pos[0] = 200
    timer.Tick.fire()
    timer.Tick.fire()
    user.ShowWindow.assert_called_once()
    pos[0] = 800
    timer.Tick.fire()
    assert user.SetWindowPos.call_args.args[-1] == 0x50
    paint.assert_called_once()
    user.GetAsyncKeyState.return_value = 0
    timer.Tick.fire()
    timer.Dispose.assert_called_once()
    user.DestroyWindow.assert_called_once()

    # 即使鼠标已经松开、光标位于另一屏，也要以手指相对 WebView 的位置绘制。
    user.GetCursorPos.reset_mock()
    timer = Mock(Tick=Signal())
    contact = [-100, 90]
    gui_drop.show_tab_preview(form, b'', [20, 10, 100, 30], lambda: bool(contact),
                              token='touch', contact=lambda: contact)
    assert user.SetWindowPos.call_args.args[2:] == (-120, 80, 100, 30, 0x50)
    contact[0] = -120
    timer.Tick.fire()
    assert user.SetWindowPos.call_args.args[2:] == (-140, 80, 100, 30, 0x15)
    user.GetCursorPos.assert_not_called()
    contact.clear()
    timer.Tick.fire()
    timer.Dispose.assert_called_once()


def test_move_and_hide_only_the_detached_source(desktop, monkeypatch):
    import gui_windows
    group, made = desktop
    home, = made
    peer = group.create('peer')
    peer.hide = Mock()
    peer.native = Mock()
    monkeypatch.setattr(gui_windows, 'sys', SimpleNamespace(platform='win32'))
    move = Mock(return_value=True)
    monkeypatch.setattr(gui_windows, 'move_tab_window', move)
    assert not home.api.move_tab_window(0, 0, 2, 4)
    assert not peer.api.move_tab_window(1, 2, -1, 1)
    assert peer.api.move_tab_window(-500, 200, 120, 16)
    move.assert_called_once_with(peer.native, -500, 200, 120, 16)
    assert not home.api.window_action('hide_for_transfer')
    assert peer.api.window_action('hide_for_transfer')
    peer.hide.assert_called_once()
    assert not peer.events.closed.is_set()
    assert peer.api.window_action('restore_transfer')
    peer.show.assert_called_once()
    assert peer.api.window_action('restore_transfer')
    peer.show.assert_called_once()


def test_drop_only_hits_current_peer_window(desktop, monkeypatch):
    import gui_windows

    group, made = desktop
    first, = made
    assert first.api.open_workspace('peer')
    peer = made[-1]
    peer_id = peer.api.window_info()['id']
    monkeypatch.setattr(gui_windows, 'sys', SimpleNamespace(platform='win32'))
    hit = Mock()
    monkeypatch.setattr(gui_windows, 'tab_window_at_release', hit)
    first.native, peer.native = object(), object()
    hit.return_value = ((-600, 230), peer.native)
    assert first.api.workspace_drop_target() == peer_id
    hit.return_value = ((-600, 230), first.native)
    assert first.api.workspace_drop_target() == ''
    hit.return_value = ((-600, 230), object())
    assert first.api.workspace_drop_target() == ''
    hit.return_value = ((-600, 230), peer.native)
    peer.url = 'https://example.invalid/'
    assert first.api.workspace_drop_target() == ''
    peer.url = first.url
    group.probe(None)
    assert first.api.workspace_drop_target() == ''
    group.probe(8790)
    peer.api.close_window()
    assert first.api.workspace_drop_target() == ''


def test_touch_drop_uses_scaled_release_even_when_mouse_is_elsewhere(desktop, monkeypatch):
    import gui_drop
    import gui_windows

    _, made = desktop
    first, = made
    assert first.api.open_workspace('peer')
    peer = made[-1]
    peer_id = peer.api.window_info()['id']
    first.native, peer.native = object(), object()
    for module in (gui_drop, gui_windows):
        monkeypatch.setattr(module, 'sys', SimpleNamespace(platform='win32'))
    screens = [
        gui_drop.Monitor((0, 0, 2880, 1800), (0, 0, 2880, 1740), 144),
        gui_drop.Monitor((-2400, 0, 2400, 1500), (-2400, 0, 2400, 1450), 120),
    ]
    user = Mock()
    monkeypatch.setattr(gui_drop.ct, 'WinDLL', lambda *_: user, raising=False)
    monkeypatch.setattr(gui_drop, '_monitors', lambda _: screens)

    def hit(_user, forms, pos):
        assert forms == [peer.native]
        return peer.native if (pos.x, pos.y) == (-1000, 250) else None

    monkeypatch.setattr(gui_drop, '_hit', hit)
    assert first.api.workspace_drop_target(-800, 200) == peer_id
    assert first.api.workspace_drop_target(-800, 400) == ''
    assert first.api.open_workspace('detached', -800, 400)
    assert made[-1].api._native.saved.point == (-1000, 500)
    user.GetCursorPos.assert_not_called()


def test_move_existing_window_uses_grab_offset_and_target_dpi(monkeypatch):
    import gui_drop
    user = Mock()
    monkeypatch.setattr(gui_drop.ct, 'WinDLL', lambda *_: user, raising=False)
    user.IsIconic.return_value = False
    user.IsZoomed.return_value = True
    source = Mock()
    source.Handle.ToInt64.return_value = 1
    monkeypatch.setattr(gui_drop, 'release_position', lambda *_: ((-550, 90), None, 192, 96))
    assert gui_drop.move_tab_window(source, -275, 45, 140, 15)
    user.ShowWindow.assert_called_once()
    assert user.SetWindowPos.call_args.args[2:] == (-830, 60, 0, 0, 0x15)
    user.IsIconic.return_value = True
    assert not gui_drop.move_tab_window(source, -275, 45, 140, 15)
    user.SetWindowPos.assert_called_once()


def test_drop_samples_once_before_persistence_and_never_uses_later_cursor(desktop, monkeypatch):
    import gui_windows
    import gui_drop

    group, made = desktop
    first, = made
    screen = gui_drop.Monitor((-2400, 0, 2400, 1500), (-2400, 0, 2400, 1450), 144)
    hit = Mock(return_value=((-1501, 301), None))
    monkeypatch.setattr(gui_windows, 'sys', SimpleNamespace(platform='win32'))
    monkeypatch.setattr(gui_windows, 'tab_window_at_release', hit)
    monkeypatch.setattr(gui_drop, 'sys', SimpleNamespace(platform='win32'))
    user = Mock()
    user.GetCursorPos.side_effect = AssertionError('不可在保存完成后重读光标')
    monkeypatch.setattr(gui_drop.ct, 'WinDLL', lambda *_: user, raising=False)
    monkeypatch.setattr(gui_drop, '_monitors', lambda _: [screen])
    assert first.api.workspace_drop_target() == ''
    hit.return_value = ((-730, 715), None)
    assert first.api.open_workspace('delayed', -1000, 200)
    assert made[-1].api._native.saved.point == (-1501, 301)
    assert hit.call_count == 1
    assert first.api.open_workspace('without-sample', -1000, 200)
    assert made[-1].api._native.saved.point == (-1500, 300)
    assert first.api.workspace_drop_target() == ''
    assert first.api.open_workspace('other-release', -1000, 200)
    assert made[-1].api._native.saved.point == (-1500, 300)


def test_drop_unknown_platform_uses_browser_geometry(desktop, monkeypatch):
    import gui_windows

    _, (first,) = desktop
    monkeypatch.setattr(gui_windows, 'sys', SimpleNamespace(platform='linux'))
    assert first.api.workspace_drop_target() is None


def test_mixed_dpi_desktop_scales_relative_to_each_screen_and_keeps_release():
    from gui_drop import Monitor, _from_css

    main = Monitor((0, 0, 2880, 1800), (0, 0, 2880, 1740), 144)
    left = Monitor((-2400, 0, 2400, 1500), (-2360, 0, 2360, 1500), 120)
    above = Monitor((0, -2160, 3840, 2160), (0, -2160, 3840, 2120), 192)
    right = Monitor((2880, 0, 1920, 1080), (2880, 40, 1920, 1040), 96)
    screens = [right, above, main, left]
    assert _from_css((-800, 200), screens, None) == ((-1000, 250), left.work, 120, 144)
    assert _from_css((2240, 250), screens, (-111, 50)) == ((3200, 250), right.work, 96, 144)
    assert _from_css((100, -900), screens, None) == ((200, -1800), above.work, 192, 144)
    assert _from_css((0, 0), screens, (-1, -1)) == ((0, 0), main.work, 144, 144)
    assert _from_css((200.5, 300.5), screens, None)[0] == (301, 451)


def test_drop_rechecks_work_area_and_scales_offset_only(monkeypatch):
    import gui_layout
    from gui_layout import DropPlacement

    monkeypatch.setattr(gui_layout, 'sys', SimpleNamespace(platform='win32'))
    area = (-3000, -500, 3000, 1800)
    placement = DropPlacement((-2050, -140), (920, 610), 120, True)
    assert placement.restore([area], 192) == (-2370, -190, 1840, 1220)
    # 从左上副屏移除后必须落在当前可用屏，包含极小工作区。
    assert placement.restore([(30, 40, 600, 400)], 192) == (30, 40, 600, 400)
    edge = DropPlacement((-1, 1350), (920, 610), 96, True)
    assert edge.restore([area]) == (-720, 820, 720, 480)
    assert DropPlacement((-1000, 740), (920, 610), 96, True).restore([area]) == (-1160, 715, 920, 585)


def test_hit_test_uses_real_topmost_webview_and_scaled_bar(monkeypatch):
    import gui_drop

    user = Mock()
    root = 0x1_0000_0123
    view = root + 1
    form = SimpleNamespace(IsHandleCreated=True, IsDisposed=False, Handle=SimpleNamespace(ToInt64=lambda: root),
                           webview=SimpleNamespace(IsHandleCreated=True, Handle=SimpleNamespace(ToInt64=lambda: view)))
    user.WindowFromPoint.return_value = view + 1
    user.GetAncestor.return_value = root
    user.IsChild.return_value = True
    user.GetDpiForWindow.return_value = 144
    cursor = [-1100, -300]

    def get_cursor(ptr):
        ptr._obj.x, ptr._obj.y = cursor
        return True

    def bounds(hwnd, ptr):
        assert hwnd.value == view
        rect = ptr._obj
        rect.left, rect.top, rect.right, rect.bottom = -1200, -300, -200, 380
        return True

    user.GetCursorPos.side_effect = get_cursor
    user.GetWindowRect.side_effect = bounds
    monkeypatch.setattr(gui_drop.ct, 'WinDLL', lambda *_: user, raising=False)
    hit = gui_drop.tab_window_at_release
    assert hit([form]) == ((-1100, -300), form)
    assert hit([form], (-1100, -243))[1] is None
    cursor[1] = -244
    assert hit([form])[1] is form
    cursor[1] = -243
    assert hit([form])[1] is None
    cursor[:] = [-200, -295]
    assert hit([form])[1] is None
    assert hit([form], (-1100, -244))[1] is form
    cursor[:] = [-900, -280]
    user.GetAncestor.return_value = root + 10
    assert hit([form])[1] is None
    user.GetAncestor.return_value = root
    user.IsChild.return_value = False
    assert hit([form])[1] is None
    user.WindowFromPoint.return_value = view
    form.IsDisposed = True
    assert hit([form])[1] is None
    form.IsDisposed = False
    form.webview.IsHandleCreated = False
    assert hit([form])[1] is None
    form.webview.IsHandleCreated = True
    user.WindowFromPoint.return_value = 0
    assert hit([form]) == (tuple(cursor), None)
    user.WindowFromPoint.return_value = view
    user.GetWindowRect.side_effect = lambda *_: False
    assert hit([form])[1] is None
    user.GetWindowRect.side_effect = OSError()
    assert hit([form]) == (tuple(cursor), None)
    user.GetCursorPos.side_effect = None
    user.GetCursorPos.return_value = False
    assert hit([form]) == (None, None)


def test_drop_coordinate_validation_and_document_scope(desktop, monkeypatch):
    import gui_windows

    group, made = desktop
    first, = made
    monkeypatch.setattr(gui_windows, 'sys', SimpleNamespace(platform='win32'))
    hit = Mock(return_value=((500, 300), None))
    monkeypatch.setattr(gui_windows, 'tab_window_at_release', hit)
    for args in [(0,), (None, 2), (False, True), ('1', 2), (float('nan'), 0), (1, float('inf')), (1, 2**63)]:
        assert first.api.workspace_drop_target(*args) == ''
        assert not first.api.open_workspace('bad', *args)
    hit.assert_not_called()
    assert len(made) == 1
    position = Mock(return_value=((0, 0), (0, 0, 1280, 720), 96, 96))
    monkeypatch.setattr(gui_windows, 'release_position', position)
    first.api.workspace_drop_target()
    first.load_url(first.url)
    assert first.api.open_workspace('after-reload', 0, 0)
    position.assert_called_once_with(0, 0, None)
    assert (made[-1].options['x'], made[-1].options['y']) == (0, 0)


def test_drop_follows_bottom_aligned_screen_and_negative_vertical_offset():
    from gui_drop import Monitor, _from_css

    main = Monitor((0, 0, 2880, 1800), (0, 0, 2880, 1740), 144)
    # 物理底边对齐。副屏在逻辑桌面的上沿是 1200 - 1080，不是 720 / 1.5。
    right = Monitor((2880, 720, 1920, 1080), (2880, 720, 1920, 1040), 96)
    assert _from_css((2200, 270), [main, right], None)[0] == (3160, 870)
    left = Monitor((-2560, -600, 2560, 1400), (-2560, -600, 2560, 1360), 192)
    # 负偏移时按两屏相交的末端定位。逻辑上沿约为 800 / 1.5 - 700。
    assert _from_css((-600, -67), [main, left], (-1200, -400))[0] == (-1200, -400)


def test_drop_cocoa_flips_screen_y_and_gtk_keeps_signed_coordinates(monkeypatch):
    import gui_layout
    import sys
    from gui_layout import DropPlacement

    frame = SimpleNamespace(size=SimpleNamespace(height=1080))
    screen = SimpleNamespace(frame=lambda: frame)
    monkeypatch.setitem(sys.modules, 'AppKit', SimpleNamespace(NSScreen=SimpleNamespace(screens=lambda: [screen])))
    monkeypatch.setattr(gui_layout, 'sys', SimpleNamespace(platform='darwin'))
    placement = DropPlacement((-900, 200), (900, 600), 96, True)
    work = [(-1920, 0, 1920, 1040), (0, 0, 1920, 1040)]
    assert placement.restore(work) == (-1060, 305, 900, 600)
    monkeypatch.setattr(gui_layout, 'sys', SimpleNamespace(platform='linux'))
    assert placement.restore(work) == (-1060, 175, 900, 600)


def test_native_monitor_enumeration_retains_target_work_area_at_inner_taskbar(desktop, monkeypatch):
    import ctypes
    import gui_drop
    import gui_layout

    # 主屏 150%，副屏 100%，副屏在左边缘放置任务栏。
    main = (0, 0, 2880, 1800)
    secondary = (2880, 0, 4800, 1080)
    data = {1: (main, (0, 0, 2880, 1740), 144), 2: (secondary, (2960, 0, 4800, 1080), 96)}

    def enumerate_monitors(_dc, _clip, cb, _data):
        for handle in (2, 1):
            assert cb(handle, None, None, 0)
        return True

    def info(handle, ptr):
        bounds, work, _ = data[handle.value]
        row = ptr._obj
        assert row.size == ctypes.sizeof(row)
        row.bounds = gui_drop.wt.RECT(*bounds)
        row.work = gui_drop.wt.RECT(*work)
        return True

    def monitor_dpi(handle, kind, x, y):
        assert kind == 0
        x._obj.value = y._obj.value = data[handle.value][2]
        return 0

    user = SimpleNamespace(EnumDisplayMonitors=enumerate_monitors, GetMonitorInfoW=info)
    libraries = {'user32': user, 'shcore': SimpleNamespace(GetDpiForMonitor=monitor_dpi)}
    monkeypatch.setattr(gui_drop, 'sys', SimpleNamespace(platform='win32'))
    monkeypatch.setattr(gui_layout, 'sys', SimpleNamespace(platform='win32'))
    monkeypatch.setattr(ctypes, 'WinDLL', libraries.__getitem__, raising=False)
    monkeypatch.setattr(ctypes, 'WINFUNCTYPE', ctypes.CFUNCTYPE, raising=False)
    group, made = desktop
    assert made[0].api.open_workspace('taskbar', 1922, 160)
    child = made[-1]
    assert child.options['x'] == round(2960 / 1.5)
    areas = [(0, 0, 2880, 1740), (2960, 0, 1840, 1080)]
    placement = child.api._native.saved
    assert placement.restore(areas) == (2960, 135, 1440, 900)
    assert placement.restore(areas[:1]) == (2160, 135, 720, 900)


def test_release_when_monitor_query_fails_uses_saved_sample_or_css(desktop, monkeypatch):
    import gui_drop

    _, made = desktop
    monkeypatch.setattr(gui_drop, 'sys', SimpleNamespace(platform='win32'))
    monkeypatch.setattr(gui_drop.ct, 'WinDLL', Mock(side_effect=OSError()), raising=False)
    assert gui_drop.release_position(600, 200, (900, 300)) == ((900, 300), None, 96, 96)
    assert made[0].api.open_workspace('fallback', -600, -100)
    assert made[-1].options['x'] == -760 and made[-1].options['y'] == -125
    area = (-1200, -400, 1200, 800)
    assert made[-1].api._native.saved.restore([area]) == (-760, -125, 760, 525)


def test_third_monitor_reached_through_another_screen_and_disconnected_fallback():
    from gui_drop import Monitor, _from_css

    main = Monitor((0, 0, 1920, 1080), (0, 0, 1920, 1040), 96)
    middle = Monitor((1920, -120, 2560, 1440), (1920, -120, 2560, 1400), 120)
    far = Monitor((4480, -120, 1920, 1080), (4480, -120, 1920, 1040), 96)
    assert _from_css((4100, 100), [main, far, middle], None) == ((4612, 76), far.work, 96, 96)
    # 显示器重新枚举时，可能暂时看不到中间一块屏。
    assert _from_css((4612, 76), [main, far], None) == ((4612, 76), far.work, 96, 96)


def test_non_windows_release_never_probes_native_cursor(monkeypatch):
    import gui_drop

    monkeypatch.setattr(gui_drop, 'sys', SimpleNamespace(platform='linux'))
    monkeypatch.setattr(gui_drop.ct, 'WinDLL', Mock(side_effect=AssertionError()), raising=False)
    assert gui_drop.release_position(-750.25, 100.75, None) == ((-750, 101), None, 96, 96)


@pytest.mark.parametrize('left', [0, -1920])
def test_drop_shrinks_to_right_edge_before_moving_on_150_percent_screen(monkeypatch, left):
    import gui_layout
    from gui_layout import DropPlacement, minimum

    monkeypatch.setattr(gui_layout, 'sys', SimpleNamespace(platform='win32'))
    area = (left, 0, 1920, 1040)
    # 默认宽度为 2160 物理像素，窗口按松手点右侧的可用空间收窄。
    for offset, expected in [(540, 1620), (840, 1320), (1200, 960), (1880, 960)]:
        placement = DropPlacement((left + offset, 200), (1440, 900), 144, True)
        x, y, w, h = placement.restore([area], 144)
        assert (x, w) == (left + 1920 - expected, expected)
        assert w >= minimum(area, 144)[0]
        assert (y, h) == (162, 878)
        if offset <= 1200:
            assert x + 240 == left + offset


def test_open_workspace_sizes_initial_and_native_window_to_release(desktop, monkeypatch):
    import gui_layout
    import gui_windows

    monkeypatch.setattr(gui_layout, 'sys', SimpleNamespace(platform='win32'))
    area = (0, 0, 1920, 1040)
    monkeypatch.setattr(gui_windows, 'release_position', lambda *_: ((840, 300), area, 144, 144))
    _, made = desktop
    assert made[0].api.open_workspace('shrink', 560, 200)
    child = made[-1]
    assert (child.options['x'], child.options['width']) == (400, 880)
    assert child.api._native.saved.restore([area], 144) == (600, 262, 1320, 778)
