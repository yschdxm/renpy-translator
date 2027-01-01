"""Visible DesktopWindows against the actual service and its bundled Vue files."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit

from smoke import seed, service


def wait_for(condition, stage, seconds=20):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return
        time.sleep(.15)
    raise TimeoutError(stage)


def exercise(port):
    import webview
    from gui_windows import DesktopWindows, start_desktop
    from local_service import desktop_identity

    home = Path(os.environ['RT_HOME'])
    expected = os.environ.pop('RT_PROBE_SERVICE')

    def identity(current):
        pair = desktop_identity(current, home) if current == port else None
        return pair if pair and pair[1] == expected else None

    if home.resolve() != Path.cwd().resolve() or not identity(port):
        raise RuntimeError('not the isolated fixture instance')
    group = DesktopWindows(webview, 'en', lambda current: bool(identity(current)), identity=identity)
    window = group.create()
    completed = []

    def check():
        def expect(js, stage):
            wait_for(lambda: window.evaluate_js(js), stage)
            print('WebView:', stage, flush=True)

        if not window.events.loaded.wait(15):
            raise TimeoutError('boot page')
        group.connected(port)
        expect("!!document.querySelector('header.bar .theme-switch') && "
               "document.visibilityState === 'visible' && innerWidth > 300 && innerHeight > 200",
               'visible workspace')
        window.run_js("document.querySelector('header.bar button[title*=\"Ctrl+K\"]').click()")
        expect("!!document.querySelector('.picker input')", 'project switcher')
        window.run_js("""
          const input = document.querySelector('.picker input')
          input.value = 'absent-project'
          input.dispatchEvent(new Event('input', {bubbles: true}))
        """)
        expect("document.querySelector('.picker input').value === 'absent-project' && "
               "!document.querySelector('.picker .options button')", 'empty search')
        window.run_js("""
          const search = document.querySelector('.picker input')
          search.value = 'sample'
          search.dispatchEvent(new Event('input', {bubbles: true}))
        """)
        expect("document.querySelector('.picker .options button')?.innerText.trim() === 'sample'",
               'project found')
        window.run_js("document.querySelector('.picker .options button').click()")
        frame = """document.querySelector('iframe[title="sample"]')?.contentDocument"""
        expect(frame + "?.querySelector('.app-header')?.clientHeight > 0", 'project loaded')
        window.run_js("window.dispatchEvent(new KeyboardEvent('keydown', "
                      "{key:'j',ctrlKey:true,bubbles:true}))")
        expect(frame + "?.querySelector('.n-drawer')?.clientHeight > 0", 'jobs drawer')
        window.run_js("window.dispatchEvent(new KeyboardEvent('keydown', "
                      "{key:'j',ctrlKey:true,bubbles:true}))")
        expect("!" + frame + "?.querySelector('.n-drawer')", 'drawer closed')
        # WebKitGTK takes a UTF-8 byte count. Keep the JS source ASCII even on a Chinese UI.
        def click(selector, text):
            button = (f"Array.from({frame}.querySelectorAll('{selector}'))"
                      f".find(e => e.clientHeight && e.innerText.trim() === {json.dumps(text)})")
            expect("!!" + button, text)
            window.run_js(button + ".click()")

        click('.app-sider span, .app-sider a, .app-sider .n-menu-item-content-header', '对话')
        click('tbody tr:first-child span, tbody tr:first-child div', '（点击输入译文）')
        expect(frame + "?.querySelector('.n-modal textarea')?.clientHeight > 0", 'edit dialog')
        value = json.dumps('WebView-校对')
        window.run_js(f"""
          const editor = {frame}.querySelector('.n-modal textarea')
          editor.value = {value}
          editor.dispatchEvent(new editor.ownerDocument.defaultView.Event('input', {{bubbles:true}}))
        """)
        click('.n-modal button', '保存')
        expect(frame + f"?.querySelector('tbody')?.innerText.includes({value})",
               'manual edit visible')
        expect("!" + frame + "?.querySelector('.n-modal textarea') && "
               "!document.querySelector('iframe[title=sample][inert]')", 'editor closed')
        completed.append(True)
        if not window._js_api.window_action('close') or not window.events.closed.wait(20):
            raise TimeoutError('workspace did not acknowledge close')
        print('WebView: closed', flush=True)

    def run():
        try:
            check()
        except BaseException:
            import traceback
            traceback.print_exc()
            os._exit(1)

    start_desktop(webview, run)
    if not completed or not group.stopped.wait(10):
        raise RuntimeError('desktop closed before checks completed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=lambda p: Path(p).resolve(strict=True))
    parser.add_argument('--tray', action='store_true', help='also verify default tray startup')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='rt-window-', ignore_cleanup_errors=True) as tmp:
        home = Path(tmp)
        os.environ.update(RT_HOME=tmp, PYTHON_DOTENV_DISABLED='1', RT_LAN_ENABLED='false')
        seed(home)
        from server.appdb import AppDatabase
        db = AppDatabase(home / 'data' / 'app.db')
        db.set_setting('project_defaults', '{"ui_locale":"zh-Hans"}')
        db.close()
        if args.tray:
            from gui_layout import Layout
            with service(home, args.exe, tray=True) as (api, _, proc):
                wait_for(lambda: proc.poll() is None and 0 in Layout().slots,
                         'default window did not report native geometry', 45)
                print('default tray + native window geometry passed', flush=True)
        with service(home, args.exe) as (api, url, _):
            port = urlsplit(url).port
            subprocess.run([sys.executable, __file__, '--probe', str(port)],
                           cwd=home, check=True, timeout=120,
                           env=dict(os.environ, RT_PROBE_SERVICE=api('health')['service_id']))
            if Path(api('health')['home']).resolve() != home.resolve():
                raise RuntimeError('service changed after window close')
        with service(home, args.exe) as (api, _, _):
            sid = api('sessions', {'name': 'sample'})['sid']
            rows = api(f'sessions/{sid}/texts/dialogue?size=100')['rows']
            edited = [row for row in rows if row['translated_text']]
            if len(edited) != 1 or edited[0]['translated_text'] != 'WebView-校对':
                raise RuntimeError('manual edit lost after restart')
            print('WebView: persisted edit after restart', flush=True)


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--probe':
        import faulthandler
        faulthandler.dump_traceback_later(90)
        exercise(int(sys.argv[2]))
    else:
        main()
