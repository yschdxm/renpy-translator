"""AppState 生命周期、项目切换、提示词/模型配置刷新、目录迁移与残留清理测试。

严格隔离：全部路径落在 pytest tmp_path，指针与 exe_dir 均通过 monkeypatch 隔离，
绝不触及用户目录、真实注册表、系统进程或真实网络。
"""
import asyncio
import json
import sqlite3
import logging
import shutil
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from server import state as state_mod
from server.errors import ApiError
from server.state import AppState, _RingBufferHandler, _copy_tree, _prune_tree


async def _open_runtime(state, name):
    tab = await state.workspaces.open(name, False, '')
    return state.workspaces.sessions[tab['sid']].runtime


def _make_model_config(name='mock-cfg', api_base='http://127.0.0.1:9/v1',
                       api_key='sk-fake', model='mock-llm',
                       max_context=8192, max_tokens=1024, context_lines=3):
    from config_manager import ModelConfig
    return ModelConfig(
        name=name,
        api_base=api_base,
        api_key=api_key,
        model=model,
        provider='openai',
        max_context=max_context,
        max_tokens=max_tokens,
        context_lines=context_lines,
    )


def _create_temp_project(state: AppState, name='demo'):
    """在当前隔离 RT_HOME 下创建真实 SQLite 项目。"""
    from db import ProjectDatabase
    pdir = state.project_manager.project_dir(name)
    pdir.mkdir(parents=True, exist_ok=True)
    db = ProjectDatabase(pdir / 'project.db')
    db.connect()
    db.set_meta('tl_target_language', 'chinese')
    db.close()
    return pdir


# ---- _RingBufferHandler & _copy_tree ----

def test_ring_buffer_handler_formats_panel_and_swallows_errors():
    from collections import deque
    buf = deque(maxlen=5)
    handler = _RingBufferHandler(buf)
    handler.setFormatter(logging.Formatter())

    rec_panel = logging.LogRecord(
        'renpy_translator.settings', logging.INFO, __file__, 1, '已保存设置', (), None,
    )
    rec_root = logging.LogRecord(
        'plain', logging.WARNING, __file__, 2, '无点号记录', (), None,
    )
    handler.emit(rec_panel)
    handler.emit(rec_root)
    assert len(buf) == 2
    assert buf[0]['panel'] == 'settings'
    assert buf[0]['message'] == '已保存设置'
    assert buf[1]['panel'] == ''
    assert buf[1]['level'] == 'WARNING'

    # 坏 record 不应抛出异常
    handler.emit(SimpleNamespace(name='x.y'))
    assert len(buf) == 2


def test_copy_tree_preserves_locked_files_after_cutover(tmp_path, monkeypatch):
    """切换前保留所有源文件，切换后删除失败时保留原文件和父目录。"""
    src = tmp_path / 'src'
    dst = tmp_path / 'dst'
    (src / 'sub' / 'empty_after').mkdir(parents=True)
    ok_file = src / 'sub' / 'ok.txt'
    locked_file = src / 'locked.log'
    ok_file.write_text('hello', encoding='utf-8')
    locked_file.write_text('busy', encoding='utf-8')

    real_unlink = Path.unlink

    def fake_unlink(self, *args, **kwargs):
        if self.name == 'locked.log':
            raise OSError('file in use')
        return real_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, 'unlink', fake_unlink)

    _copy_tree(src, dst)
    assert ok_file.exists() and locked_file.exists()
    leftover = _prune_tree(src, dst)
    assert leftover == ['locked.log']
    assert (dst / 'sub' / 'ok.txt').read_text(encoding='utf-8') == 'hello'
    assert (dst / 'locked.log').read_text(encoding='utf-8') == 'busy'
    assert not ok_file.exists()
    assert locked_file.exists()
    assert not (src / 'sub' / 'empty_after').exists()


def test_copy_tree_and_cleanup_succeed(tmp_path):
    src = tmp_path / 'src_ok'
    dst = tmp_path / 'dst_ok'
    src.mkdir()
    (src / 'a.txt').write_text('data', encoding='utf-8')
    _copy_tree(src, dst)
    assert _prune_tree(src, dst) == []
    assert not src.exists()
    assert (dst / 'a.txt').read_text(encoding='utf-8') == 'data'


