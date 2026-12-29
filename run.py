"""Ren'Py 翻译工具统一入口

用法:
    python run.py                  # 托盘模式（默认，无窗口驻系统托盘）
    python run.py --mode gui       # GUI 模式（pywebview 桌面窗口，关窗即退）
    python run.py --mode web       # WebUI 模式（自动打开浏览器）
    python run.py --mode server    # 前台服务（调试用，Ctrl+C 停止）
    python run.py --mode stop      # 停止后台服务

架构:
    服务以分离进程常驻后台（server-detached），托盘/窗口/浏览器只是界面。
    关闭任何界面进程都不影响任务；托盘菜单可重新打开界面或退出服务。
"""
import argparse
import faulthandler
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from pathlib import Path

# Windows 编码（windowed exe 无控制台时 stdout 为 None，跳过）
if sys.platform == "win32" and sys.stdout is not None:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 打包资源根（src/、web/dist）：冻结后在 _MEIPASS
if getattr(sys, 'frozen', False):
    BUNDLE = Path(sys._MEIPASS)
else:
    BUNDLE = Path(__file__).resolve().parent

sys.path.insert(0, str(BUNDLE / "src"))
from launcher_locale import failure_html, service_error, startup_html, startup_locale, startup_messages, MESSAGES
from local_service import (MovePort, bind_local, publish_port, recorded_port, request_local,
                           server_alive as _server_alive, wait_ready)

# 加载 .env（若存在；位置随程序：exe/仓库根旁）
env_file = (Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False)
            else BUNDLE) / ".env"
if env_file.exists():
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())

# 用户数据根（rt_home 三级解析：指针 → 便携 exe 旁 → 平台默认；
# 环境变量 RT_HOME 可覆盖，见 src/rt_home.py）
from rt_home import home as _rt_home, ensure_usable_home, open_diagnostic_stream  # noqa: E402

# 数据根失效自愈：指针指向已删除/离线路径时（v0.5.2 窗口版曾弹
# PyInstaller 未处理异常框、直接无法启动），能重建则重建（空数据根 +
# 旗标），盘符缺失则回退平台默认目录；RT_HOME 覆盖保证进程内后续
# home() 调用一致，旗标经 /api/health 暴露给前端弹应用内警告
HOME, _home_broken, _home_recreated = ensure_usable_home(_rt_home())
if _home_broken:
    os.environ['RT_HOME'] = str(HOME)
    os.environ['RT_HOME_BROKEN'] = _home_broken
elif _home_recreated:
    os.environ['RT_HOME_RECREATED'] = _home_recreated

# 打包版普通 print 不进入文件。仅保留标准错误、崩溃与应用错误。
def _log_location(filename):
    with open_diagnostic_stream(HOME, filename) as stream:
        return stream.name if stream.name != os.devnull else '日志不可写，请检查数据目录与临时目录权限'


if getattr(sys, 'frozen', False) and sys.stdout is None:
    sys.stdout = open(os.devnull, 'w', encoding='utf-8')
    if sys.stderr is None:
        filename = ('server.log' if 'server-detached' in sys.argv else
                    'gui.log' if {'gui', 'gui-wait'}.intersection(sys.argv) else 'launcher.log')
        sys.stderr = open_diagnostic_stream(HOME, filename)

# 段错误/致命信号时把全线程 Python 栈打进 stderr（随启动器日志落盘）。
# 2026-11-30 update 管线两次瞬时 Segmentation fault 无任何 OS 痕迹，
# 常驻 faulthandler 让下次崩溃可直接定位调用栈（仅崩溃瞬间有开销）
faulthandler.enable()

PORT = int(os.environ.get("PORT", 7861))


def _port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        # Windows 默认会对未监听的本机端口重试约两秒。
        s.settimeout(0.15)
        return s.connect_ex(("127.0.0.1", port)) == 0


def _bind_server(sock: socket.socket, port: int) -> int:
    """绑定的套接字直接交给 uvicorn，避免探测后释放端口的竞争窗口。"""
    try:
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        return bind_local(sock, '127.0.0.1', port)
    except OSError as exc:
        try:
            with open_diagnostic_stream(HOME, 'server.log') as stream:
                print(time.strftime('%Y-%m-%d %H:%M:%S'), f'bind 127.0.0.1:{port}', exc, file=stream)
        except OSError:
            pass
        message = service_error(startup_locale(HOME), 'bind_failed', port, str(_log_location('server.log')))
        raise SystemExit(f'{message}\n{exc}') from exc


