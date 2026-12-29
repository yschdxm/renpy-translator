"""渲染沙盒、引擎模式剧情图与任务编排测试（模拟 SDK 边界，真实图像与 SQLite）。"""
import json
import subprocess
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image, ImageDraw

import render_sandbox
import sdk_manager
from flow_parser import SceneOp
from scene_composer import _SceneState
from server.tasks.graph import _engine_avatars, start_relations_build, start_story_build
from services.story_graph import build_story_graph


def _make_game_project(root: Path, *, nested: bool = False):
    """创建包含背景图、立绘、角色定义与多 label 剧情的合成项目。"""
    src = root / 'game' / 'game' if nested else root / 'game'
    (src / 'images' / 'bg').mkdir(parents=True, exist_ok=True)
    (src / 'images' / 'chars').mkdir(parents=True, exist_ok=True)

    # 亮/暗两张背景 + 一张竖幅角色立绘
    Image.new('RGB', (640, 360), (20, 20, 25)).save(src / 'images' / 'bg' / 'dark.png')
    Image.new('RGB', (640, 360), (140, 175, 220)).save(src / 'images' / 'bg' / 'harbor.png')
    portrait = Image.new('RGBA', (200, 400), (0, 0, 0, 0))
    ImageDraw.Draw(portrait).rectangle((40, 20, 160, 380), fill=(210, 90, 90, 255))
    portrait.save(src / 'images' / 'chars' / 'anna.png')

    (src / 'script.rpy').write_text(
        'define a = Character("Anna", image="anna")\n'
        'define b = Character("Ben")\n'
        'image bg dark = "images/bg/dark.png"\n'
        'image bg harbor = "images/bg/harbor.png"\n'
        'label start:\n'
        '    scene bg dark\n'
        '    a "Opening line"\n'
        '    scene bg harbor\n'
        '    show anna at left\n'
        '    a "Welcome to the harbor."\n'
        '    jump alley\n'
        'label alley:\n'
        '    b "Following up."\n'
        '    return\n',
        encoding='utf-8',
    )
    return src


def _fake_sdk_env(monkeypatch, tmp_path: Path, handler):
    """模拟已安装的 Ren'Py SDK 与进程执行，禁止下载和启动真实引擎。"""
    sdk_dir = tmp_path / 'fake_sdk'
    sdk_dir.mkdir(exist_ok=True)
    fake_exe = sdk_dir / 'renpy.exe'
    fake_exe.write_bytes(b'')

    monkeypatch.setattr(sdk_manager, 'find_installed_sdks',
                        lambda: [((8, 5, 3), str(sdk_dir))])
    monkeypatch.setattr(sdk_manager, 'detect_engine_version', lambda _base: (8, 5, 3))
    monkeypatch.setattr(sdk_manager, 'unmangle_mac_binaries', lambda _root: None)
    monkeypatch.setattr(sdk_manager.SDKManager, 'get_renpy_exe',
                        lambda _self, _root: fake_exe)

    tracked = []
    untracked = []
    killed = []
    monkeypatch.setattr(render_sandbox, 'track', lambda p: tracked.append(p))
    monkeypatch.setattr(render_sandbox, 'untrack', lambda p: untracked.append(p))
    monkeypatch.setattr(render_sandbox, 'kill_tree', lambda p: killed.append(p))

    monkeypatch.setattr(subprocess, 'Popen', handler)
    return SimpleNamespace(sdk_dir=sdk_dir, tracked=tracked,
                           untracked=untracked, killed=killed)


