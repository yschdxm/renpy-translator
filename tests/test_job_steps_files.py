"""文件任务的进度窗口与历史回放。只使用临时项目和模拟下载、引擎、模型。"""
from upload_client import async_upload, post_upload
import asyncio
import errno
import io
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from zipfile import BadZipFile

import pytest

from server import sdk_download
from server.appdb import AppDatabase
from server.errors import ApiError
from server.jobs import JobCancelled
from server.jobs.registry import JobRegistry
from server.scheduler import ProjectRuntime
from server.tasks import export, graph, platforms
from tests.test_project_flows_api import (
    _answer_job, _install_fake_sdk, _make_game_dir, _make_zip_bytes,
    _setup_sdk_getter, _wait_job, api_env,
)


def _logs(state, job_id):
    events = state.app_db.get_events(job_id)
    logs = [e['data'] for e in events if e['kind'] == 'log']
    assert logs[0]['category'] == 'start'
    assert all(len(row['time']) == 8 and '\n' not in row['text'] for row in logs)
    return '\n'.join(row['text'] for row in logs)


def _finish(env, response):
    client, state, _ = env
    job_id = response.raise_for_status().json()['job_id']
    job = _wait_job(client, state, job_id)
    assert job['status'] == 'succeeded'
    return job['result'], _logs(state, job_id)


@pytest.mark.parametrize('update', [False, True])
def test_game_source_and_confirmation(api_env, monkeypatch, update):
    client, state, root = api_env
    script = 'translate chinese start_1:\n    # "Hello"\n    "你好"\n'
    _install_fake_sdk(monkeypatch, root / 'sdk', script)
    _setup_sdk_getter(state, root / 'sdk', monkeypatch)
    game = _make_game_dir(root / 'private_source', tl_files={'schinese/script.rpy': script})
    if update:
        state.project_manager.create_project('demo', '').close()
    response = client.post('/api/projects/' + ('demo/update' if update else 'create'),
                           json=dict(name='demo', game_dir=str(game), backup=False))
    job_id = response.raise_for_status().json()['job_id']
    assert _wait_job(client, state, job_id, allow_waiting=True)['status'] == 'waiting_input'
    _answer_job(client, state, job_id, {'action': 'keep'})
    result, logs = _finish(api_env, response)
    assert result['success'] and 'private_source' not in logs
    assert logs.index('游戏目录') < logs.index('解包游戏资源') < logs.index('译本 1 个文件')
    assert logs.index('保留译本') < logs.index('更新完成' if update else '创建成功')
    assert 'MiB)' in logs or ' B)' in logs or 'KiB)' in logs
    assert '正在解析源码… (' in logs and '正在定位字符串上下文… (' in logs
    if update:
        assert f"待复核 {result['review']} 条" in logs
        assert '正在写入新版对话… (1/1)' in logs


def test_project_zip_roundtrip_and_delete(api_env):
    client, state, _ = api_env
    pm = state.project_manager
    pm.create_project('demo', '').close()
    game = pm.project_dir('demo') / 'game'
    game.mkdir(exist_ok=True)
    (game / 'one').write_bytes(b'1' * (2 << 20))
    result, packed = _finish(api_env, client.post('/api/projects/demo/export-zip'))
    imported, unpacked = _finish(api_env, post_upload(client, '/api/projects/import', data={'name': 'copy'},
        files={'file': ('demo.zip', Path(result['path']).read_bytes())}))
    assert imported['project_name'] == 'copy' and (pm.project_dir('copy') / 'game/one').is_file()
    _, deleted = _finish(api_env, client.delete('/api/projects/copy'))
    assert not pm.project_exists('copy') and pm.project_exists('demo')
    assert '正在复制游戏文件… (2/2 MiB)' in packed
    assert '正在打包项目… (' in packed and 'MiB)' in unpacked
    assert '正在导入项目… (' in unpacked
    assert packed.index('备份项目') < packed.index('已复制 1 个') < packed.index('已打包 2 个')
    assert unpacked.index('已解压 2 项') < unpacked.index('正在导入') < unpacked.index('已导入')
    assert deleted.index('统计项目文件') < deleted.index('删除项目文件') < deleted.index('删除完成')


