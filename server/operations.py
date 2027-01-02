"""HTTP intent admission, receipt lookup and upload cancellation. No automatic re-dispatch."""
import hashlib
import json
import re
import secrets

from anyio import CancelScope
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.datastructures import MutableHeaders
from starlette.formparsers import MultiPartException

from . import operation_store as store
from . import operation_upload as upload
from .errors import ApiError
from .workspace_context import current_identity

router = APIRouter(include_in_schema=False)
_COOKIE = 'rt-operations'


def _owner(request):
    secret = request.cookies.get(_COOKIE, '')
    if not re.fullmatch('[a-f0-9]{64}', secret):
        raise store.forbidden()
    return store.digest(bool(request.scope.get('rt_lan')), secret)


def _live(request: Request, row: dict) -> dict:
    """Expose only the cancellation capability and byte count, never the live permit."""
    permit = request.app.state.upload_permits.get(row['operation_id'])
    if permit:
        row['received'] = permit.loaded
    row['cancellable'] = bool(permit and row['status'] in ('ready', 'receiving'))
    if job_id := row.get('job_id'):
        job = request.app.state.app_state.jobs.get(job_id)
        row['cancellable'] = bool(job and not job.done and job.committed_result is None
                                  and not job.cancel_event.is_set())
    return row


@router.get('/operations')
async def recent(request: Request, uploads: bool = False) -> JSONResponse:
    """Issue a session-only browser cookie. Never return it in the receipt body."""
    state = request.app.state.app_state
    if not re.fullmatch('[a-f0-9]{64}', request.cookies.get(_COOKIE, '')):
        response = JSONResponse({'operations': []})
        response.set_cookie(_COOKIE, secrets.token_hex(32), path='/api', httponly=True,
                            secure=request.url.scheme == 'https', samesite='strict')
        return response
    rows = await state.run_sync(store.recent, state.app_db, _owner(request), uploads)
    return JSONResponse({'operations': [_live(request, row) for row in rows]})


@router.post('/sessions/{sid}/operations')
@router.post('/operations')
async def register_upload(request: Request) -> dict:
    """Register a manifest. Suppress input echo even on validation failure."""
    owner = _owner(request)
    try:
        data = bytearray()
        async for part in request.stream():
            data.extend(part)
            if len(data) > upload.MIB:
                raise upload.invalid()
        body = upload.Manifest.model_validate_json(data)
    except ValidationError:
        raise upload.invalid() from None
    return await upload.register(request, body, owner)


@router.get('/operations/{operation_id}')
async def lookup(operation_id: str, request: Request) -> dict:
    """Return the original receipt and live byte count without exposing request data."""
    state = request.app.state.app_state
    row = await state.run_sync(store.read, state.app_db, operation_id, _owner(request))
    return _live(request, row)


@router.post('/operations/{operation_id}/cancel')
async def cancel(operation_id: str, request: Request) -> dict:
    """Cancellation wins only before commit. Registered jobs arbitrate their own cancellation."""
    state = request.app.state.app_state
    row = await lookup(operation_id, request)
    if job_id := row.get('job_id'):
        job = state.jobs.get(job_id)
        if job and job.committed_result is None and state.jobs.cancel(job_id):
            return dict(row, status='cancelling', cancellable=False)
    elif row['status'] in ('cancelling', 'cancelled'):
        return row
    elif row['status'] in ('ready', 'receiving'):
        status = 'cancelled' if row['status'] == 'ready' else 'cancelling'
        if await state.run_sync(store.transition, state.app_db, operation_id, row['status'], status):
            permits = request.app.state.upload_permits
            if status == 'cancelled':
                upload.release(request.app, operation_id)
            elif permit := permits.get(operation_id):
                permit.cancelled = True
                if permit.pending_read:
                    permit.pending_read.cancel()
            return dict(row, status=status, cancellable=False)
    raise ApiError(409, 'NOT_CANCELLABLE', '任务不在运行中（或已结束）')


