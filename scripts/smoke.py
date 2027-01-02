"""本地临时数据根 + 仅回环模拟模型的可重复验收。"""
import argparse
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import HTTPCookieProcessor, Request, ProxyHandler, build_opener
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]


def seed(home, *, layout=False):
    from db import ProjectDatabase
    from server.appdb import AppDatabase

    folder = home / 'projects' / 'sample'
    folder.mkdir(parents=True)
    db = ProjectDatabase(folder / 'project.db')
    db.connect()
    try:
        ids = range(1, 66)
        db.set_meta('tl_target_language', 'chinese')
        if layout:
            db.set_source_language_profile('project', detected_lang='en')
        db.insert_characters([dict(variable=f'a{i}', display_name=f'Anna{i}', cn_name='') for i in ids])
        db.insert_dialogues([dict(file_path='game/start.rpy', label='start', line_number=i,
                                  character=f'a{i}', original_text=f'Welcome {i}') for i in ids])
        db.insert_ui_texts([dict(file_path='game/ui.rpy', label='', line_number=i,
                                 original_text=f'Harbor {i}') for i in ids])
        for i in ids:
            db.add_glossary_term('Harbor 61' if layout and i == 64 else f'Example{i}', f'示例{i}')
    finally:
        db.close()
    app = AppDatabase(home / 'data' / 'app.db')
    from server.version import app_version
    app.set_setting('current_project', 'sample')
    app.set_setting('auto_update_check', '0')
    app.set_setting('setup_done', 'kept')
    app.set_setting('changelog_shown_version', app_version())
    app.close()