def _spawn_detached(args: list, log_name: str = None,
                    visible_console: bool = False, home: Path = None):
    """以分离进程启动（父进程退出后存活）

    visible_console=True（开发模式）：开一个独立的可见控制台窗口，
    实时显示该进程日志；窗口随新进程组独立，关启动终端不影响它。
    home：数据根（缺省用进程启动时解析的 HOME；迁移后重启时需传入
    重新解析的新数据根，旧 HOME 已过期）。
    """
    base = home or HOME
    out = None
    if log_name:
        out = open_diagnostic_stream(base, log_name)
    if sys.platform == 'win32':
        if visible_console:
            flags = (subprocess.CREATE_NEW_CONSOLE
                     | subprocess.CREATE_NEW_PROCESS_GROUP)
        else:
            flags = (subprocess.DETACHED_PROCESS
                     | subprocess.CREATE_NEW_PROCESS_GROUP
                     | subprocess.CREATE_NO_WINDOW)
        return subprocess.Popen(
            args,
            stdout=subprocess.DEVNULL if out else None,
            stderr=out if out else None,
            creationflags=flags, cwd=str(base), close_fds=True)
    return subprocess.Popen(
        args,
        stdout=subprocess.DEVNULL if out else None,
        stderr=out if out else None,
        start_new_session=True, cwd=str(base), close_fds=True)


def _self_cmd(mode: str) -> list:
    """以当前形态（冻结 exe / 脚本）再起一个本程序实例"""
    if getattr(sys, 'frozen', False):
        return [sys.executable, '--mode', mode]
    return [sys.executable, str(BUNDLE / 'run.py'), '--mode', mode]


def _running_port(port: int) -> int | None:
    # 兼容没有登记文件的旧服务，但不能打开或关闭其他数据目录的服务。
    home = _rt_home()
    recorded = recorded_port(home)
    if recorded and _server_alive(recorded, home=home):
        return recorded
    if recorded != port and _port_open(port) and _server_alive(port, timeout=.6, home=home):
        return port
    return None


def _await_service(port: int, process=None) -> int:
    actual = wait_ready(port, home=_rt_home(), process=process)
    if not actual:
        key = 'invalid_service' if process and process.poll() is not None else 'timeout'
        raise SystemExit(service_error(startup_locale(HOME), key, port, str(_log_location('server.log'))))
    return actual


def ensure_server(port: int, on_spawn=None) -> int:
    """启动或复用本数据目录的服务，返回其实际端口。"""
    running = _running_port(port)
    if running:
        print(f"检测到后台服务已在运行: http://127.0.0.1:{running}")
        return running

    frozen = getattr(sys, 'frozen', False)
    if frozen:
        process = _spawn_detached(_self_cmd('server-detached'), 'server.log')
    else:
        process = _spawn_detached(_self_cmd('server-detached'), visible_console=True)

    if on_spawn:
        on_spawn()
    actual = _await_service(port, process)
    print(f"后台服务已启动: http://127.0.0.1:{actual}"
          f"（{'日志: logs/server.log' if frozen else '日志见新开的控制台窗口'}）")
    if actual != port:
        print(f"首选端口 {port} 不可用，本次改用 {actual}。")
    return actual


