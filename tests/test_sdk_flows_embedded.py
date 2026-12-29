"""内嵌文本管线与 API 真实 SQLite / FastAPI 流程测试。

覆盖 src/services/embedded_pipeline.py 与 server/api/embedded.py：
- 真实 ProjectDatabase（SQLite）、真实临时项目源码、FastAPI TestClient
- 模拟 AIScreener / 翻译器边界，断言数据库状态、错误码、回滚与日志
"""
from __future__ import annotations

import asyncio
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

import ai_screener
from database import ProjectDatabase
from embedded_strings import Candidate
from server.api import embedded as embedded_api
from server.deps import require_project
from server.errors import ApiError
from server.jobs import JobCancelled
from services import embedded_pipeline as ep
from services.embedded_pipeline import EmbeddedPipeline, _embedded_cache_tier, _swallow_task_error


class _FakeLogger:
    def __init__(self):
        self.infos = []
        self.warnings = []
        self.errors = []

    def info(self, msg, **kwargs):
        self.infos.append(msg)

    def warning(self, msg, **kwargs):
        self.warnings.append(msg)

    def error(self, msg, **kwargs):
        self.errors.append(msg)


class _FakeJob:
    def __init__(self, jid='j1'):
        self.id = jid
        self.cancel_event = threading.Event()
        self.logs = []
        self.stages = []
        self.progress = []

    def emit_log(self, msg):
        self.logs.append(msg)

    def emit_stage(self, text):
        self.stages.append(text)

    def emit_progress(self, value, text=''):
        self.progress.append((value, text))

    def check_cancelled(self):
        if self.cancel_event.is_set():
            raise JobCancelled()


class _FakeAppDB:
    def __init__(self):
        self.active_jobs = []

    def list_jobs(self, active_only=True):
        return list(self.active_jobs)


class _FakeJobs:
    def claim_one(self, project, content, item_id):
        from contextlib import nullcontext
        return nullcontext()

    def __init__(self):
        self.app_db = _FakeAppDB()
        self.created = []

    def create(self, kind, label, payload, body, exclusive=False):
        job = _FakeJob(f'job-{len(self.created) + 1}')
        self.created.append(SimpleNamespace(
            job=job, kind=kind, label=label, payload=payload,
            body=body, exclusive=exclusive,
        ))
        return job


class _FakeProjectManager:
    def __init__(self, proj_dir: Path, db=None):
        self._dir = proj_dir
        self._db = db

    def project_dir(self, name):
        return self._dir

    def open_project(self, name):
        if name == 'missing':
            return None
        db = ProjectDatabase(str(self._dir / 'project.db'))
        db.connect()
        return db


class _FakeState:
    def __init__(self, db: ProjectDatabase, proj_dir: Path, translator=None, name='demo'):
        self.db = db
        self.current_project = name
        self.translator = translator
        self.logger = _FakeLogger()
        self.jobs = _FakeJobs()
        self.project_manager = _FakeProjectManager(proj_dir, db)
        self.config = SimpleNamespace(sdk_path='')
        self.sdk_path = ''

    async def run_sync(self, fn, *args, **kwargs):
        return fn(*args, **kwargs)

    async def db_call(self, fn, *args, **kwargs):
        return fn(*args, **kwargs)


def _setup_project(tmp_path: Path, *, nested_game: bool = True):
    proj_dir = tmp_path / 'proj'
    src_root = proj_dir / 'game' / 'game' if nested_game else proj_dir / 'game'
    src_root.mkdir(parents=True, exist_ok=True)
    script = src_root / 'ui.rpy'
    script.write_text(
        '\n'.join([
            'label start:',
            '    $ a = "Press Start"',
            '    $ b = "This is a very long natural sentence dropped by mistake"',
            '    $ c = "Flip Item"',
            '    $ d = "Refine Target"',
        ]) + '\n',
        encoding='utf-8',
    )
    db = ProjectDatabase(str(proj_dir / 'project.db'))
    db.connect()
    return proj_dir, src_root, script, db


def _seed_candidate(db: ProjectDatabase, src_root: Path, rel: str, line: int, raw: str, *, col: int = 10):
    text = raw[1:-1]
    cand = Candidate(
        file=str(src_root / rel), rel_file=rel, line=line,
        col_start=col, col_end=col + len(raw), raw=raw, text=text,
        kind='python', hint='', confidence='high',
    )
    return db.merge_embedded_candidates([cand])[0]['id'], cand


