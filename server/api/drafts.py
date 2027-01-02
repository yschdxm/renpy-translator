"""Local private snapshots. No profile or content in URLs, logs or OpenAPI."""
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError, JsonValue

from ..access import require_local
from ..errors import ApiError
from ..private_drafts import access, archive


router = APIRouter(prefix='/drafts', include_in_schema=False, dependencies=[Depends(require_local)])
_PROJECT = {'texts.ui', 'texts.dialogue', 'glossary.create', 'glossary.edit', 'names.edit', 'quality.names',
            'quality.ui', 'quality.dialogue', 'export.conflicts', 'prompts', 'style-guide', 'names.list',
            'glossary.list', 'scroll', 'font-config', 'export'}
_HOME = {'prompts', 'layout', 'usage.prices', 'models.prices', 'usage.quota'}
_PRIVATE = {'apikey', 'authorization', 'password', 'secret', 'token', 'cookie',
            'filehandle', 'credentials', 'privatekey', 'accesstoken', 'refreshtoken'}


class Reader(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    profile: str = Field(pattern=r'^[0-9a-f]{64}$')


class Edit(Reader):
    language: str = Field(max_length=256)
    revision: int = Field(ge=0, le=2**53 - 2)
    resource: str
    dirty: bool
    value: JsonValue


def _safe(value, depth=0):
    if depth > 20:
        return False
    if isinstance(value, list):
        return all(_safe(item, depth+1) for item in value)
    if isinstance(value, dict):
        return all(k.lower().replace('_', '').replace('-', '') not in _PRIVATE
                   and _safe(item, depth+1) for k, item in value.items())
    return True


async def _snapshot(request: Request, response: Response, *, save=False, export=False):
    response.headers['Cache-Control'] = 'no-store'
    state = request.scope.get('rt_state')
    if state is None or (export and state.workspace_id):
        raise ApiError(403, 'MISSING_SCOPE', '请从应用页面操作')
    # FastAPI's default validation error echoes the offending input.
    try:
        raw = await request.body()
        if len(raw) > 2**21:
            raise ValueError
        data = (Edit if save else Reader).model_validate_json(raw)
        if save and (data.resource not in (_PROJECT if state.workspace_id else _HOME)
                     or not _safe(data.value) or (data.dirty and data.value is None)):
            raise ValueError
    except (ValidationError, ValueError, RecursionError):
        raise ApiError(400, 'BAD_DRAFT', '数据格式错误') from None
    root = state.workspaces.root
    if root._relocation_lock.locked() or root.root != state.root:
        raise ApiError(409, 'RELOCATION_BUSY', '数据目录正在迁移，请等待完成')
    # Home requests have no pinned project. Block relocation until the connection closes.
    root.workspaces.uploads += 1
    try:
        if export:
            return await state.run_sync(archive, state.root, data.profile)
        return await state.db_call(access, state, data, save)
    finally:
        root.workspaces.uploads -= 1


@router.post('/archive')
async def export_private(request: Request, response: Response):
    return await _snapshot(request, response, export=True)


@router.post('/read')
async def read_private(request: Request, response: Response):
    return await _snapshot(request, response)


@router.post('/save')
async def save_private(request: Request, response: Response):
    return await _snapshot(request, response, save=True)