# ---- startup / _clean_temp / _run_pending_cleanup / _import_legacy_api_jsonl / shutdown ----

async def test_startup_cleans_temp_marks_interrupted_imports_jsonl_without_opening_last_project(
    tmp_path, monkeypatch,
):
    monkeypatch.setenv('RT_HOME', str(tmp_path / 'new'))
    state = AppState(tmp_path / 'new')
    # 1) 残留临时文件与目录
    stale_file = state.temp_dir / 'stale.tmp'
    stale_dir = state.temp_dir / 'stale_dir'
    stale_dir.mkdir()
    (stale_dir / 'inner.txt').write_text('x', encoding='utf-8')
    stale_file.write_text('y', encoding='utf-8')

    # 2) 上次退出残留的运行中任务
    jid = state.app_db.create_job('translate', '未完成任务', {})

    # 3) 历史 api.log.jsonl 迁移（含一条损坏行）
    jsonl = state.root / 'logs' / 'api.log.jsonl'
    jsonl.parent.mkdir(parents=True, exist_ok=True)
    jsonl.write_text(
        '\n'.join([
            '',
            '{bad json',
            json.dumps({
                'ts': '2026-10-01T08:00:00',
                'ok': True,
                'task_type': 'dialogue',
                'model': 'legacy-m',
                'duration_ms': 999,
                'usage': {'input_tokens': 12, 'output_tokens': 6},
                'request': {'messages': [{'role': 'user', 'content': 'hi'}]},
                'response': {'text': '你好'},
            }),
        ]),
        encoding='utf-8',
    )

    # 4) 上次打开的项目
    _create_temp_project(state, 'last_proj')
    state.app_db.set_setting('current_project', 'last_proj')

    # 5) 迁移残留清理（已解锁文件 + 空目录）
    old_home = tmp_path / 'old_home'
    leftover_file = old_home / 'logs' / 'old.log'
    leftover_file.parent.mkdir(parents=True)
    leftover_file.write_text('old', encoding='utf-8')
    shutil.copy2(leftover_file, state.root / 'logs/old.log')
    state.app_db.set_setting('pending_cleanup', json.dumps({
        'old_home': str(old_home),
        'files': [str(leftover_file)],
    }))

    await state.startup()
    try:
        assert not stale_file.exists()
        assert not stale_dir.exists()
        assert state.interrupted_count == 1
        assert state.app_db.get_job(jid)['status'] == 'interrupted'
        assert not state.workspaces.sessions and not state.workspaces.runtimes
        assert not hasattr(state, 'db')
        runtime = await _open_runtime(state, 'last_proj')
        assert runtime.current_project == 'last_proj' and runtime.db.connected
        assert not leftover_file.exists()
        assert not old_home.exists()
        assert state.app_db.get_setting('pending_cleanup') == ''

        entries = state.app_db.list_api_log_entries(limit=10)
        assert len(entries) == 1
        assert entries[0]['duration_ms'] is None
        assert entries[0]['model'] == 'legacy-m'
        assert state.app_db.get_setting('api_log_imported') == '1'

        # 再次调用导入应幂等跳过
        state._import_legacy_api_jsonl()
        assert len(state.app_db.list_api_log_entries(limit=10)) == 1
    finally:
        await state.shutdown()


async def test_startup_handles_corrupt_last_project_and_pending_cleanup_edge_cases(
    tmp_path, monkeypatch,
):
    state = AppState(tmp_path)
    _create_temp_project(state, 'broken')
    state.app_db.set_setting('current_project', 'broken')
    state.app_db.set_setting('pending_cleanup', '{not-json')

    monkeypatch.setattr(
        state.project_manager, 'open_project',
        Mock(side_effect=sqlite3.DatabaseError('database disk image is malformed')),
    )

    await state.startup()
    try:
        assert not state.workspaces.sessions and not state.workspaces.runtimes
        assert not hasattr(state, 'current_project')
        assert state.app_db.get_setting('pending_cleanup') == ''
        assert state.app_db.get_setting('api_log_imported') == '1'
        with pytest.raises(sqlite3.DatabaseError, match='malformed'):
            await _open_runtime(state, 'broken')
        assert not state.workspaces.runtimes
    finally:
        await state.shutdown()


