"""用本地 SDK 运行合成游戏，走项目创建、翻译失败恢复、人工编辑和成品导出。"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer
from zipfile import ZipFile

from smoke import Model, ROOT, job, service
from services.translation_targets import DEFAULT, resolve
import game_player


# Only the synthetic cross-host sample includes a real main menu and a save slot.
VISUAL = r'''
init python:
    import os
    import io
    def probe_path(name):
        return os.path.join(os.environ["RT_VISUAL_PROBE"], name)
    def probe_frame(stage, message):
        renpy.scene()
        renpy.show("caption", what=Text(message, size=38, color="#fff"),
                   at_list=[center])
        renpy.pause(.55, hard=True)
        renpy.screenshot(probe_path(stage + ".png"))
    def visual_line(what, **kwargs):
        filename = probe_path("lines.txt")
        probe_frame("second" if os.path.exists(filename) else "first", what)
        with io.open(filename, "a", encoding="utf-8") as f:
            f.write(what + u"\n")

screen probe_options():
    vbox:
        textbutton "A" action Return(1)
        textbutton "B" action Return(2)
    timer .35 action Return(2)

label main_menu:
    if os.environ.get("RT_VISUAL_PHASE") == "reload":
        $ renpy.load("probe")
    $ probe_frame("menu", "START")
    return

label after_load:
    python:
        with io.open(probe_path("loaded"), "w", encoding="utf-8") as f:
            f.write(u"branch-%d" % probe_choice)
        renpy.quit()
'''

SAVE = '''
    if os.environ.get("RT_VISUAL_PHASE") == "play":
        call screen probe_options
        $ probe_choice = _return
        $ renpy.checkpoint()
        $ renpy.take_screenshot()
        $ renpy.save("probe")
        $ renpy.quit()
'''


def make_game(target, *, visual=False, mobile=False):
    layer_literal = json.dumps(target.layer)
    draw = '''
        if os.environ.get("RT_VISUAL_PHASE"):
            return visual_line(what)''' if visual else ''
    if mobile:
        draw = '''
        if renpy.android:
            return renpy.say(None, what)'''
    return f'''
define config.save_directory = None
define config.name = "Local probe"

init python:
    from renpy.arguments import register_command
    def record_line(what, **kwargs):
        import io
        import os{draw}
        with io.open(os.path.join(config.basedir, "observed.txt"), "a", encoding="utf-8") as out:
            out.write(what + u"\\n")

    def run_probe():
        renpy.game.preferences.language = {layer_literal}
        renpy.call_in_new_context("start")
        return False
    register_command("rt_probe", run_probe)

label start:
    record_line "Harbor one"
    jump harbor_two
''' + (VISUAL if visual else '')


GAME = make_game(resolve(DEFAULT))


SECOND_BODY = '''
label harbor_two:
    record_line "Harbor two"
'''
SECOND = SECOND_BODY + '''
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


def verify_language_matrix(home, sdk):
    """在一次引擎启动中逐层查表，检查变量和切回原版。无界面，不验证字形。"""
    from services.embedded_table import write_strings_table
    from services.translation_targets import TARGETS

    root = home / 'matrix'
    game = root / 'game'
    game.mkdir(parents=True)
    probe = 'Probe 0123 [slot] !'
    expected = []
    layers = []
    for target in TARGETS.values():
        path = write_strings_table(game / 'tl' / target.directory,
                                   [dict(file='probe.rpy', line=1, text=probe)], target.layer)
        value = target.native + ' 0123 [slot] !'
        template = path.read_text(encoding='utf-8')
        assert template.count('new ""') == 1
        path.write_text(template.replace('new ""', 'new ' + json.dumps(value, ensure_ascii=False)),
                        encoding='utf-8')
        expected.extend([value, probe])
        layers.extend([target.layer, None])

    (game / 'script.rpy').write_text(f'''
define config.save_directory = None
define config.name = "Offline locale matrix"
init python:
    from renpy.arguments import register_command
    def run_probe():
        import io, os
        with io.open(os.path.join(config.basedir, "observed.txt"), "w", encoding="utf-8") as f:
            for layer in {layers!r}:
                renpy.game.preferences.language = layer
                f.write(renpy.translate_string(u"{probe}") + u"\\n")
        return False
    register_command("rt_probe", run_probe)
label start:
    return
''', encoding='utf-8')
    play(sdk, root, expected)
    print(f'{sdk.name} passed {len(TARGETS)} target and original round trips', flush=True)


def install_font(home, sdk, version, font=None):
    fonts_dir = home / 'fonts'
    fonts_dir.mkdir(parents=True, exist_ok=True)
    if font is not None:
        source_font = Path(font)
        if not source_font.is_file():
            raise FileNotFoundError(f'合成测试字体不存在: {source_font}')
        dest = fonts_dir / source_font.name
        shutil.copyfile(source_font, dest)
        return dest
    # 正式版不分发字体。只将测试 SDK 附带的中文字体放入本次临时数据目录。
    font_dir = 'launcher/game/fonts' if version.startswith('7.') else 'sdk-fonts'
    dest = fonts_dir / 'SourceHanSansLite.ttf'
    shutil.copyfile(sdk / font_dir / 'SourceHanSansLite.ttf', dest)
    return dest


def build_create_payload(source, target):
    return dict(
        name='probe',
        game_dir=str(source),
        backup=False,
        target_locale=target.locale,
    )


def verify_export(play_dir, target, language_switch='default'):
    """校验导出目录、翻译层与语言切换脚本与所选目标一致。"""
    tl_root = Path(play_dir) / 'game' / 'tl'
    tl_dirs = sorted(p.name for p in tl_root.iterdir() if p.is_dir()) if tl_root.is_dir() else []
    assert target.directory in tl_dirs, f'缺少目标目录 game/tl/{target.directory}，实际: {tl_dirs}'
    extra_dirs = [name for name in tl_dirs if name != target.directory]
    assert not extra_dirs, f'存在非目标语言目录: {extra_dirs}'

    tl_dir = tl_root / target.directory
    rpy_files = sorted(tl_dir.rglob('*.rpy'))
    assert rpy_files, f'目标目录缺少 .rpy 文件: {tl_dir}'
    combined = '\n'.join(p.read_text(encoding='utf-8', errors='replace') for p in rpy_files)

    translate_re = re.compile(r'^\s*translate\s+([A-Za-z_][A-Za-z0-9_]*)\b', re.MULTILINE)
    layers = translate_re.findall(combined)
    assert layers, f'缺少 translate {target.layer} 块'
    wrong = sorted({layer for layer in layers if layer != target.layer})
    assert not wrong, f'导出层与目标语言不一致: 期望 {target.layer}，发现 {wrong}'

    pref_re = re.compile(rf'_preferences\.language\s*=\s*["\']{re.escape(target.layer)}["\']')
    assert pref_re.search(combined), f'未找到默认语言设置: _preferences.language = "{target.layer}"'

    if language_switch == 'float':
        float_file = tl_dir / 'zz_rt_language.rpy'
        assert float_file.is_file(), f'缺少浮标切换文件: {float_file}'
        float_text = float_file.read_text(encoding='utf-8', errors='replace')
        switch_re = re.compile(rf'Language\(\s*["\']{re.escape(target.layer)}["\']\s*\)')
        assert switch_re.search(float_text), f'浮标未切换到目标层 {target.layer}'


def mobile_packages(api, project, home, output):
    """Build a fresh pair with the same disposable identity. No device access."""
    from uuid import uuid4
    package = 'org.rtprobe.g' + uuid4().hex
    files = {}
    for name in ('first.apk', 'upgrade.apk'):
        batch = job(api, project + '/export/game', body=dict(
            targets=['android'], language_switch='default',
            android=dict(identity='probe', package=package, license=False)), polls=18000)
        apk = home / 'exports' / 'probe' / f'probe-translated-{batch}-android.apk'
        with ZipFile(apk) as z:
            if 'AndroidManifest.xml' not in z.namelist() or z.testzip():
                raise ValueError('invalid synthetic APK')
        files[name] = apk
    output.mkdir(parents=True)
    for name, apk in files.items():
        shutil.copyfile(apk, output / name)
    manifest = {'package': package, 'hashes': {n: game_player.digest(p) for n, p in files.items()}}
    (output / 'android.json').write_text(json.dumps(manifest), encoding='utf-8')


def run(home, version, exe, model, compiled, target_locale=DEFAULT, font=None, platforms=False,
        output=None, host=None, android_output=None):
    target = resolve(target_locale)
    from sdk_manager import SDKManager
    import prompt_store
    model.translation, manual = {
        'zh-Hans': ('港口一', '手动校对'),
        'zh-Hant': ('第一港口', '手動校對'),
        'ja': ('第一の港', '手動で校正'),
        'ar': ('الميناء الأول', 'مراجعة يدوية'),
    }.get(target.locale, (target.native + ' 1', target.native + ' 2'))
    original = ROOT / 'tools' / f'renpy-{version}-sdk'
    if not SDKManager().is_valid_sdk(original):
        raise SystemExit(f'本机未安装 SDK {version}')
    sdk = home / 'tools' / original.name
    shutil.copytree(original, sdk, ignore=shutil.ignore_patterns(
        'rapt', '*.keystore', '*.jks', '*.p12', 'local.properties'))
    install_font(home, sdk, version, font)
    verify_language_matrix(home, sdk)
    game_script = make_game(target, visual=bool(output), mobile=bool(android_output))
    second_script = SECOND_BODY + SAVE + '    return\n' if output else SECOND
    source = home / 'source'
    (source / 'game').mkdir(parents=True)
    (source / 'game/script.rpy').write_text(game_script, encoding='utf-8')
    (source / 'game/script_version.txt').write_text(str(tuple(map(int, version.split('.')))))
    # 分开运行原始副本，确保缓存、存档与执行标记不会被导入。
    raw = home / 'raw'
    shutil.copytree(source, raw)
    (raw / 'game/second.rpy').write_text(second_script, encoding='utf-8')
    play(sdk, raw, ['Harbor one', 'Harbor two'])
    if output:
        control = home / 'control'
        control.mkdir()
        game_player.run_game([SDKManager().get_renpy_exe(sdk), raw], control,
                             ['Harbor one', 'Harbor two'])
        print('original visual control passed', version, flush=True)
    second_file = 'game/second.rpyc' if compiled else 'game/second.rpy'
    before = (raw / second_file).read_bytes()
    (source / second_file).write_bytes(before)
    print('original game passed', version, flush=True)
    exports = {}
    with service(home, exe) as (api, _, proc):
        job(api, 'projects/create', body=build_create_payload(source, target))
        for _ in range(100):
            if not api('jobs?active=true'):
                break
            time.sleep(.1)
        else:
            raise TimeoutError('项目初始化任务未结束')
        project = 'sessions/' + api('sessions', dict(name='probe'))['sid']
        rows = api(project + '/texts/dialogue')['rows']
        assert {r['original_text'] for r in rows} == {'Harbor one', 'Harbor two'}
        api('configs', dict(name='sample', model='mock', api_key='fixture-only-secret',
                            api_base=f'http://127.0.0.1:{model.server_port}/v1',
                            provider='custom', max_context=32768, max_tokens=4096))
        api('configs/sample/activate', {})
        assert len({r['file_path'] for r in rows}) == 2
        path = project + '/texts/dialogue/translate-all'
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
        project = 'sessions/' + api('sessions', dict(name='probe'))['sid']
        base = project + '/texts/dialogue'
        second = next(row for row in api(base)['rows'] if row['original_text'] == 'Harbor two')
        api(base + '/' + str(second['id']), dict(
            translated_text=manual, expected_revision=second['row_revision'],
            expected_translation=second['translated_text'], source_version=second['source_version'],
            tl_language=second['tl_language']), 'PATCH')
        job(api, f'jobs/{failed}/resume')
        assert not api(f'jobs/{failed}/resume', {})['job_id']
        assert len(model.calls) == 2
        sent = json.dumps(model.calls[-1]['messages'], ensure_ascii=False)
        assert sent.count(prompt_store.REGISTRY['target.' + target.locale].default_text) == 1
        assert 'Harbor one' in sent and 'Harbor two' not in sent
        translated = {r['original_text']: r['translated_text'] for r in api(project + '/texts/dialogue')['rows']}
        assert translated == {'Harbor one': model.translation, 'Harbor two': manual}
        job(api, project + '/export/game', body=dict(shell=False, language_switch='default'))
        if platforms:
            job(api, project + '/export/game', body=dict(targets=['pc', 'mac'], language_switch='default'), polls=3000)
            for target_os in ('pc', 'mac'):
                archive, = (home / 'exports/probe').glob(f'probe-translated-*-{target_os}.zip')
                exports[target_os] = archive
                with ZipFile(archive) as dist:
                    assert dist.testzip() is None
                    root = home / ('check-' + target_os)
                    dist.extractall(root)
                    story, = root.glob('**/game/script.rpy')
                    verify_export(story.parent.parent, target, language_switch='default')
                    if target_os == 'pc' and sys.platform == 'win32':
                        base = story.parent.parent
                        exe_path = base / 'RTprobe.exe'
                        subprocess.run([str(exe_path), str(base), 'rt_probe'], cwd=base, check=True,
                                       timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
                        assert (base / 'observed.txt').read_text('utf-8-sig').splitlines() == [
                            model.translation, manual]
        if android_output:
            mobile_packages(api, project, home, android_output)
        assert len(model.calls) == 2
    with ZipFile(home / 'exports/probe/probe-translated.zip') as package:
        assert package.testzip() is None
        package.extractall(home / 'play')
    verify_export(home / 'play', target, language_switch='default')
    play(sdk, home / 'play', [model.translation, manual])
    assert (source / 'game/script.rpy').read_text(encoding='utf-8') == game_script
    assert (source / second_file).read_bytes() == before
    if compiled:
        assert not (source / 'game/second.rpy').exists()
    if output:
        output.mkdir(parents=True)
        for kind, archive in exports.items():
            shutil.copyfile(archive, output / f'{kind}.zip')
        game_player.seal(output, host, version, os.environ.get('GITHUB_SHA', 'local'))
    print(f'exported game passed {version} [{target.locale}] (recovered from {expected})', flush=True)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdk', required=True, choices=['7.4.11', '8.5.3'])
    parser.add_argument('--exe', type=lambda p: Path(p).resolve(strict=True))
    parser.add_argument('--interrupt', action='store_true',
                        help='模型收到请求后中断临时服务进程，默认模拟 401')
    parser.add_argument('--platforms', action='store_true', help='同时验证 PC 与 macOS 发行包')
    parser.add_argument('--compiled', action='store_true',
                        help='第二个脚本只提供本次合成游戏的 .rpyc，验证包内反编译环境')
    parser.add_argument('--target-locale', default=DEFAULT,
                        help=f'目标语言代码（默认 {DEFAULT}）')
    parser.add_argument('--font', type=lambda p: Path(p).resolve(strict=True), default=None,
                        help='合成测试字体文件路径；省略时使用测试 SDK 附带字体')
    output = parser.add_mutually_exclusive_group()
    output.add_argument('--output', type=Path, help='新目录，仅保存跨平台合成成品与批次摘要')
    output.add_argument('--android-output', type=Path, help='本地临时身份生成首次安装、升级两个 APK')
    args = parser.parse_args(argv)
    if args.output:
        if args.output.exists() or args.target_locale != 'zh-Hans':
            parser.error('可视批次需要新目录及简中目标')
        args.platforms = True
    if args.android_output and (args.android_output.exists() or os.getenv('CI')):
        parser.error('APK 验收只允许在本地新目录执行')
    return args


if __name__ == '__main__':
    import platform
    args = parse_args()
    host = {'win32': 'win', 'darwin': 'mac'}.get(sys.platform,
        'arm' if platform.machine().lower() in ('aarch64', 'arm64') else 'linux')
    target = resolve(args.target_locale)
    with tempfile.TemporaryDirectory(prefix='rt-game-') as tmp:
        home = Path(tmp)
        os.environ.update(RT_HOME=tmp, APPDATA=str(home / 'profile'), RENPY_DISABLE_SOUND='1',
                          PYTHON_DOTENV_DISABLED='1', RT_LAN_ENABLED='false',
                          SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy',
                          RENPY_PATH_TO_SAVES=str(home / 'saves'))
        for key in ('OPENAI_API_KEY', 'DEEPSEEK_API_KEY', 'ANTHROPIC_API_KEY',
                    'RT_VISUAL_PROBE', 'RT_VISUAL_PHASE'):
            os.environ.pop(key, None)
        handler = BlockingModel if args.interrupt else Model
        with ThreadingHTTPServer(('127.0.0.1', 0), handler) as model:
            model.received = threading.Event()
            model.release = threading.Event()
            model.calls = []
            threading.Thread(target=model.serve_forever, daemon=True).start()
            try:
                run(home, args.sdk, args.exe, model, args.compiled,
                    target_locale=target.locale, font=args.font, platforms=args.platforms,
                    output=args.output, host=host, android_output=args.android_output)
            finally:
                model.shutdown()
