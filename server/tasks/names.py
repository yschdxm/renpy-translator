import asyncio
from collections import Counter
from ..target_prompts import checked, name_templates
from ..model_admission import check_selection, preserve_selection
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


@preserve_selection
async def start_names_all(rt, mode: str, *, rows=None, ids: list[int] | None = None,
                          project: str | None = None,
                          expected_identities: dict[str, dict[str, str]] | None = None) -> dict:
    """启动人名批量任务（rt 可为 AppState 或项目运行时）"""
    if mode not in _MODES:
        raise ApiError(400, 'BAD_MODE', f'不支持的操作模式：{mode}')
    db = rt.db
    initial_project = rt.current_project
    selected = ids is not None or rows is not None
    if ids is not None and (not ids or project != initial_project):
        raise ApiError(409, 'SCOPE_CHANGED', '项目或选区已变化，请重新选择')
    if hasattr(rt, 'require_model_ready'):
        await rt.run_sync(rt.require_model_ready)

    from ..jobs.scope import capture, name_actions, remaining
    if rt.db is not db:
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
    if rows is None:
        rows = await rt.db_call(db.get_characters)
        if ids is not None:
            requested = set(ids)
            rows = [r for r in rows if r['id'] in requested and not r['is_placeholder']]
            snapshots = {str(r['id']): {'display_name': r['display_name'] or '',
                                        'variable': r['variable'] or ''} for r in rows}
            if len(rows) != len(ids) or snapshots != expected_identities:
                raise ApiError(409, 'SCOPE_CHANGED', '角色已变化，请刷新后重新选择')
    scope = await rt.db_call(capture, db, initial_project, 'names', rows, mode)
    if rt.db is not db or rt.current_project != initial_project:
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')

    if not scope['entries']:
        return {'job_id': None, 'message': '范围内没有待处理的角色'}

    from .texts import _freeze_job_context
    from services.name_translation import NameTranslationService

    snapshot = await checked(rt, *name_templates(mode))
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
        job.emit_log(f"正在重新核对范围内的 {len(scope['entries'])} 个角色")
        pending = await rt.db_call(remaining, db, rt.current_project, scope)
        actions = {'name': '仅翻译', 'analyze': '仅分析', 'both': '翻译并分析'}
        counts = Counter(row['resume_action'] for row in pending)
        job.emit_log('，'.join(f'{label} {counts[key]} 人' for key, label in actions.items())
                     + f"，跳过 {len(scope['entries']) - len(pending)} 人")

        def progress(i, total, _text):
            # 服务的原始提示包含显示名。编号区分角色，也让连续同类操作可逐个回放。
            row = pending[i]
            text = f"角色 {i + 1}/{total} · #{row['id']} · {actions[row['resume_action']]}"
            job.emit_progress(i / max(total, 1), text)
            service.on_step = lambda fraction, phase: job.emit_progress(
                (i + fraction) / max(total, 1), f'{text} · {phase}')
            service.on_stage = lambda phase: job.emit_stage(f'{text} · {phase}' if phase else text)

        service.on_progress = progress

        async def recheck(row):
            current = await rt.db_call(db.single_character_snapshot, row['display_name'], row['variable'])
            if current is None and not row['variable']:
                # 同显示名没有唯一键时仍按原选区的 ID 定位。
                current = next((c for c in await rt.db_call(db.get_characters) if c['id'] == row['id']), None)
            if not current or any(current[k] != row[k] for k in ('id', 'variable', 'display_name', 'created_at')):
                raise ApiError(409, 'SCOPE_CHANGED', '角色已变化，请重新选择')
            return name_actions(current, row['resume_action'])

        service.recheck_action = recheck
        # 只有强停才丢弃未完成分析。普通停止允许本次返回结果入库。
        task = asyncio.create_task(service.translate_all(mode=mode, todo=pending))
        while not task.done():
            if getattr(job, 'abort_event', job.cancel_event).is_set():
                service.stop()
            await asyncio.sleep(0.3)
        result = await task
        job.emit_log(f"角色处理完成 {result['completed']}/{result['total']}，"
                     f"未完成 {result['total'] - result['completed']} 人")
        job.check_cancelled()
        if result['completed'] < result['total']:
            raise RuntimeError(
                f"已完成 {result['completed']}/{result['total']}，仍有 {result['total'] - result['completed']} 个角色未完成。"
                "已保留有效结果，请检查模型输出格式和上下文设置，再重试原任务。")
        job.emit_progress(1.0, '角色处理结束' if pending else '范围内已无待处理角色')
        return result

    title = {'both': '全部翻译+分析（人名）', 'name': '全部翻译（人名）',
             'analyze': '全部分析（角色）'}[mode]
    if selected:
        title = title.replace('全部', '选中') + f" · {len(scope['entries'])} 人"
    try:
        with snapshot:
            check_selection(rt)
            job = rt.jobs.create(f'names.translate-all.{mode}', title, {
                '_scope': scope, '_claim': (rt.current_project, 'names', list(scope['entries']))}, body,
                                 exclusive=True)
    except Exception:
        if owned:
            frozen.close()
        raise
    return {'job_id': job.id}
