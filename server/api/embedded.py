"""内嵌文本提取 API：扫描任务（含复核 ask/重判循环）、单句精判、源码查看"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from typing import Literal

from ..deps import require_project
from ..errors import ApiError
from ..jobs import JobCancelled
from ..state import AppState

from ..tasks.embedded import (
    _pipeline,
    _row_payload,
    _rows_payload,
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
    if not state.translator:
        raise ApiError(409, 'NO_TRANSLATOR', '请先配置翻译器（模型配置）')
    pipe = _pipeline(state)
    try:
        keep, reason, danger, evidence, apply_path = await pipe.refine_by_id(
            row_id)
    except KeyError as e:
        raise ApiError(404, 'NOT_FOUND', str(e))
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


class ReviewFilter(BaseModel):
    result_keys: list[str] | None = None
    selection: bool = False
    tab: Literal['', 'keep', 'check', 'risk', 'drop', 'selected', 'done'] = ''
    search: str = ''
    kind: str = ''
    processed: Literal['', 'marked', 'skipped'] = ''
    page: int = Field(1, ge=1)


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
        if any(r['kind']=='embedded.scan' for r in state.jobs.app_db.list_jobs(active_only=True)):
            raise ApiError(409, 'JOB_ACTIVE', '内嵌文本任务正在运行')
        try:
            return await state.db_call(db.decide_embedded, targets, status)
        except ValueError as exc:
            raise ApiError(409, 'BAD_SELECTION', str(exc)) from exc

    def validate_positions(records):
        root = pipe.base_dir.resolve()
        files = {}
        for rec in records:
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
        def progress(phase, done, total):
            job.emit_progress(done / max(total, 1), f'{phase} {int(done)}/{total}')
        opts = dict(on_progress=progress, cancel_event=job.cancel_event)
        if action == 'scan':
            job.emit_stage('扫描源码并保存候选')
            rows = await pipe.scan_and_merge()
            job.check_cancelled()
            await pipe.screen_undecided(rows, skip_ai_prescreen=True, **opts)
            return {'count': len(rows)}
        if action == 'undo':
            if req.tab != 'done' or not req.ids:
                raise ValueError('请选择已处理的条目')
            job.check_cancelled()
            return await state.run_sync(db.undo_embedded, targets,
                lambda: regen_embedded_table(db, pipe.game_root, pipe.logger))
        records = await state.run_sync(targets)
        job.check_cancelled()
        if action == 'apply':
            await state.run_sync(validate_positions, records)
            job.check_cancelled()
        if any(r['status'] in ('marked','skipped') for r in records):
            raise ValueError('已处理的条目请先撤销')
        rows = [pipe.saved_row(r) for r in records]
        if action == 'apply':
            return await pipe.apply_selection(rows, rows, stage=job.emit_stage, cancel_event=job.cancel_event)
        if action == 'screen':
            await pipe.screen_undecided(rows, **opts)
        elif action == 'recheck':
            await pipe.recheck_grayzone(rows, **opts)
        else:
            await pipe.refine_rows(rows, **opts)
        failed_rows = [
            r for r in rows
            if getattr(r.get('candidate'), 'ai_failed', False)
            or (r.get('ai_keep') == -1 and '精审失败' in (r.get('ai_reason') or ''))
        ]
        if failed_rows:
            sample_err = (failed_rows[0].get('ai_reason') or '精审调用失败')[:200]
            raise RuntimeError(
                f'{len(failed_rows)}/{len(rows)} 条内嵌审查失败（其余已判定结果已保存）：{sample_err}'
            )
        return {'count': len(rows)}

    label = dict(scan='扫描内嵌文本', screen='AI 初审', refine='AI 精审', recheck='灰区复核',
                 apply='应用内嵌文本', undo='撤销内嵌文本处理')[action]
    job = state.jobs.create('embedded.scan', label, {}, body, exclusive=True)
    return {'job_id':job.id}


def auto_active(state, name):
    return any(r['kind']=='embedded.auto' and (r.get('payload') or {}).get('name')==name
               for r in state.jobs.app_db.list_jobs(active_only=True))


def schedule_local_scan(state, name, parent):
    """Run on a dedicated project connection, never on the active tab's DB."""
    async def body(job):
        from services.embedded_pipeline import EmbeddedPipeline
        db = await state.run_sync(state.project_manager.open_project, name)
        if db is None:
            raise RuntimeError('项目不存在')
        try:
            job.check_cancelled()
            pipe = EmbeddedPipeline(db, None, str(state.project_manager.project_dir(name)),
                                    None, state.logger)
            rows = await pipe.scan_and_merge()
            job.check_cancelled()
            await pipe.screen_undecided(
                rows, skip_ai_prescreen=True, cancel_event=job.cancel_event,
                on_progress=lambda phase, n, total: job.emit_progress(
                    n/max(total,1), f'{phase} {int(n)}/{total}'))
            return {'count': len(rows)}
        finally:
            await state.run_sync(db.close)
    try:
        state.jobs.create('embedded.auto', f'自动扫描内嵌文本 · {name}', {'name':name}, body)
    except Exception as exc:
        # A secondary task failing to start must never roll back a successful creation.
        parent.emit_log(f'自动扫描未启动，可在内嵌文本审查中重新扫描：{exc}')


@router.get('/review/count')
async def overview_counts(state: AppState = Depends(require_project)):
    db, name = state.db, state.current_project
    page = await state.db_call(db.embedded_review)
    return {'counts':page['counts'], 'scanning':auto_active(state,name)}
