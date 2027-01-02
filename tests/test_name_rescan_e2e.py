"""真实入口 E2E 回归测试：rescan 202、非阻塞旧版分页、互斥桶、review 门控与只读审计克隆。"""
from __future__ import annotations

import asyncio
from pathlib import Path
import time
from types import SimpleNamespace

import pytest
from fastapi import Response

from database import ProjectDatabase
from server.api import names as names_api
from server.api import review as review_api
from server.errors import ApiError
from services.name_readiness import NamePreparationCoordinator
from services.name_review_audit import audit_real_entry
from tests.test_name_readiness import _create_legacy_v2_db, _write_spanish_game_scripts


def _make_state(db: ProjectDatabase, coord: NamePreparationCoordinator, project_dir: Path):
    async def _run_sync(fn, *args, **kwargs):
        return fn(*args, **kwargs)

    async def _db_call(fn, *args, **kwargs):
        return fn(*args, **kwargs)

    pm = SimpleNamespace(project_dir=lambda _name: project_dir)
    st = SimpleNamespace(
        db=db,
        translator=None,
        current_project=project_dir.name,
        project_manager=pm,
        name_prep=coord,
        jobs=None,
        _scheduled_runtimes={},
        run_sync=_run_sync,
        db_call=_db_call,
    )

    def _notify(key, _res):
        if st.db is not None:
            st.db.invalidate_name_caches()

    def _sched(db_path, **kwargs):
        return coord.request(db_path, on_committed=_notify, **kwargs)

    st.schedule_name_preparation = _sched
    return st


def test_rescan_202_nonblocking_review_page_buckets_and_review_gate(tmp_path):
    """验证 POST /rescan 202、旧版 review/page(rescan=true) 非阻塞返回、互斥桶求和与 review/ai 准备门控。"""
    proj_dir = tmp_path / 'proj_e2e'
    db_path = _create_legacy_v2_db(proj_dir / 'project.db')
    _write_spanish_game_scripts(proj_dir / 'game')

    db = ProjectDatabase(str(db_path))
    coord = NamePreparationCoordinator(max_workers=2)
    try:
        db.connect()
        st = _make_state(db, coord, proj_dir)

        # 1) 旧版 review/page(rescan=true) 立即返回不阻塞，附带 readiness/preparing/stale/job_id
        page_res = asyncio.run(names_api.review_page(names_api.ReviewPageIn(pending=True, deep=True, rescan=True), st))
        assert page_res['job_id']
        assert page_res['preparing'] is True
        assert page_res['stale'] is True
        assert 'buckets' in page_res
        assert sum(page_res['buckets'].values()) == sum(page_res['counts'].values())

        # 2) POST /rescan 返回 202；若任务仍在运行则复用同一 job_id
        resp = Response()
        r202 = asyncio.run(names_api.rescan_name_data(resp, st))
        assert resp.status_code == 202
        assert r202['job_id']

        # 等待后台准备完成
        asyncio.run(coord.wait_project_async(db_path, timeout=15))
        db.invalidate_name_caches()

        # 3) 准备完成后 GET /readiness 与 GET /review/count 返回最新 v3 / es / generation=1 与互斥桶
        rd = asyncio.run(names_api.get_name_readiness(st))
        assert rd['status'] == 'ready'
        assert rd['generation'] == 1
        assert rd['ruleset'] == 'v3'
        assert rd['ruleset_origin'] == 'default'
        assert rd['latest_revertible_ruleset_event'] is not None
        assert rd['latest_revertible_ruleset_event']['trigger'] == 'auto_upgrade'

        cnt = asyncio.run(names_api.review_count(st))
        assert cnt['ruleset'] == 'v3'
        assert cnt['project_language'] == 'es'
        assert cnt['generation'] == 1
        assert cnt['preparing'] is False
        assert sum(cnt['buckets'].values()) == len(db.review_index(True, True))

        # 4) 规则独立回退 HTTP 入口：preview + apply 后回退到 v2 并锁定
        rpv = asyncio.run(names_api.ruleset_revert_preview(names_api.RulesetRevertIn(), st))
        assert rpv['can_apply'] is True
        r_applied = asyncio.run(names_api.ruleset_revert_apply(
            names_api.RulesetRevertIn(event_id=rpv['event_id'], digest=rpv['digest']), st
        ))
        assert r_applied['ruleset'] == 'v2'
        assert r_applied['ruleset_origin'] == 'user'

        # 5) review.plan 摘要包含 generation；准备中阻止发送（409 NAME_DATA_PREPARING）
        req_plan = review_api.Request(domain='names', mode='smart', scope='all')
        pv_before, _ = review_api.plan(db, req_plan)
        assert pv_before['generation'] == 1
        # 模拟有准备任务活跃时，发送带 digest 的 /review/ai 与 /review/start 均返回 409 NAME_DATA_PREPARING
        orig_get_active = coord.get_active
        coord.get_active = lambda _p: {'job_id': 'prep-busy', 'trigger': 'rescan', 'force_verify': True, 'subscribers': ['ui'], 'start_generation': 1}
        st.translator = SimpleNamespace()
        try:
            pv_while_prep = asyncio.run(review_api.ai_review(req_plan, st))
            assert pv_while_prep.get('readiness_preparing') is True
            with pytest.raises(ApiError) as ei:
                asyncio.run(review_api.ai_review(
                    review_api.Request(domain='names', mode='smart', scope='all', digest=pv_before['digest']),
                    st,
                ))
            assert ei.value.code == 'NAME_DATA_PREPARING'

            with pytest.raises(ApiError) as ei_start:
                asyncio.run(names_api.review_start(names_api.ReviewIn(pending=True, deep=True), st))
            assert ei_start.value.code == 'NAME_DATA_PREPARING'
        finally:
            st.translator = None
            coord.get_active = orig_get_active
    finally:
        coord.shutdown()
        db.close()