def test_backup_attach_reuse_and_verify(api_env):
    client, state, _ = api_env
    state.project_manager.create_project('demo', '').close()
    payload = _make_zip_bytes({'game/script.rpy': 'return'})

    def attach():
        return _finish(api_env, post_upload(client, '/api/backups/attach/demo',
                                            files={'file': ('private.zip', payload)}))
    first, logs = attach()
    second, reused = attach()
    assert first == second
    verified, checks = _finish(api_env, client.post(f"/api/backups/{first['id']}/verify"))
    assert verified['verified'] and first['id'] not in logs + reused + checks
    assert '正在解压原游戏包… (6/6 B)' in logs
    assert '正在备份原始游戏… (6/6 B)' in logs
    assert logs.index('解压') < logs.index('已归档 1 个') < logs.index('已关联')
    assert reused.index('复用已有备份') < reused.index('已关联')
    assert ' B)' in checks and '校验通过' in checks


@pytest.fixture
def runtime(tmp_path, sample_project):
    async def invoke(fn, *args, **kwargs):
        return fn(*args, **kwargs)

    db = AppDatabase(tmp_path / 'app.db')
    (tmp_path / 'game/game').mkdir(parents=True)
    state = SimpleNamespace(root=tmp_path, db=sample_project, run_sync=invoke, db_call=invoke,
                            app_db=db, jobs=JobRegistry(db, None), logger=Mock(), translator=None,
                            current_project='demo', project_manager=Mock(), sdk_manager=Mock())
    sample_project.set_meta('translation_project_id', 'fixture-export')
    sample_project.set_meta('workspace_generation', '1')
    state.project_manager.project_dir.return_value = tmp_path
    yield state
    db.close()


async def _run(state, response, status='succeeded'):
    job_id = response['job_id']
    async with asyncio.timeout(10):
        while not state.jobs.get(job_id).done:
            await asyncio.sleep(0)
    assert state.app_db.get_job(job_id)['status'] == status
    return _logs(state, job_id)


async def test_graph_counts_and_throttling(runtime, monkeypatch):
    def build(*args, progress, **kwargs):
        for i in range(20, 2001, 20):
            progress(.1 + .5 * i / 2000, f'正在合成场景缩略图... ({i}/2000，复用 {i})')
        progress(1, '完成')
        return dict(nodes=2000, edges=1500, scenes=40, ai_titles=0, thumbs=2000)

    monkeypatch.setattr('services.story_graph.build_story_graph', build)
    logs = await _run(runtime, await graph.start_story_build(runtime, incremental=True))
    assert 1 <= logs.count('正在合成场景缩略图') <= 12
    assert '节点 2000' in logs and '场景 40' in logs and '未配置模型' in logs


async def test_relations_render_counts(runtime, monkeypatch):
    runtime.translator = Mock()
    monkeypatch.setattr('services.relation_graph.build_relations', Mock(return_value=dict(
        characters=5, relations=2, cooccur=3, factions=1)))
    monkeypatch.setattr(graph, '_engine_avatars', Mock(return_value=4))
    logs = await _run(runtime, await graph.start_relations_build(runtime, engine_render=True))
    assert logs.index('角色 5') < logs.index('渲染引擎立绘') < logs.index('立绘 4')


async def test_export_repair_and_retry_only_missing(runtime, monkeypatch):
    def assemble(*args, export_dir, log, **kwargs):
        (export_dir / 'game').mkdir(parents=True, exist_ok=True)
        log('翻译字典: 42 条')
        log('  · private_sample — example')
        log('导出目录: private_dir')
        return dict(success=True)

    async def heal(*args, log, **kwargs):
        log('编译校验（第 1/3 轮）...')
        if exporter.export.call_count == 1:
            log('发现 500 处报错，开始自动修复:')
            for i in range(500):
                log(f'  修复译文: private_{i} → private_target')
            return 'reexport'
        return 'ok'

    exporter = Mock()
    exporter.export.side_effect = assemble
    monkeypatch.setattr('services.game_export.GameExporter', Mock(return_value=exporter))
    monkeypatch.setattr('services.export_healer.ExportHealer.validate_and_heal', heal)
    monkeypatch.setattr(sdk_download, 'ensure_sdk', AsyncMock(return_value='fixture'))
    package = Mock(side_effect=['pc.zip', ValueError('private_error'), 'mac.zip'])
    monkeypatch.setattr(platforms, 'package', package)
    original = await export.start_export_game(runtime, targets=['pc', 'mac'])
    logs = await _run(runtime, original, 'failed')
    record = runtime.app_db.get_job(original['job_id'])
    assert 'private_' not in str(record['result']) + record['error']
    assert record['result']['platform_errors']['mac'] in logs
    source = runtime.root / 'game' / 'private_file'
    source.write_bytes(b'changed')
    rejected = await _run(runtime, await platforms.retry(runtime, original['job_id']), 'failed')
    assert '核对游戏目录' in rejected and '打包' not in rejected and 'private_file' not in rejected
    source.unlink()
    retry = await platforms.retry(runtime, original['job_id'])
    again = await _run(runtime, retry)
    assert [call.args[2] for call in package.call_args_list] == ['pc', 'mac', 'mac']
    assert exporter.export.call_count == 2
    assert 'private_' not in logs + again and len(logs.splitlines()) < 60
    assert '42 条' in logs and '修复译文 500 条' in logs and 'mac 导出失败' in logs
    assert again.index('重试 1 个') < again.index('核对项目') < again.index('打包 mac')
    assert '本次生成 1' in again and '累计 2' in again


