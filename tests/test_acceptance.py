"""成品验收不能把错包、空画面、错误平台记为成功。"""
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import game_player
import game_smoke
import acceptance
import android_smoke
import desktop_smoke
import smoke


def test_tray_cleanup_does_not_touch_other_instances():
    import psutil
    import subprocess
    import time

    idle = [sys.executable, '-c', 'import time; time.sleep(60)']
    launch = f'import subprocess; p=subprocess.Popen({idle!r}); p.wait()'
    with subprocess.Popen(idle) as other, subprocess.Popen([sys.executable, '-c', launch]) as tray:
        children = []
        try:
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                children = smoke._tray_children(tray)
                if children:
                    break
                time.sleep(.05)
            assert children and other.pid not in {c.pid for c in children}
            smoke._finish_children(children)
            tray.wait(timeout=10)
            assert other.poll() is None
            assert all(not c.is_running() for c in children)
        finally:
            for p in (tray, other):
                if p.poll() is None:
                    p.terminate()
            for child in children:
                try:
                    if child.is_running():
                        child.kill()
                except psutil.NoSuchProcess:
                    pass


def test_long_export_renews_its_own_session_without_resubmitting(monkeypatch):
    from types import SimpleNamespace
    clock = [0]
    calls = []

    def api(path, body=None):
        calls.append(path)
        if path == 'jobs/synthetic':
            return {'status': 'succeeded' if clock[0] >= 90 else 'running'}
        return {'job_id': 'synthetic'}

    monkeypatch.setattr(smoke, 'time', SimpleNamespace(
        monotonic=lambda: clock[0], sleep=lambda _: clock.__setitem__(0, clock[0] + 45)))
    path = 'sessions/probe/export/game'
    assert smoke.job(api, path) == 'synthetic'
    assert calls == [path, 'jobs/synthetic', 'sessions/probe/renew', 'jobs/synthetic',
                     'sessions/probe/renew', 'jobs/synthetic']


def test_android_mobile_pair_is_local_and_never_replaces_existing_app(tmp_path, monkeypatch):
    package_ids = []
    calls = []
    def export(api, path, *, body, polls):
        assert path == 'sessions/probe/export/game' and body['targets'] == ['android']
        assert body['android']['license'] is False and body['android']['identity'] == 'probe'
        package_ids.append(body['android']['package'])
        index = len(package_ids)
        with ZipFile(home / f'probe-translated-{index}-android.apk', 'w') as z:
            z.writestr('AndroidManifest.xml',
                       f'<manifest package="{package_ids[-1]}" versionCode="{index}"/>')
        return index

    home = tmp_path / 'exports/probe'
    home.mkdir(parents=True)
    out = tmp_path / 'mobile'
    monkeypatch.setattr(game_smoke, 'job', export)
    game_smoke.mobile_packages(None, 'sessions/probe', tmp_path, out)
    assert package_ids[0] == package_ids[1] == android_smoke.inspect_pair(out)
    def device(*args):
        calls.append(args)
        return 'package:' + package_ids[0]
    with pytest.raises(RuntimeError, match='already installed'):
        android_smoke.exercise(out, device)
    assert len(calls) == 1 and calls[0][:4] == ('shell', 'pm', 'list', 'packages')
    operations = []
    def fresh_device(*args):
        operations.append(args)
        if args[:2] == ('shell', 'pm'):
            return ''
        if args[:2] == ('shell', 'dumpsys'):
            return 'mResumedActivity ' + package_ids[0] + '/.Main'
        return 'Success'

    from types import SimpleNamespace
    clock = iter(range(1, 60, 3))
    monkeypatch.setattr(android_smoke, 'time', SimpleNamespace(
        monotonic=lambda: next(clock), sleep=lambda _: None))
    android_smoke.exercise(out, fresh_device)
    assert [op[1] for op in operations if op[0] == 'install'] == ['-R', '-r']
    assert sum(op[:2] == ('shell', 'monkey') for op in operations) == 2
    (out / 'upgrade.apk').write_bytes(b'changed')
    with pytest.raises(ValueError, match='APK changed'):
        android_smoke.exercise(out, device)
    assert len(calls) == 1
    monkeypatch.setenv('CI', 'true')
    with pytest.raises(SystemExit):
        game_smoke.parse_args(['--sdk', '8.5.3', '--android-output', str(tmp_path / 'absent')])


def test_missing_window_times_out_with_stage():
    with pytest.raises(TimeoutError, match='no window'):
        desktop_smoke.wait_for(lambda: False, 'no window', seconds=0)


def test_visual_fixture_is_opt_in():
    target = game_smoke.resolve('zh-Hans')
    assert 'RT_VISUAL_PHASE' not in game_smoke.make_game(target)
    visible = game_smoke.make_game(target, visual=True)
    assert 'return visual_line(what)' in visible and 'renpy.load("probe")' in visible
    assert 'renpy.say(None, what)' in game_smoke.make_game(target, mobile=True)