def _make_success_popen(source_root: Path, *, write_avatars=True,
                        write_blank_avatar=False, corrupt_png=False):
    """模拟沙盒正常跑完并写出 PNG 与完成标记。"""
    calls = []

    class FakeProc:
        def __init__(self, cmd, **kwargs):
            calls.append((cmd, kwargs))
            self.returncode = 0
            self.driver = (source_root / 'zz_sandbox_driver.rpy').read_text(encoding='utf-8')
            self.jobs = json.loads((source_root / 'zz_sandbox_jobs.json').read_text(encoding='utf-8'))
            self._alive = False

        def communicate(self, timeout=None):
            out_dir = source_root / 'zz_sandbox_out'
            out_dir.mkdir(parents=True, exist_ok=True)
            for job in self.jobs:
                if job.get('avatar'):
                    if not write_avatars:
                        continue
                    im = Image.new('RGB', (160, 200), (0, 254, 0))
                    if not write_blank_avatar:
                        ImageDraw.Draw(im).rectangle((40, 20, 120, 180), fill=(220, 80, 60))
                    im.save(out_dir / f"avatar__{job['name']}.png")
                    continue
                for i, shot in enumerate(job.get('shots', [])):
                    dest = out_dir / f"{job['name']}{shot['suffix']}.png"
                    if corrupt_png and i == 0:
                        dest.write_bytes(b'not-a-png')
                    else:
                        shade = 30 if i == 0 else 200
                        Image.new('RGB', (320, 180), (shade, shade, min(255, shade + 20))).save(dest)
            (source_root / 'zz_sandbox_done.flag').write_text('done', encoding='utf-8')
            return 'SANDBOX_OK', ''

        def poll(self):
            return 0 if not self._alive else None

    return FakeProc, calls


def test_sdk_root_tolerates_version_detection_failure(tmp_path, monkeypatch):
    sdk_dir = tmp_path / 'sdk'
    sdk_dir.mkdir()
    monkeypatch.setattr(sdk_manager, 'find_installed_sdks',
                        lambda: [((8, 5, 3), str(sdk_dir))])

    def boom(_base):
        raise OSError('broken renpy dir')

    monkeypatch.setattr(sdk_manager, 'detect_engine_version', boom)
    monkeypatch.setattr(sdk_manager, 'unmangle_mac_binaries', lambda _r: None)
    assert render_sandbox._sdk_root(tmp_path / 'proj' / 'game') == sdk_dir


def test_build_jobs_and_driver_script_cover_ops_init_and_avatars():
    init = _SceneState()
    init.bg = ('bg', 'room')
    init.layers['anna'] = (('anna', 'happy'), ['left'])

    ops = [
        SceneOp(10, 'scene', ['bg', 'harbor'], ['center']),
        SceneOp(12, 'show', ['anna', 'smile'], ['right'], code='a_helper()'),
        SceneOp(14, 'hide', ['anna'], []),
        SceneOp(16, 'exec', [], [], code='the_person = anna'),
        SceneOp(18, 'show', ['bg', 'sun'], []),
    ]
    jobs = render_sandbox.build_jobs([('no_dlg', ops, 0, 0, init),
                                      ('with_dlg', ops[:2], 10, 12, None)])
    assert jobs[0]['init']['bg'] == (['bg', 'room'], [])
    assert jobs[0]['init']['layers'] == [[['anna', 'happy'], ['left']]]
    assert len(jobs[0]['shots']) >= 3  # 无台词按语句位置补中间态
    assert jobs[1]['shots'][0]['suffix'] == ''

    avatar_jobs = render_sandbox.build_avatar_jobs([
        {'variable': '', 'image_tag': 'ignored'},
        {'variable': 'anna', 'image_tag': 'anna happy'},
        {'variable': 'ben', 'image_tag': ''},
    ])
    assert [j['name'] for j in avatar_jobs] == ['anna', 'ben']
    assert avatar_jobs[0]['images'] == ['anna', 'happy']
    assert 'draw_person' in avatar_jobs[1]['code']

    script = render_sandbox.build_driver_script(jobs + avatar_jobs)
    assert 'label zz_sandbox_entry:' in script
    assert "_sb_scene(['bg', 'room'], [])" in script
    assert "_sb_show(['anna', 'happy'], ['left'])" in script
    assert "_sb_hide('anna')" in script
    assert "_sb_exec('the_person = anna')" in script
    assert "_sb_shot('avatar__anna')" in script
    assert "_sb_shot('avatar__ben')" in script
    assert '$ _sb_finish()' in script
    assert '$ renpy.quit()' in script