def _package_drop(window, origin, event):
    """Only relay a complete drop back to the originating local page."""
    token = event.get('rtPackageId')
    if not token or not (window.get_current_url() or '').startswith(origin + '/'):
        return
    paths = []
    try:
        for item in event['dataTransfer']['files']:
            path = Path(item['pywebviewFullPath'])
            if (not path.is_absolute() or path.name != item['name']
                    or path.stat().st_size != item['size']
                    or abs(path.stat().st_mtime_ns // 1_000_000 - item['lastModified']) > 2):
                return
            paths.append(str(path))
    except (OSError, KeyError, TypeError, ValueError):
        return
    if paths:
        detail = json.dumps({'token': token, 'paths': paths})
        window.run_js(f"if (location.origin === {json.dumps(origin)}) "
                      f"window.dispatchEvent(new CustomEvent('rt-package-drop', {{detail:{detail}}}))")


def run_gui(port: int, *, wait_only=False):
    """GUI 窗口模式：pywebview 窗口，关窗即退出（服务留后台）"""
    try:
        import webview
    except ImportError:
        raise SystemExit(_webview_missing_msg())

    class JsApi:
        """暴露给前端的原生能力（前端检测 window.pywebview 存在即用）"""

        def set_ui_locale(self, locale: str):
            if isinstance(locale, str) and locale in MESSAGES:
                window.set_title(MESSAGES[locale]['title'])

        def pick_directory(self):
            result = window.create_file_dialog(webview.FOLDER_DIALOG)
            return result[0] if result else None

        def enable_package_drop(self):
            if (window.get_current_url() or '').startswith(url + '/'):
                window.dom.document.on('drop', lambda event: _package_drop(window, url, event))

        def pick_game_files(self):
            selected = window.create_file_dialog(
                webview.OPEN_DIALOG, allow_multiple=True,
                file_types=('Game (*.zip;*.apk;*.apks;*.xapk;*.obb;*.rpa)',))
            return list(selected or ())

        def pick_zip(self):
            result = window.create_file_dialog(
                webview.OPEN_DIALOG, file_types=('ZIP (*.zip)',))
            return result[0] if result else None

        def open_folder(self, path):
            # 只打开已存在的目录：前端传的是服务端导出/数据目录，这里是纵深防御——
            # 万一有页面被诱导调用桥接口，也不至于用它启动可执行文件或 UNC 路径
            if not path or not os.path.isdir(path):
                return
            if sys.platform == 'win32':
                os.startfile(path)  # noqa: S606（本地工具，路径来自服务端导出）
            elif sys.platform == 'darwin':
                subprocess.Popen(['open', path])
            else:
                subprocess.Popen(['xdg-open', path])

        def open_url(self, url):
            """外部浏览器打开（更新弹窗的下载页等；浏览器模式下前端直接 window.open）"""
            # 只放行 http(s)：webbrowser.open 会把 file:// 之类直接交给系统处理
            if urllib.parse.urlsplit(str(url)).scheme not in ('http', 'https'):
                return
            webbrowser.open(url)

        def close_window(self):
            """后端广播 shutdown 后，前端调用此方法关闭窗口"""
            window.destroy()

    url = f"http://127.0.0.1:{port}"
    language = startup_locale(HOME)
    window = webview.create_window(
        MESSAGES[language]['title'],
        html=startup_html(language),
        width=1440, height=900, min_size=(1100, 700),
        js_api=JsApi(),
        # 125% DPI 下 WebView2 内容与窗口边框可能有 1-2px 取整缝隙，
        # 露出窗口底色（默认白）形成"白边"；用应用底色让其不可见
        background_color='#101014',
        # 允许页面文本拖选复制（默认 False：非输入框文字不可选——
        # 原文/译文精润需要复制；译文拖选不弹编辑窗由前端选区检测配合）
        text_select=True,
    )

    # 看门狗：服务异常死掉（崩溃/被杀）时向前端发提示事件；持续失联
    # 约 60 秒后自动关窗——托盘「退出服务」的关停广播若恰逢 SSE 断线
    # 重连会漏收，不关窗 GUI 进程就成无界面的残留进程。
    # （正常退出服务由后端广播 shutdown，前端自行关窗，见 JsApi.close_window；
    #  迁移重启的服务中断只有几秒，远低于 60s 阈值，不会误关）
    def _watchdog():
        nonlocal port, url
        time.sleep(5)  # 启动宽限
        fails = 0
        notified = False
        while True:
            time.sleep(2)
            home = _rt_home()
            current = recorded_port(home) or port
            if _server_alive(current, home=home):
                if current != port:
                    port = current
                    url = f"http://127.0.0.1:{port}"
                    window.load_url(url)
                fails = 0
                notified = False
            else:
                fails += 1
                if fails >= 3 and not notified:
                    notified = True
                    try:
                        window.evaluate_js(
                            "window.dispatchEvent(new Event('rt-server-lost'))")
                    except Exception:
                        pass
                if fails >= 30:
                    # 走 JS 桥调 close_window（与广播路径一致），
                    # 避免在非 GUI 线程直接 destroy
                    try:
                        window.evaluate_js(
                            "window.pywebview && window.pywebview.api"
                            " && window.pywebview.api.close_window()")
                    except Exception:
                        pass
                    return

    def connect():
        nonlocal port, url
        try:
            # 托盘冷启动已派生后台进程，窗口只等待，避免重复拉起服务。
            port = _await_service(port) if wait_only else ensure_server(port)
            url = f"http://127.0.0.1:{port}"
            window.events.loaded.wait(15)
            if not window.events.closed.is_set():
                window.load_url(url)
                threading.Thread(target=_watchdog, daemon=True).start()
        except (SystemExit, Exception) as exc:
            print(f'启动失败：{exc}', file=sys.stderr, flush=True)
            window.events.loaded.wait(5)
            if not window.events.closed.is_set():
                window.load_html(failure_html(language, str(exc), str(_log_location('gui.log')), url))

    webview.start(connect)
    # 窗口关闭：服务留在后台，任务不受影响
    print("窗口已关闭。服务仍在后台运行（可用托盘或 run.py 重新打开界面）")


def _webview_missing_msg() -> str:
    if sys.platform.startswith('linux'):
        return ("GUI 窗口需要系统 GTK/WebKit 支持："
                "sudo apt install python3-gi gir1.2-webkit2-4.1，"
                "或改用托盘/浏览器模式")
    return "GUI 窗口模式需要 pywebview（uv add pywebview）"


def _load_tray_icon_image():
    """加载应用图标（installer/make_icon.py 生成，打包进 assets/）"""
    from PIL import Image
    for p in (BUNDLE / 'assets' / 'icon.png',
              BUNDLE / 'installer' / 'icon.png'):
        if p.exists():
            return Image.open(p)
    # 兜底：运行时画一个（图标文件丢失时不至于起不来）
    img = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
    from PIL import ImageDraw
    ImageDraw.Draw(img).rounded_rectangle(
        (2, 2, 62, 62), radius=14, fill=(59, 130, 246, 255))
    return img


def run_tray(port: int):
    """托盘模式（默认）：无窗口驻系统托盘

    服务在独立分离进程，窗口/浏览器也是独立进程——
    任何界面关闭都不影响服务与任务，仅「退出服务」会停止服务。
    """
    try:
        import pystray
    except ImportError:
        raise SystemExit("托盘模式需要 pystray：uv add pystray pillow")

    # 托盘拉起的界面进程：正常关停由后端广播 shutdown、前端自关；
    # 漏收广播（SSE 断线重连窗口）的残留由 quit_all 兜底终止
    from gui_launcher import GuiLauncher
    gui_mode = 'gui-wait'
    gui_launcher = GuiLauncher(lambda: _spawn_detached(_self_cmd(gui_mode), 'gui.log'))
    port = ensure_server(port, on_spawn=gui_launcher.open)
    gui_mode = 'gui'

    def open_window(icon=None, item=None):
        gui_launcher.open()

    def open_browser(icon=None, item=None):
        if actual := _running_port(port):
            webbrowser.open(f"http://127.0.0.1:{actual}")

    def quit_all(icon, item):
        try:
            stop_server(port)
        except SystemExit:
            return  # 停止超时（服务正忙）：托盘保持驻留，用户可稍后再试
        # 兜底终止漏收关停广播的界面进程：杀进程树（terminate 只杀
        # 单进程，WebView2 子进程不会跟着退）
        from proc_registry import kill_tree
        p = gui_launcher.process
        if p is not None and p.poll() is None:
            kill_tree(p)
        icon.stop()

    labels = startup_messages(HOME)
    icon = pystray.Icon(
        'renpy-translator', _load_tray_icon_image(), labels['title'],
        menu=pystray.Menu(
            pystray.MenuItem(labels['open'], open_window, default=True),
            pystray.MenuItem(labels['browser'], open_browser),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(labels['quit'], quit_all),
        ))
    # 启动时顺便开一个窗口（首次使用体验）
    if gui_launcher.process is None:
        open_window()
    icon.run()


def run_web(port: int):
    port = ensure_server(port)
    url = f"http://127.0.0.1:{port}"
    print(f"WebUI: {url}（服务常驻后台，关闭浏览器不影响任务）")
    webbrowser.open(url)


def run_server(port: int, detached: bool = False):
    """前台跑服务（--mode server 调试用 / server-detached 由 ensure_server 拉起）"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        actual = _bind_server(sock, port)
        try:
            with publish_port(HOME, actual) as move:
                preferred = int(os.environ.pop('_RT_RESTART_PREFERRED', port)) if detached else port
                _serve_bound(sock, preferred, actual, move)
        except BlockingIOError as exc:
            raise SystemExit(str(exc)) from exc
    if detached:
        _finish_detached(preferred)


def _serve_bound(sock: socket.socket, preferred: int, port: int, move: MovePort) -> None:
    os.environ['PORT'] = str(port)  # MCP 与设置页使用实际地址，外部配置保持不变。
    print(f"本机服务 http://127.0.0.1:{port}" + (
        f"（首选端口 {preferred} 不可用，已自动改用空闲端口）" if preferred != port else ''), flush=True)
    import server.app  # noqa: F401 让 PyInstaller 追踪 uvicorn 字符串入口
    import uvicorn

    app = server.app.create_app()
    app.state.local_ports = (preferred, port)
    app.state.move_service_port = move
    config = uvicorn.Config(
        app,
        host="127.0.0.1", port=port, proxy_headers=False, log_level="error" if getattr(sys, "frozen", False) else "info",
        access_log=False,  # 请求日志由 server.app 中间件按状态码分级
        # 优雅关闭的连接等待上限：SSE 长连接/半开 TCP 可能永不关闭，
        # 不设上限 uvicorn 会卡在 "Shutting down"（进程残留、控制台不关）
        timeout_graceful_shutdown=5,
    )
    try:
        uvicorn.Server(config).run(sockets=[sock])
    except KeyboardInterrupt:
        # uvicorn 已完成优雅关闭（lifespan：关库、取消任务），静默即可
        pass


def _finish_detached(preferred: int) -> None:
    # 冻结环境下解释器退出可能被残留线程卡住
    # （优雅关闭已在上面完成），显式退出保证服务进程可终止
    try:
        sys.stdout.flush()
    except Exception:
        pass
    # 迁移后自动重启：server.api.system.schedule_restart 写好标记后
    # 触发优雅退出走到这里。数据根已切换（指针已改），必须重新解析
    # rt_home，不能用进程启动时缓存的 HOME。
    from rt_home import home as _cur_home
    cur = _cur_home()
    flag = cur / 'data' / 'restart.flag'
    if flag.exists():
        flag.unlink(missing_ok=True)
        # 迁移重启先尝试维持浏览器的原地址，同时保留首选端口用于提示。
        os.environ['_RT_RESTART_PREFERRED'] = str(preferred)
        _spawn_detached(_self_cmd('server-detached'), 'server.log',
                        home=cur)
    os._exit(0)


def stop_server(port: int):
    port = _running_port(port)
    if port is None:
        recorded = recorded_port(_rt_home())
        if recorded and _port_open(recorded):
            raise SystemExit(service_error(startup_locale(_rt_home()), 'invalid_service', recorded,
                                           str(_log_location('server.log'))))
        print("后台服务未在运行")
        return
    try:
        request_local(port, 'POST', '/api/shutdown', timeout=5)
    except Exception:
        pass  # 服务可能已开始退出，连接断开属正常
    deadline = time.time() + 10
    while time.time() < deadline:
        if not _port_open(port):
            print("后台服务已停止")
            return
        time.sleep(0.3)
    raise SystemExit("停止超时（10 秒）——服务可能在执行长任务，请稍后再试")


def main_cli():
    parser = argparse.ArgumentParser(description="Ren'Py 翻译工具")
    parser.add_argument('--mode', default='tray',
                        choices=['tray', 'gui', 'gui-wait', 'web', 'server',
                                 'server-detached', 'stop'])
    args = parser.parse_args()

    if args.mode in ('gui', 'gui-wait'):
        run_gui(PORT, wait_only=args.mode == 'gui-wait')
    elif args.mode == 'web':
        run_web(PORT)
    elif args.mode == 'server':
        run_server(PORT)
    elif args.mode == 'server-detached':
        run_server(PORT, detached=True)
    elif args.mode == 'stop':
        stop_server(PORT)
    else:
        run_tray(PORT)


if __name__ == '__main__':
    try:
        main_cli()
    except SystemExit:
        raise
    except Exception:
        # 无控制台环境下异常不能静默死：写启动器日志后原样抛出
        import traceback
        try:
            with open_diagnostic_stream(HOME, 'launcher.log') as f:
                f.write('\n' + traceback.format_exc() + '\n')
        except OSError:
            pass
        raise
