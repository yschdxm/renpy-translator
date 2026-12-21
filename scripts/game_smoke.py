"""用本地 SDK 运行合成游戏，走项目创建、翻译失败恢复、人工编辑和成品导出。"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer
from zipfile import ZipFile

from smoke import Model, ROOT, job, service


GAME = '''
define config.save_directory = None
define config.name = "Local probe"

init python:
    from renpy.arguments import register_command
    def record_line(what, **kwargs):
        import io
        import os
        with io.open(os.path.join(config.basedir, "observed.txt"), "a", encoding="utf-8") as out:
            out.write(what + u"\\n")

    def run_probe():
        renpy.game.preferences.language = "chinese"
        renpy.call_in_new_context("start")
        return False
    register_command("rt_probe", run_probe)

label start:
    record_line "Harbor one"
    jump harbor_two
'''


SECOND = '''
label harbor_two:
    record_line "Harbor two"
    return
'''


class BlockingModel(Model):
    """第一次请求到达后停住，直到测试结束发送请求的服务进程。"""

    def reply(self, req):
        if len(self.server.calls) == 1:
            self.server.received.set()
            self.server.release.wait(timeout=60)
            return
        super().reply(req)


def play(sdk, game, expected):
    from sdk_manager import SDKManager
    executable = SDKManager().get_renpy_exe(sdk)
    marker = game / 'observed.txt'
    assert not marker.exists()
    result = subprocess.run(
        [str(executable), str(game), 'rt_probe'], cwd=sdk, timeout=60,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode or not marker.exists():
        traces = [game / name for name in ('errors.txt', 'traceback.txt', 'log.txt')]
        tail = next((p.read_text(encoding='utf-8-sig', errors='replace') for p in traces if p.exists()),
                    result.stdout.decode(errors='replace'))
        raise RuntimeError(f'engine {result.returncode}: {tail[-1200:]}')
    assert marker.read_text(encoding='utf-8-sig').splitlines() == expected, '引擎执行结果不匹配'


def run(home, version, exe, model, compiled):
    from sdk_manager import SDKManager
    original = ROOT / 'tools' / f'renpy-{version}-sdk'
    if not SDKManager().is_valid_sdk(original):
        raise SystemExit(f'本机未安装 SDK {version}')
    sdk = home / 'tools' / original.name
    shutil.copytree(original, sdk)
    # 正式版不分发字体。只将测试 SDK 附带的中文字体放入本次临时数据目录。
    font_dir = 'launcher/game/fonts' if version.startswith('7.') else 'sdk-fonts'
    (home / 'fonts').mkdir()
    shutil.copyfile(sdk / font_dir / 'SourceHanSansLite.ttf',
                    home / 'fonts/SourceHanSansLite.ttf')
    source = home / 'source'
    (source / 'game').mkdir(parents=True)
    (source / 'game/script.rpy').write_text(GAME, encoding='utf-8')
    (source / 'game/script_version.txt').write_text(str(tuple(map(int, version.split('.')))))
    # 分开运行原始副本，确保缓存、存档与执行标记不会被导入。
    raw = home / 'raw'
    shutil.copytree(source, raw)
    (raw / 'game/second.rpy').write_text(SECOND, encoding='utf-8')
    play(sdk, raw, ['Harbor one', 'Harbor two'])
    second_file = 'game/second.rpyc' if compiled else 'game/second.rpy'
    before = (raw / second_file).read_bytes()
    (source / second_file).write_bytes(before)
    print('original game passed', version, flush=True)
    with service(home, exe) as (api, _, proc):
        job(api, 'projects/create', body=dict(name='probe', game_dir=str(source), backup=False))
        for _ in range(100):
            if not api('jobs?active=true'):
                break
            time.sleep(.1)
        else:
            raise TimeoutError('项目初始化任务未结束')
        api('session/open', dict(name='probe'))
        rows = api('current/texts/dialogue')['rows']
        assert {r['original_text'] for r in rows} == {'Harbor one', 'Harbor two'}
        api('configs', dict(name='sample', model='mock', api_key='fixture-only-secret',
                            api_base=f'http://127.0.0.1:{model.server_port}/v1',
                            provider='custom', max_context=32768, max_tokens=4096))
        api('configs/sample/activate', {})
        assert len({r['file_path'] for r in rows}) == 2
        path = 'current/texts/dialogue/translate-all'
        if model.RequestHandlerClass is BlockingModel:
            failed = api(path, {})['job_id']
            try:
                assert model.received.wait(30), '模拟模型没有收到请求'
                assert api('jobs/' + failed)['status'] == 'running'
                # 只中断本脚本刚启动、数据目录已核实的临时进程。
                proc.kill()
                proc.wait(timeout=10)
            finally:
                model.release.set()
            expected = 'interrupted'
        else:
            failed = job(api, path, 'failed')
            expected = 'failed'
    with service(home, exe) as (api, _, _):
        assert api('jobs/' + failed)['status'] == expected
        assert len(model.calls) == 1
        second = next(row for row in rows if row['original_text'] == 'Harbor two')
        api('current/texts/dialogue/' + str(second['id']), dict(translated_text='手动校对'), 'PATCH')
        job(api, f'jobs/{failed}/resume')
        assert not api(f'jobs/{failed}/resume', {})['job_id']
        assert len(model.calls) == 2
        sent = json.dumps(model.calls[-1]['messages'], ensure_ascii=False)
        assert 'Harbor one' in sent and 'Harbor two' not in sent
        translated = {r['original_text']: r['translated_text'] for r in api('current/texts/dialogue')['rows']}
        assert translated == {'Harbor one': '港口一', 'Harbor two': '手动校对'}
        job(api, 'current/export/game', body=dict(shell=False, language_switch='default'))
        assert len(model.calls) == 2
    with ZipFile(home / 'exports/probe/probe-translated.zip') as package:
        assert package.testzip() is None
        package.extractall(home / 'play')
    play(sdk, home / 'play', ['港口一', '手动校对'])
    assert (source / 'game/script.rpy').read_text(encoding='utf-8') == GAME
    assert (source / second_file).read_bytes() == before
    if compiled:
        assert not (source / 'game/second.rpy').exists()
    print(f'exported game passed {version} (recovered from {expected})', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdk', required=True, choices=['7.4.11', '8.5.3'])
    parser.add_argument('--exe', type=lambda p: Path(p).resolve(strict=True))
    parser.add_argument('--interrupt', action='store_true',
                        help='模型收到请求后中断临时服务进程，默认模拟 401')
    parser.add_argument('--compiled', action='store_true',
                        help='第二个脚本只提供本次合成游戏的 .rpyc，验证包内反编译环境')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='rt-game-') as tmp:
        home = Path(tmp)
        os.environ.update(RT_HOME=tmp, APPDATA=str(home / 'profile'), RENPY_DISABLE_SOUND='1',
                          SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy',
                          RENPY_PATH_TO_SAVES=str(home / 'saves'))
        for key in ('OPENAI_API_KEY', 'DEEPSEEK_API_KEY', 'ANTHROPIC_API_KEY'):
            os.environ.pop(key, None)
        handler = BlockingModel if args.interrupt else Model
        with ThreadingHTTPServer(('127.0.0.1', 0), handler) as model:
            model.received = threading.Event()
            model.release = threading.Event()
            model.calls = []
            threading.Thread(target=model.serve_forever, daemon=True).start()
            try:
                run(home, args.sdk, args.exe, model, args.compiled)
            finally:
                model.shutdown()