def _safe_result(data):
    # Only exact, non-textual response shapes can satisfy the original API contract.
    try:
        result = json.loads(data)
    except (ValueError, RecursionError):
        return None
    if not isinstance(result, dict) or not result:
        return None
    if set(result) == {'counts', 'total', 'stats'} and type(result['total']) is int:
        kinds = {'dialogue', 'ui', 'names', 'glossary'}
        def counts(value, keys):
            return (isinstance(value, dict) and value.keys() <= keys
                    and all(type(n) is int for n in value.values()))
        stats = result['stats']
        if (counts(result['counts'], kinds) and isinstance(stats, dict) and stats.keys() <= kinds
                and all(counts(v, {'matched', 'unmatched', 'unchanged', 'skipped_empty'})
                        for v in stats.values())):
            return result
    if all((key == 'ok' and type(value) is bool)
           or (key in ('count', 'updated', 'cleared', 'applied', 'skipped', 'total', 'revision')
               and type(value) is int) for key, value in result.items()):
        return result
    return None


def _origin(request):
    origin = request.headers.get('origin')
    if (request.headers.get('sec-fetch-site') in ('same-site', 'cross-site')
            or (origin and origin != str(request.base_url).rstrip('/'))):
        raise ApiError(403, 'BAD_ORIGIN', '请从应用页面操作')


