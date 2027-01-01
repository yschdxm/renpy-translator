"""真实 pywebview 回环验证。本机测试窗口隐藏或完全透明，不抢焦点。"""
import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.skipif(sys.platform != 'win32', reason='WinForms / WebView2')
def test_winforms_workspace(tmp_path):
    _run_desktop(tmp_path)


@pytest.mark.skipif(sys.platform != 'darwin' and not (sys.platform.startswith('linux') and
                    (os.getenv('DISPLAY') or os.getenv('WAYLAND_DISPLAY'))), reason='需要 Cocoa 或 GTK 桌面')
def test_native_webkit_workspace(tmp_path):
    _run_desktop(tmp_path)


def _run_desktop(tmp_path):
    src = Path(__file__).resolve().parents[1] / 'src'
    subprocess.run([sys.executable, str(Path(__file__).resolve())], check=True, timeout=60,
                   cwd=tmp_path, env={**os.environ, 'PYTHONPATH': str(src),
                                      'RT_HOME': str(tmp_path), 'RT_NATIVE_FRAME': '0',
                                      'PYTHON_DOTENV_DISABLED': '1'})


def _exercise():
    import ctypes
    from ctypes import wintypes
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import threading
    import time
    import traceback

    import webview
    from gui_windows import DesktopWindows, start_desktop

    class Page(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.send_response(200)
            health = self.path == '/api/health'
            self.send_header('Content-Type', 'application/json' if health else 'text/html')
            self.end_headers()
            self.wfile.write(b'{"ok":true}' if health else b"""
                <div id="boot-status" lang="en"><button id="boot-retry">Retry</button></div>
                <header class="bar" style="display:flex">
                  <div class="pywebview-drag-region">Drag</div>
                  <button aria-keyshortcuts="F11">Full screen</button>
                  <button id="min">Minimize</button><button id="max">Maximize</button>
                  <button class="quit">Close</button>
                </header>
                <script>
                  window.addEventListener('rt-window-closing', () => window.requested = true)
                  window.bus = new BroadcastChannel('fixture')
                  bus.onmessage = e => window.received = e.data
                </script>
            """)

    def server():
        listener = ThreadingHTTPServer(('127.0.0.1', 0), Page)
        threading.Thread(target=listener.serve_forever, daemon=True).start()
        return listener.server_port

    def until(condition):
        deadline = time.monotonic() + 8
        while not condition():
            assert time.monotonic() < deadline
            time.sleep(.05)

    if sys.platform != 'darwin' or os.getenv('GITHUB_ACTIONS') != 'true':
        create = webview.create_window
        webview.create_window = lambda *a, **kw: create(*a, **kw, hidden=True, focus=False)
    ports = (server(), server())
    group = DesktopWindows(webview, 'en', ports.__contains__)
    first = group.create()

    def check():
        assert first.events.loaded.wait(15)
        print('native boot page ready', flush=True)
        group.connected(ports[0])
        assert first.events.loaded.wait(10)
        until(lambda: first.evaluate_js("document.querySelectorAll('#boot-status #rt-frame button').length === 3"))
        assert first.evaluate_js(
            """document.querySelector('#rt-frame [data-rt-maximize]').getAttribute('aria-label')"""
        ) == 'Maximize / Restore window'
        first.run_js("document.getElementById('boot-status').remove()")
        assert first.evaluate_js("document.getElementById('rt-frame') === null")
        first.run_js('pywebview.api.window_info().then(x => window.info = x)')
        until(lambda: first.evaluate_js('!!window.info'))
        assert first.evaluate_js('window.info.frameless')
        assert first.evaluate_js('window.info.primary')
        first.run_js("pywebview.api.draft_profile().then(x => window.profileOK = /^[a-f0-9]{64}$/.test(x))")
        until(lambda: first.evaluate_js('window.profileOK === true'))
        until(lambda: first._js_api._native._drag_rect)
        first.run_js("document.cookie = 'rt-test=kept; Path=/; SameSite=Strict'")
        assert first.evaluate_js("document.cookie.includes('rt-test=kept')")
        first.run_js("pywebview.api.open_workspace('demo').then(x => window.opened = x)")
        until(lambda: first.evaluate_js('window.opened'))
        second = webview.windows[1]
        assert second.events.loaded.wait(10)
        assert str(second.get_current_url()) == f'http://127.0.0.1:{ports[0]}/#transfer=demo'
        assert second._js_api.window_info()['id'] != first.evaluate_js('window.info.id')
        assert first.evaluate_js("document.cookie.includes('rt-test=kept')"), 'opening a window lost session cookies'
        assert second.evaluate_js("document.cookie.includes('rt-test=kept')")
        second.run_js("bus.postMessage('ready')")
        until(lambda: first.evaluate_js("window.received === 'ready'"))
        print('native cross-window channel ready', flush=True)

        if sys.platform == 'win32':
            attached_package(second)
            windows_frame()
        if sys.platform == 'darwin':
            from PyObjCTools import AppHelper
            AppHelper.callAfter(first.native.performClose_, None)
        else:
            first.destroy()
        until(lambda: first.evaluate_js('!!window.requested'))
        assert not first.events.closed.is_set()
        first.run_js('pywebview.api.close_window()')
        assert first.events.closed.wait(5)
        until(lambda: second._js_api.window_info()['primary'])
        assert second._js_api.open_workspace('third')
        third = webview.windows[-1]
        assert third.events.loaded.wait(10)
        assert third._js_api.draft_profile() == second._js_api.draft_profile()
        third._js_api.close_window()
        assert third.events.closed.wait(5)
        second.run_js("sessionStorage.setItem('rt.draft.demo.page', 'sample')")
        group.probe(ports[1])
        until(lambda: second.evaluate_js('!!window.requested'))
        second._js_api.close_window()
        assert second.events.loaded.wait(10)
        assert str(second.get_current_url()) == f'http://127.0.0.1:{ports[1]}/'
        assert second.evaluate_js("sessionStorage.getItem('rt.draft.demo.page')") == 'sample'
        print('native session restored', flush=True)
        second._js_api.close_window()

    def attached_package(second):
        """只向隔离测试页的文件控件绑定合成文件，不操作真实鼠标或系统选择器。"""
        import json
        import tempfile
        from System import Action

        with tempfile.NamedTemporaryFile(dir=os.environ['RT_HOME'], suffix='.zip', delete=False) as tmp:
            tmp.write(b'fixture')
            file = Path(tmp.name)
        form = second.native

        def command(method, **args):
            pending = []
            form.Invoke(Action(lambda: pending.append(
                form.webview.CoreWebView2.CallDevToolsProtocolMethodAsync(method, json.dumps(args)))))
            assert pending[0].Wait(5000)
            return json.loads(pending[0].Result)

        second.run_js("""
            window.picker = document.createElement('input')
            picker.type = 'file'
            document.body.append(picker)
            pywebview.api.enable_package_drop().then(channel => window.channel = channel)
            window.addEventListener('rt-package-drop', e => window.result = e.detail)
        """)
        until(lambda: second.evaluate_js('!!window.channel'))
        node = command('DOM.getDocument')['root']['nodeId']
        picker = command('DOM.querySelector', nodeId=node, selector='input')['nodeId']
        command('DOM.setFileInputFiles', nodeId=picker, files=[str(file)])
        second.run_js("""
            const files = Array.from(picker.files)
            const event = {type:'rt-package-drop', rtPackageId:'d'.repeat(32),
                dataTransfer:{files:files.map(({name, size, lastModified}) => ({name,size,lastModified}))}}
            chrome.webview.postMessageWithAdditionalObjects(
                ['pywebviewEventHandler', JSON.stringify({nodeId:channel,event}), 'rt-package-drop'], files)
        """)
        until(lambda: second.evaluate_js('!!window.result'))
        result = second.evaluate_js('window.result')
        assert result['paths'] == [str(file)]
        assert not first._js_api.claim_package(result['ticket'], 'd' * 32, result['paths'])
        assert second._js_api.claim_package(result['ticket'], 'd' * 32, result['paths'])

    def windows_frame():
        from System import Action
        from System.Windows.Forms import Screen
        from gui_win32 import _com, _proc, _user as user

        until(lambda: first.evaluate_js(
            "getComputedStyle(document.querySelector('.bar > div')).getPropertyValue('app-region') === 'drag'"))
        form = first.native
        # 在屏幕外模拟跨屏移动，实际创建点击穿透的原生浮标，不挪动用户鼠标。
        import gui_drop
        from types import SimpleNamespace
        from unittest.mock import patch

        driver = ctypes.WinDLL('user32')
        driver.GetAsyncKeyState = lambda _: 0x8000
        point = [-29000, -29000]
        def position(ptr):
            ptr._obj.x, ptr._obj.y = point
            return 1

        driver.GetCursorPos = position
        import base64
        import io
        from PIL import Image
        buf = io.BytesIO()
        Image.new('RGBA', (125, 34), (42, 76, 242, 255)).save(buf, format='PNG')
        png = 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()
        update = driver.UpdateLayeredWindow
        pixels = []
        gdi = ctypes.WinDLL('gdi32')
        def capture(*args):
            pixels.append(gdi.GetPixel(args[4], 30, 10))
            return update(*args)
        driver.UpdateLayeredWindow = capture
        proxy = SimpleNamespace(WinDLL=lambda lib: driver if lib == 'user32' else gdi,
                                byref=ctypes.byref, c_void_p=ctypes.c_void_p, memmove=ctypes.memmove)
        user.FindWindowW.restype = wintypes.HWND
        title = 'rt-preview-test'
        def locate():
            return user.FindWindowW('Static', title)
        with patch.object(gui_drop, 'ct', proxy):
            first._js_api.tab_preview('test', png, [35, 10, 125, 34])
            try:
                until(locate)
                handle = wintypes.HWND(locate())
                bounds = wintypes.RECT()
                until(lambda: user.GetWindowRect(handle, ctypes.byref(bounds)) and bounds.left == -29035)
                assert pixels == [0xF24C2A]
                assert bounds.top == -29010 and bounds.right - bounds.left == 125
                assert user.GetWindowLongW(handle, -20) & 0x080800A0 == 0x080800A0
                point[0] += 84
                until(lambda: user.GetWindowRect(handle, ctypes.byref(bounds)) and bounds.left == -28951)
            finally:
                first._js_api.tab_preview('test', '', [])
                until(lambda: not locate())

        user.ChildWindowFromPointEx.argtypes = [wintypes.HWND, wintypes.POINT, wintypes.UINT]
        user.ChildWindowFromPointEx.restype = wintypes.HWND
        user.GetLayeredWindowAttributes.argtypes = [
            wintypes.HWND, ctypes.POINTER(wintypes.DWORD),
            ctypes.POINTER(wintypes.BYTE), ctypes.POINTER(wintypes.DWORD)]
        until(lambda: first._js_api._native._max_button)
        expected = first.evaluate_js("""
            (() => { const r = document.getElementById('max').getBoundingClientRect()
              return [r.left,r.top,r.right,r.bottom].map(x => Math.round(x * devicePixelRatio)) })()
        """)
        assert first._js_api._native._max_button == tuple(expected)
        hits = []
        edges = []

        def measure():
            handle = form.Handle.ToInt64()
            rect = wintypes.RECT()
            user.GetWindowRect(handle, ctypes.byref(rect))
            assert form.webview.Bounds == form.ClientRectangle
            left, top, *_ = first._js_api._native._max_button
            drag = first._js_api._native._drag_rect
            for x, y in ((1, 1), (left + 1, top + 1), (drag[0] + 1, drag[1] + 1)):
                point = ((rect.top + y) << 16) | ((rect.left + x) & 65535)
                hits.append(user.SendMessageW(handle, 0x84, 0, point))
            w, h = form.ClientSize.Width, form.ClientSize.Height
            edge = round(6 * user.GetDpiForWindow(handle) / 96)
            # 直接给父窗口发 WM_NCHITTEST 不能证明鼠标可达。先按子窗口的 Z 序找实际目标。
            for x, y in ((1, 1), (w // 2, 1), (w - 2, 1), (1, h // 2), (w - 2, h // 2),
                         (1, h - 2), (w // 2, h - 2), (w - 2, h - 2), (edge, h // 2)):
                target = user.ChildWindowFromPointEx(handle, wintypes.POINT(x, y), 1)
                point = ((rect.top + y) << 16) | ((rect.left + x) & 65535)
                edges.append((target, user.SendMessageW(target, 0x84, 0, point)))
            assert edges[-1][0] == form.webview.Handle.ToInt64()
            assert all(target not in (handle, edges[-1][0]) for target, _ in edges[:-1])
            # 透明度为零时真实点击会穿透。确认 Windows 实际应用了分层与最小非零透明度。
            for grip in {target for target, _ in edges[:-1]}:
                alpha, flags = wintypes.BYTE(), wintypes.DWORD()
                assert user.GetLayeredWindowAttributes(grip, None, ctypes.byref(alpha), ctypes.byref(flags))
                assert flags.value == 2 and alpha.value == 1

        form.Invoke(Action(measure))
        assert hits == [13, 9, 2]
        assert [hit for _, hit in edges] == [13, 12, 14, 10, 11, 16, 15, 17, 1], edges
        commands = []

        def resize():
            handle = form.Handle.ToInt64()

            @_proc
            def observe(hwnd, msg, w, l, ident, data):
                if msg in (0x112, 0x231, 0x232):
                    commands.append((msg, w))
                if msg == 0x231:
                    # 已进入系统缩放循环，在测试窗内松开，不移动用户的鼠标。
                    user.PostMessageW(hwnd, 0x202, 0, 0)
                return _com.DefSubclassProc(hwnd, msg, w, l)

            assert _com.SetWindowSubclass(handle, observe, 2, 0)
            try:
                rect = wintypes.RECT()
                user.GetWindowRect(handle, ctypes.byref(rect))
                point = (((rect.top + rect.bottom) // 2) << 16) | ((rect.right - 2) & 65535)
                target, hit = edges[4]
                user.SendMessageW(target, 0xA1, hit, point)
            finally:
                _com.RemoveWindowSubclass(handle, observe, 2)

        form.Invoke(Action(resize))
        assert (0x112, 0xf002) in commands  # WM_SYSCOMMAND / SC_SIZE + WMSZ_RIGHT
        assert (0x231, 0) in commands and (0x232, 0) in commands

        def check_surface(resizable):
            def check_bounds():
                assert form.webview.Bounds == form.ClientRectangle
                for grip in {target for target, _ in edges[:-1]}:
                    assert bool(user.GetWindowLongW(grip, -16) & 0x10000000) == resizable
                    if resizable:
                        box = wintypes.RECT()
                        assert user.GetWindowRect(grip, ctypes.byref(box))
                        edge = round(6 * user.GetDpiForWindow(form.Handle.ToInt64()) / 96)
                        assert min(box.right - box.left, box.bottom - box.top) == edge
            form.Invoke(Action(check_bounds))

        def show_transparent():
            form.Opacity = 0
            form.Show()

        form.Invoke(Action(show_transparent))
        first.maximize()
        check_surface(False)
        first.restore()
        check_surface(True)
        sizes = []

        def tile():
            area = Screen.FromControl(form).WorkingArea
            assert form.MinimumSize.Width <= 960
            for x in (0, 960):
                form.SetBounds(area.Left + x, area.Top, 960, 800)
                sizes.append((form.Left - area.Left, form.Width))
            form.SetBounds(-30000, -30000, 600, 400)
            user.SendMessageW(form.Handle.ToInt64(), 0x7E, 0, 0)

        form.Invoke(Action(tile))
        assert sizes == [(0, 960), (960, 960)]
        until(lambda: first._js_api._native.saved.normal[0] > -30000)
        check_surface(True)
        assert first._js_api.window_action('toggle_fullscreen')
        assert first._js_api.window_info()['fullscreen']
        check_surface(False)
        first.run_js("document.getElementById('max').remove()")
        until(lambda: first._js_api._native._max_button is None)
        assert first._js_api.window_action('toggle_fullscreen')
        assert not first._js_api.window_info()['fullscreen']
        check_surface(True)
        form.Invoke(Action(form.Hide))

    def run():
        try:
            check()
        except BaseException:
            traceback.print_exc()
            os._exit(1)

    start_desktop(webview, run)
    assert group.stopped.wait(5)
    print('native windows stopped', flush=True)


if __name__ == '__main__':
    import faulthandler
    faulthandler.dump_traceback_later(45)
    _exercise()
