"""内嵌文本提取 API：扫描任务（含复核 ask/重判循环）、单句精判、源码查看"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from typing import Literal

from services.review_plan import ReviewFilter
from ..deps import get_state, require_project
from ..model_admission import check_selection
from ..errors import ApiError
from ..jobs import JobCancelled
from ..state import AppState
from ..tasks.scheduled_local import start_local_scan
from ..tasks.model_job import start_model_job

from ..tasks.embedded import (
    _apply_selection,
    _pipeline,
    _review_counts,
    _review_rows,
    _row_payload,
    _rows_payload,
    _scan_candidates,
    start_embedded_scan,
)

router = APIRouter(prefix='/current/embedded', tags=['embedded'])


class EmbeddedScanRequest(BaseModel):
    # 跳过 AI 预筛：只做零 token 规则分流，未决项交人工复核
    # （无模型也可用；复核界面可再按需精判）
    skip_ai_prescreen: bool = False


@router.post('/scan')
async def scan(req: EmbeddedScanRequest | None = None,
               state: AppState = Depends(require_project)):
    return await start_embedded_scan(
        state, skip_ai_prescreen=bool(req and req.skip_ai_prescreen))


@router.post('/refine/{row_id}')
async def refine(row_id: int, state: AppState = Depends(require_project)):
    """单句 AI 精判（复核对话框等待期间也可调用；写库并返回判定）"""
    check_selection(state)
    if not state.translator:
        raise ApiError(409, 'NO_TRANSLATOR', '请先配置翻译器（模型配置）')
    pipe = _pipeline(state)
    try:
        with state.jobs.claim_one(state.current_project, 'embedded', row_id):
            keep, reason, danger, evidence, apply_path = await pipe.refine_by_id(row_id)
    except KeyError as e:
        raise ApiError(404, 'NOT_FOUND', str(e))
    return _verdict(keep, reason, danger, evidence, apply_path)


def _verdict(keep, reason, danger, evidence, apply_path):
    return {'ai_keep': 1 if keep else 0, 'ai_reason': reason,
            'ai_danger': 1 if danger else 0, 'ai_evidence': evidence,
            'apply_path': apply_path}


@router.get('/snippet')
async def snippet(file: str, line: int, ctx: int = 6,
                  state: AppState = Depends(require_project)):
    """候选处源码（前后 ctx 行）；file 为相对 game/game/ 的路径（防目录穿越）"""
    project_dir = state.project_manager.project_dir(state.current_project)
    # 与 find_candidates 的 rel_file 基准一致：game/ 子目录存在时以它为根
    base = project_dir / 'game'
    if (base / 'game').is_dir():
        base = base / 'game'
    base = base.resolve()
    target = (base / file).resolve()
    if not target.is_relative_to(base) or not target.is_file():
        raise ApiError(404, 'NOT_FOUND', f'文件不存在: {file}')

    def _read():
        lines = target.read_text(encoding='utf-8', errors='ignore').split('\n')
        start = max(1, line - ctx)
        end = min(len(lines), line + ctx)
        return [
            {'no': i, 'text': lines[i - 1], 'is_target': i == line}
            for i in range(start, end + 1)
        ]

    return {'file': file, 'line': line, 'lines': await state.run_sync(_read)}


def _stale_review():
    return ApiError(409, 'SCOPE_CHANGED', '复核已结束或候选已变化，请刷新后重试')


def _review_runtime(state, job_id, question_id):
    """与 Job.try_answer 一样拒绝已提交但尚未清除的问题。"""
    rt = state._scheduled_runtimes.get(job_id, state)
    if rt.db is None:
        raise _stale_review()
    job = state.jobs.waiting_job(job_id, question_id, rt.current_project)
    # 调度器登记了释放回调时，运行时缺失也不能回退到前台。
    if not job or job.kind != 'embedded.scan' or (rt is state and job.on_finished is not None):
        raise _stale_review()
    return rt, job


async def _review_candidate(state, job_id, question_id, row_id):
    _review_runtime(state, job_id, question_id)
    record = await state.run_sync(state.app_db.get_job, job_id)
    question = (record or {}).get('question') or {}
    if question.get('type') != 'embedded_review' or question.get('question_id') != question_id:
        raise _stale_review()
    row = next((r for r in question['payload']['rows'] if r['id'] == row_id), None)
    if row is None:
        raise _stale_review()
    rt, job = _review_runtime(state, job_id, question_id)
    return rt, job, row


@router.get('/review/{job_id}/{question_id}/rows/{row_id}/snippet')
async def review_snippet(job_id: str, question_id: str, row_id: int,
                         state: AppState = Depends(get_state)):
    rt, _, row = await _review_candidate(state, job_id, question_id, row_id)
    result = await snippet(row['file'], row['line'], state=rt)
    _review_runtime(state, job_id, question_id)
    return result


@router.post('/review/{job_id}/{question_id}/rows/{row_id}/refine')
async def review_refine(job_id: str, question_id: str, row_id: int,
                        state: AppState = Depends(get_state)):
    rt, job, row = await _review_candidate(state, job_id, question_id, row_id)
    review = getattr(job, 'review_snapshot', None)
    if review is None:
        raise _stale_review()
    if not review.translator:
        raise ApiError(409, 'NO_TRANSLATOR', '扫描时未配置模型，请配置模型后重新扫描')
    return await review.run(_refine_candidate(state, rt, job, question_id, row, review))


async def _refine_candidate(state, rt, job, question_id, row, review):
    from llm_client import RequestCancelledError, bind_request_context

    job_id, row_id = job.id, row['id']
    _review_runtime(state, job_id, question_id)
    with state.jobs.claim_one(rt.current_project, 'embedded', row_id):
        pipe = _pipeline(rt)
        pipe.translator = review.translator
        db = pipe.db
        rec = await rt.db_call(db.get_embedded_candidate, row_id)
        _review_runtime(state, job_id, question_id)
        if (not rec or rec['rel_file'] != row['file']
                or any(rec[k] != row[k] for k in ('line', 'raw', 'text', 'kind'))):
            raise _stale_review()
        # claim_one 阻止换题，但仍允许停止任务。即便模型迟到也不向已释放的库写入。
        class VerdictWriter:
            def update_embedded_ai(self, *args, **kwargs):
                if job.cancel_event.is_set():
                    raise _stale_review()
                return db.update_embedded_ai(*args, **kwargs)

        pipe.db = VerdictWriter()
        try:
            with bind_request_context(extra=review.context):
                result = await pipe.refine_single(pipe.saved_row(rec))
        except RequestCancelledError as exc:
            raise _stale_review() from exc
        _review_runtime(state, job_id, question_id)
        return _verdict(*result)


class ReviewAction(ReviewFilter):
    action: Literal['scan', 'screen', 'refine', 'recheck', 'apply', 'undo', 'select', 'skip', 'reset']
    ids: list[int] | None = None
    expected: int = 0


@router.post('/review/page')
async def review_page(req: ReviewFilter, state: AppState = Depends(require_project)):
    result = await state.db_call(state.db.embedded_review, req.tab, req.search, req.kind, req.page,
                                 False, req.result_keys, req.selection, req.processed)
    for row in result['rows']:
        row['file'] = row['rel_file']
        if row['ai_reason'].startswith('⚠'):
            row['ai_danger'] = 1
    return result


@router.post('/review/action')
async def review_action(req: ReviewAction, state: AppState = Depends(require_project)):
    from services.embedded_table import regen_embedded_table
    action = req.action
    pipe = _pipeline(state)
    db = pipe.db
    if auto_active(state, getattr(state,'current_project','')):
        raise ApiError(409, 'JOB_ACTIVE', '正在自动扫描此项目，请稍后重试')
    if action in ('screen','refine','recheck') and not pipe.translator:
        raise ApiError(409, 'NO_TRANSLATOR', '请先配置模型')
    if action != 'scan' and not req.tab:
        raise ApiError(400, 'BAD_SELECTION', '请选择分类')

    def targets():
        if action == 'apply':
            rows = db.embedded_review('selected', all_rows=True)
        elif req.ids is not None:
            ids = set(req.ids)
            if not ids or len(ids) != len(req.ids) or (len(ids)>1 and action not in ('select','skip','reset','undo')):
                raise ValueError('请选择不重复的条目')
            if req.result_keys is not None and not set(map(str, ids)).issubset(req.result_keys):
                raise ValueError('选择超出本次审查范围')
            rows = db.embedded_review(req.tab, req.search, req.kind, all_rows=True,
                                      result_keys=list(ids), processed=req.processed)
            if len(rows) != len(ids):
                raise ValueError('候选已变化，请刷新')
        else:
            rows = db.embedded_review(req.tab, req.search, req.kind, all_rows=True,
                                      result_keys=req.result_keys, processed=req.processed)
        if not rows or len(rows) != req.expected:
            raise ValueError('候选数量已变化，请刷新后确认')
        return rows

    if action in ('select','skip','reset'):
        status = {'select':'selected','skip':'skipped','reset':'pending'}[action]
        try:
            with state.jobs.reserve('embedded.edit', '修改内嵌文本判定', state.current_project):
                return await state.db_call(db.decide_embedded, targets, status)
        except ValueError as exc:
            raise ApiError(409, 'BAD_SELECTION', str(exc)) from exc

    from services.transfer_progress import subprogress, tracked

    def validate_positions(records, progress):
        root = pipe.base_dir.resolve()
        files = {}
        for rec in tracked(records, progress, '正在校验源码位置'):
            file = (root / rec['rel_file']).resolve()
            if not file.is_relative_to(root) or not file.is_file():
                raise ValueError('候选源码已变化，请重新扫描')
            if file not in files:
                files[file] = file.read_text(encoding='utf-8', errors='ignore').splitlines()
            lines = files[file]
            if not (0 < rec['line'] <= len(lines) and
                    lines[rec['line']-1].startswith(rec['raw'], rec['col_start'])):
                raise ValueError(f"候选位置已变化，请重新扫描：{rec['rel_file']}:{rec['line']}")

    async def body(job):
        if action == 'scan':
            rows = await _scan_candidates(job, pipe)
            job.check_cancelled()
            await _review_rows(job, pipe, rows, 'screen', local=True, start=.4)
            _review_counts(job, rows)
            return {'count': len(rows)}
        job.emit_stage(f'正在核对 {req.expected} 条候选的范围和处理状态')
        if action == 'undo':
            if req.tab != 'done' or not req.ids:
                raise ValueError('请选择已处理的条目')
            job.check_cancelled()
            job.emit_log(f'正在撤销 {len(req.ids)} 条处理记录')
            result = await state.run_sync(db.undo_embedded, targets,
                                          lambda: regen_embedded_table(
                                              db, pipe.game_root, pipe.logger,
                                              subprogress(job.emit_progress, .8, .99)),
                                          subprogress(job.emit_progress, 0., .8))
            rebuild = '已重建翻译表' if result['marked'] else '无需重建翻译表'
            job.emit_progress(1., f"已撤销 {result['updated']} 条，其中已标记 {result['marked']} 条，{rebuild}")
            return result
        records = await state.run_sync(targets)
        job.check_cancelled()
        if action == 'apply':
            job.emit_stage(f'正在校验 {len(records)} 条候选的源码位置')
            await state.run_sync(validate_positions, records, subprogress(job.emit_progress, 0., .45))
            job.check_cancelled()
        if any(r['status'] in ('marked','skipped') for r in records):
            raise ValueError('已处理的条目请先撤销')
        rows = [pipe.saved_row(r) for r in records]
        if action == 'apply':
            return await _apply_selection(job, pipe, rows, rows, start=.45)
        await _review_rows(job, pipe, rows, action)
        _review_counts(job, rows, fail_on_error=True)
        return {'count': len(rows)}

    label = dict(scan='扫描内嵌文本', screen='AI 初审', refine='AI 精审', recheck='灰区复核',
                 apply='应用内嵌文本', undo='撤销内嵌文本处理')[action]
    if action in ('screen', 'refine', 'recheck'):
        async def run(job, translator):
            pipe.translator = translator
            return await body(job)

        return await start_model_job(state, 'embedded.scan', label, {}, run)
    job = state.jobs.create('embedded.scan', label, {}, body, exclusive=True)
    return {'job_id':job.id}


def auto_active(state, name):
    return any(r['kind']=='embedded.auto' and (r.get('payload') or {}).get('name')==name
               for r in state.jobs.app_db.list_jobs(active_only=True))


def schedule_local_scan(state, name, parent):
    """更新已成功，派生任务未能启动时仅通知父任务。"""
    try:
        start_local_scan(state, name, parent_id=parent.id)
    except Exception as exc:
        parent.emit_log(f'自动扫描未启动，可在内嵌文本审查中重新扫描：{exc}')


@router.get('/review/count')
async def overview_counts(state: AppState = Depends(require_project)):
    db, name = state.db, state.current_project
    page = await state.db_call(db.embedded_review)
    return {'counts':page['counts'], 'scanning':auto_active(state,name)}