def test_run_pending_cleanup_retains_locked_files(tmp_path, monkeypatch):
    monkeypatch.setenv('RT_HOME', str(tmp_path / 'new'))
    state = AppState(tmp_path / 'new')
    try:
        old_home = tmp_path / 'old_locked'
        f = old_home / 'logs' / 'gui.log'
        f.parent.mkdir(parents=True)
        f.write_text('locked', encoding='utf-8')
        shutil.copy2(f, state.root / 'logs/gui.log')
        state.app_db.set_setting('pending_cleanup', json.dumps({
            'old_home': str(old_home),
            'files': [str(f)],
        }))
        real_unlink = Path.unlink

        def fail_unlink(self, *args, **kwargs):
            if self == f:
                raise OSError('still locked')
            return real_unlink(self, *args, **kwargs)

        monkeypatch.setattr(Path, 'unlink', fail_unlink)
        state._run_pending_cleanup()

        kept = json.loads(state.app_db.get_setting('pending_cleanup'))
        assert kept['files'] == [str(f)]
        assert f.exists()
    finally:
        state.app_db.close()


async def test_shutdown_cancels_active_jobs_and_marks_leftover_interrupted(
    tmp_path, monkeypatch,
):
    state = AppState(tmp_path)
    jid = state.app_db.create_job('translate', 'stubborn', {})
    stub_job = SimpleNamespace(done=False)
    monkeypatch.setattr(state.jobs, 'get', Mock(return_value=stub_job))
    monkeypatch.setattr(state.jobs, 'cancel', Mock())
    monkeypatch.setattr('proc_registry.kill_all', Mock(side_effect=RuntimeError('proc err')))
    monkeypatch.setattr(state.name_prep, 'shutdown', Mock(side_effect=RuntimeError('prep err')))

    # 加速关停轮询等待
    real_sleep = asyncio.sleep
    monkeypatch.setattr(state_mod.asyncio, 'sleep', AsyncMock(return_value=None))
    await state.shutdown()
    monkeypatch.setattr(state_mod.asyncio, 'sleep', real_sleep)

    state.jobs.cancel.assert_called_once_with(jid, immediate=True)
    # 关停后重开 app.db 校验兜底状态已持久化
    from server.appdb import AppDatabase
    reopened = AppDatabase(tmp_path / 'data' / 'app.db')
    try:
        assert reopened.get_job(jid)['status'] == 'interrupted'
    finally:
        reopened.close()


# ---- model config / translator / prompts / name service / SDK helpers ----