def test_m01_real_appstate_open_project_and_scheduler_runtime(tmp_path, monkeypatch):
    """M01：打开项目、重复打开与定时任务运行时均不启动扫描或升级规则。"""
    import rt_home
    from server.state import AppState

    monkeypatch.setattr(rt_home, 'home', lambda: tmp_path)
    proj_name = 'legacy_es_proj'
    proj_dir = tmp_path / 'projects' / proj_name
    db_path = _create_legacy_v2_db(proj_dir / 'project.db')
    _write_spanish_game_scripts(proj_dir / 'game')

    state = AppState(tmp_path)

    def unexpected_scan(*args, **kwargs):
        pytest.fail('打开项目不得启动人名扫描或检查源码目录')

    monkeypatch.setattr(state, 'schedule_name_preparation', unexpected_scan)
    monkeypatch.setattr('services.name_readiness.check_name_readiness_fast', unexpected_scan)

    def check_unscanned(db):
        assert state.name_prep.get_active(db_path) is None
        assert db.get_name_policy_meta()['ruleset'] == 'v2'
        assert db.get_source_language_profiles() == []
        assert db.get_name_data_state()['generation'] == 0

    async def _run():
        for _ in range(2):
            tab = await state.workspaces.open(proj_name, False, '')
            runtime = state.workspaces.sessions.pop(tab['sid']).runtime
            check_unscanned(runtime.db)
            await state.workspaces.collect()

        rt = state.project_runtime(proj_name)
        assert rt is not None
        try:
            check_unscanned(rt.db)
        finally:
            rt.close()

    try:
        asyncio.run(_run())
    finally:
        state.name_prep.shutdown()
        state.app_db.close()


def test_audit_real_entry_readonly_clone_never_writes_source(tmp_path):
    """Batch A：只读克隆审计命令走真实入口输出聚合指标，绝不修改原库且不泄漏原文。"""
    proj_dir = tmp_path / 'proj_audit'
    db_path = _create_legacy_v2_db(proj_dir / 'project.db')
    _write_spanish_game_scripts(proj_dir / 'game')
    raw_before = db_path.read_bytes()

    report = audit_real_entry(db_path, game_dir=proj_dir / 'game', trigger='open', rescan_twice=True)
    # 原库字节级零修改
    assert db_path.read_bytes() == raw_before
    assert report['before']['ruleset'] == 'v2'
    assert report['after']['ruleset'] == 'v3'
    assert report['project_language'] == 'es'
    assert report['prep1']['auto_upgraded'] is True
    assert report['prep2']['generation'] == report['prep1']['generation']
    assert report['prep2']['template_diffs_applied'] == 0
    # 默认输出不含原文正文或绝对路径
    serialized = str(report)
    assert 'Hombre, pero si es Jack' not in serialized
    assert str(tmp_path) not in serialized