async def test_platform_error_summary_in_history_and_sse(tmp_path, monkeypatch):
    from live_app import running, wait_job
    from tests.test_live_job_contract import replay

    async with running(tmp_path) as (client, state):
        # 同批次保留已发布平台。错误模拟构建工具名、输出、路径与原包文件名。
        package = Mock(side_effect=[
            'pc.zip', RuntimeError('构建工具 private_tool 失败，退出码 9\nprivate_output'),
            ValueError('游戏包路径无效 private_path/fixture\nprivate_text')])
        monkeypatch.setattr(platforms, 'package', package)

        async def body(job):
            folder = platforms.cache_path(state, job.id)
            folder.mkdir(parents=True)
            info = dict(project='sample', batch=job.id, published={}, pending=['pc', 'mac', 'android'])
            return await platforms.publish(state, job, folder, info)

        job = state.jobs.create('export.game', '导出游戏', {'_project': 'sample'}, body)
        row = await wait_job(client, job.id, 'failed', 'succeeded')
        events = await replay(client, job.id)
        stored = state.app_db.get_job(job.id)
        assert row['status'] == events[-1]['status'] == 'failed'
        assert row['result'] == stored['result'] == events[-1]['result']
        assert row['error'] == stored['error'] == events[-1]['error']
        assert 'private_' not in str((stored, events, state.app_db.get_events(job.id)))
        assert row['result']['packages'] == {'pc': 'pc.zip'} and row['result']['failed'] == 2
        errors = row['result']['platform_errors']
        assert set(errors) == {'mac', 'android'}
        assert '构建工具' in errors['mac'] and '游戏包路径' in errors['android']
        logs = _logs(state, job.id)
        for target, summary in errors.items():
            assert summary in logs and f'{target} {summary}' in row['error']


@pytest.mark.parametrize('exc, expected', [
    (PermissionError('private_path'), '权限'),
    (TimeoutError('private_host'), '超时'),
    (BadZipFile('private_archive'), '压缩包'),
    (OSError(errno.ENOSPC, 'private_disk'), '磁盘空间不足'),
    (FileNotFoundError('private_path'), '目录'),
    (ValueError('下载 Android SDK 前请阅读并同意 Android SDK 许可协议\nprivate_text'), '许可协议'),
    (ValueError('缺少 Android SDK 组件 private_part'), 'Android SDK 组件'),
    (ValueError('签名身份缺失或包名不符 private_id'), '恢复原身份'),
    (ValueError('目标原包的同名脚本或归档与项目版本不一致 private_source'), '完整原包'),
    (RuntimeError('构建工具执行超时 private_cmd'), '执行超时'),
    (RuntimeError('private_error'), '导出选项'),
    (type('private_exception', (Exception,), {})(), '导出选项'),
])
def test_platform_errors_only_use_controlled_text(exc, expected):
    summary = platforms._package_error(exc)
    assert expected in summary and '请' in summary
    assert 'private_' not in summary and '\n' not in summary