async def test_model_config_readiness_frozen_translator_and_refresh_flow(tmp_path):
    state = AppState(tmp_path)
    try:
        _create_temp_project(state, 'proj_m')
        # 无 db 时 refresh_translator 为 no-op
        state.refresh_translator()

        # 未配置模型时 require_model_ready → 409
        with pytest.raises(ApiError) as exc_missing:
            state.require_model_ready()
        assert exc_missing.value.status == 409
        assert exc_missing.value.code == 'NO_TRANSLATOR'

        # 打开无模型项目后，get_name_service → 409
        state = await _open_runtime(state, 'proj_m')
        assert state.translator is None
        with pytest.raises(ApiError) as exc_ns:
            state.get_name_service()
        assert exc_ns.value.status == 409

        # 配置不完整（max_context=0）→ 400
        bad_cfg = _make_model_config(name='bad', max_context=0, max_tokens=512)
        state.config_manager.add_config(bad_cfg)
        state.config_manager.set_active('bad')
        with pytest.raises(ApiError) as exc_bad:
            state.require_model_ready()
        assert exc_bad.value.status == 400
        assert exc_bad.value.code == 'MODEL_CONFIG_INCOMPLETE'

        # 切换到完整配置 → build_frozen_translator 与 refresh_translator 补齐服务
        good_cfg = _make_model_config(name='good', max_context=8192, max_tokens=1024, context_lines=0)
        state.config_manager.add_config(good_cfg)
        state.config_manager.set_active('good')
        ready = state.require_model_ready()
        assert ready.name == 'good'
        frozen, fcfg = state.build_frozen_translator()
        assert fcfg.name == 'good'
        assert frozen.api_log_callback == state._on_api_log

        state.refresh_translator()
        assert state.translator is not None
        assert state.translation_service is not None
        provider = state._make_config_provider()
        assert provider() == (8192, 1024)

        # name_service 按参数缓存复用，参数变化时关闭旧实例并重建
        ns1 = state.get_name_service(max_context_tokens=4096)
        assert state.get_name_service(max_context_tokens=4096) is ns1
        old_close = Mock(wraps=ns1.close)
        ns1.close = old_close
        ns2 = state.get_name_service(max_context_tokens=8192)
        assert ns2 is not ns1
        old_close.assert_called_once()

        # 已有 translator 时再次 refresh 原地更新配置
        good_cfg2 = _make_model_config(name='good2', max_context=16384, max_tokens=2048)
        state.config_manager.add_config(good_cfg2)
        state.config_manager.set_active('good2')
        old_translator = state.translator
        state.refresh_translator()
        assert state.translator is old_translator
        assert state.translator.config.max_context == 16384

        # 清空激活配置后 refresh_translator 关闭服务并清空 translator
        state.config_manager.delete_config('good2')
        state.config_manager.delete_config('good')
        state.config_manager.delete_config('bad')
        state.refresh_translator()
        assert state.translator is None
        assert state.translation_service is None
    finally:
        await state.workspaces.stop()
        state.app_db.close()


async def test_prompts_migration_context_lines_and_project_runtime(tmp_path):
    state = AppState(tmp_path)
    try:
        # 全局提示词保存与读取
        state.save_global_prompts({'dialogue_system': '全局覆写'})
        state._load_global_prompts()
        assert state._prompts_config_path().exists()

        # 准备旧关联模型与激活模型
        legacy_cfg = _make_model_config(name='legacy', context_lines=7)
        active_cfg = _make_model_config(name='active', context_lines=0)
        state.config_manager.add_config(legacy_cfg)
        state.config_manager.add_config(active_cfg)
        state.config_manager.set_active('')

        _create_temp_project(state, 'legacy_proj')
        db = state.project_manager.open_project('legacy_proj')
        db.set_meta('model_config_name', 'legacy')
        db.set_meta('prompt_overrides', '{broken-json')
        db.close()

        # 未激活全局配置时回退项目旧关联模型
        assert state._current_model_config(state.project_manager.open_project('legacy_proj')).name == 'legacy'
        # 后台批译在校验配置和规划批次时不能借用前台项目。
        _create_temp_project(state, 'foreground')
        state = await _open_runtime(state, 'foreground')
        background = state.project_runtime('legacy_proj')
        try:
            assert background.require_model_ready().name == 'legacy'
            assert background.translation_service.config_provider() == (
                legacy_cfg.max_context, legacy_cfg.max_tokens)
            assert state.translator is None
        finally:
            background.close()
        state = await _open_runtime(state, 'legacy_proj')
        from translate_options import parse_options
        assert parse_options(state.db.get_meta('translate_options')).context_lines == 7

        # 保存项目提示词覆盖
        state.save_project_prompts({'dialogue_user': '项目覆写'})
        assert json.loads(state.db.get_meta('prompt_overrides')) == {'dialogue_user': '项目覆写'}

        # project_runtime: 不存在的项目返回 None；存在项目返回独立上下文
        assert state.project_runtime('no_such_project') is None
        state.config_manager.set_active('active')
        rt = state.project_runtime('legacy_proj')
        assert rt is not None
        assert rt.translator is not None
        rt.close()

        # _migrate_project_context_lines: 显式 0 保留；已有值不覆盖
        _create_temp_project(state, 'zero_cl')
        zdb = state.project_manager.open_project('zero_cl')
        state._migrate_project_context_lines(zdb, active_cfg)
        assert parse_options(zdb.get_meta('translate_options')).context_lines == 0
        zdb.close()

        # 打开不存在的项目 → 404
        with pytest.raises(ApiError) as exc_404:
            state = await _open_runtime(state, 'does_not_exist')
        assert exc_404.value.status == 404
    finally:
        await state.workspaces.stop()
        state.app_db.close()


