"""pywebview 原生窗口适配。延迟导入平台库，服务进程不依赖 GUI 运行时。"""
from __future__ import annotations

import json
import sys
import threading
from dataclasses import replace
from html import escape
from typing import Callable, TYPE_CHECKING

from gui_layout import Layout, Placement

if TYPE_CHECKING:
    from webview.window import Window


def framed_html(html: str, frameless: bool, labels: dict | None = None) -> str:
    """为应用脚本尚未加载的启动页和错误页提供可键盘操作的窗口按钮。"""
    if not frameless:
        return html
    end = '</body>' if '</body>' in html else '</html>'
    return html.replace(end, _frame_controls(labels) + end)


def _frame_controls(labels: dict | None) -> str:
    controls = """
    <style>
    #rt-frame {position:fixed;inset:0 0 auto;display:flex;height:36px;user-select:none}
    #rt-frame {z-index:1000}
    @media (prefers-color-scheme:light) {
      body:has(> #rt-frame), #boot-status:has(> #rt-frame) {background:#fafafa!important;color:#222!important}
      main[role=status], main[role=status] h1 {color:#222}
      #rt-frame button:hover {background:#0001}
    }
    #rt-frame span {flex:1}
    #rt-frame button {border:none;background:transparent;color:inherit;width:46px;font:18px system-ui}
    #rt-frame button:hover {background:#ffffff24}
    #rt-frame button:last-child:hover {background:#c42b1c}
    </style>
    <header id="rt-frame"><span class="pywebview-drag-region"></span>
    <button aria-label="Minimize" onclick="pywebview.api.window_action('minimize')">−</button>
    <button data-rt-maximize aria-label="Maximize / Restore" onclick="pywebview.api.window_action('toggle_maximize')">□</button>
    <button aria-label="Close" onclick="pywebview.api.window_action('close')">×</button></header>
    """
    if labels:
        for key, fallback in [('minimize', 'Minimize'), ('maximize_restore', 'Maximize / Restore'),
                              ('close_window', 'Close')]:
            controls = controls.replace(f'aria-label="{fallback}"',
                                        f'aria-label="{escape(labels.get(key, fallback))}"')
    if sys.platform == 'darwin':
        controls += '<style>#rt-frame{direction:ltr}#rt-frame button:last-child{order:-3}#rt-frame button{order:-2}</style>'
    return controls


def edge_hit(point: tuple[int, int], rect: tuple[int, int, int, int], dpi: int) -> int:
    """物理屏幕坐标转 Win32 HT 值，保留副屏负坐标。"""
    x, y = point
    left, top, right, bottom = rect
    edge = round(6 * dpi / 96)
    col = 0 if x < left + edge else 2 if x >= right - edge else 1
    row = 0 if y < top + edge else 2 if y >= bottom - edge else 1
    return ((13, 12, 14), (10, 1, 11), (16, 15, 17))[row][col]