def test_run_sandbox_empty_jobs_and_success_harvest_lifecycle(tmp_path, monkeypatch):
    # 空任务不启动引擎
    assert render_sandbox.run_sandbox(str(tmp_path), []) == {'__out_dir__': ['']}

    src = _make_game_project(tmp_path)
    out_dir = src / 'zz_sandbox_out'
    out_dir.mkdir(parents=True)
    stale = out_dir / 'stale.png'
    stale.write_bytes(b'old')

    popen_cls, calls = _make_success_popen(src, corrupt_png=True)
    hooks = _fake_sdk_env(monkeypatch, tmp_path, popen_cls)

    jobs = (
        render_sandbox.build_jobs([('start', [SceneOp(5, 'scene', ['bg', 'harbor'])], 5, 5, None)])
        + render_sandbox.build_avatar_jobs([
            {'variable': 'anna', 'image_tag': 'anna'},
            {'variable': 'missing', 'image_tag': 'missing'},
        ])
    )
    results = render_sandbox.run_sandbox(str(src), jobs, timeout=30)

    assert not stale.exists()  # 旧输出被清空
    assert len(calls) == 1
    assert calls[0][0][1] == str(tmp_path)  # 项目根目录传给引擎
    assert len(hooks.tracked) == 1 and len(hooks.untracked) == 1
    assert not hooks.killed
    # 驱动文件随用随清
    for name in render_sandbox._DRIVER_FILES:
        assert not (src / name).exists()
    assert 'start' in results and 'avatar:anna' in results

    cache = tmp_path / 'graph_cache'
    thumbs = render_sandbox.harvest(results, str(cache))
    # 损坏的首帧被跳过，其余帧按亮度降序导出为 webp
    assert thumbs['start'] and all((cache / f).exists() for f in thumbs['start'])
    assert thumbs['start'][0].endswith('.webp')

    # 头像键控去背与裁剪；坏图/空列表/全绿图被跳过
    results['avatar:empty'] = []
    results['avatar:corrupt'] = ['does_not_exist.png']
    Image.new('RGB', (40, 40), (0, 255, 0)).save(out_dir / 'avatar__allgreen.png')
    results['avatar:allgreen'] = ['avatar__allgreen.png']
    def stop_at_end(value, text):
        if value == 1:
            raise InterruptedError('cancel')

    with pytest.raises(InterruptedError):
        render_sandbox.harvest_avatars(results, str(cache), stop_at_end)
    assert not list((cache / 'avatars').rglob('*.png'))
    avatars = render_sandbox.harvest_avatars(results, str(cache))
    assert avatars == {
        'anna': '@cache/avatars/anna.png',
        'missing': '@cache/avatars/missing.png',
    }
    with Image.open(cache / 'avatars' / 'anna.png') as im:
        assert im.mode == 'RGBA'
        assert im.size == (81, 161)  # 仅保留非绿前景 bbox


def test_run_sandbox_failure_modes_clean_up_and_kill_tree(tmp_path, monkeypatch):
    src = _make_game_project(tmp_path)
    jobs = render_sandbox.build_jobs([('start', [SceneOp(1, 'scene', ['bg', 'harbor'])], 1, 1, None)])

    # 1) 进程退出但无完成标记
    class NoFlagProc:
        def __init__(self, *args, **kwargs):
            self.returncode = 2

        def communicate(self, timeout=None):
            return 'traceback boom', ''

        def poll(self):
            return 2

    hooks = _fake_sdk_env(monkeypatch, tmp_path, NoFlagProc)
    with pytest.raises(RuntimeError, match='未完成'):
        render_sandbox.run_sandbox(str(src), jobs, timeout=5)
    assert len(hooks.untracked) == 1
    assert not (src / 'zz_sandbox_driver.rpy').exists()

    # 2) 超时必须杀进程树
    class TimeoutProc:
        def __init__(self, *args, **kwargs):
            self.returncode = None

        def communicate(self, timeout=None):
            raise subprocess.TimeoutExpired(cmd='renpy', timeout=timeout)

        def poll(self):
            return None

    hooks = _fake_sdk_env(monkeypatch, tmp_path, TimeoutProc)
    with pytest.raises(RuntimeError, match='超时'):
        render_sandbox.run_sandbox(str(src), jobs, timeout=1)
    assert len(hooks.killed) == 1 and len(hooks.untracked) == 1

    # 3) 中途 KeyboardInterrupt / BaseException 也杀树并清理驱动
    class InterruptProc:
        def __init__(self, *args, **kwargs):
            self.returncode = None

        def communicate(self, timeout=None):
            raise KeyboardInterrupt('stop')

        def poll(self):
            return None

    hooks = _fake_sdk_env(monkeypatch, tmp_path, InterruptProc)
    with pytest.raises(KeyboardInterrupt):
        render_sandbox.run_sandbox(str(src), jobs, timeout=5)
    assert len(hooks.killed) == 1 and len(hooks.untracked) == 1
    assert not (src / 'zz_sandbox_driver.rpy').exists()


