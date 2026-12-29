"""会话 API：当前项目、统计、开关项目"""
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from .. import local_picker
from ..deps import get_state, require_project
from ..errors import ApiError
from ..state import AppState
from ..version import app_version, project_update_needed

router = APIRouter(tags=['session'])


class OpenRequest(BaseModel):
    name: str


async def _stats(state: AppState) -> dict:
    if state.db is None:
        return {}
    d = await state.db_call(state.db.get_dialogue_count)
    u = await state.db_call(state.db.get_ui_text_count)
    n = await state.db_call(state.db.get_char_dict_count)
    return {'dialogue': d, 'ui': u, 'names': n}


async def _project_update_status(state: AppState) -> dict:
    """当前项目的软件版本与更新建议；手动打开和启动恢复共用。"""
    if state.db is None or not state.current_project:
        return {'project_version': '', 'project_update_needed': False}
    project_version = await state.db_call(state.db.get_meta, 'app_version')
    return {
        'project_version': project_version,
        'project_update_needed': project_update_needed(
            project_version, app_version()),
    }


async def _configured(state: AppState) -> bool:
    if state.current_project:
        return state.translator is not None
    from config_manager import check_model_config_ready
    config = await state.run_sync(state.config_manager.get_active_config)
    return check_model_config_ready(config)[0]


@router.get('/session')
async def get_session(state: AppState = Depends(get_state), request: Request = None):
    return {
        'model_configured': await _configured(state),
        'remote': bool(request and request.scope.get('rt_lan')),
        'local_picker': bool(request and not request.scope.get('rt_lan') and local_picker.available()),
        'current_project': state.current_project,
        'has_translator': state.translator is not None,
        'stats': await _stats(state),
        'active_jobs': state.app_db.list_jobs(active_only=True),
        'interrupted_jobs': state.interrupted_count,
        **await _project_update_status(state),
    }


@router.post('/session/open')
async def open_project(req: OpenRequest, state: AppState = Depends(get_state)):
    # 更新后的本地扫描自持独立连接，不读会话或调用模型。其他任务仍可能
    # 使用当前库、翻译器和提示词，切换会中断它们，必须保留冲突保护。
    if any(job['kind'] != 'embedded.auto' for job in state.app_db.list_jobs(active_only=True)):
        raise ApiError(409, 'JOBS_ACTIVE',
                       '还有任务正在执行，请等待完成或取消后再切换项目')
    with state.jobs.reserve('session.open', '切换项目', code='JOBS_ACTIVE'):
        await state.open_project(req.name)
        return {
            'current_project': state.current_project,
            'has_translator': state.translator is not None,
            'stats': await _stats(state),
            **await _project_update_status(state),
        }


@router.post('/session/close')
async def close_project(state: AppState = Depends(require_project)):
    if state.app_db.list_jobs(active_only=True):
        raise ApiError(409, 'JOBS_ACTIVE', '还有任务正在执行，请等待完成或取消后再关闭项目')
    with state.jobs.reserve('session.close', '关闭项目', code='JOBS_ACTIVE'):
        await state.close_project()
        return {'current_project': '', 'model_configured': await _configured(state)}