class Model(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.calls.append(req)
        self.reply(req)

    def reply(self, req):
        failure = len(self.server.calls) == 1
        self.send_response(401 if failure else 200)
        stream = req.get('stream') and not failure
        self.send_header('Content-Type', 'text/event-stream' if stream else 'application/json')
        self.end_headers()
        if failure:
            self.wfile.write(b'{"error":{"message":"fixture rejected","type":"invalid_api_key"}}')
            return
        args = dict(translations=[dict(id=1, translation=getattr(self.server, 'translation', '港口一'))], terms=[])
        fn = dict(name='submit_translations', arguments=json.dumps(args))
        tool = dict(id='fixture', type='function', function=fn)
        if stream:
            tool['index'] = 0
        msg = dict(role='assistant', content=None, tool_calls=[tool])
        choice = dict(index=0, finish_reason='tool_calls')
        choice['delta' if stream else 'message'] = msg
        resp = dict(id='fixture', model='mock', created=0, choices=[choice],
                    object='chat.completion.chunk' if stream else 'chat.completion',
                    usage=dict(prompt_tokens=40, completion_tokens=20, total_tokens=60,
                               prompt_tokens_details=dict(cached_tokens=12, cache_creation_input_tokens=18),
                               completion_tokens_details=dict(reasoning_tokens=6)))
        data = json.dumps(resp)
        if stream:
            data = 'data: ' + data + '\n\ndata: [DONE]\n\n'
        self.wfile.write(data.encode())


def _tray_children(proc):
    """Only direct launcher's descendants. The GUI normally survives service shutdown."""
    import psutil
    if proc.poll() is not None:
        return []
    try:
        return psutil.Process(proc.pid).children(recursive=True)
    except psutil.NoSuchProcess:
        return []


def _finish_children(children):
    import psutil
    for child in reversed(children):
        try:
            if child.is_running():
                child.terminate()
        except psutil.NoSuchProcess:
            pass
    _, remaining = psutil.wait_procs(children, timeout=5)
    for child in remaining:
        try:
            child.kill()
        except psutil.NoSuchProcess:
            pass
    if psutil.wait_procs(remaining, timeout=5)[1]:
        raise RuntimeError('test tray descendants still running')


@contextmanager
def service(home, exe, *, portable=False, tray=False):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    url = f'http://127.0.0.1:{port}'
    command = [str(exe)] if exe else [sys.executable, str(ROOT / 'run.py')]
    opener = build_opener(ProxyHandler({}), HTTPCookieProcessor())

    def api(path, body=None, method=None):
        req = Request(url + '/api/' + path, method=method,
                      data=None if body is None else json.dumps(body).encode(),
                      headers={'Content-Type': 'application/json'})
        with opener.open(req, timeout=90 if path == 'health/deep' else 30) as response:
            return response.read() if path == 'logs/report' else json.load(response)

    env = dict(os.environ, PORT=str(port), NO_PROXY='127.0.0.1,localhost',
               PYTHON_DOTENV_DISABLED='1', RT_LAN_ENABLED='false')
    if portable:
        env.pop('RT_HOME', None)
        env['APPDATA'] = str(home.parent / 'profile')
    with (home / 'server.txt').open('ab') as log:
        proc = subprocess.Popen(command if tray else command + ['--mode', 'server-detached'], cwd=home,
                                env=env,
                                stdout=log, stderr=log,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        ready = False
        try:
            for _ in range(120):
                if proc.poll() is not None:
                    raise RuntimeError((home / 'server.txt').read_text(errors='replace')[-1200:])
                try:
                    health = api('health')
                    assert Path(health['home']).resolve() == home.resolve()
                    ready = True
                    break
                except OSError:
                    time.sleep(.25)
            assert ready and api('health/deep')['ok']
            status = api('logs/status')
            assert status['production'] == bool(exe) and status['verbose'] != bool(exe)
            print('health + deep', health['version'], 'production', bool(exe), flush=True)
            yield api, url, proc
        finally:
            children = _tray_children(proc) if tray else []
            if ready and proc.poll() is None:
                try:
                    api('shutdown', {})
                    if not tray:
                        proc.wait(timeout=12)
                except (OSError, subprocess.TimeoutExpired):
                    pass
            try:
                if tray and ready:
                    for _ in range(100):
                        with socket.socket() as sock:
                            if sock.connect_ex(('127.0.0.1', port)) != 0:
                                break
                        time.sleep(.2)
                    else:
                        raise RuntimeError('tray service did not stop')
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=10)
                if children:
                    _finish_children(children)


def job(api, path, expected='succeeded', body=None, *, polls=300):
    ident = api(path, body or {})['job_id']
    assert ident
    # 全局任务轮询不刷新标签的租期。慢速 APK 构建沿用工作区的 45 秒心跳。
    session = '/'.join(path.split('/')[:2]) if path.startswith('sessions/') else None
    renew_at = time.monotonic() + 45
    for _ in range(polls):
        if session and time.monotonic() >= renew_at:
            api(session + '/renew', {})
            renew_at = time.monotonic() + 45
        result = api('jobs/' + ident)
        if result['status'] in ('failed', 'cancelled', 'interrupted', 'succeeded'):
            assert result['status'] == expected, (path, result.get('error'), result['status'])
            print(path, expected, flush=True)
            return ident
        time.sleep(.1)
    raise TimeoutError(path)


def verify_windows_tools(folder):
    from rpyc_decompiler import _BOOTSTRAP
    python = folder / 'tools/python-embed/python.exe'
    unrpyc = folder / 'tools/unrpyc/unrpyc.py'
    subprocess.run([str(python), '-c', _BOOTSTRAP, str(unrpyc), '--help'],
                   cwd=folder, stdout=subprocess.DEVNULL, check=True, timeout=30,
                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def run(home, model, options):
    os.environ['RT_HOME'] = str(home)
    for key in ('OPENAI_API_KEY', 'DEEPSEEK_API_KEY', 'ANTHROPIC_API_KEY'):
        os.environ.pop(key, None)
    seed(home, layout=options.layout)
    if options.layout:
        from PIL import ImageFont
        (home / 'fonts').mkdir(exist_ok=True)
        (home / 'fonts' / 'fixture-preview.ttf').write_bytes(ImageFont.load_default().font_bytes)
    with service(home, options.exe, portable=bool(options.portable_zip)) as (api, url, _):
        api('logs/client', dict(id='aabbccddeeff', source='vue', type='Fixture'))
        folder = Path(api('logs/status')['path'])
        assert folder.resolve() == (home / 'logs').resolve()
        assert b'aabbccddeeff' in (folder / 'app.log').read_bytes()
        with ZipFile(io.BytesIO(api('logs/report'))) as report:
            assert b'aabbccddeeff' in report.read('diagnostics.json')
        api('logs/verbose?enabled=true', method='PUT')
        api('configs', dict(name='sample', model='mock', api_key='fixture-only-secret',
                            api_base=f'http://127.0.0.1:{model.server_port}/v1',
                            provider='custom', max_context=32768, max_tokens=4096))
        api('configs/sample/activate', {})
        if options.layout:
            api('configs', dict(name='cache-fixture', model='qwen3.8-flash', provider='dashscope',
                                api_base='https://dashscope.aliyuncs.com/compatible-mode/v1',
                                max_context=32768, max_tokens=4096))
            assert not next(c for c in api('configs') if c['name'] == 'cache-fixture')['explicit_cache']
        project = 'sessions/' + api('sessions', {'name': 'sample'})['sid']
        original = job(api, project + '/texts/ui/translate-page', 'failed', dict(size=1))
        assert len(model.calls) == 1
    with service(home, options.exe, portable=bool(options.portable_zip)) as (api, url, _):
        project = 'sessions/' + api('sessions', {'name': 'sample'})['sid']

        def save_text(kind, item_id, text):
            base = project + '/texts/' + kind
            row = next(r for r in api(base + '?size=100')['rows'] if r['id'] == item_id)
            api(f'{base}/{item_id}', dict(translated_text=text, expected_revision=row['row_revision'],
                expected_translation=row['translated_text'], source_version=row['source_version'],
                tl_language=row['tl_language']), 'PATCH')

        job(api, f'jobs/{original}/resume')
        assert len(model.calls) == 2
        with ZipFile(io.BytesIO(api('logs/report'))) as report:
            record = report.read('diagnostics.json')
            assert original.encode() in record and b'fixture-only-secret' not in record
            assert b'Harbor' not in record
        assert model.calls[0]['messages'] == model.calls[1]['messages']
        assert not api(f'jobs/{original}/resume', {})['job_id']
        entries = api('logs/api')['entries']
        assert len(entries) == 2 and 'request' not in entries[0]
        detail = api('logs/api/' + str(entries[-1]['id']))
        assert detail['request']['messages'] and 'fixture-only-secret' not in json.dumps(detail)
        assert detail['response'] and entries[-1]['ok'] and not entries[0]['ok']
        assert detail['tokens'] == dict(input=40, output=20, hit=12, write=18, uncached=10,
                                        reasoning=6, miss=28)
        assert entries[0]['tokens']['hit'] is None
        assert all('prompt_cache_key' not in call and 'cache_control' not in json.dumps(call)
                   for call in model.calls)
        if options.layout:
            # 便携版重启后恢复仅记录错误。日志页验收需要本次导出的正常任务事件。
            api('logs/verbose?enabled=true', method='PUT')
            assert api('logs/status')['verbose']
        job(api, 'projects/sample/export-zip')
        with ZipFile(home / 'exports/sample/sample-project.zip') as package:
            assert 'sample/project.db' in package.namelist() and package.testzip() is None
            restored = home / 'restore.db'
            restored.write_bytes(package.read('sample/project.db'))
            from db import ProjectDatabase
            recovered = ProjectDatabase(restored)
            recovered.connect()
            try:
                assert recovered.get_ui_text_count()['translated'] == 1, '导出包丢失已确认译文'
            finally:
                recovered.close()
        if options.layout:
            target = next(p['target'] for p in api('projects') if p['name'] == 'sample')
            # 仅在独立的布局样本中植入跨页异常。用 API 保存，复用真实的版本与活动层检查。
            for i in range(50, 64):
                api(f'{project}/names/Anna{i}', dict(variable=f'a{i}', cn_name=f'安娜{i}（译注：样本）'), 'PATCH')
            save_text('ui', 61, '港口 %dHP')
            save_text('dialogue', 9, '校对（译者注：样本）' + '长文本排版' * 50)
            counts = api(project + '/export/info')['quality']['counts']
            assert counts['name'] == 14 and counts['ui'] >= 1 and counts['dialogue'] == 1
            from db import ProjectDatabase
            second = home / 'projects' / 'second'
            second.mkdir()
            db = ProjectDatabase(second / 'project.db')
            db.connect()
            db.close()
            # 浏览器有自己的会话。验收可能长于空闲租期，先释放脚本的旧会话，
            # 之后凭同一身份与代次重新打开，同时验证关闭后仍能取回已保存结果。
            scope = api(project)
            assert api(project, method='DELETE')['closed']
            subprocess.run(['node', str(ROOT / 'web/scripts/workspace-check.mjs'), url],
                           check=True, cwd=ROOT, timeout=90)
            subprocess.run(['node', str(ROOT / 'web/scripts/layout-check.mjs'), url, '--fixture'],
                           check=True, cwd=ROOT, timeout=360)
            assert len(model.calls) == 2, '仅打开、筛选和编辑异常不得发送模型请求'
            restored_tab = api('sessions', dict(project_id=scope['project_id'], generation=scope['generation']))
            assert restored_tab['project_id'] == scope['project_id'] and restored_tab['sid'] != scope['sid']
            project = 'sessions/' + restored_tab['sid']
            assert api(project + '/export/info')['quality']['counts'] == counts
            conflict, = api(project + '/export/override-conflicts')['rows']
            assert (conflict['entry'], conflict['injected']) == ('港口 %dHP', '示例64')
            save_text('ui', 61, '')
            assert api('prompts')['template_locale'] == 'ar'
            assert next(p['target'] for p in api('projects') if p['name'] == 'sample') == target
        task = api('scheduled', dict(name='fixture', kind='texts.translate-all.ui',
                                     project='sample', params=dict(search='Harbor 65'),
                                     schedule_type='delay', schedule=dict(minutes=360)))
        path = 'scheduled/' + str(task['id'])
        job(api, path + '/run-now')
        assert len(model.calls) == 3
        assert 'Harbor 65' in json.dumps(model.calls[-1]['messages'])
        rows = api(project + '/texts/ui?size=100')['rows']
        assert {r['original_text'] for r in rows if r['translated_text']} == {'Harbor 1', 'Harbor 65'}
        assert not api(path + '/run-now', {})['job_id']
        assert len(model.calls) == 3
        assert api(path, method='DELETE')['ok']
        assert not api('scheduled')['tasks']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--layout', action='store_true')
    package = parser.add_mutually_exclusive_group()
    package.add_argument('--exe', type=lambda p: Path(p).resolve(strict=True))
    package.add_argument('--portable-zip', type=lambda p: Path(p).resolve(strict=True),
                         help='在 Windows 临时目录解压本次构建的便携包，不覆盖子进程 RT_HOME')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='rt-smoke-') as tmp:
        home = Path(tmp)
        if args.portable_zip:
            if sys.platform != 'win32':
                parser.error('--portable-zip 仅支持 Windows')
            with ZipFile(args.portable_zip) as archive:
                assert archive.testzip() is None
                archive.extractall(home)
            home = home / 'renpy-translator'
            args.exe = (home / 'renpy-translator.exe').resolve(strict=True)
            assert not (home / '.rt_home').exists()
            verify_windows_tools(home)
        with ThreadingHTTPServer(('127.0.0.1', 0), Model) as server:
            server.calls = []
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                run(home, server, args)
            finally:
                server.shutdown()
    print('smoke passed')
