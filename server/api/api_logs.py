"""本地 AI 诊断。列表只读摘要，正文只在用户选中记录时读取。"""
from fastapi import APIRouter, Depends, Request, Response

from ..deps import get_state
from ..diagnostics import safe_value
from ..errors import ApiError
from ..state import AppState

router = APIRouter(tags=['api-logs'])


@router.get('/logs/api')
async def get_api_logs(limit: int = 50, task_type: str = '', before_id: int = 0,
                       after_id: int = 0, state: AppState = Depends(get_state)):
    entries = await state.run_sync(
        state.app_db.list_api_log_entries, min(max(limit, 1), 200),
        task_type, max(before_id, 0), summary=True, after_id=max(after_id, 0))
    return {'entries': safe_value(entries), 'warning': state.api_log_error}


def local_only(request: Request):
    if request.headers.get('sec-fetch-site') == 'cross-site' or (
            request.headers.get('origin') and
            request.headers['origin'] != str(request.base_url).rstrip('/')):
        raise ApiError(403, 'LOCAL_ONLY', '仅允许本地诊断页面访问')


@router.get('/logs/api/{entry_id}', include_in_schema=False)
async def detail(entry_id: int, response: Response, _: None = Depends(local_only),
                 state: AppState = Depends(get_state)):
    rows = await state.run_sync(state.app_db.list_api_log_entries, 1, '', entry_id + 1)
    if not rows or rows[0]['id'] != entry_id:
        raise ApiError(404, 'TRACE_EXPIRED', '该条记录已清理')
    response.headers['Cache-Control'] = 'no-store'
    return safe_value(rows[0])


@router.get('/logs/usage')
async def daily_usage(task_type: str = '', state: AppState = Depends(get_state)):
    return await state.run_sync(state.app_db.daily_usage, task_type)


@router.delete('/logs/api', include_in_schema=False)
async def clear_details(_: None = Depends(local_only), state: AppState = Depends(get_state)):
    await state.run_sync(state.app_db.clear_api_details)
    return {'ok': True}
