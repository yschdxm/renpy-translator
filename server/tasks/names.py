import asyncio
from ..errors import ApiError
from ..state import AppState


async def _max_context_tokens(state: AppState) -> int:
    provider = state.translation_service.config_provider \
        if state.translation_service else None
    if provider:
        cfg = await state.db_call(provider)
        if cfg and cfg[0]:
            return int(cfg[0])
    t = getattr(state, 'translator', None)
    mc = getattr(getattr(t, 'config', None), 'max_context', None)
    return int(mc) if mc else 8192


_MODES = {'name', 'analyze', 'both'}


async def start_names_all(rt, mode: str, *, rows=None):
    """启动人名批量任务（rt 可为 AppState 或项目运行时）"""
    if mode not in _MODES:
        raise ApiError(400, 'BAD_MODE', f'不支持的操作模式：{mode}')
    if hasattr(rt, 'require_model_ready'):
        await rt.run_sync(rt.require_model_ready)

    from ..jobs.scope import capture, remaining
    db = rt.db
    if rows is None:
        rows = await rt.db_call(db.get_characters)
    scope = await rt.db_call(capture, db, rt.current_project, 'names', rows, mode)
    if rt.db is not db:
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')

    from .texts import _freeze_job_context
    from services.name_translation import NameTranslationService

    frozen, _, owned = _freeze_job_context(rt)

    async def body(job):
        service = None
        try:
            service = NameTranslationService(
                db=db, translator=frozen.translator, translation_service=frozen,
                logger=rt.logger, max_context_tokens=frozen.max_context_tokens)
            return await execute(job, service)
        finally:
            if service:
                service.close()
            if owned:
                frozen.close()

    async def execute(job, service):
        pending = await rt.db_call(remaining, db, rt.current_project, scope)
        todo = [(r['display_name'], r.get('variable') or None, r['resume_action']) for r in pending]
        service.on_progress = lambda i, total, text: job.emit_progress(
            i / max(total, 1), text)
        service.on_row_busy = lambda n: job.emit_log(f'开始: {n}')
        # 取消传播：轮询 job.cancel_event → service.stop()（服务内部
        # 分批循环会检查 _cancel；批量任务体内不能随意 raise，会被吞）
        task = asyncio.create_task(service.translate_all(mode=mode, todo=todo))
        while not task.done():
            if job.cancel_event.is_set():
                service.stop()
            await asyncio.sleep(0.3)
        result = await task
        job.check_cancelled()
        if result['completed'] < result['total']:
            raise RuntimeError(f"仍有 {result['total'] - result['completed']} 个角色未完成，可重试原任务")
        job.emit_progress(1.0, '完成')
        return result

    title = {'both': '全部翻译+分析（人名）', 'name': '全部翻译（人名）',
             'analyze': '全部分析（角色）'}[mode]
    try:
        job = rt.jobs.create(f'names.translate-all.{mode}', title, {
            '_scope': scope, '_claim': (rt.current_project, 'names', list(scope['entries']))}, body,
                             exclusive=True)
    except Exception:
        if owned:
            frozen.close()
        raise
    return {'job_id': job.id}