def test_sdk_helpers_and_on_api_log_error_tracking(tmp_path, monkeypatch):
    state = AppState(tmp_path)
    try:
        fake_sdks = [
            ((7, 4, 11), tmp_path / 'sdk74'),
            ((8, 5, 1), tmp_path / 'sdk851'),
            ((8, 5, 3), tmp_path / 'sdk853'),
        ]
        monkeypatch.setattr('sdk_manager.find_installed_sdks', lambda: fake_sdks)
        monkeypatch.setattr('sdk_manager.detect_engine_version', lambda _dir: (7, 4, 9))

        assert state.sdk_paths() == {
            7: str(tmp_path / 'sdk74'),
            8: str(tmp_path / 'sdk853'),
        }
        listed = state.list_all_sdks()
        assert [e['version'] for e in listed] == ['8.5.3', '8.5.1', '7.4.11']
        assert state.resolve_sdk_path(tmp_path / 'game') == str(tmp_path / 'sdk74')

        # _on_api_log 失败时记录异常类型，成功后清空 api_log_error
        monkeypatch.setattr(state_mod, 'record_call', Mock(side_effect=OSError('disk full')))
        state._on_api_log({}, {}, 'dialogue')
        assert state.api_log_error == 'OSError'

        monkeypatch.setattr(state_mod, 'record_call', Mock(return_value=None))
        state._on_api_log({}, {}, 'dialogue')
        assert state.api_log_error == ''
    finally:
        state.app_db.close()


async def test_pause_drain_and_notify_name_preparation(tmp_path, monkeypatch):
    state = AppState(tmp_path)
    try:
        _create_temp_project(state, 'prep_proj')
        state = await _open_runtime(state, 'prep_proj')
        from services.name_readiness import normalize_project_key
        pkey = normalize_project_key(state.db.db_path)

        inv_db = Mock(wraps=state.db.invalidate_name_caches)
        monkeypatch.setattr(state.db, 'invalidate_name_caches', inv_db)
        rt_db = Mock(db_path=state.db.db_path)
        state._scheduled_runtimes['j1'] = SimpleNamespace(db=rt_db)
        state._notify_name_data_committed(pkey, {})
        inv_db.assert_called_once()
        rt_db.invalidate_name_caches.assert_called_once()

        # drain_project_preparation 超时返回 409
        monkeypatch.setattr(state.name_prep, 'drain_project_async', AsyncMock(return_value=False))
        with pytest.raises(ApiError) as exc_busy:
            await state.drain_project_preparation('prep_proj')
        assert exc_busy.value.status == 409
        assert exc_busy.value.code == 'NAME_PREP_BUSY'

        # pause_name_preparation 全局 drain 繁忙 → 409
        monkeypatch.setattr(state.name_prep, 'drain_all_async', AsyncMock(return_value=False))
        with pytest.raises(ApiError) as exc_all_busy:
            async with state.pause_name_preparation(None):
                pass
        assert exc_all_busy.value.status == 409

        # reserve_mutation 冲突 → 409
        monkeypatch.setattr(state.name_prep, 'reserve_mutation', Mock(side_effect=RuntimeError('locked')))
        with pytest.raises(ApiError) as exc_res:
            async with state.pause_name_preparation('prep_proj'):
                pass
        assert exc_res.value.status == 409

        # name_prep 为 None 时 pause_name_preparation 直接放行
        orig_prep = state.name_prep
        state.name_prep = None
        entered = False
        async with state.pause_name_preparation('prep_proj'):
            entered = True
        assert entered is True
        state.name_prep = orig_prep
    finally:
        state._scheduled_runtimes.clear()
        await state.workspaces.stop()
        state.app_db.close()


# ---- relocate_home ----

