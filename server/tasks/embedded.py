import asyncio
from contextlib import asynccontextmanager

from llm_client import get_request_context
from ..jobs import JobCancelled
from ..errors import ApiError
from ..state import AppState
from .model_job import start_model_job


class _ReviewSnapshot:
    """复核期间借用父任务的模型和请求上下文。仅保存在运行中的任务句柄上。"""

    def __init__(self, translator):
        self.translator = translator
        self.context = get_request_context().copy()
        self.workers = set()

    async def run(self, operation):
        # HTTP 断开不能提前释放条目、模型或项目库。底层同步线程仍可能在使用它们。
        worker = asyncio.create_task(operation)
        self.workers.add(worker)
        worker.add_done_callback(self.workers.discard)
        try:
            return await asyncio.shield(worker)
        except asyncio.CancelledError:
            await asyncio.gather(asyncio.shield(worker), return_exceptions=True)
            raise


@asynccontextmanager
async def _review_snapshot(job, translator):
    review = _ReviewSnapshot(translator)
    job.review_snapshot = review
    try:
        yield
    finally:
        job.review_snapshot = None
        if review.workers:
            await asyncio.gather(*review.workers, return_exceptions=True)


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


async def _scan_candidates(job, pipe):
    def stage(step, text):
        job.check_cancelled()
        job.emit_progress(step / 10, text)

    rows = await pipe.scan_and_merge(on_stage=stage)
    job.emit_log(f'扫描合并后待处理候选 {len(rows)} 条')
    return rows


async def _review_rows(job, pipe, rows, action, *, local=False, start=0., end=.99):
    """按服务回报的单位显示进度。初筛各票按条，双跑与决胜按批计数。"""
    screen = action == 'screen'
    if screen:
        pending = sum(r['ai_keep'] == -1 for r in rows)
        label = '本地规则初筛（不调用模型）' if local else 'AI 初审'
        job.emit_log(f'{label}，待筛 {pending} 条，已有判定 {len(rows) - pending} 条')
    elif action == 'recheck':
        label = '灰区复核'
        job.emit_log(f'从 {len(rows)} 条候选中筛选需要灰区复核的条目')
    else:
        label = 'AI 精审'
        job.emit_log(f'正在精审 {len(rows)} 条候选')

    # 各票及决胜都会从零重新计数。初筛还需为批量写回预留进度。
    spans = {
        '规则分流': (0, .05), '粗筛': (.05, .05),
        '粗筛·第 1 票': (.05, .2), '粗筛·第 2 票': (.2, .35),
        '粗筛·第 3 票': (.35, .5), '精审·双跑': (.5 if screen else 0, .9),
        '精审·决胜': (.9, 1),
    }
    save_start = start + (end - start) * .9

    def progress(phase, done, total):
        if phase == '保存判定':
            return saved(done, total)
        low, high = (0, 1) if local else spans.get(phase, (0, 1))
        value = low + (high - low) * min(1, done / max(total, 1))
        unit = '（批）' if phase in ('精审·双跑', '精审·决胜') else ''
        text = f'{label} · {phase}{unit}... ({int(done)}/{total})'
        job.emit_progress(start + (save_start - start) * value, text)

    def saved(done, total):
        job.emit_progress(save_start + (end - save_start) * done / max(total, 1),
                          f'{label} · 保存判定... ({done}/{total})')

    opts = dict(on_progress=progress, cancel_event=job.cancel_event)
    if screen:
        await pipe.screen_undecided(rows, skip_ai_prescreen=local, on_saved=saved, **opts)
    elif action == 'recheck':
        await pipe.recheck_grayzone(rows, **opts)
    else:
        await pipe.refine_rows(rows, **opts)


def _review_counts(job, rows, *, fail_on_error=False):
    """汇总当前候选状态，不把已判定数量当作模型实际处理量。"""
    failed = sum(1 for r in rows if getattr(r.get('candidate'), 'ai_failed', False)
                 or (r.get('ai_keep') == -1 and '精审失败' in (r.get('ai_reason') or '')))
    decided = sum(1 for r in rows if r.get('ai_keep') in (0, 1) and not r.get('ai_danger'))
    manual = len(rows) - decided
    job.emit_log(f'候选 {len(rows)} 条，已判定 {decided} 条，需人工核对 {manual} 条，精审失败 {failed} 条')
    if failed and fail_on_error:
        raise RuntimeError(f'{failed}/{len(rows)} 条内嵌审查失败（其他已判定结果已保存）')
    return decided, manual