def _make_client(state: _FakeState) -> TestClient:
    app = FastAPI()

    @app.exception_handler(ApiError)
    async def _api_err(request, exc: ApiError):
        return JSONResponse(status_code=exc.status, content={'code': exc.code, 'message': exc.message})

    app.include_router(embedded_api.router)
    app.dependency_overrides[require_project] = lambda: state
    return TestClient(app)


# ---------------- src/services/embedded_pipeline.py ----------------

def test_swallow_task_error_and_cache_tier():
    fut = asyncio.Future if False else None
    class _Done:
        def result(self):
            raise RuntimeError('ignored')
    _swallow_task_error(_Done())

    c = SimpleNamespace(ai_needs_verify=False, ai_confident=True, ai_evidence='')
    assert _embedded_cache_tier(c, keep_db=-1, danger=False, stage='coarse') == 'low'
    assert _embedded_cache_tier(c, keep_db=1, danger=True, stage='coarse') == 'low'
    assert _embedded_cache_tier(c, keep_db=1, danger=False, stage='refine') == 'low'
    c.ai_evidence = 'ui.rpy:2'
    assert _embedded_cache_tier(c, keep_db=1, danger=False, stage='refine') == 'high'


def test_screen_undecided_empty_missing_translator_and_cancel(tmp_path, monkeypatch):
    proj_dir, src_root, script, db = _setup_project(tmp_path)
    try:
        pipe_no_tr = EmbeddedPipeline(db, None, str(proj_dir), '', _FakeLogger())
        with pytest.raises(RuntimeError, match='AI 判定需要翻译器'):
            asyncio.run(pipe_no_tr.screen_undecided([]))

        pipe = EmbeddedPipeline(db, object(), str(proj_dir), '', _FakeLogger())
        # 空未决直接返回
        asyncio.run(pipe.screen_undecided([{'ai_keep': 1}]))

        # 取消路径
        rid, cand = _seed_candidate(db, src_root, 'ui.rpy', 2, '"Press Start"')
        row = pipe.saved_row(db.get_embedded_candidate(rid))
        row['ai_keep'] = -1
        row['candidate'].ai_keep = None

        started = []

        class _SlowScreener:
            def __init__(self, *a, **kw):
                pass
            def screen_all(self, targets, progress, cancel_event, skip):
                started.append('coarse')
                raise RuntimeError('stopped')
            def close(self):
                pass

        monkeypatch.setattr(ai_screener, 'AIScreener', _SlowScreener)
        ev = threading.Event()
        ev.set()
        with pytest.raises(ai_screener.ScreeningCancelled):
            asyncio.run(pipe.screen_undecided([row], cancel_event=ev))
        assert not started
    finally:
        db.close()


def test_recheck_grayzone_and_refine_rows_flows(tmp_path, monkeypatch):
    proj_dir, src_root, script, db = _setup_project(tmp_path)
    logger = _FakeLogger()
    try:
        id1, _ = _seed_candidate(db, src_root, 'ui.rpy', 2, '"Press Start"')
        id2, _ = _seed_candidate(db, src_root, 'ui.rpy', 3, '"This is a very long natural sentence dropped by mistake"')
        id3, _ = _seed_candidate(db, src_root, 'ui.rpy', 4, '"Flip Item"')
        db.update_embedded_ai(id1, 1, 'ok', True, '', 'table', 'coarse')
        db.update_embedded_ai(id2, 0, 'drop', False, '', '', 'coarse')
        db.update_embedded_ai(id3, 1, 'keep1', False, '', 'table', 'coarse')
        db.update_embedded_ai(id3, 0, 'drop2', False, '', '', 'recheck')

        pipe = EmbeddedPipeline(db, object(), str(proj_dir), '', logger)
        # 没有灰区目标时提前返回
        asyncio.run(pipe.recheck_grayzone([]))
        assert any('没有判定与证据冲突的行' in m for m in logger.infos)

        # 构造灰区目标：id1(danger), id2(长自然语言drop), id3(flip历史)
        rows = [pipe.saved_row(db.get_embedded_candidate(i)) for i in (id1, id2, id3)]

        class _FakeScreener:
            def __init__(self, *a, **kw):
                pass
            def _refine_screen(self, cands, progress, cancel_event, anchored=None):
                for c in cands:
                    c.ai_keep = True if 'long natural' in c.text else False
                    c.ai_reason = 'checked'
                    c.ai_evidence = 'ui.rpy:2'
                    c.ai_apply = 'table'
                progress['done'] = len(cands)
                progress['finished'] = True
            def close(self):
                pass

        monkeypatch.setattr(ai_screener, 'AIScreener', _FakeScreener)
        prog = []
        asyncio.run(pipe.recheck_grayzone(rows, on_progress=lambda p, d, t: prog.append((p, d, t))))
        assert any('灰区复核完成' in m and '翻转' in m for m in logger.infos)
        assert db.get_embedded_candidate(id2)['ai_keep'] == 1

        # refine_rows 空与正常
        asyncio.run(pipe.refine_rows([]))
        asyncio.run(pipe.refine_rows(rows))
        assert db.get_embedded_candidate(id1)['ai_evidence'] == 'ui.rpy:2'
    finally:
        db.close()