async def test_relocate_home_prechecks_and_success_with_leftover_and_failure_recovery(
    tmp_path, monkeypatch,
):
    old_home = tmp_path / 'home_a'
    old_home.mkdir()
    monkeypatch.setenv('RT_HOME', str(old_home))
    pointer_calls = []
    def fake_set_home(p):
        pointer_calls.append(Path(p))
        monkeypatch.setenv('RT_HOME', str(p))

    monkeypatch.setattr('rt_home.set_home', fake_set_home)

    state = AppState(old_home)
    _create_temp_project(state, 'reloc_proj')
    from server.project_delete import recover_project_deletions
    recover_project_deletions(state.app_db, state.project_manager)
    project = await _open_runtime(state, 'reloc_proj')
    with pytest.raises(ApiError) as busy:
        await state.relocate_home(tmp_path / 'occupied')
    assert busy.value.code == 'PROJECT_BUSY'
    await state.workspaces.stop()

    # 1) 同目录 → 400 SAME_DIR
    with pytest.raises(ApiError) as exc_same:
        await state.relocate_home(old_home)
    assert exc_same.value.code == 'SAME_DIR'

    # 2) 互为子目录 → 400 NESTED_DIR
    with pytest.raises(ApiError) as exc_nested:
        await state.relocate_home(old_home / 'child')
    assert exc_nested.value.code == 'NESTED_DIR'

    # 3) 目标非空冲突 → 409 DEST_CONFLICT
    conflict_dir = tmp_path / 'home_conflict'
    (conflict_dir / 'data').mkdir(parents=True)
    (conflict_dir / 'data' / 'existing.db').write_text('x', encoding='utf-8')
    with pytest.raises(ApiError) as exc_conf:
        await state.relocate_home(conflict_dir)
    assert exc_conf.value.code == 'DEST_CONFLICT'

    # 4) 有活跃任务 → 409 JOBS_RUNNING
    jid = state.app_db.create_job('translate', 'active', {})
    with pytest.raises(ApiError) as exc_jobs:
        await state.relocate_home(tmp_path / 'home_busy')
    assert exc_jobs.value.code == 'JOBS_RUNNING'
    state.app_db.update_job(jid, status='succeeded')

    # 5) 迁移中途失败（关库后）→ 恢复旧 app_db、jobs.app_db 和原项目
    fail_dst = tmp_path / 'home_fail'
    orig_copy_tree = state_mod._copy_tree
    monkeypatch.setattr(state_mod, '_copy_tree', Mock(side_effect=OSError('disk full')))
    with pytest.raises(OSError, match='disk full'):
        await state.relocate_home(fail_dst)
    monkeypatch.setattr(state_mod, '_copy_tree', orig_copy_tree)
    assert state.jobs.app_db is state.app_db
    assert state.project_manager.catalog.check('reloc_proj') == (project.workspace_id, project.generation)
    reopened = await _open_runtime(state, 'reloc_proj')
    assert reopened.current_project == 'reloc_proj' and reopened.workspace_id == project.workspace_id
    await state.workspaces.stop()
    assert pointer_calls == []

    # 6) 正常迁移（含一个模拟被占用残留文件）→ 切换根、写指针、重开项目并记录 pending_cleanup
    new_home = tmp_path / 'home_b'
    (old_home / 'logs').mkdir(parents=True, exist_ok=True)
    (old_home / 'logs' / 'busy.log').write_text('stay', encoding='utf-8')

    real_unlink = Path.unlink

    def locked_log(path, *args, **kwargs):
        if path == old_home / 'logs' / 'busy.log':
            raise PermissionError('in use')
        return real_unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'unlink', locked_log)
    result = await state.relocate_home(new_home)
    assert result['home'] == str(new_home.resolve())
    assert 'logs/busy.log' in result['leftover']
    assert pointer_calls == [new_home.resolve()]
    assert state.root == new_home.resolve()
    assert state.project_manager.catalog.check('reloc_proj') == (project.workspace_id, project.generation)
    reopened = await _open_runtime(state, 'reloc_proj')
    assert reopened.current_project == 'reloc_proj' and reopened.workspace_id == project.workspace_id
    await state.workspaces.stop()
    assert state.jobs.app_db is state.app_db
    pending = json.loads(state.app_db.get_setting('pending_cleanup'))
    assert pending['old_home'] == str(old_home.resolve())

    await state.workspaces.stop()
    state.app_db.close()