def test_release_requires_exactly_the_tested_packages(tmp_path):
    rows = list(acceptance.packages('1.0.0'))
    assert len(rows) == 11
    assert {r['host'] for r in rows if r['producer']} == {'win', 'linux', 'mac'}
    assert len({(r['host'], r['kind']) for r in rows}) == 11
    for item in rows:
        file = tmp_path / item['file']
        file.write_bytes(b'tested')
        report = tmp_path / (file.name + '.json')
        report.write_text(json.dumps(acceptance.record(file, 'commit')))
    acceptance.verify(tmp_path, tmp_path, 'commit', '1.0.0')
    with pytest.raises(ValueError):
        acceptance.verify(tmp_path, tmp_path, 'new', '1.0.0')
    file.write_bytes(b'rebuilt')
    with pytest.raises(ValueError):
        acceptance.verify(tmp_path, tmp_path, 'commit', '1.0.0')
    file.write_bytes(b'tested')
    report.unlink()
    with pytest.raises(ValueError):
        acceptance.verify(tmp_path, tmp_path, 'commit', '1.0.0')


def test_game_grid_requires_both_generations_and_same_pc_bytes(tmp_path):
    for host in ('win', 'linux', 'mac'):
        for sdk in ('7.4.11', '8.5.3'):
            for target in ('win', 'linux', 'mac'):
                path = tmp_path / f'{host}-{sdk}-{target}.json'
                path.write_text(json.dumps(dict(host=host, sdk=sdk, target=target,
                                                sha='v1', digest=('f' if target == 'mac' else 'a') * 64)))
    acceptance.verify_games(tmp_path, 'v1')
    with pytest.raises(ValueError):
        acceptance.verify_games(tmp_path, 'v2')
    path = tmp_path / 'win-8.5.3-linux.json'
    path.write_text(path.read_text().replace('a' * 64, 'b' * 64))
    with pytest.raises(ValueError, match='PC ZIP'):
        acceptance.verify_games(tmp_path, 'v1')
    path.unlink()
    with pytest.raises(ValueError, match='缺少'):
        acceptance.verify_games(tmp_path, 'v1')


def sample(path, name='probe/RTprobe.sh', mode=0o100755):
    with ZipFile(path, 'w') as z:
        entry = ZipInfo(name)
        entry.external_attr = mode << 16
        z.writestr(entry, 'fixture')


def test_batch_bound_to_commit_host_and_sdk(tmp_path):
    for target in ('pc', 'mac'):
        sample(tmp_path / f'{target}.zip')
    game_player.seal(tmp_path, 'win', '7.4.11', 'a' * 40)
    def read(host='win', sdk='7.4.11', sha='a' * 40):
        return game_player.verify(tmp_path, host, sdk, sha, 'pc')
    assert read() == tmp_path / 'pc.zip'
    for args in [dict(sha='b'*40), dict(host='mac'), dict(sdk='8.5.3')]:
        with pytest.raises(ValueError):
            read(**args)
    sample(tmp_path / 'pc.zip', 'other')
    with pytest.raises(ValueError):
        read()


@pytest.mark.parametrize('name,mode', [
    ('../escape', 0o100644), ('dir/../../escape', 0o100644),
    ('C:/escape', 0o100644), ('/escape', 0o100644), ('dir/link', 0o120777),
    ('foo/.env', 0o100644), ('x/project.db', 0o100644), ('foo/key.jks', 0o100644),
])
def test_reject_unsafe_members(tmp_path, name, mode):
    sample(tmp_path / 'pc.zip', name, mode)
    with pytest.raises(ValueError):
        game_player.inspect_zip(tmp_path / 'pc.zip')


def test_graphics_checks_pixels_and_transition(tmp_path):
    for name in ('menu', 'first', 'second'):
        image = Image.new('RGB', (640, 360))
        image.save(tmp_path / (name + '.png'))
    with pytest.raises(ValueError):
        game_player.check_frames(tmp_path)
    for i, name in enumerate(('menu', 'first', 'second')):
        ImageDraw.Draw(image).rectangle((10 + i * 40, 80, 38 + i * 40, 115), fill='white')
        image.save(tmp_path / (name + '.png'))
    game_player.check_frames(tmp_path)
    image.save(tmp_path / 'first.png')
    with pytest.raises(ValueError):
        game_player.check_frames(tmp_path)


def test_batch_requires_explicit_output(tmp_path):
    args = game_smoke.parse_args(['--sdk','8.5.3','--output',str(tmp_path/'out')])
    assert args.platforms and args.output == tmp_path/'out'
    assert not game_smoke.parse_args(['--sdk','7.4.11']).platforms
    with pytest.raises(SystemExit):
        game_smoke.parse_args(['--sdk', '8.5.3', '--output', str(tmp_path)])