def test_recheck_and_refine_cancel(tmp_path, monkeypatch):
    proj_dir, src_root, script, db = _setup_project(tmp_path)
    try:
        id1, _ = _seed_candidate(db, src_root, 'ui.rpy', 2, '"Press Start"')
        db.update_embedded_ai(id1, 1, 'ok', True, '', 'table', 'coarse')
        pipe = EmbeddedPipeline(db, object(), str(proj_dir), '', _FakeLogger())
        rows = [pipe.saved_row(db.get_embedded_candidate(id1))]

        started = []

        class _HangScreener:
            def __init__(self, *a, **kw):
                pass
            def _refine_screen(self, cands, progress, cancel_event, anchored=None):
                started.append('refine')
                raise RuntimeError('cancelled')
            def close(self):
                pass

        monkeypatch.setattr(ai_screener, 'AIScreener', _HangScreener)
        ev = threading.Event()
        ev.set()
        with pytest.raises(ai_screener.ScreeningCancelled):
            asyncio.run(pipe.recheck_grayzone(rows, cancel_event=ev))
        with pytest.raises(ai_screener.ScreeningCancelled):
            asyncio.run(pipe.refine_rows(rows, cancel_event=ev))
        assert not started
    finally:
        db.close()


def test_refine_by_id_missing_and_apply_selection_rollback(tmp_path, monkeypatch):
    proj_dir, src_root, script, db = _setup_project(tmp_path)
    try:
        pipe = EmbeddedPipeline(db, object(), str(proj_dir), '', _FakeLogger())
        with pytest.raises(KeyError, match='候选不存在'):
            asyncio.run(pipe.refine_by_id(9999))

        id1, _ = _seed_candidate(db, src_root, 'ui.rpy', 2, '"Press Start"')
        id2, _ = _seed_candidate(db, src_root, 'ui.rpy', 5, '"Refine Target"')
        db.set_embedded_status([id1], 'selected')
        rows = [pipe.saved_row(db.get_embedded_candidate(i)) for i in (id1, id2)]

        # 取消 apply_selection
        ev = threading.Event()
        ev.set()
        with pytest.raises(ai_screener.ScreeningCancelled):
            asyncio.run(pipe.apply_selection(rows, [rows[0]], cancel_event=ev))

        # 空 chosen 全部跳过
        res_empty = asyncio.run(pipe.apply_selection(rows, []))
        assert res_empty == {'tabled': 0, 'wrapped': 0, 'skipped': 2, 'inserted': 0}
        assert db.get_embedded_candidate(id1)['status'] == 'skipped'

        # regen 失败必须回滚状态
        db.set_embedded_status([id1], 'selected')
        r1 = pipe.saved_row(db.get_embedded_candidate(id1))
        from services import embedded_table
        monkeypatch.setattr(
            embedded_table, 'regen_embedded_table',
            lambda *a, **kw: (_ for _ in ()).throw(RuntimeError('write failed')),
        )
        with pytest.raises(RuntimeError, match='write failed'):
            asyncio.run(pipe.apply_selection([r1], [r1]))
        assert db.get_embedded_candidate(id1)['status'] == 'selected'
    finally:
        db.close()


# ---------------- server/api/embedded.py ----------------

