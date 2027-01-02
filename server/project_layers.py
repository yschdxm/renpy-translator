"""协调破坏性翻译层操作的目录预留、单库回执和旧会话失效。"""
from .errors import ApiError


async def apply_layer_change(state, operation, *args):
    """调用方已持有 language.edit。只暂停本项目视图，事务回滚后原样恢复。"""
    ws = getattr(state, 'workspaces', None)
    if ws is None:
        return await state.db_call(operation, state.db, *args)
    name, identity, previous = state.current_project, state.workspace_id, state.generation
    catalog = state.project_manager.catalog
    key = ws.key(name)
    async with ws.lock_for(name):
        tabs = {sid: tab for sid, tab in ws.sessions.items() if tab.runtime is state}
        if (ws.runtimes.get(key) is not state or state.requests != 1 or not tabs
                or key in ws.maintenance or any(tab.ticket for tab in tabs.values())):
            raise ApiError(409, 'PROJECT_BUSY', '项目正在使用，请等待操作完成后重试')

        # 取得写锁前已准入的请求计入 requests。暂停旧 sid 期间，后到的请求不能
        # 在释放锁后带旧上下文写入新代次。交接中的标签不参与此次操作。
        ws.maintenance.add(key)
        for sid in tabs:
            del ws.sessions[sid]
        generation = previous

        def commit():
            nonlocal generation
            generation = None
            change = catalog.begin_layer_change(name, identity, previous)
            try:
                result = operation(state.db, *args, change=change)
            finally:
                # 请求取消时 run_sync 仍会等工作线程完成。只凭持久回执恢复会话。
                generation = catalog.finish_layer_change(name, change)
            if generation != previous + 1:
                raise ApiError(409, 'SCOPE_CHANGED', '项目身份或版本已变化，请重新预览')
            return dict(result, project_id=identity, generation=generation, reopen_required=True)

        try:
            return await state.run_sync(commit)
        finally:
            try:
                if generation == previous:
                    ws.sessions.update(tabs)
                else:
                    del ws.runtimes[key]
                    await state.run_sync(state.dispose)
            finally:
                ws.maintenance.discard(key)