async def test_single_zip_diagnostics_and_progress(runtime, monkeypatch):
    def assemble(*args, export_dir, log, **kwargs):
        (export_dir / 'game').mkdir(parents=True)
        (export_dir / 'game/private_file').write_bytes(b'original')
        log('填充对话翻译...')
        log('⚠ 标记校验拦截 3 条译文（已保留原文）:')
        log('  · private_text — private_error')
        log('保留 5 个反编译文件（载体）: private_file')
        log('复制字体失败 private_font')
        log('清理反编译文件失败 private_path')
        log('警告：未找到可添加语言切换按钮的位置 private_line')
        return dict(success=True)

    async def heal(*args, log, **kwargs):
        log('发现 2 处报错，开始自动修复:')
        log('  放弃该条翻译（回退原文）: private_content')
        log('  放弃该处翻译（标 skipped）: private_content')
        log('反编译文件 private_source')
        log('无法修复的报错，且不在翻译文件内 private_sample')
        log('译文存在编译错误需要自动修复，但尚未配置模型 private_text')
        log('重新填充导出的翻译文件...')
        log('编译校验通过')
        return 'ok'

    exporter = Mock()
    exporter.export.side_effect = assemble
    monkeypatch.setattr('services.game_export.GameExporter', Mock(return_value=exporter))
    monkeypatch.setattr('services.export_healer.ExportHealer.validate_and_heal', heal)
    monkeypatch.setattr(sdk_download, 'ensure_sdk', AsyncMock(return_value='fixture'))
    response = await export.start_export_game(runtime)
    logs = await _run(runtime, response)
    result = runtime.app_db.get_job(response['job_id'])['result']
    assert Path(result['package']).is_file()
    assert 'private_' not in logs and str(runtime.root) not in logs
    assert '拦截 3 条' in logs and '保留 5 个' in logs
    assert '回退原文 1 条' in logs and '跳过内嵌翻译 1 条' in logs
    assert '字体复制失败 1 条' in logs and '清理反编译文件失败' in logs
    assert '回退原始字节码 1 条' in logs and '翻译文件外的编译报错 1 条' in logs
    assert '请检查游戏菜单' in logs and '未配置模型，无法自动修复译文' in logs
    assert logs.index('校验通过') < logs.index('正在打包') < logs.index('已生成游戏 ZIP 包')


@pytest.mark.parametrize('valid', [True, False])
async def test_sdk_ready_only_after_validation(runtime, monkeypatch, valid):
    data = _make_zip_bytes({f'renpy-8.5.3-sdk/{i}': 'x' for i in range(200)})
    response = io.BytesIO(data)
    response.headers = {'Content-Length': str(len(data))}
    monkeypatch.setattr('urllib.request.urlopen', Mock(return_value=response))
    monkeypatch.setattr(sdk_download, 'sdk_package', lambda v: ('sdk.zip', 'zip'))
    runtime.sdk_manager.is_valid_sdk.return_value = valid
    job = runtime.jobs.create('settings.sdk-download', '下载 SDK', {},
                              sdk_download.make_download_body(runtime, '8.5.3'))
    logs = await _run(runtime, {'job_id': job.id}, 'succeeded' if valid else 'failed')
    assert str(runtime.root) not in logs and '0/0 MB' not in logs and 'https://' not in logs
    assert logs.index('下载') < logs.index('解压') < logs.index('校验 SDK')
    assert ' KiB)' in logs
    assert logs.count('正在解压') < 10
    if valid:
        assert logs.index('安装 SDK') < logs.index('SDK 就绪')
    else:
        assert '就绪' not in logs and runtime.app_db.get_job(job.id)['progress'] < 1


@pytest.mark.parametrize('phase', ['下载', '解压', '安装'])
async def test_sdk_cancel_in_stream_or_unpack(runtime, monkeypatch, phase):
    data = _make_zip_bytes({f'renpy-8.5.3-sdk/{i}': 'x' for i in range(50)})
    response = io.BytesIO(data)
    response.headers = {'Content-Length': str(len(data))}
    monkeypatch.setattr('urllib.request.urlopen', Mock(return_value=response))
    monkeypatch.setattr(sdk_download, 'sdk_package', lambda v: ('sdk.zip', 'zip'))
    job = Mock(cancel_event=threading.Event())

    def stop(value, text):
        if value > 0 and text.startswith(f'正在{phase}') and ('/' in text or phase == '安装'):
            job.cancel_event.set()

    job.emit_progress.side_effect = stop
    with pytest.raises(JobCancelled):
        await sdk_download.make_download_body(runtime, '8.5.3')(job)
    assert not list((runtime.root / 'tools').iterdir())
    if phase != '安装':
        runtime.sdk_manager.is_valid_sdk.assert_not_called()
    else:
        runtime.sdk_manager.is_valid_sdk.assert_called_once()