def test_embedded_api_scan_refine_snippet_count_and_page(tmp_path, monkeypatch):
    proj_dir, src_root, script, db = _setup_project(tmp_path, nested_game=True)
    try:
        id1, _ = _seed_candidate(db, src_root, 'ui.rpy', 2, '"Press Start"')
        db.update_embedded_ai(id1, 1, '⚠ 需要核实', False, '', 'table', 'coarse')
        state = _FakeState(db, proj_dir, translator=None)
        client = _make_client(state)

        # POST /scan
        async def _fake_scan(s, skip_ai_prescreen=False):
            return {'job_id': 's1'}
        monkeypatch.setattr(embedded_api, 'start_embedded_scan', _fake_scan)
        r_scan = client.post('/current/embedded/scan', json={'skip_ai_prescreen': True})
        assert r_scan.status_code == 200 and r_scan.json()['job_id'] == 's1'

        # POST /refine 无翻译器 409
        r_no_tr = client.post(f'/current/embedded/refine/{id1}')
        assert r_no_tr.status_code == 409 and r_no_tr.json()['code'] == 'NO_TRANSLATOR'

        # 有翻译器：不存在 404，存在成功
        state.translator = object()
        r_404 = client.post('/current/embedded/refine/9999')
        assert r_404.status_code == 404

        class _SingleScreener:
            def __init__(self, *a, **kw):
                pass
            def _refine_batch(self, batch):
                return [(True, 'display text', 'ui.rpy:2', 'table')]
            def close(self):
                pass

        monkeypatch.setattr(ai_screener, 'AIScreener', _SingleScreener)
        r_ok = client.post(f'/current/embedded/refine/{id1}')
        assert r_ok.status_code == 200
        assert r_ok.json()['ai_keep'] == 1 and r_ok.json()['ai_evidence'] == 'ui.rpy:2'

        # GET /snippet 正常与目录穿越
        r_snip = client.get('/current/embedded/snippet', params={'file': 'ui.rpy', 'line': 2, 'ctx': 1})
        assert r_snip.status_code == 200
        assert any(l['is_target'] and 'Press Start' in l['text'] for l in r_snip.json()['lines'])
        assert client.get('/current/embedded/snippet', params={'file': '../project.db', 'line': 1}).status_code == 404

        # POST /review/page 警告前缀标 ai_danger=1
        db.update_embedded_ai(id1, 1, '⚠ 风险提示', False, '', 'table', 'coarse')
        r_page = client.post('/current/embedded/review/page', json={'tab': 'risk'})
        assert r_page.status_code == 200
        assert r_page.json()['rows'][0]['ai_danger'] == 1

        # GET /review/count
        r_cnt = client.get('/current/embedded/review/count')
        assert r_cnt.status_code == 200 and r_cnt.json()['scanning'] is False
    finally:
        db.close()


