"""One-use browser upload permissions. Only the manifest digest survives a restart."""
import asyncio
from dataclasses import dataclass
from pathlib import Path
import re
import secrets
import time
from urllib.parse import parse_qs, unquote

from anyio import CancelScope
from fastapi import FastAPI, Request
from pydantic import BaseModel, ConfigDict, Field
from starlette.datastructures import UploadFile

from . import operation_store as store
from .errors import ApiError

ID = r'^[0-9a-f]{32}$'
GAME = {'.zip', '.apk', '.apks', '.xapk', '.obb', '.rpa'}
MIB = 1 << 20
_TARGET = re.compile(r'/api/(?:projects/([^/]+)/update-zip|backups/attach/([^/]+))')
_SESSION = re.compile(r'/api/sessions/([0-9a-f]{32})/import/texts')


class Part(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    field: str
    name: str = Field(min_length=1, max_length=255)
    size: int = Field(ge=0, le=2**53 - 1)


class Manifest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    operation_id: str = Field(pattern=ID)
    document_id: str = Field(pattern=ID)
    path: str = Field(max_length=4096)
    fields: dict[str, str]
    files: list[Part] = Field(max_length=1000)


def invalid() -> ApiError:
    return ApiError(400, 'BAD_UPLOAD', '上传表单格式无效')


def _validate(body: Manifest, path: str) -> None:
    from services.game_sources import safe_path
    from .api.fonts import MAX_FONT_BYTES
    from .api.import_texts import _MAX_UPLOAD

    fields = body.fields
    target = _TARGET.fullmatch(path)
    game = path == '/api/projects/create-zip' or (target and target[1])
    extensions, limit = {'.zip'}, 2**53 - 1
    if game:
        extensions = GAME
        if not target and not fields.get('name', '').strip():
            raise invalid()
    elif path == '/api/fonts':
        extensions, limit = {'.ttf', '.otf', '.ttc'}, MAX_FONT_BYTES
    elif _SESSION.fullmatch(path):
        extensions, limit = {'.json', '.docx'}, _MAX_UPLOAD
    elif path != '/api/projects/import' and not target:
        raise invalid()
    if not body.files:
        if ((path == '/api/projects/import' and fields.get('local_file'))
                or (target and target[2] and fields.get('game_dir'))):
            return
        raise invalid()
    names = set()
    for i, part in enumerate(body.files):
        if part.size > limit:
            raise ApiError(413, 'TOO_LARGE', '文件过大')
        try:
            if (part.field != ('companions' if i else 'file') or (i and not game)
                    or safe_path(part.name) != [part.name] or part.name.casefold() in names
                    or Path(part.name).suffix.lower() not in extensions):
                raise invalid()
        except ValueError:
            raise invalid() from None
        names.add(part.name.casefold())


def _target_identity(state, target, query):
    name = target[1] or target[2]
    params = parse_qs(query, keep_blank_values=True)
    expected = params.get('project_id', [''])[0]
    catalog = state.project_manager.catalog
    if catalog and target[1]:
        name, expected = catalog.resolve(name, expected, write=True)
    if not state.project_manager.valid_directory(name):
        raise invalid()
    pair = catalog.check(name) if catalog else None
    if not pair or not all(pair):
        raise ApiError(409, 'SCOPE_CHANGED', '项目已更换')
    if query or expected:
        if (not expected or params.keys() - {'project_id', 'generation'}
                or any(len(values) != 1 for values in params.values())
                or not re.fullmatch(r'[0-9]{1,19}', params.get('generation', [''])[0])
                or pair != (expected, int(params['generation'][0]))):
            raise ApiError(409, 'SCOPE_CHANGED', '项目已更换')
    return store.digest(*pair), store.digest(state.workspaces.key(name))


@dataclass
class Permit:
    owner: str
    token_hash: str
    document: str
    path: str
    query: str
    sid: str
    identity: str
    manifest: str
    limit: int
    expires: int
    loaded: int = 0
    cancelled: bool = False
    pending_read: CancelScope | None = None
    timer: asyncio.TimerHandle | None = None


def release(app: FastAPI, ident: str) -> None:
    """End a reservation exactly once on expiry, cancellation or completed request."""
    if permit := app.state.upload_permits.pop(ident, None):
        if permit.timer:
            permit.timer.cancel()
        app.state.app_state.workspaces.uploads -= 1


async def register(request: Request, body: Manifest, owner: str) -> dict:
    """Reserve a destination and issue a short-lived permit once. Never reissue on replay."""
    state = request.app.state.app_state
    raw_path, _, query = body.path.partition('?')
    path = unquote(raw_path)
    _validate(body, path)
    session = _SESSION.fullmatch(path)
    if request.scope.get('rt_sid') != (session[1] if session else None):
        raise store.forbidden()
    if query and not _TARGET.fullmatch(path):
        raise invalid()
    sid = identity = resource = ''
    kind = {'/api/projects/create-zip': 'create', '/api/projects/import': 'import',
            '/api/fonts': 'font'}.get(path, 'texts')
    if session:
        sid = session[1]
        tab = state.workspaces.sessions.get(sid)
        if (not tab or tab.remote != bool(request.scope.get('rt_lan')) or tab.ticket
                or tab.expires <= time.monotonic() or tab.mcp):
            raise store.forbidden()
        identity = store.digest(tab.runtime.workspace_id, tab.runtime.generation)
    elif target := _TARGET.fullmatch(path):
        kind = 'update' if target[1] else 'backup'
        name = target[1] or target[2]
        if name in ('.', '..') or Path(name).name != name:
            raise invalid()
        identity, resource = await state.run_sync(_target_identity, state, target, query)
    elif kind == 'font':
        resource = store.digest('font', body.files[0].name.casefold())
    elif name := body.fields.get('name', '').strip():
        if path == '/api/projects/import':
            name = re.sub(r'-(project|translated)$', '', name)
        if name:
            resource = store.digest(state.workspaces.key(name))
    token = secrets.token_hex(32)
    expires = int(time.time()) + 300
    manifest = store.digest(body.fields, [f.model_dump() for f in body.files])
    fingerprint = store.digest(path, query, sid, identity, body.document_id, manifest)
    permits = request.app.state.upload_permits
    old = await state.run_sync(store.begin, state.app_db, body.operation_id, owner,
                               fingerprint, expires, resource, kind=kind)
    if old:
        return old
    limit = sum(f.size for f in body.files) + MIB + len(body.files) * 4096
    permit = Permit(owner, store.digest(token), body.document_id,
                    path, query, sid, identity, manifest, limit, expires)
    permits[body.operation_id] = permit
    state.workspaces.uploads += 1
    permit.timer = asyncio.get_running_loop().call_later(300, release, request.app, body.operation_id)
    return dict(operation_id=body.operation_id, status='ready', expires_at=expires, permit=token)


async def consume(request: Request, ident: str, owner: str) -> Permit:
    """Validate before reading any multipart bytes. An old ticket cannot open a new stream."""
    state = request.app.state.app_state
    permit = request.app.state.upload_permits.get(ident)
    if not permit:
        raise store.conflict()
    if (permit.owner != owner or request.scope['path'] != permit.path
            or request.scope['query_string'] != permit.query.encode() or request.method != 'POST'
            or request.headers.get('x-document-id') != permit.document
            or not secrets.compare_digest(permit.token_hash, store.digest(request.headers.get('x-upload-permit')))):
        raise store.forbidden()
    if permit.sid:
        tab = state.workspaces.sessions.get(permit.sid)
        rt = request.scope.get('rt_state')
        if (not tab or not rt or tab.runtime is not rt or request.cookies.get('rt-tab') != tab.secret
                or store.digest(rt.workspace_id, rt.generation) != permit.identity):
            raise store.forbidden()
    length = request.headers.get('content-length')
    if length is not None and (not length.isdecimal() or len(length) > 20 or int(length) > permit.limit):
        raise ApiError(413, 'TOO_LARGE', '文件过大')
    await _check_generation(state, permit)
    if not await state.run_sync(store.transition, state.app_db, ident, 'ready', 'receiving'):
        raise store.conflict()
    if permit.timer:
        permit.timer.cancel()
    return permit


async def _check_generation(state, permit):
    if target := _TARGET.fullmatch(permit.path):
        actual, _ = await state.run_sync(_target_identity, state, target, permit.query)
        if actual != permit.identity:
            raise ApiError(409, 'SCOPE_CHANGED', '项目已更换')


async def before_commit(request: Request) -> None:
    """Use FastAPI's already parsed form, including staged game files. Never spool a second copy."""
    permit = request.scope.get('rt_upload')
    if not permit:
        return
    fields, files = {}, []
    for field, value in (await request.form()).multi_items():
        if isinstance(value, UploadFile):
            files.append(dict(field=field, name=value.filename, size=value.size))
        elif field in fields:
            raise store.conflict()
        else:
            fields[field] = value
    if permit.manifest != store.digest(fields, files):
        raise store.conflict()
    state = request.app.state.app_state
    await _check_generation(state, permit)
    if not await state.run_sync(store.transition, state.app_db, request.scope['rt_operation'],
                                'receiving', 'committing'):
        raise store.busy()