async def test_inline_sdk_retry_does_not_log_network_details(runtime, monkeypatch):
    monkeypatch.setattr('sdk_manager.detect_engine_version_info', lambda root: ((8, 5, 3), True))
    installed = []
    monkeypatch.setattr('sdk_manager.find_installed_sdks', lambda: installed)

    async def download(*args):
        if attempt.await_count == 1:
            raise OSError('private_network')
        installed.append(((8, 5, 3), runtime.root / 'private_install'))

    attempt = AsyncMock(side_effect=download)
    monkeypatch.setattr(sdk_download, '_download_once', attempt)

    async def body(job):
        path = await sdk_download.ensure_sdk(runtime, runtime.root, job, retry_delays=(0,))
        return {'sdk_path': path}

    job = runtime.jobs.create('project.create', '创建项目', {}, body)
    logs = await _run(runtime, {'job_id': job.id})
    assert attempt.await_count == 2 and '重试（1/1）' in logs and 'private_' not in logs


MODEL_TASKS = [graph.start_story_build, graph.start_relations_build, export.start_export_game]


@pytest.mark.parametrize('start', MODEL_TASKS)
async def test_model_snapshot_owned_until_job_exit(runtime, start, monkeypatch):
    live, frozen = Mock(), Mock()
    runtime.translator = live
    runtime.build_frozen_translator = Mock(return_value=(frozen, object()))
    story = Mock(return_value=dict(nodes=1, edges=0, scenes=1, thumbs=0))
    relations = Mock(return_value=dict(characters=2, relations=1, cooccur=0, factions=0))
    monkeypatch.setattr('services.story_graph.build_story_graph', story)
    monkeypatch.setattr('services.relation_graph.build_relations', relations)
    monkeypatch.setattr(sdk_download, 'ensure_sdk', AsyncMock(return_value='fixture'))
    exporter = Mock()
    exporter.export.return_value = {'success': True}
    monkeypatch.setattr('services.game_export.GameExporter', Mock(return_value=exporter))
    healer = Mock()
    healer.return_value.validate_and_heal = AsyncMock(side_effect=RuntimeError('stop'))
    monkeypatch.setattr('services.export_healer.ExportHealer', healer)
    response = await start(runtime)
    runtime.translator = Mock()
    frozen._llm.close.assert_not_called()
    await _run(runtime, response, 'failed' if start is export.start_export_game else 'succeeded')
    if start is export.start_export_game:
        assert healer.call_args.args[1] is frozen
    elif start is graph.start_story_build:
        assert story.call_args.kwargs['translator'] is frozen
    else:
        assert relations.call_args.args[1] is frozen
    frozen._llm.close.assert_called_once_with()
    live._llm.close.assert_not_called()
    runtime.translator._llm.close.assert_not_called()


@pytest.mark.parametrize('start', MODEL_TASKS)
async def test_no_live_fallback_and_release_on_conflict(runtime, start):
    runtime.translator = Mock()
    runtime.build_frozen_translator = Mock(side_effect=ValueError('private_config'))
    with pytest.raises(ApiError) as error:
        await start(runtime)
    assert error.value.code == 'MODEL_FREEZE_FAILED' and 'private_config' not in str(error.value)
    frozen = Mock()
    runtime.build_frozen_translator = Mock(return_value=(frozen, object()))
    with runtime.jobs.reserve('project.update', '更新', 'demo'):
        with pytest.raises(ApiError) as conflict:
            await start(runtime)
    assert conflict.value.code == 'JOB_ACTIVE'
    frozen._llm.close.assert_called_once_with()
    assert not runtime.app_db.list_jobs()


async def test_export_prompt_rejection_releases_snapshot(runtime, monkeypatch):
    runtime.translator = Mock()
    frozen = Mock()
    runtime.build_frozen_translator = Mock(return_value=(frozen, object()))
    monkeypatch.setattr(export, 'checked', AsyncMock(side_effect=ApiError(409, 'PROMPT_CONFIRM_REQUIRED', '确认')))
    with pytest.raises(ApiError) as error:
        await export.start_export_game(runtime)
    assert error.value.code == 'PROMPT_CONFIRM_REQUIRED'
    frozen._llm.close.assert_called_once_with()
    assert not runtime.app_db.list_jobs()


