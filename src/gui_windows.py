"""一个 pywebview 循环和一个服务探针。所有文档能力均属于具体窗口。"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
from time import monotonic
from types import SimpleNamespace
import urllib.parse
from uuid import uuid4
import webbrowser
from typing import Callable, TYPE_CHECKING

from gui_native import NativeWindow, framed_html
from gui_packages import PackageTickets, bind_package_drop
from gui_layout import DropPlacement, Layout, MIN_SIZE, draft_profile
from gui_drop import decode_tab_preview, move_tab_window, release_position, show_tab_preview, tab_window_at_release
from launcher_locale import MESSAGES, startup_html

if TYPE_CHECKING:
    from webview.window import Window

_LAYOUT_KEYS = ('rt.workspace.layout', 'rt.workspace.group', 'rt.workspace.incoming')


def _valid_drop_point(x, y) -> bool:
    return all(type(n) in (int, float) and abs(n) <= 1_000_000 for n in (x, y))


def _package_drop(window, origin, event, issue=None):
    """Only relay a complete drop back to the originating local page."""
    token = event.get('rtPackageId')
    if issue is not None and (not isinstance(token, str) or not re.fullmatch('[a-f0-9]{32}', token)):
        return
    if not token or not str(window.get_current_url() or '').startswith(origin + '/'):
        return
    paths = []
    try:
        for item in event['dataTransfer']['files']:
            path = Path(item['pywebviewFullPath'])
            if (not path.is_absolute() or path.as_posix().startswith('//') or path.name != item['name']
                    or path.stat().st_size != item['size']
                    or abs(path.stat().st_mtime_ns // 1_000_000 - item['lastModified']) > 2):
                return
            paths.append(str(path))
    except (OSError, KeyError, TypeError, ValueError):
        return
    if paths:
        data = {'token': token, 'paths': paths}
        if issue is not None:
            ticket = issue(token, paths)
            if not ticket:
                return
            data['ticket'] = ticket
        detail = json.dumps(data)
        window.run_js(f"if (location.origin === {json.dumps(origin)}) "
                      f"window.dispatchEvent(new CustomEvent('rt-package-drop', {{detail:{detail}}}))")


class DesktopWindows:
    """由 GUI 进程持有，最后一窗关闭时停止探活，不停止服务。"""

    def __init__(self, view, language: str, verify: Callable[[int], bool], *,
                 identity: Callable[[int], tuple[str, str] | None] | None = None):
        self.view = view
        self.verify = verify
        self._identity = identity
        self._instance = None
        self.language = language
        self.frameless = os.getenv('RT_NATIVE_FRAME', '').lower() not in ('1', 'true', 'yes', 'on')
        # 平台接管拖动，避免 pywebview 的 JS move 与系统拖窗同时发生。
        view.settings['DRAG_REGION_SELECTOR'] = ':not(*)'
        self.stopped = threading.Event()
        self._lock = threading.Lock()
        self._windows: dict[str, JsApi] = {}
        self._creating = threading.Lock()
        self._home = None
        self.layout = Layout()
        self._origin = ''
        self._failures = 0

    def create(self, token: str | None = None, *, release=None) -> Window:
        """副窗先加载本地启动页，绑定完事件后才交给目标文档。"""
        origin = self._origin
        instance = self._instance
        with self._creating:
            used = {item._slot for item in self._snapshot()}
            slot = self.layout.recent if not used else next(i for i in range(len(used) + 1) if i not in used)
            api = JsApi(self, slot)
            window = self._create(api, release)
        if token is not None:
            try:
                if (not window.events.loaded.wait(15) or window.events.closed.is_set()
                        or origin != self._origin or instance != self._instance or self._failures):
                    raise RuntimeError('window unavailable')
                api._navigate(origin, '#transfer=' + token)
            except Exception:
                if not window.events.closed.is_set():
                    window.destroy()
                raise
        return window

    def _create(self, api: JsApi, release=None) -> Window:
        saved = self.layout.slots.get(api._slot)
        width, height = (round(n * 96 / saved.dpi) for n in saved.normal[2:]) if saved else (1440, 900)
        position = {}
        drop = None
        if release is not None:
            point, work, dpi, initial_dpi = release
            drop = DropPlacement(point, (width, height), dpi, self.frameless, work)
            # pywebview 会先按建窗屏幕缩放。原生适配器随后在目标屏按真实 DPI 再定位。
            if work:
                x, y, w, h = drop.restore([work], dpi)
                position = dict(x=round(x * 96 / initial_dpi), y=round(y * 96 / initial_dpi))
                width, height = round(w * 96 / dpi), round(h * 96 / dpi)
            else:
                position = dict(x=point[0] - 160, y=point[1] - 25)
        window = self.view.create_window(
            MESSAGES[self.language]['title'],
            html=framed_html(startup_html(self.language), self.frameless, MESSAGES[self.language]),
            width=min(width, 16384), height=min(height, 16384), min_size=MIN_SIZE,
            frameless=self.frameless, easy_drag=False, text_select=True,
            background_color='#101014', js_api=api, **position,
        )
        if window is None:
            raise RuntimeError('create_window failed')
        api._bind(window, drop)
        with self._lock:
            if not window.events.closed.is_set():
                self._windows[api._id] = api
                if self._home is None:
                    self._home = api
        return window

    def _active(self, api: JsApi) -> None:
        with self._lock:
            if self._windows.pop(api._id, None):
                self._windows[api._id] = api
                self.layout.update(api._slot)

    def _remove(self, api: JsApi) -> None:
        with self._lock:
            if not self._windows.pop(api._id, None):
                return
            remaining = list(self._windows.values())
            promote = self._home is api
            if promote:
                self._home = remaining[-1] if remaining else None
            self.layout.update(remaining[-1]._slot if remaining else api._slot)
        if promote:
            for other in remaining:
                other._state_changed()
        self.layout.flush()
        if not remaining:
            self.stopped.set()

    def _snapshot(self) -> list[JsApi]:
        with self._lock:
            return list(self._windows.values())

    def control(self, stream) -> None:
        """托盘私有管道只接受唤醒和请求关闭。管道断开不影响任务或窗口。"""
        for line in stream:
            with self._creating:
                windows = self._snapshot()
            if line == b'focus\n' and windows:
                windows[-1]._native.focus()
            elif line == b'close\n':
                for api in windows:
                    api._request_close()

    def connected(self, port: int) -> None:
        """首次通过数据根探活后进入应用。"""
        if self._identity:
            self._instance = self._identity(port)
            if not self._instance:
                raise RuntimeError('Desktop service handshake failed')
        self._origin = f'http://127.0.0.1:{port}'
        for api in self._snapshot():
            api._navigate(self._origin)

    def _verified(self, port, instance):
        return instance == self._instance and (
            self._identity(port) == instance if self._identity else self.verify(port))

    def probe(self, port: int | None) -> bool:
        """每周期只核对一次服务身份。失联三次通知，持续失联请求安全关闭。"""
        if port and self._identity:
            instance = self._identity(port)
            if not instance or not self._instance or self._instance[0] != instance[0]:
                port = None
            else:
                self._instance = instance
        if port is None:
            self._failures += 1
            if self._failures == 3:
                for api in self._snapshot():
                    api._emit('rt-server-lost')
            if self._failures == 30:
                for api in self._snapshot():
                    api._request_close()
            return False

        self._origin = f'http://127.0.0.1:{port}'
        restored, self._failures = self._failures >= 3, 0
        for api in self._snapshot():
            if api._reconnect_approved:
                api._pending = self._origin
                if not api._reconnecting.locked():
                    threading.Thread(target=api._reconnect, daemon=True).start()
            elif api._origin and (api._origin != self._origin or api._instance != self._instance):
                api._request_reconnect()
            else:
                api._pending = ''
                api._reconnect_token = ''
                if restored:
                    api._emit('rt-server-restored')
        return True


class JsApi:
    """pywebview 递归暴露公开方法。窗口、管理器和原生句柄必须保持私有。"""

    def __init__(self, group: DesktopWindows, slot: int):
        self._group = group
        self._instance = None
        self._slot = slot
        self._id = uuid4().hex
        self._origin = ''
        self._pending = ''
        self._pending_instance = None
        self._reconnect_token = ''
        self._reconnect_deadline = 0.
        self._negotiating = threading.Lock()
        self._reconnect_cancelled = False
        self._generation = 0
        self._drop_channel = ''
        self._drop_lock = threading.Lock()
        self._unbind_drop = None
        self._release = None
        self._preview = ''
        self._contact = (0, 0)
        self._hidden_transfer = None
        self._packages = PackageTickets()
        self._confirmed = False
        self._protected = False
        self._dialog = threading.Lock()
        self._reconnecting = threading.Lock()
        self._reconnect_approved = False
        self._storage = None

    def _bind(self, window: Window, drop: DropPlacement | None = None) -> None:
        self._window = window
        layout = self._group.layout
        if drop:
            # 只替代该窗口的首次读取。其他窗口及布局写盘线程始终看见原槽位。
            layout = SimpleNamespace(slots={self._slot: drop}, update=layout.update)
        self._native = NativeWindow(window, self._group.frameless, lambda: self._group._active(self),
                                    layout, self._slot, self._state_changed)
        state = getattr(window, 'state', None)
        if state is not None:
            state += self._frame_regions
        window.events.closing += self._closing
        window.events.closed += self._closed
        window.events.before_load += self._before_load
        window.events.loaded += self._loaded
        if window.events.closed.is_set():
            self._closed()

    def _before_load(self) -> None:
        self._generation += 1
        self._drop_channel = ''
        self._reconnect_token = ''
        self._release = None
        self._packages.clear()
        self._protected = False
        self._native.reset_regions()

    def _loaded(self) -> None:
        if not self._window.events.closed.is_set():
            self._native.document(self._generation, self._origin, MESSAGES[self._group.language])

    def _frame_regions(self, _, key, value) -> None:
        if (key == 'rtFrame' and isinstance(value, list) and len(value) == 2
                and self._native.frameless and value[0] == self._generation):
            self._native.regions(value[1])

    def _navigate(self, origin: str, fragment: str = '') -> None:
        if self._window.events.closed.is_set():
            return
        self._generation += 1
        self._origin = origin
        self._instance = self._group._instance
        self._pending = ''
        self._protected = False
        self._window.load_url(origin + '/' + fragment)

    def _local(self) -> bool:
        return (bool(self._origin) and not self._window.events.closed.is_set()
                and str(self._window.get_current_url() or '').startswith(self._origin + '/'))

    def _current(self) -> bool:
        return (not self._group._failures and not self._pending and self._local()
                and self._origin == self._group._origin
                and self._instance == self._group._instance)

    def _emit(self, name: str, **detail) -> None:
        if name == 'rt-window-closing' and not detail:
            detail = {'reason': 'close'}
        self._native.dispatch(
            f'if (location.origin === {json.dumps(self._origin)}) '
            f'window.dispatchEvent(new CustomEvent("{name}", {{detail:{json.dumps(detail)}}}))'
        )

    def _closed(self) -> None:
        if self._hidden_transfer:
            self._hidden_transfer.cancel()
            self._hidden_transfer = None
        self._generation += 1
        self._drop_channel = ''
        if self._unbind_drop:
            try:
                self._unbind_drop()
            except Exception:
                pass  # 宿主可能已销毁
            self._unbind_drop = None
        self._packages.clear()
        self._native.dispose()
        self._group._remove(self)

    def _closing(self) -> bool:
        # 在 GUI 线程中同步取消。不可等待 JS 返回，否则 WebView2 会死锁。
        if self._confirmed:
            return True
        if self._reconnect_approved:
            threading.Thread(target=self._confirm_interrupted_close, daemon=True).start()
            return False
        if not self._protected:
            return True
        self._emit('rt-window-closing')
        return False

    def _confirm_interrupted_close(self) -> None:
        # 旧页面已经确认并停止编辑，新服务却未就绪，不能依赖前端再次应答。
        if not self._reconnecting.acquire(False):
            return
        try:
            if self._reconnect_approved and self._window.create_confirmation_dialog(
                    MESSAGES[self._group.language]['title'],
                    self._window.localization['global.quitConfirmation']):
                self._confirmed = True
                self._window.destroy()
        finally:
            self._reconnecting.release()

    def _request_close(self) -> None:
        if self._window.events.closed.is_set():
            return
        if self._reconnect_approved:
            self._confirm_interrupted_close()
        elif self._protected:
            self._emit('rt-window-closing')
        else:
            self._window.destroy()

    def _request_reconnect(self) -> None:
        with self._negotiating:
            if self._confirmed or self._reconnect_approved or self._window.events.closed.is_set():
                return
            target = self._group._origin, self._group._instance
            if (self._pending, self._pending_instance) != target:
                self._pending, self._pending_instance = target
                self._reconnect_token = ''
            if not self._protected:
                token = ''
            else:
                # 异步派发不保证页面收到。仅未应答时换新编号，明确取消后等用户重试。
                now = monotonic()
                if self._reconnect_token and (self._reconnect_cancelled or now < self._reconnect_deadline):
                    return
                token = self._reconnect_token = uuid4().hex
                self._reconnect_deadline = now + 30
                self._reconnect_cancelled = False
        if token:
            self._emit('rt-window-closing', reason='reconnect', token=token)
        else:
            self._navigate(target[0])

    def reconnect_reply(self, token: str, status: str) -> bool:
        """忙碌等下一次探活；用户取消后只接受主动重试。旧目标的应答不能授权导航。"""
        if not self._local():
            return False
        with self._negotiating:
            if (not token or token != self._reconnect_token or not self._pending or self._confirmed
                    or self._reconnect_approved
                    or (self._pending, self._pending_instance) != (self._group._origin, self._group._instance)):
                return False
            if self._reconnect_cancelled:
                if status != 'retry':
                    return False
                self._reconnect_token = ''
            elif status == 'busy':
                self._reconnect_token = ''
            elif status == 'cancel':
                self._reconnect_cancelled = True
            elif status != 'confirm':
                return False
        if status == 'retry' and not self._group._failures:
            self._request_reconnect()
        elif status == 'confirm':
            return self._reconnect(token)
        return True

    def window_info(self) -> dict:
        """应用注册关闭保护，返回本窗口的稳定 ID 和实际边框、最大化状态。"""
        if self._local():
            self._protected = True
        return self._info()

    def _info(self) -> dict:
        home = self._group._home
        return dict(id=self._id, frameless=self._native.frameless, maximized=self._native.maximized,
                    platform=sys.platform, fullscreen=self._native.fullscreen, slot=self._slot,
                    primary=home is self, homeSlot=home._slot if home else None)

    def _state_changed(self) -> None:
        if self._protected:
            self._native.dispatch(
                f'if (location.origin === {json.dumps(self._origin)}) '
                f'window.dispatchEvent(new CustomEvent("rt-window-state", {{detail:{json.dumps(self._info())}}}))'
            )

    def draft_profile(self) -> str | None:
        generation = self._generation
        if not self._current():
            return None
        profile = draft_profile()
        return profile if generation == self._generation and self._current() else None

    def _restore_transfer(self) -> None:
        timer = self._hidden_transfer
        if timer:
            self._hidden_transfer = None
            timer.cancel()
            if not self._confirmed and not self._window.events.closed.is_set():
                self._window.show()

    def window_action(self, action: str) -> bool:
        """窗口按钮、快捷键只操作调用者。请求关闭与确认关闭分开。"""
        if self._window.events.closed.is_set() or (self._origin and not self._local()):
            return False
        if action == 'close':
            self._request_close()
        elif action == 'hide_for_transfer':
            if self._group._home is self or self._hidden_transfer or not self._current():
                return False
            # 只隐藏，仍由前端核对交接回执并确认关闭。页面异常退出也不能永久藏窗。
            timer = threading.Timer(12, lambda: self._hidden_transfer is timer and self._restore_transfer())
            timer.daemon = True
            self._hidden_transfer = timer
            timer.start()
            self._window.hide()
        elif action == 'restore_transfer':
            self._restore_transfer()
        elif action == 'minimize':
            self._window.minimize()
        elif action == 'toggle_maximize':
            self._native.toggle_maximize()
        elif action == 'toggle_fullscreen':
            self._native.toggle_fullscreen()
        elif action == 'focus_home':
            home = self._group._home
            if not home or not self._current() or not home._current():
                return False
            home._native.focus()
            home._emit('rt-home-requested')
        elif action == 'focus':
            self._native.focus()
        else:
            return False
        return True

    def close_window(self, reason: str = '') -> None:
        """明确的关窗不参与迁移。仅兼容旧页面无参数的重连确认。"""
        if self._confirmed or not self._local():
            return
        if self._pending and not reason:
            if self._reconnect_cancelled:
                return
            self._reconnect_approved = True
            self._reconnect()
            return
        # pywebview 6.2.1 在桥方法返回后同步回传结果。WebKit 销毁后不会再
        # 触发 JS 完成回调，非守护桥线程就会阻止进程退出。只停用这个已
        # 确认关闭的窗口，保留协商、重连和其他窗口的正常脚本执行。
        evaluate = self._window.evaluate_js if sys.platform in ('darwin', 'linux') else None
        self._confirmed = True
        try:
            if evaluate is not None:
                self._window.evaluate_js = lambda *args, **kwargs: None
            self._window.destroy()
        except Exception:
            self._confirmed = False
            if evaluate is not None:
                self._window.evaluate_js = evaluate
            raise

    def _reconnect(self, token: str = '') -> bool:
        """端口改变会隔离 sessionStorage。仅在确认后移交本窗布局与草稿。"""
        if not self._reconnecting.acquire(False):
            return False
        try:
            origin = self._pending
            instance = self._group._instance
            port = urllib.parse.urlsplit(origin).port
            if (self._group._failures or origin != self._group._origin
                    or not port or not self._group._verified(port, instance)):
                return False
            if self._storage is None:
                generation = self._generation
                if not self._local():
                    return False
                data = self._window.evaluate_js(f"""
                    location.origin === {json.dumps(self._origin)} && Object.fromEntries(Object.keys(sessionStorage)
                      .filter(k => {json.dumps(_LAYOUT_KEYS)}.includes(k) || k.startsWith('rt.draft.'))
                      .map(k => [k, sessionStorage.getItem(k)]))
                """)
                if generation != self._generation or not isinstance(data, dict):
                    return False
                snapshot = {k: v for k, v in data.items() if isinstance(v, str)
                            and (k in _LAYOUT_KEYS or k.startswith('rt.draft.'))}
                with self._negotiating:
                    # 原页面尚可编辑。只有核验并取得本次确认的快照后才能自动继续迁移。
                    if token and (token != self._reconnect_token or self._reconnect_cancelled
                                  or generation != self._generation or self._group._failures
                                  or (origin, instance) != (self._group._origin, self._group._instance)
                                  or (origin, instance) != (self._pending, self._pending_instance)):
                        return False
                    self._storage = snapshot
                    self._reconnect_approved = True
            if self._storage:
                # 先加载无应用脚本的同源页面，恢复完成后才启动 Vue。
                url = origin + '/api/health'
                self._window.load_url(url)
                if (not self._window.events.loaded.wait(15) or self._window.events.closed.is_set()
                        or str(self._window.get_current_url()) != url or self._pending != origin
                        or not self._group._verified(port, instance)):
                    return True
                if not self._window.evaluate_js(f"""
                    (() => {{
                      if (location.href !== {json.dumps(url)}) return false
                      for (const [key, value] of {json.dumps(list(self._storage.items()))})
                        sessionStorage.setItem(key, value)
                      return true
                    }})()
                """):
                    return True
            if self._pending != origin or self._group._origin != origin or instance != self._group._instance:
                return True
            self._navigate(origin)
            self._reconnect_approved = False
            self._storage = None
            return True
        finally:
            if token:
                with self._negotiating:
                    if token == self._reconnect_token and not self._reconnect_cancelled:
                        self._reconnect_token = ''
            self._reconnecting.release()

    def move_tab_window(self, x: float, y: float, grab_x: float, grab_y: float) -> bool:
        if (sys.platform != 'win32' or self._group._home is self or self._native.fullscreen
                or not _valid_drop_point(x, y) or not _valid_drop_point(grab_x, grab_y)
                or not (0 <= grab_x <= 16384 and 0 <= grab_y <= 128) or not self._current()):
            return False
        return move_tab_window(self._window.native, x, y, grab_x, grab_y)

    def tab_preview_move(self, token: str, x: int, y: int) -> None:
        if token and self._preview == token and _valid_drop_point(x, y):
            self._contact = round(x), round(y)

    def tab_preview(self, token: str, image: str, grab: list, point=None) -> None:
        """每次拖动只传入一次抓取点和大小。结束、页面重载或松开鼠标即失效。"""
        if not image:
            if self._preview == token:
                self._preview = ''
            return
        if (sys.platform != 'win32' or not isinstance(image, str)
                or not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', token)
                or not isinstance(grab, list) or len(grab) != 4 or any(type(n) is not int for n in grab)
                or not (0 <= grab[0] <= grab[2] <= 2048 and 0 <= grab[1] <= grab[3] <= 512)
                or min(grab[2:]) < 8 or not self._current()):
            return
        if point is not None and (not isinstance(point, list) or len(point) != 2 or not _valid_drop_point(*point)):
            return
        generation = self._generation
        pixels = decode_tab_preview(image, *grab[2:])
        if not pixels or generation != self._generation:
            return
        self._preview = token
        if point is not None:
            self.tab_preview_move(token, *point)
        show_tab_preview(self._window.native, pixels, grab,
                         lambda: self._preview == token and self._generation == generation, token=token,
                         contact=(lambda: self._contact) if point is not None else None)

    def workspace_drop_target(self, x: float | None = None, y: float | None = None) -> str | None:
        """只返回当前服务、同组且实际命中标签栏的另一窗口 ID。"""
        if sys.platform != 'win32':
            return None
        self._release = None
        generation = self._generation
        point = None
        if x is not None or y is not None:
            if not _valid_drop_point(x, y):
                return ''
            # 与拆窗共用 WebView 逻辑坐标到目标屏物理坐标的换算。
            point = release_position(x, y, None)[0]
        peers = [api for api in self._group._snapshot()
                 if api is not self and not api._confirmed and not api._window.events.closed.is_set()]
        # 先采样，再做可能跨 GUI 线程的 URL 检查。保存草稿后绝不重新读取光标。
        point, hit = tab_window_at_release([api._window.native for api in peers], point)
        if not self._current() or generation != self._generation:
            return ''
        for api in peers:
            if hit is not None and api._window.native is hit and api._current():
                return api._id
        if point is not None:
            self._release = (generation, monotonic(), point)
        return ''

    def open_workspace(self, token: str, x: float | None = None, y: float | None = None) -> bool:
        """只接受前端随机生成的握手编号，服务端移交票据不得放进 URL。"""
        if (not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,512}', token)
                or not self._current() or self._group._failures):
            return False
        try:
            sample, self._release = self._release, None
            if x is None and y is None:
                self._group.create(token)
            elif _valid_drop_point(x, y):
                cursor = (sample[2] if sample and sample[0] == self._generation
                          and monotonic() - sample[1] < 30 else None)
                self._group.create(token, release=release_position(x, y, cursor))
            else:
                return False
        except Exception:
            return False
        return True

    def set_ui_locale(self, locale: str) -> None:
        if isinstance(locale, str) and locale in MESSAGES and self._current():
            self._group.language = locale
            self._window.set_title(MESSAGES[locale]['title'])

    def _pick(self, kind, **options) -> list[str] | None:
        if not self._current() or not self._dialog.acquire(False):
            return None
        try:
            generation = self._generation
            result = self._window.create_file_dialog(kind, **options)
            return list(result or ()) if generation == self._generation and self._current() else None
        finally:
            self._dialog.release()

    def pick_directory(self) -> str | None:
        result = self._pick(self._group.view.FOLDER_DIALOG)
        return result[0] if result else None

    def pick_game_files(self) -> list[str]:
        return self._pick_files(True) or []

    def _pick_files(self, multiple: bool) -> list[str] | None:
        types = 'Game (*.zip;*.apk;*.apks;*.xapk;*.obb;*.rpa)' if multiple else 'ZIP (*.zip)'
        return self._pick(self._group.view.OPEN_DIALOG, allow_multiple=multiple, file_types=(types,))

    def pick_zip(self) -> str | None:
        result = self._pick_files(False)
        return result[0] if result else None

    def pick_package(self, operation: str, multiple: bool) -> dict | None:
        """Bind the selected package to the originating window, document and operation."""
        generation = self._generation
        paths = self._pick_files(multiple)
        if paths is None:
            return {'error': 'unavailable'}
        if not paths or not isinstance(operation, str) or not re.fullmatch('[a-f0-9]{32}', operation):
            return None
        ticket = self._packages.issue(generation, operation, paths)
        if ticket and generation == self._generation and self._current():
            return {'paths': paths, 'ticket': ticket}
        return {'error': 'unavailable' if ticket else 'invalid'}

    def claim_package(self, ticket: str, operation: str, paths: list[str]) -> bool:
        """Validate once immediately before submitting local paths to the service."""
        generation = self._generation
        return (self._current() and self._packages.claim(ticket, generation, operation, paths)
                and generation == self._generation and self._current())

    def enable_package_drop(self) -> str:
        generation = self._generation
        if not self._current():
            return ''
        with self._drop_lock:
            if not self._unbind_drop:
                self._unbind_drop = bind_package_drop(self._window, self._receive_drop)
            if not self._unbind_drop or generation != self._generation or not self._current():
                return ''
            if not self._drop_channel:
                self._drop_channel = uuid4().hex
            return self._drop_channel

    def _receive_drop(self, source, channel, event):
        generation, origin = self._generation, self._origin
        if not channel or channel != self._drop_channel or not source.startswith(origin + '/'):
            return

        def issue(operation, paths):
            ticket = self._packages.issue(generation, operation, paths)
            return ticket if generation == self._generation and self._current() else ''

        def receive():
            if generation == self._generation and channel == self._drop_channel and self._current():
                _package_drop(self._window, origin, event, issue)

        threading.Thread(target=receive, daemon=True).start()

    def open_folder(self, path: str) -> None:
        if (not self._current() or not isinstance(path, str) or not os.path.isabs(path)
                or path.replace('\\', '/').startswith('//') or not os.path.isdir(path)):
            return
        if sys.platform == 'win32':
            os.startfile(path)
        else:
            subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', path])

    def open_url(self, url: str) -> None:
        if self._current() and isinstance(url, str) and urllib.parse.urlsplit(url).scheme in ('http', 'https'):
            webbrowser.open(url)


def start_desktop(view, connect) -> None:
    """WebView2 的私密模式在每次建窗时删除所有共用 Cookie。每次运行单独创建临时配置目录。"""
    import sys
    import tempfile

    if (sys.platform == 'darwin' or sys.platform.startswith('linux')) and hasattr(view, 'guilib'):
        from gui_unix import start_webkit
        start_webkit(view, connect)
        return
    if sys.platform != 'win32':
        view.start(connect)
        return
    from time import sleep
    directory = tempfile.TemporaryDirectory(prefix='rt-webview-')
    try:
        view.start(connect, private_mode=False, storage_path=directory.name)
    finally:
        # WebView2 关闭后仍可能短暂持有缓存文件。只重试本轮临时目录的清理。
        for attempt in range(11):
            try:
                directory.cleanup()
                break
            except OSError as exc:
                if attempt == 10 or (not isinstance(exc, PermissionError) and getattr(exc, 'winerror', None) != 145):
                    raise
                sleep(.2)
