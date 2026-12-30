"""Application bootstrap and explicitly bound project API routes."""
from fastapi import APIRouter, Depends, Request
from fastapi.routing import APIRoute

from .. import local_picker
from ..deps import get_state, require_project
from ..errors import ApiError
from ..state import AppState
from ..jobs.ownership import request_scope
from ..version import app_version, project_update_needed

router = APIRouter(tags=['session'])


def _session_path(sid: str, request: Request) -> None:
    if request.scope.get('rt_sid') != sid:
        raise ApiError(409, 'STALE_SESSION', '项目会话已失效，请重新打开')


def include_scoped(router: APIRouter, source: APIRouter) -> None:
    """Mount project operations only under a session, preserving schema and response types."""
    for route in source.routes:
        if not isinstance(route, APIRoute):
            raise TypeError('Expected an API operation')
        path = route.path
        if path == '/current/texts/{content_type}/failed-batches/retry':
            # A paid retry must be resolved from the recorded job, never a content category.
            continue
        if path.startswith('/current/embedded/review/{job_id}/'):
            path = path.replace('/current/embedded/review/{job_id}/{question_id}/',
                                '/jobs/{job_id}/questions/{question_id}/embedded/')
        if path.startswith('/current/'):
            paths = ['/sessions/{sid}' + path.removeprefix('/current')]
        elif path.startswith(('/jobs', '/prompts')):
            paths = ['/sessions/{sid}' + path]
            if path not in ('/prompts/confirm-target', '/jobs/{job_id}/resume'):
                paths.append(path)
        else:
            raise ValueError(f'Unclassified API operation: {path}')
        for target in paths:
            deps = [Depends(_session_path)] if target.startswith('/sessions/') else []
            router.add_api_route(
                target, route.endpoint, methods=route.methods, tags=route.tags,
                dependencies=[*deps, *route.dependencies], name=route.name,
                status_code=route.status_code, response_class=route.response_class,
                response_model=route.response_model, responses=route.responses,
                summary=route.summary, description=route.description,
                include_in_schema=route.include_in_schema,
            )


def _version_status(project_version: str) -> dict:
    return {
        'project_version': project_version,
        'project_update_needed': project_update_needed(
            project_version, app_version()),
    }


async def _project_update_status(state: AppState) -> dict:
    """打开和续期只需版本信息，不扫描文本。"""
    if state.db is None or not state.current_project:
        return {'project_version': '', 'project_update_needed': False}
    return _version_status(await state.db_call(state.db.get_meta, 'app_version'))


def _project_summary(db) -> dict:
    """会话刷新在同一次项目锁与工作线程调度中读取计数和版本。"""
    stats = {'dialogue': db.get_dialogue_count(), 'ui': db.get_ui_text_count(),
             'names': db.get_char_dict_count()}
    return {'stats': stats, **_version_status(db.get_meta('app_version'))}


async def _configured(state: AppState) -> bool:
    if state.current_project:
        return state.translator is not None
    from config_manager import check_model_config_ready
    config = await state.run_sync(state.config_manager.get_active_config)
    return check_model_config_ready(config)[0]


async def _summary(state: AppState, request: Request) -> dict:
    project = (await state.db_call(_project_summary, state.db) if state.db is not None else
               {'stats': {}, 'project_version': '', 'project_update_needed': False})
    return {
        'model_configured': await _configured(state),
        'remote': bool(request and request.scope.get('rt_lan')),
        'local_picker': bool(request and not request.scope.get('rt_lan') and local_picker.available()),
        'current_project': state.current_project,
        'has_translator': state.translator is not None,
        **project,
        'active_jobs': await state.run_sync(state.app_db.list_jobs, active_only=True, **request_scope(state)),
        'interrupted_jobs': (state.app_db.interrupted_for(**request_scope(state))
                             if request_scope(state) else state.interrupted_count),
    }


@router.get('/bootstrap')
async def bootstrap(request: Request, state: AppState = Depends(get_state)) -> dict:
    """Application capabilities, without opening any project."""
    from ..workspaces import ProjectState
    return dict(await _summary(ProjectState(state), request), service_id=state.workspaces.service_id,
                data_root_id=state.workspaces.data_root_id)


@router.post('/jobs/{job_id}/resume')
async def resume(job_id: str, request: Request, state: AppState = Depends(get_state)):
    from ..workspaces import resume_from_home
    return await resume_from_home(job_id, request, state)


@router.get('/sessions/{sid}', dependencies=[Depends(_session_path)])
async def get_session(sid: str, request: Request, state: AppState = Depends(require_project)) -> dict:
    """Return a snapshot only for the authenticated session."""
    return dict(await _summary(state, request), **request.scope['rt_tab'].describe(sid))