def test_embedded_api_review_action_guards_and_jobs(tmp_path, monkeypatch):
    proj_dir, src_root, script, db = _setup_project(tmp_path, nested_game=False)
    try:
        id1, _ = _seed_candidate(db, src_root, 'ui.rpy', 2, '"Press Start"', col=10)
        id2, _ = _seed_candidate(db, src_root, 'ui.rpy', 5, '"Refine Target"', col=10)
        db.update_embedded_ai(id1, 1, 'keep', False, '', 'table', 'coarse')
        db.update_embedded_ai(id2, 1, 'keep', False, '', 'table', 'coarse')
        state = _FakeState(db, proj_dir, translator=None)
        client = _make_client(state)

        # auto_active 拦截
        state.jobs.app_db.active_jobs = [{'kind': 'embedded.auto', 'payload': {'name': 'demo'}}]
        assert client.post('/current/embedded/review/action', json={'action': 'scan'}).status_code == 409
        state.jobs.app_db.active_jobs = []

        # 无翻译器 / 缺少 tab
        assert client.post('/current/embedded/review/action', json={'action': 'screen', 'tab': 'keep'}).status_code == 409
        assert client.post('/current/embedded/review/action', json={'action': 'select'}).status_code == 400

        # select 在 embedded.scan 运行时拒绝
        state.jobs.app_db.active_jobs = [{'kind': 'embedded.scan', 'payload': {}}]
        assert client.post('/current/embedded/review/action', json={'action': 'select', 'tab': 'keep', 'ids': [id1], 'expected': 1}).status_code == 409
        state.jobs.app_db.active_jobs = []

        # ids 校验错误：重复、超范围、候选变化
        r_dup = client.post('/current/embedded/review/action', json={'action': 'select', 'tab': 'keep', 'ids': [id1, id1], 'expected': 2})
        assert r_dup.status_code == 409
        r_scope = client.post('/current/embedded/review/action', json={
            'action': 'select', 'tab': 'keep', 'ids': [id1], 'result_keys': [str(id2)], 'expected': 1,
        })
        assert r_scope.status_code == 409
        r_chg = client.post('/current/embedded/review/action', json={'action': 'select', 'tab': 'keep', 'ids': [999], 'expected': 1})
        assert r_chg.status_code == 409

        # 正常 select
        r_sel = client.post('/current/embedded/review/action', json={'action': 'select', 'tab': 'keep', 'ids': [id1], 'expected': 1})
        assert r_sel.status_code == 200
        assert db.get_embedded_candidate(id1)['status'] == 'selected'

        # apply 位置变化报错
        orig_text = script.read_text(encoding='utf-8')
        script.write_text(orig_text.replace('Press Start', 'Changed Text'), encoding='utf-8')
        r_apply = client.post('/current/embedded/review/action', json={'action': 'apply', 'tab': 'selected', 'expected': 1})
        assert r_apply.status_code == 200
        apply_job = state.jobs.created[-1]
        with pytest.raises(ValueError, match='候选位置已变化'):
            asyncio.run(apply_job.body(apply_job.job))

        # 还原源码并成功 apply
        script.write_text(orig_text, encoding='utf-8')
        res_apply = asyncio.run(apply_job.body(apply_job.job))
        assert res_apply['tabled'] == 1
        assert db.get_embedded_candidate(id1)['status'] == 'marked'

        # undo 校验：非 done 拒绝；done 成功
        client.post('/current/embedded/review/action', json={'action': 'undo', 'tab': 'keep', 'ids': [id1], 'expected': 1})
        with pytest.raises(ValueError, match='请选择已处理的条目'):
            asyncio.run(state.jobs.created[-1].body(state.jobs.created[-1].job))

        client.post('/current/embedded/review/action', json={'action': 'undo', 'tab': 'done', 'ids': [id1], 'expected': 1})
        asyncio.run(state.jobs.created[-1].body(state.jobs.created[-1].job))
        assert db.get_embedded_candidate(id1)['status'] == 'pending'

        # refine 失败行抛出 RuntimeError
        state.translator = object()

        class _FailRefineScreener:
            def __init__(self, *a, **kw):
                pass
            def screen_all(self, targets, progress, cancel_event, skip):
                progress['done'] = len(targets)
                progress['finished'] = True
            def _refine_screen(self, cands, progress, cancel_event, anchored=None):
                for c in cands:
                    c.ai_keep = None
                    c.ai_failed = True
                    c.ai_reason = '精审失败: rate limit'
                progress['done'] = len(cands)
                progress['finished'] = True
            def close(self):
                pass

        monkeypatch.setattr(ai_screener, 'AIScreener', _FailRefineScreener)
        client.post('/current/embedded/review/action', json={'action': 'refine', 'tab': 'keep', 'ids': [id2], 'expected': 1})
        with pytest.raises(RuntimeError, match='内嵌审查失败'):
            asyncio.run(state.jobs.created[-1].body(state.jobs.created[-1].job))

        # schedule_local_scan: 成功、项目不存在、create 异常不抛
        parent = _FakeJob('parent')
        embedded_api.schedule_local_scan(state, 'missing', parent)
        with pytest.raises(RuntimeError, match='项目不存在'):
            asyncio.run(state.jobs.created[-1].body(state.jobs.created[-1].job))

        embedded_api.schedule_local_scan(state, 'demo', parent)
        scan_res = asyncio.run(state.jobs.created[-1].body(state.jobs.created[-1].job))
        assert scan_res['count'] >= 0

        monkeypatch.setattr(state.jobs, 'create', lambda *a, **kw: (_ for _ in ()).throw(RuntimeError('busy')))
        embedded_api.schedule_local_scan(state, 'demo', parent)
        assert any('自动扫描未启动' in m for m in parent.logs)
    finally:
        db.close()