@pytest.mark.parametrize('cancel', [True, False])
async def test_freeze_interrupted_before_registration(runtime, cancel):
    entered, finish = asyncio.Event(), asyncio.Event()
    frozen = Mock()
    runtime.translator = Mock()
    runtime.build_frozen_translator = Mock(return_value=(frozen, object()))

    async def pending(fn):
        result = fn()
        entered.set()
        await finish.wait()
        return result

    runtime.db_call = pending
    async with asyncio.timeout(5):
        request = asyncio.create_task(graph.start_story_build(runtime))
        await entered.wait()
        if cancel:
            request.cancel()
        else:
            runtime.current_project = 'other'
        finish.set()
        with pytest.raises(asyncio.CancelledError if cancel else ApiError):
            await request
    frozen._llm.close.assert_called_once_with()
    assert not runtime.app_db.list_jobs()


async def test_scheduled_graph_uses_its_own_model(runtime, monkeypatch):
    runtime.translator = Mock()
    runtime.build_frozen_translator = Mock(side_effect=AssertionError('unexpected freeze'))
    owner = ProjectRuntime(runtime, 'scheduled', runtime.db, Mock(), None)
    story = Mock(return_value=dict(nodes=1, edges=0, scenes=1, thumbs=0))
    monkeypatch.setattr('services.story_graph.build_story_graph', story)
    await _run(runtime, await graph.start_story_build(owner))
    assert story.call_args.kwargs['translator'] is owner.translator
    runtime.build_frozen_translator.assert_not_called()
    runtime.translator._llm.close.assert_not_called()


async def test_backup_attach_uses_registry_for_active_tasks(tmp_path):
    from live_app import running_project, wait_job

    async with running_project(tmp_path) as (client, state):
        gate = asyncio.Event()
        data = {'game_dir': str(_make_game_dir(tmp_path / 'src_game'))}
        url = 'backups/attach/sample'
        assert (await async_upload(client, 'backups/attach/missing', data=data)).status_code == 404
        async def hold(job):
            await gate.wait()
            return {}

        for kind in ('settings.sdk-download', 'backup.verify'):
            gate.clear()
            active = state.jobs.create(kind, '测试', {'_project': 'sample'}, hold)
            try:
                response = await async_upload(client, url, data=data)
                if kind == 'backup.verify':
                    assert response.status_code == 409 and response.json()['error']['code'] == 'JOB_ACTIVE'
                else:
                    job_id = response.raise_for_status().json()['job_id']
                    result = await wait_job(client, job_id, 'succeeded', 'failed')
                    assert result['status'] == 'succeeded'
                    assert state.db.get_meta('original_backup') == result['result']['id']
            finally:
                gate.set()
                await wait_job(client, active.id, 'succeeded')


def test_shell_and_bytecode_measure_only_copied_files(tmp_path):
    from services.game_pipeline import sync_app_shell
    from services.original_rpyc import backup_original_rpyc

    events = []
    app = tmp_path / 'app'
    game = app / 'Contents/Resources/autorun/game'
    game.mkdir(parents=True)
    (game / 'main.rpyc').write_bytes(b'test')
    (app / 'Contents/info').write_bytes(b'abc')
    emit = lambda p, text: events.append((p, text))
    assert sync_app_shell(tmp_path, app, progress=emit)
    assert events[-1] == (1., '正在保留 macOS 应用壳... (3/3 B)')
    assert backup_original_rpyc(game.parent, progress=emit) == 1
    assert events[-1] == (1., '正在备份原始脚本... (1/1)')


def test_cancel_after_backup_leaves_project_unlinked(api_env, monkeypatch):
    from server import originals
    client, state, root = api_env
    state.project_manager.create_project('sample', '').close()
    game = _make_game_dir(root / 'source')

    def cancel(state, source, name, directory, job, *args, **kwargs):
        job.cancel_event.set()
        return 'unused'

    bind = Mock()
    monkeypatch.setattr(originals, 'archive', cancel)
    monkeypatch.setattr(originals, 'link', bind)
    reply = post_upload(client, '/api/backups/attach/sample', data={'game_dir': str(game)})
    jid = reply.raise_for_status().json()['job_id']
    assert _wait_job(client, state, jid)['status'] == 'cancelled'
    bind.assert_not_called()