class NativeWindow:
    def __init__(self, window: Window, frameless: bool, active: Callable[[], None],
                 layout: Layout, slot: int, changed: Callable[[], None]):
        self.window = window
        self.frameless = frameless
        self.layout, self.slot = layout, slot
        self.saved = layout.slots.get(slot)
        self.maximized = bool(self.saved and self.saved.maximized)
        self.fullscreen = False
        self._changed = changed
        self.dispose = lambda: None
        self._toggle_fullscreen = None
        self._minimized = False
        self._active = active
        self._max_button = None
        self._drag_rect = None
        self._installed = False
        window.events.maximized += self._maximize
        window.events.minimized += self._minimize
        window.events.restored += self._restore
        window.events.before_show += self._install
        # WinForms 动态建窗在 create_window 返回前已触发 before_show。
        if window.native is not None and not self._qt():
            if sys.platform == 'darwin':
                from PyObjCTools import AppHelper
                AppHelper.callAfter(self._install)
            elif sys.platform.startswith('linux'):
                from gi.repository import GLib
                GLib.idle_add(self._install)
            else:
                self._install()

    def record(self, normal, area, dpi, maximized, fullscreen=False) -> None:
        changed = self.fullscreen != fullscreen or self.maximized != maximized
        self.fullscreen, self.maximized = fullscreen, maximized
        if not fullscreen:
            if maximized and self.saved:
                self.saved = replace(self.saved, maximized=True)
            else:
                self.saved = Placement(normal, area, dpi, maximized)
            self.layout.update(self.slot, self.saved)
        if changed:
            self._changed()

    def _maximize(self) -> None:
        if not self._installed:
            self.maximized = True
        self._minimized = False

    def _minimize(self) -> None:
        self._minimized = True

    def _restore(self) -> None:
        if not self._installed:
            self.maximized = False
        self._minimized = False

    def _qt(self) -> bool:
        return getattr(getattr(self.window, 'gui', None), '__name__', '') == 'webview.platforms.qt'

    def _install(self) -> None:
        if self._installed or self.window.native is None or self._qt():
            return
        self._installed = True
        form = self.window.native
        if sys.platform == 'win32':
            from System import Action

            def install():
                try:
                    from gui_win32 import install_window
                    install_window(form, self)
                except Exception:
                    from System.Windows.Forms import FormBorderStyle
                    self.frameless = False
                    form.FormBorderStyle = FormBorderStyle.Sizable
                    self._changed()

            if form.InvokeRequired:
                form.Invoke(Action(install))
            else:
                install()
        elif sys.platform.startswith('linux') or sys.platform == 'darwin':
            from gui_unix import install
            install(self)

    def toggle_fullscreen(self) -> None:
        if self._toggle_fullscreen:
            self._toggle_fullscreen()
        else:
            self.window.toggle_fullscreen()

    def reset_regions(self) -> None:
        self._drag_rect = self._max_button = None

    def document(self, generation: int, origin: str, labels: dict) -> None:
        """按当前文档安装拖动区，输入、按钮和标签保留浏览器行为。"""
        native = self.window.native
        if native is None:
            return
        if not self.frameless:
            self.dispatch("document.getElementById('rt-frame')?.remove()")
            return
        self.dispatch("""
            (() => {
              if (!window.pywebview?.state || window.rtFrameObserver === GENERATION) return
              window.rtFrameObserver = GENERATION
              // Keep injected JS ASCII: GTK passes len(script) as a UTF-8 byte count.
              // Controls disappear with the boot panel and never enter an editor frame.
              const boot = document.getElementById('boot-status')
              if (boot && window === window.top && location.origin === LOCAL_ORIGIN &&
                  !document.getElementById('rt-frame')) {
                boot.insertAdjacentHTML('afterbegin', FRAME_CONTROLS)
              }
              let last, observed
              function rect(el, scale) {
                const r = el?.getBoundingClientRect()
                return r?.width && r.height ? [r.left,r.top,r.right,r.bottom].map(
                  v => Math.round(v * scale)) : []
              }
              const report = () => {
                const drag = document.querySelector('.pywebview-drag-region')
                // Fullscreen removes the maximize control. Never report another
                // button as the snap target or identify it by localized text.
                const bar = drag?.parentElement
                const max = bar?.querySelector(':scope > [data-rt-maximize]') ??
                  bar?.querySelectorAll(':scope > .pywebview-drag-region ~ button:not([aria-keyshortcuts]):not(.quit)')[1]
                if (observed !== drag) {
                  resize.disconnect()
                  if (drag) resize.observe(drag)
                  observed = drag
                }
                const detail = [rect(drag, DRAG_SCALE), rect(max, devicePixelRatio)]
                const signature = JSON.stringify(detail)
                if (signature === last) return
                last = signature
                window.pywebview.state.rtFrame = [GENERATION, detail]
              }
              const resize = new ResizeObserver(report)
              const observer = new MutationObserver(report)
              observer.observe(document.documentElement, {childList:true, subtree:true,
                attributes:true, attributeFilter:['dir','aria-keyshortcuts','data-rt-maximize']})
              window.addEventListener('resize', report)
              report()
            })()
        """.replace('GENERATION', str(generation))
            .replace('DRAG_SCALE', 'devicePixelRatio' if sys.platform == 'win32' else '1')
            .replace('LOCAL_ORIGIN', json.dumps(origin))
            .replace('FRAME_CONTROLS', json.dumps(_frame_controls(labels))))
        if sys.platform != 'win32':
            if sys.platform == 'darwin':
                self.dispatch("""
                    (() => {
                      const style = document.createElement('style')
                      style.textContent = '.bar .pywebview-drag-region ~ button:not([aria-keyshortcuts]) {order:-2}' +
                        '.bar .pywebview-drag-region ~ button.quit {order:-3}'
                      document.head.appendChild(style)
                    })()
                """)
            return
        if sys.platform == 'win32':
            from System import Action

            def enable_drag():
                native.webview.CoreWebView2.Settings.IsNonClientRegionSupportEnabled = True

            try:
                native.Invoke(Action(enable_drag))
                self.dispatch("""
                    (() => {
                      if (document.getElementById('rt-window-drag-css')) return
                      const style = document.createElement('style')
                      style.id = 'rt-window-drag-css'
                      style.textContent = '.pywebview-drag-region {app-region:drag; -webkit-app-region:drag; user-select:none}' +
                        '.pywebview-drag-region * {app-region:no-drag; -webkit-app-region:no-drag}'
                      document.head.appendChild(style)
                    })()
                """)
                return
            except Exception:
                # 老 WebView2 运行时仍可使用系统标题栏移动消息。
                if self.window.events.closed.is_set() or native.IsDisposed:
                    return

        self.window.dom.document.on('rt-native-drag', self._drag)
        self.window.run_js("""
            document.addEventListener('mousedown', e => {
              if (e.button || !e.target.matches('.pywebview-drag-region')) return
              e.preventDefault()
              if (e.detail === 2) pywebview.api.window_action('toggle_maximize')
              else document.dispatchEvent(new Event('rt-native-drag'))
            }, true)
            document.addEventListener('dblclick', e => {
              if (e.target.matches('.pywebview-drag-region')) e.stopPropagation()
            }, true)
        """)

    def regions(self, pair) -> None:
        def valid(rect):
            if (isinstance(rect, list) and len(rect) == 4
                    and all(type(n) is int and 0 <= n <= 65536 for n in rect)
                    and rect[0] < rect[2] and rect[1] < rect[3] <= 256):
                return tuple(rect)
        if isinstance(pair, list) and len(pair) == 2:
            self._drag_rect, self._max_button = map(valid, pair)

    def _drag(self, event) -> None:
        from gui_win32 import drag
        drag(self.window.native)

    def dispatch(self, script: str) -> None:
        """禁止在 closing 回调中同步等待 WebView。"""
        if self.window.events.closed.is_set():
            return
        if self.window.native is None:
            self.window.run_js(script)
            return
        if sys.platform == 'win32':
            from System import Action
            form = self.window.native

            def execute():
                try:
                    if not form.IsDisposed and not form.Disposing and form.webview.CoreWebView2:
                        form.webview.CoreWebView2.ExecuteScriptAsync(script)
                except Exception:
                    pass  # WinForms 异步委托不得向 GUI 循环抛出销毁异常

            try:
                form.BeginInvoke(Action(execute))
            except Exception:
                pass  # 关闭后 HWND 已失效
            return

        def send():
            try:
                self.window.run_js(script)
            except Exception:
                pass  # 页面导航或窗口销毁

        threading.Thread(target=send, daemon=True).start()

    def toggle_maximize(self) -> None:
        native = None if self._qt() else self.window.native
        if self.fullscreen:
            self.toggle_fullscreen()
            return
        if native is not None and sys.platform == 'darwin':
            from PyObjCTools import AppHelper

            AppHelper.callAfter(native.zoom_, None)
        elif native is not None and sys.platform.startswith('linux'):
            from gi.repository import GLib
            GLib.idle_add(native.unmaximize if self.maximized else native.maximize)
        elif self.maximized:
            self.window.restore()
        else:
            self.window.maximize()

    def focus(self) -> None:
        if self.window.native is not None and sys.platform.startswith('linux') and not self._qt():
            from gi.repository import GLib
            GLib.idle_add(self.window.native.present)
            self._active()
            return
        if self._minimized and sys.platform == 'darwin':
            self.window.restore()
        elif self._minimized:
            if self.maximized:
                self.window.maximize()
            else:
                self.window.restore()
        self.window.show()
        self._active()