async def _apply_selection(job, pipe, rows, chosen, start=.94):
    from services.transfer_progress import subprogress
    job.emit_log(f'正在应用选择，选中 {len(chosen)}/{len(rows)} 条')
    result = await pipe.apply_selection(rows, chosen, stage=job.emit_stage, cancel_event=job.cancel_event,
                                        progress=subprogress(job.emit_progress, start, .99))
    job.emit_progress(1., f"已入表 {result['tabled']} 条，新增 {result['inserted']} 条，跳过 {result['skipped']} 条")
    return result


async def start_embedded_scan(state, skip_ai_prescreen: bool = False):
    """内嵌文本提取全管线任务（state 可为 AppState 或项目运行时）：
    扫描→AI预筛(可跳过)→ask 复核(重判循环)→标记→重建翻译表"""
    if not skip_ai_prescreen and not state.translator:
        raise ApiError(409, 'NO_TRANSLATOR', 'AI 预筛需要翻译器，请先配置模型'
                       '（或勾选「跳过 AI 预筛」，不消耗模型额度）')
    pipe = _pipeline(state)

    async def body(job, translator):
        pipe.translator = translator
        rows = await _scan_candidates(job, pipe)
        if not rows:
            return {'message': '未发现可提取的内嵌文本（或全部已处理）', 'wrapped': 0}

        # 筛查/精判/拆除阶段取消时抛 ScreeningCancelled（cancel_event 已置位），
        # 由 registry 统一归一化为 cancelled
        job.check_cancelled()
        # AI 预筛（只判未决；失败即任务失败，不降级）；
        # skip 模式只做零 token 规则分流，unknown 保持未决交人工
        await _review_rows(job, pipe, rows, 'screen', local=skip_ai_prescreen, start=.4, end=.82)

        review_start = .82
        overrides = {}
        while True:
            job.check_cancelled()
            _review_counts(job, rows)
            async with _review_snapshot(job, translator):
                answer = await job.ask('embedded_review', {
                    'rows': _rows_payload(rows), 'overrides': overrides,
                    'ai_prescreen_run': not skip_ai_prescreen,
                })
            action = answer.get('action')

            # Single-row refinement runs through a separate request. Refresh the
            # in-flight rows before rerunning a subset or selecting export paths.
            overrides = answer.get('overrides') or {}
            refined_ids = set(answer.get('refined_ids') or [])
            refreshed = 0
            for r in rows:
                if r['id'] in refined_ids:
                    saved = await state.db_call(state.db.get_embedded_candidate, r['id'])
                    if saved:
                        refreshed += 1
                        for key in ('ai_keep', 'ai_reason', 'ai_danger', 'ai_evidence', 'apply_path'):
                            r[key] = saved[key]
                        r['candidate'].ai_keep = None if saved['ai_keep'] == -1 else bool(saved['ai_keep'])
                        r['candidate'].ai_reason = saved['ai_reason']
            if refined_ids:
                job.emit_log(f'已重新读取 {refreshed} 条单条精判结果')
            # 重判/精判都基于前端筛出的行（row_ids），未传则作用于全部
            def _target_rows():
                ids = set(answer.get('row_ids') or [])
                return [r for r in rows if r['id'] in ids] if 'row_ids' in answer else rows

            if action in ('recheck', 'refine_all') and not pipe.translator:
                raise ApiError(409, 'NO_TRANSLATOR',
                               'AI 复核/精判需要翻译器，请先配置模型')
            if action in ('recheck', 'refine_all'):
                review_end = (review_start + .94) / 2
                await _review_rows(job, pipe, _target_rows(), action, start=review_start, end=review_end)
                review_start = review_end
                continue
            if action == 'cancel':
                job.emit_log('已取消复核，未应用选择')
                raise JobCancelled()

            if action not in (None, 'confirm') or not isinstance(answer.get('chosen_ids'), list):
                raise ApiError(400, 'BAD_SELECTION', '请明确选择需要标记的内嵌文本')
            chosen_ids = set(answer.get('chosen_ids') or [])
            if not chosen_ids <= {r['id'] for r in rows}:
                raise ApiError(409, 'BAD_SELECTION', '候选已变化，请重新扫描')
            chosen = [r for r in rows if r['id'] in chosen_ids]
            return await _apply_selection(job, pipe, rows, chosen)

    return await start_model_job(state, 'embedded.scan', '提取内嵌文本',
                                  {'_project': state.current_project}, body)