class OperationMiddleware:
    """Runs inside the workspace guard, before routing, body parsing and staging."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get('path', '')
        if scope['type'] != 'http' or not path.startswith('/api/'):
            return await self.app(scope, receive, send)
        path = path.rstrip('/')
        scoped = scope.get('rt_sid')
        control = (path == '/api/operations' or path.startswith('/api/operations/')
                   or (scoped is not None and path == f'/api/sessions/{scoped}/operations'))
        request = Request(scope, receive)
        try:
            _origin(request)
        except ApiError as exc:
            request.state.error_code = exc.code
            response = JSONResponse({'error': {'code': exc.code, 'message': exc.message}},
                                    status_code=exc.status)
            return await response(scope, receive, send)
        if not control and (scope['method'] not in ('POST', 'PUT', 'PATCH', 'DELETE')
                            or (path.startswith('/api/sessions/') and not scoped)
                            or path.startswith(('/api/drafts/', '/api/home/drafts/',
                                                '/api/transfers/'))
                            or path in ('/api/sessions', '/api/settings/data-dir')):
            return await self.app(scope, receive, send)
        ident = request.headers.get('x-operation-id')
        multipart = request.headers.get('content-type', '').partition(';')[0].strip().lower() == 'multipart/form-data'
        # Form-only requests (e.g. local_file) must not bypass upload admission by changing media type.
        form_route = scope['method'] == 'POST' and (
            path in ('/api/projects/import', '/api/projects/create-zip', '/api/fonts')
            or path.startswith('/api/backups/attach/') or path.endswith('/update-zip')
            or (scoped and path.endswith('/import/texts')))
        if not (ident is not None or control or multipart or form_route):
            return await self.app(scope, receive, send)
        state = request.app.state.app_state
        started = False

        async def private(message):
            nonlocal started
            if message['type'] == 'http.response.start':
                started = True
                MutableHeaders(scope=message)['Cache-Control'] = 'no-store'
            await send(message)

        try:
            if state._relocation_lock.locked():
                raise ApiError(409, 'RELOCATION_BUSY', '数据目录正在迁移，请等待完成')
            pin = int(multipart or control or 'rt_maintenance' in scope)
            state.workspaces.uploads += pin
            try:
                if control:
                    return await self.app(scope, receive, private)
                if (form_route and not multipart) or not re.fullmatch(upload.ID, ident or ''):
                    raise ApiError(428, 'OPERATION_REQUIRED', '缺少操作编号或上传许可')
                return await self._write(request, ident, multipart, private)
            finally:
                state.workspaces.uploads -= pin
        except ApiError as exc:
            if started:
                raise
            request.state.error_code = exc.code
            response = JSONResponse({'error': {'code': exc.code, 'message': exc.message}},
                                    status_code=exc.status)
            await response(scope, receive, private)

    async def _write(self, request, ident, multipart, send):
        state = request.app.state.app_state
        scope = request.scope
        owner = _owner(request)
        edit = None
        if multipart:
            permit = await upload.consume(request, ident, owner)
            scope['rt_upload'] = permit

            async def receive():
                # Cancellation in another document must also release a stalled stream.
                if not permit.cancelled:
                    with CancelScope() as permit.pending_read:
                        try:
                            message = await request.receive()
                        finally:
                            permit.pending_read = None
                if permit.cancelled:
                    raise MultiPartException('上传已取消')
                permit.loaded += len(message.get('body', b''))
                if permit.loaded > permit.limit:
                    raise MultiPartException('文件过大')
                return message
        else:
            body = await request.body()
            identity = current_identity()
            path = scope['path']
            if sid := scope.get('rt_sid'):
                path = path.removeprefix('/api/sessions/' + sid)
            fingerprint = store.digest(request.method, path, scope['query_string'].hex(),
                                       identity, hashlib.sha256(body).hexdigest())
            if identity and request.method == 'PATCH' and re.fullmatch(r'/texts/(ui|dialogue)/[0-9]+', path):
                edit = store.ManualReceipt(*identity, store.digest(ident, owner, fingerprint))
            existing = await state.run_sync(store.begin, state.app_db, ident, owner, fingerprint, edit=edit)
            if existing:
                if 'result' not in existing:
                    raise store.busy()
                return await JSONResponse(existing['result'])(scope, request.receive, send)

            async def receive():
                nonlocal body
                if body is None:
                    return await request.receive()
                chunk, body = body, None
                return {'type': 'http.request', 'body': chunk, 'more_body': False}

        scope['rt_operation'] = ident
        token = store.current_operation.set(ident)
        edit_token = store.manual_receipt.set(edit)
        finished = False
        status = 0

        async def record(message):
            nonlocal status, finished
            if multipart and permit.cancelled:
                # Multipart parsers translate cancellation into a generic 400.
                if not finished:
                    finished = True
                    request.state.error_code = 'UPLOAD_CANCELLED'
                    response = JSONResponse({'error': {'code': 'UPLOAD_CANCELLED', 'message': '上传已取消'}},
                                            status_code=409)
                    await response(scope, request.receive, send)
                return
            if message['type'] == 'http.response.start':
                status = message['status']
            elif message['type'] == 'http.response.body' and not message.get('more_body', False):
                result = None
                if 200 <= status < 300:
                    outcome = 'succeeded'
                    data = message.get('body', b'')
                    if len(data) <= 4096:
                        result = _safe_result(data)
                else:
                    outcome = 'rejected' if 400 <= status < 500 else 'unknown'
                await state.run_sync(store.transition, state.app_db, ident, 'committing', outcome, result)
                finished = True
            await send(message)

        try:
            if guard := scope.get('rt_maintenance'):
                async with guard:
                    await self.app(scope, receive, record)
            else:
                await self.app(scope, receive, record)
        except ApiError as exc:
            if not status and 400 <= exc.status < 500:
                await state.run_sync(store.transition, state.app_db, ident, 'committing', 'rejected')
                finished = True
            raise
        finally:
            store.manual_receipt.reset(edit_token)
            store.current_operation.reset(token)
            if multipart:
                upload.release(request.app, ident)
                await state.run_sync(store.transition, state.app_db, ident, 'receiving', 'rejected')
                await state.run_sync(store.transition, state.app_db, ident, 'cancelling', 'cancelled')
            if not finished:
                await state.run_sync(store.transition, state.app_db, ident, 'committing', 'unknown')