def test_story_graph_engine_render_and_cache_reuse(tmp_path, sample_project, monkeypatch):
    src = _make_game_project(tmp_path, nested=True)
    cache = tmp_path / 'graph_cache'
    popen_cls, calls = _make_success_popen(src)
    _fake_sdk_env(monkeypatch, tmp_path, popen_cls)

    progress_events = []
    stats = build_story_graph(
        sample_project, str(tmp_path / 'game'), str(cache),
        translator=None,
        progress=lambda v, t: progress_events.append((v, t)),
        engine_render=True,
    )
    assert stats['nodes'] == 2
    assert stats['thumbs'] == 2
    assert stats['avatars'] >= 1
    assert len(calls) == 1
    assert any('引擎渲染完成' in t for _, t in progress_events)
    assert any('正在解析剧情脚本... (' in t for _, t in progress_events)
    assert any('正在收集渲染截图... (' in t for _, t in progress_events)
    assert any(t == '正在整理剧情节点... (2/2)' for _, t in progress_events)
    assert any('正在整理场景数据... (' in t for _, t in progress_events)
    assert any('正在映射剧情节点... (2/2)' == t for _, t in progress_events)
    assert [p for p, _ in progress_events] == sorted(p for p, _ in progress_events)
    assert sample_project.get_char_avatars()['a'] == '@cache/avatars/a.png'

    # 二次构建命中 _thumb_manifest.json，不重复启动沙盒
    stats2 = build_story_graph(
        sample_project, str(tmp_path / 'game'), str(cache),
        translator=None, engine_render=True,
    )
    assert stats2['thumbs'] == 2
    assert len(calls) == 1

    # 取消事件在引擎批次前触发
    cancel = Event()
    cancel.set()
    with pytest.raises(InterruptedError):
        build_story_graph(
            sample_project, str(tmp_path / 'game'), str(tmp_path / 'empty_cache'),
            translator=None, cancel_event=cancel, engine_render=True,
        )


async def test_relations_task_engine_avatars_flow(tmp_path, sample_project, monkeypatch):
    src = _make_game_project(tmp_path, nested=True)
    popen_cls, calls = _make_success_popen(src)
    _fake_sdk_env(monkeypatch, tmp_path, popen_cls)

    async def invoke(fn, *args):
        return fn(*args)

    model = Mock(cache_prompt_total=0, cache_hit_total=0)
    model.cache_stats_delta.return_value = (0, 0)
    model.analyze_text.return_value = json.dumps({
        'relations': [{'source': 'Anna', 'target': 'Ben', 'relation': 'friend'}],
        'factions': [],
    })
    sample_project.insert_characters([{'variable': 'b', 'display_name': 'Ben', 'cn_name': ''}])

    state = SimpleNamespace(
        db=sample_project, run_sync=invoke, current_project='demo',
        translator=model, jobs=Mock(), project_manager=Mock(),
    )
    state.project_manager.project_dir.return_value = tmp_path
    state.jobs.create.return_value.id = 'rel-engine'

    resp = await start_relations_build(state, engine_render=True)
    assert resp == {'job_id': 'rel-engine'}
    body = state.jobs.create.call_args.args[3]
    job = Mock(cancel_event=Event())
    result = await body(job)
    assert result['relations'] == 1
    events = [call.args for call in job.emit_progress.call_args_list]
    assert any('正在整理人物关系... (1/1)' == t for _, t in events)
    assert any('正在收集渲染截图... (' in t for _, t in events)
    assert [p for p, _ in events] == sorted(p for p, _ in events)
    assert len(calls) == 1
    assert sample_project.get_char_avatars()['a'] == '@cache/avatars/a.png'

    # 引擎立绘未返回任何可用头像时不覆盖已有表
    sample_project.replace_char_avatars({'existing': 'images/existing.png'})
    blank_cls, _ = _make_success_popen(src, write_blank_avatar=True)
    _fake_sdk_env(monkeypatch, tmp_path, blank_cls)
    _engine_avatars(state, job)
    assert sample_project.get_char_avatars() == {'existing': 'images/existing.png'}
