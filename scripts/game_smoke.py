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
    record_line "Harbor two"
    return
'''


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


def run(home, version, exe, model):
    from sdk_manager import SDKManager
    original = ROOT / 'tools' / f'renpy-{version}-sdk'
    if not SDKManager().is_valid_sdk(original):
        raise SystemExit(f'本机未安装 SDK {version}')
    sdk = home / 'tools' / original.name
    shutil.copytree(original, sdk)
    source = home / 'source'
    (source / 'game').mkdir(parents=True)
    (source / 'game/script.rpy').write_text(GAME, encoding='utf-8')
    (source / 'game/script_version.txt').write_text(str(tuple(map(int, version.split('.')))))
    # 分开运行原始副本，确保缓存、存档与执行标记不会被导入。
    raw = home / 'raw'
    shutil.copytree(source, raw)
    play(sdk, raw, ['Harbor one', 'Harbor two'])
    print('original game passed', version, flush=True)
    with service(home, exe) as (api, _):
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
        failed = job(api, 'current/texts/dialogue/translate-all', 'failed')
        assert len(model.calls) == 1
        second = next(row for row in rows if row['original_text'] == 'Harbor two')
        api('current/texts/dialogue/' + str(second['id']), dict(translated_text='手动校对'), 'PATCH')
    with service(home, exe) as (api, _):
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
    print('exported game passed', version, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdk', required=True, choices=['7.4.11', '8.5.3'])
    parser.add_argument('--exe', type=lambda p: Path(p).resolve(strict=True))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='rt-game-') as tmp:
        home = Path(tmp)
        os.environ.update(RT_HOME=tmp, APPDATA=str(home / 'profile'), RENPY_DISABLE_SOUND='1',
                          SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy',
                          RENPY_PATH_TO_SAVES=str(home / 'saves'))
        for key in ('OPENAI_API_KEY', 'DEEPSEEK_API_KEY', 'ANTHROPIC_API_KEY'):
            os.environ.pop(key, None)
        with ThreadingHTTPServer(('127.0.0.1', 0), Model) as model:
            model.calls = []
            threading.Thread(target=model.serve_forever, daemon=True).start()
            try:
                run(home, args.sdk, args.exe, model)
            finally:
                model.shutdown()
