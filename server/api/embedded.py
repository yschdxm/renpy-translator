"""内嵌文本提取 API：扫描任务（含复核 ask/重判循环）、单句精判、源码查看"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from typing import Literal

from ..deps import require_project
from ..errors import ApiError
from ..jobs import JobCancelled
from ..state import AppState

router = APIRouter(prefix='/current/embedded', tags=['embedded'])


class EmbeddedScanRequest(BaseModel):
    # 跳过 AI 预筛：只做零 token 规则分流，未决项交人工复核
    # （无模型也可用；复核界面可再按需精判）
    skip_ai_prescreen: bool = False


def _pipeline(state: AppState):
    from services.embedded_pipeline import EmbeddedPipeline
    project_dir = state.project_manager.project_dir(state.current_project)
    # 标记与重建翻译表无需 SDK，避免每次审查决定都扫描安装目录。
    sdk_path = None
    return EmbeddedPipeline(state.db, state.translator, str(project_dir),
                            sdk_path, state.logger)


def _row_payload(r: dict) -> dict:
    from usage_rules import RULE_REASON_PREFIX
    c = r['candidate']
    reason = r['ai_reason'] or ''
    danger = 1 if r.get('ai_danger') else 0
    # 旧库兼容：危险警示曾以 ⚠ 前缀拼在理由里，拆回独立标记
    if reason.startswith('⚠'):
        danger = 1
        reason = reason.split('；', 1)[1] if '；' in reason else ''
    return {
        'id': r['id'], 'text': c.text, 'kind': c.kind, 'hint': c.hint,
        'file': c.rel_file, 'line': c.line, 'confidence': c.confidence,
        'raw': c.raw,
        'ai_keep': r['ai_keep'], 'ai_reason': reason, 'ai_danger': danger,
        'ai_evidence': r.get('ai_evidence', ''),
        'apply_path': r.get('apply_path', ''),
        # 判定来源：rule=静态规则确定，ai=模型判定，pending=未判定
        # （跳过预筛/未决行不算 AI 判定，前端筛选不混入）
        'source': ('rule' if reason.startswith(RULE_REASON_PREFIX)
                   else 'pending' if r['ai_keep'] == -1 else 'ai'),
        'status': r.get('status', 'pending'),
    }


def _rows_payload(rows: list) -> list:
    """复核界面的行数据：同一个库行 id 只出一次。

    同一行里同一字面量出现多次时（如 affinity['Diego'] = affinity['Diego'] + 1），
    扫描会产出多个候选，合并入库后是同一行（各自保留位置供后续包裹用）。
    两条都发给前端会让同一条重复显示，勾选、理由、源码按钮全部联动。
    """
    out, seen = [], set()
    for r in rows:
        if r['id'] in seen:
            continue
        seen.add(r['id'])
        out.append(_row_payload(r))
    return out


async def start_embedded_scan(state, skip_ai_prescreen: bool = False):
    """内嵌文本提取全管线任务（state 可为 AppState 或项目运行时）：
    扫描→AI预筛(可跳过)→ask 复核(重判循环)→标记→SDK→入库"""
    if not skip_ai_prescreen and not state.translator:
        raise ApiError(409, 'NO_TRANSLATOR', 'AI 预筛需要翻译器，请先配置模型'
                       '（或勾选「跳过 AI 预筛」，不消耗模型额度）')
    pipe = _pipeline(state)

    async def body(job):
        job.emit_stage('正在扫描源码中的内嵌文本...')
        rows = await pipe.scan_and_merge()
        if not rows:
            return {'message': '未发现可提取的内嵌文本（或全部已处理）', 'wrapped': 0}
        job.emit_log(f'扫描到 {len(rows)} 条候选')

        # 筛查/精判/拆除阶段取消时抛 ScreeningCancelled（cancel_event 已置位），
        # 由 registry 统一归一化为 cancelled
        job.check_cancelled()
        # AI 预筛（只判未决；失败即任务失败，不降级）；
        # skip 模式只做零 token 规则分流，unknown 保持未决交人工
        prescreen_label = ('正在按规则初筛，不消耗模型额度' if skip_ai_prescreen
                           else '正在 AI 预筛')
        await pipe.screen_undecided(
            rows,
            on_progress=lambda phase, done, total: job.emit_progress(
                done / max(total, 1) * 0.9,
                f'{prescreen_label}（{phase}）... ({int(done)}/{total})'),
            cancel_event=job.cancel_event,
            skip_ai_prescreen=skip_ai_prescreen)

        overrides = {}
        while True:
            job.check_cancelled()
            answer = await job.ask('embedded_review', {
                'rows': _rows_payload(rows), 'overrides': overrides,
                'ai_prescreen_run': not skip_ai_prescreen,
            })
            action = answer.get('action')

            # Single-row refinement runs through a separate request. Refresh the
            # in-flight rows before rerunning a subset or selecting export paths.
            overrides = answer.get('overrides') or {}
            refined_ids = set(answer.get('refined_ids') or [])
            for r in rows:
                if r['id'] in refined_ids:
                    saved = await state.db_call(state.db.get_embedded_candidate, r['id'])
                    if saved:
                        for key in ('ai_keep', 'ai_reason', 'ai_danger', 'ai_evidence', 'apply_path'):
                            r[key] = saved[key]
                        r['candidate'].ai_keep = None if saved['ai_keep'] == -1 else bool(saved['ai_keep'])
                        r['candidate'].ai_reason = saved['ai_reason']
            # 重判/精判都基于前端筛出的行（row_ids），未传则作用于全部
            def _target_rows():
                ids = set(answer.get('row_ids') or [])
                return [r for r in rows if r['id'] in ids] if 'row_ids' in answer else rows

            if action in ('recheck', 'refine_all') and not state.translator:
                raise ApiError(409, 'NO_TRANSLATOR',
                               'AI 复核/精判需要翻译器，请先配置模型')
            if action == 'recheck':
                target = _target_rows()
                job.emit_log(f'灰区复核 {len(target)} 条（锚定上轮判定，'
                             '仅纠错不重猜）')
                await pipe.recheck_grayzone(
                    target,
                    on_progress=lambda phase, done, total: job.emit_progress(
                        done / max(total, 1) * 0.9,
                        f'正在灰区复核（{phase}）... ({int(done)}/{total})'),
                    cancel_event=job.cancel_event)
                continue
            if action == 'refine_all':
                target = _target_rows()
                job.emit_log(f'正在精判 {len(target)} 条')
                await pipe.refine_rows(
                    target,
                    on_progress=lambda phase, done, total: job.emit_progress(
                        done / max(total, 1) * 0.9,
                        f'正在 AI 精判（{phase}）... ({int(done)}/{total})'),
                    cancel_event=job.cancel_event)
                continue
            if action == 'cancel':
                raise JobCancelled()

            if action not in (None, 'confirm') or not isinstance(answer.get('chosen_ids'), list):
                raise ApiError(400, 'BAD_SELECTION', '请明确选择需要标记的内嵌文本')
            chosen_ids = set(answer.get('chosen_ids') or [])
            if not chosen_ids <= {r['id'] for r in rows}:
                raise ApiError(409, 'BAD_SELECTION', '候选已变化，请重新扫描')
            chosen = [r for r in rows if r['id'] in chosen_ids]
            result = await pipe.apply_selection(
                rows, chosen,
                stage=lambda text: job.emit_stage(text),
                cancel_event=job.cancel_event)
            job.emit_progress(1.0, '完成')
            return result

    job = state.jobs.create('embedded.scan', '提取内嵌文本', {}, body,
                            exclusive=True)
    return {'job_id': job.id}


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