async def test_adopt_name_index_and_last_tab_releases_ui_subscriber(tmp_path, monkeypatch):
    """_adopt_name_index 仅接收匹配当前项目且版本未漂移的索引；切换项目时释放旧项目 ui 订阅。"""
    state = AppState(tmp_path)
    try:
        _create_temp_project(state, 'proj_one')
        _create_temp_project(state, 'proj_two')
        state = await _open_runtime(state, 'proj_one')

        from services.name_readiness import normalize_project_key
        pkey = normalize_project_key(state.db.db_path)

        # 不同项目 key 直接忽略
        src = state.project_manager.open_project('proj_one')
        try:
            stamp = src._review_stamp(True, True)
            sentinel_index = {'roles': ['anna']}
            src._review_index = (stamp, sentinel_index, None)
            src._role_report_cache = (stamp[:2] + ('extra',), {'ok': True})

            state._adopt_name_index('other-key', src)
            assert state.db._review_index is None

            # 匹配项目且版本一致 → 成功接管索引与角色报告缓存
            state._adopt_name_index(pkey, src)
            assert state.db._review_index[1] is sentinel_index
            assert state.db._role_report_cache[1] == {'ok': True}
        finally:
            src.close()

        # schedule_name_preparation 透传回调给 name_prep.request
        captured = {}
        def fake_request(db_path, **kwargs):
            captured['db_path'] = db_path
            captured['kwargs'] = kwargs
            return {'state': 'queued'}
        monkeypatch.setattr(state.name_prep, 'request', fake_request)
        res = state.schedule_name_preparation(state.db.db_path, project_label='proj_one')
        assert res == {'state': 'queued'}
        assert captured['kwargs']['on_committed'] == state._notify_name_data_committed
        assert captured['kwargs']['on_index_ready'] == state._adopt_name_index

        # 切换项目时释放旧项目 ui 订阅并关闭旧库
        released = []
        monkeypatch.setattr(
            state.name_prep, 'release_subscriber',
            lambda path, sub: released.append((Path(path), sub)),
        )
        old_db_path = Path(state.db.db_path)
        await state.workspaces.stop()
        assert state.db is None
        state = await _open_runtime(state, 'proj_two')
        assert state.current_project == 'proj_two'
        assert released == [(old_db_path, 'ui')]
    finally:
        await state.workspaces.stop()
        state.app_db.close()


async def test_run_sync_propagates_request_context(tmp_path):
    """run_sync 在存在请求上下文时将其透传到 executor 线程。"""
    from llm_client import bind_request_context, get_request_context
    state = AppState(tmp_path)
    try:
        with bind_request_context(job_id='job-1', stage='translate', extra={'trace': 'state-flow-123'}):
            seen = await state.run_sync(get_request_context)
        assert seen['job_id'] == 'job-1'
        assert seen['stage'] == 'translate'
        assert seen['trace'] == 'state-flow-123'
    finally:
        state.app_db.close()


async def test_relocate_home_failure_preserves_db_when_explicit_reopen_also_fails(tmp_path, monkeypatch):
    """迁移中途失败且尝试重开旧项目也失败时，仍保留可用的旧 app_db 并抛出原迁移异常。"""
    old_home = tmp_path / 'home_reopen_fail'
    old_home.mkdir()
    monkeypatch.setenv('RT_HOME', str(old_home))
    state = AppState(old_home)
    try:
        _create_temp_project(state, 'p_rf')
        await _open_runtime(state, 'p_rf')
        await state.workspaces.stop()

        monkeypatch.setattr(state_mod, '_copy_tree', Mock(side_effect=OSError('io boom')))

        with pytest.raises(OSError, match='io boom'):
            await state.relocate_home(tmp_path / 'home_rf_dst')

        assert state.jobs.app_db is state.app_db
        monkeypatch.setattr(state.project_manager, 'open_project', Mock(side_effect=RuntimeError('reopen boom')))
        with pytest.raises(RuntimeError, match='reopen boom'):
            await _open_runtime(state, 'p_rf')
        assert not state.workspaces.runtimes
        assert state.app_db.list_jobs() == []
    finally:
        state.app_db.close()
