"""Project runtimes are pinned by HTTP requests, tabs and jobs, never by GUI focus."""
import asyncio
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
import os
import secrets
import time
import uuid

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.requests import HTTPConnection

from .deps import get_state
from .errors import ApiError
from .model_admission import bind_selection
from .state import AppState
from .workspace_context import binding

router = APIRouter(tags=['workspaces'], include_in_schema=False)
_TTL = 300
_TRANSFER_TTL = 45
_request_sid = ContextVar('workspace_sid', default=None)


class ProjectState(AppState):
    """Only application resources are shared. Never delegate a missing project field."""

    def __init__(self, root: AppState, name: str = ''):
        for key in ('root', 'app_db', 'jobs', 'bus', 'config_manager', '_config_lock',
                    '_price_generations', 'project_manager', 'sdk_manager', 'logger',
                    'log_buffer', 'name_prep', '_scheduled_runtimes', 'temp_dir',
                    'interrupted_count', 'workspaces', 'quota', '_relocation_lock'):
            if hasattr(root, key):
                setattr(self, key, getattr(root, key))
        self.current_project = name
        self.workspace_id = ''
        self.runtime_id = uuid.uuid4().hex
        self.generation = 0
        self.db = self.translator = self.translation_service = None
        self.name_service = self._name_service_key = None
        self.db_lock = root.workspaces.lock_for(name) if name else root._settings_lock
        self.api_log_error = ''
        self.requests = 0
        self.model_revision = -1
        self.binding_revision = 0
        self._prompt_tickets = {}

    @property
    def target_prompt_tickets(self) -> dict:
        """One ticket per operation, discarded with the issuing tab."""
        sid = _request_sid.get()
        tab = self.workspaces.sessions.get(sid)
        if not tab or tab.runtime is not self:
            raise ApiError(409, 'STALE_SESSION', '项目会话已失效，请重新打开')
        return self._prompt_tickets.setdefault(sid, {})

    def connect(self) -> None:
        """Open on a worker. Only the catalog assigns persistent identity."""
        self.db = self.project_manager.open_project(self.current_project)
        if self.db is None:
            raise ApiError(404, 'PROJECT_NOT_FOUND', '项目不存在')
        try:
            self.workspace_id = self.db.get_meta('translation_project_id')
            self.generation = int(self.db.get_meta('workspace_generation') or 0)
            if not self.workspace_id or self.generation < 1:
                raise ApiError(409, 'SCOPE_CHANGED', '项目已更换')
            self.model_revision = self.workspaces.model_revision
            self.refresh_translator(migrate_context=True)
        except BaseException:
            self.dispose()
            raise

    def dispose(self) -> None:
        """Release services only after the last job and request have drained."""
        self._close_session_services()
        client = getattr(self.translator, '_llm', None)
        if client:
            client.close()
        if self.db:
            self.name_prep.release_subscriber(self.db.db_path, 'ui')
            self.db.close()
            self.db = None
        self.translator = None

    def _set_project_prompts(self, db):
        # Each request reads its own layers from the pinned DB.
        pass

    def save_project_prompts(self, overrides: dict) -> None:
        """Persist only the scoped layer. Never publish to the legacy process default."""
        from prompt_history import save_project
        save_project(self.db, overrides)


@dataclass
class Tab:
    runtime: ProjectState
    remote: bool
    mcp: str = ''
    expires: float = field(default_factory=lambda: time.monotonic() + _TTL)
    secret: str = field(default_factory=lambda: secrets.token_hex(24))
    ticket: str = ''
    pending_until: float = 0
    writes: int = 0
    view: str = ''

    def describe(self, sid: str) -> dict:
        """Return tab identity and immutable project metadata."""
        return dict(sid=sid, name=self.runtime.current_project, project_id=self.runtime.workspace_id,
                    generation=self.runtime.generation, runtime_id=self.runtime.runtime_id)


class Workspaces:
    """Accessed on the service event loop. Blocking database work stays on workers."""

    def __init__(self, state: AppState):
        self.root = state
        self.service_id = uuid.uuid4().hex
        self.data_root_id = state.app_db.get_setting('data_root_id', '')
        if not self.data_root_id:
            self.data_root_id = uuid.uuid4().hex
            state.app_db.set_setting('data_root_id', self.data_root_id)
        self.sessions: dict[str, Tab] = {}
        self.runtimes: dict[str, ProjectState] = {}
        self.locks: dict[str, asyncio.Lock] = {}
        self.maintenance: set[str] = set()
        self.model_revision = 0
        self.uploads = 0
        self._timer = None

    def key(self, name: str) -> str:
        """Canonical key matches the job registry, including Windows case folding."""
        return os.path.normcase(self.root.project_manager.project_dir(name))

    def lock_for(self, name: str) -> asyncio.Lock:
        """One write coordinator per project for interactive and scheduled work."""
        return self.locks.setdefault(self.key(name), asyncio.Lock())

    def busy(self, key: str) -> bool:
        """Check jobs and preparation reservations before retiring a runtime."""
        return any(o.project == key for o in self.root.jobs._active)

    async def maintenance_reason(self, identity: str, generation: int) -> str | None:
        """只读预检所有客户端。返回 open、busy 或空，不续租、不回收、不授予维护权。"""
        from .operation_store import digest, upload_reserved
        root = self.root
        catalog = root.project_manager.catalog
        if root._relocation_lock.locked() or not catalog:
            return 'busy'

        def check():
            name, active = catalog.maintenance_target(identity, generation)
            key = self.key(name)
            return name, key, active or upload_reserved(root.app_db, digest(key))

        # 与回执查询一样，在工作线程读取期间固定数据根。
        self.uploads += 1
        try:
            name, key, active = await root.run_sync(check)
        finally:
            self.uploads -= 1
        rt = self.runtimes.get(key)
        if rt:
            if rt.workspace_id and (rt.workspace_id, rt.generation) != (identity, generation):
                raise ApiError(409, 'SCOPE_CHANGED', '项目身份或版本已变化，请刷新项目列表')
            now = time.monotonic()
            if any(tab.runtime is rt and tab.expires >= now for tab in self.sessions.values()):
                return 'open'
            if rt.requests or self.busy(key) or any(tab.runtime is rt and tab.writes
                                                     for tab in self.sessions.values()):
                return 'busy'
        if active or key in self.maintenance:
            return 'busy'
        # 复用正式提交的短操作、单条占用与全局互斥规则，不跨 await 持有预检占用。
        try:
            with root.jobs.reserve('project.update', '项目正在维护', name):
                return None
        except ApiError as exc:
            if exc.code != 'JOB_ACTIVE':
                raise
            return 'busy'

    @asynccontextmanager
    async def maintain(self, value: str, method: str):
        """仅新维护操作需要解析当前目录。回执查询不得重新占用已删除或改名的项目。"""
        root = self.root
        manager = root.project_manager
        target, _ = await root.run_sync(manager.catalog.resolve, value, '', write=False)
        if not manager.valid_directory(target):
            raise ApiError(400, 'BAD_NAME', '项目名称无效')
        key = self.key(target)
        await self.collect()
        kind = ('project.delete' if method == 'DELETE' else
                'project.rename' if method == 'PATCH' else 'project.update')
        with root.jobs.reserve(kind, '项目正在维护', target):
            pass
        if key in self.maintenance or key in self.runtimes:
            raise ApiError(409, 'PROJECT_BUSY', '项目仍在使用，请先关闭对应标签')
        self.maintenance.add(key)
        try:
            yield
        finally:
            self.maintenance.discard(key)

    async def models_changed(self) -> None:
        """Refresh idle projects and invalidate previews before acknowledging a model change."""
        self.model_revision += 1
        revision = self.model_revision
        for key, rt in list(self.runtimes.items()):
            if self.runtimes.get(key) is not rt or not rt.db or self.busy(key):
                continue
            if any(project == key and kind != 'draft' for project, kind in self.root.jobs._singles):
                continue
            rt.requests += 1
            try:
                await rt.db_call(rt.refresh_translator)
                rt.model_revision = revision
            finally:
                rt.requests -= 1

    async def _sweep(self):
        while True:
            await asyncio.sleep(30)
            await self.collect()

    async def collect(self, *, shutdown: bool = False) -> None:
        """Expire abandoned tabs, retaining connections while jobs still reference them."""
        now = time.monotonic()
        for sid, tab in list(self.sessions.items()):
            if shutdown or (tab.expires < now and not tab.writes):
                del self.sessions[sid]
                tab.runtime._prompt_tickets.pop(sid, None)
        for key, rt in list(self.runtimes.items()):
            if rt.requests or any(t.runtime is rt for t in self.sessions.values()):
                continue
            if not shutdown and self.busy(key):
                continue
            if self.runtimes.get(key) is rt:
                del self.runtimes[key]
                self.maintenance.add(key)
                try:
                    await self.root.run_sync(rt.dispose)
                finally:
                    self.maintenance.discard(key)

    async def stop(self) -> None:
        """Drain the idle timer and release tab references on service exit."""
        if self._timer:
            self._timer.cancel()
            await asyncio.gather(self._timer, return_exceptions=True)
        await self.collect(shutdown=True)

    async def open(self, name: str, remote: bool, expected: str, generation: int | None = None) -> dict:
        """Acquire an independently addressable tab without switching another client."""
        pm = self.root.project_manager
        if not pm.valid_directory(name):
            raise ApiError(400, 'BAD_NAME', '项目名称无效')
        key = self.key(name)
        async with self.lock_for(name):
            if key in self.maintenance or self.root._relocation_lock.locked():
                raise ApiError(409, 'PROJECT_BUSY', '项目正在维护')
            rt = self.runtimes.get(key)
            if rt and rt.workspace_id in pm.catalog.duplicates:
                raise ApiError(409, 'DUPLICATE_PROJECT', '项目标识重复，请重新导入副本')
            if rt is None:
                with self.root.jobs.reserve('workspace.open', '打开项目', name):
                    rt = ProjectState(self.root, name)
                    rt.requests += 1
                    self.runtimes[key] = rt
                    try:
                        if pm.catalog is None:
                            # 独立运行时未经过 HTTP 启动恢复，也由目录服务校验及迁移旧库。
                            from .project_catalog import ProjectCatalog
                            async with self.root._settings_lock:
                                if pm.catalog is None:
                                    pm.catalog = await self.root.run_sync(ProjectCatalog, self.root.app_db, pm)
                        await self.root.run_sync(rt.connect)
                        if any(other is not rt and other.workspace_id == rt.workspace_id
                               for other in self.runtimes.values()):
                            raise ApiError(409, 'DUPLICATE_PROJECT', '项目标识重复，请重新导入副本')
                    except BaseException:
                        self.runtimes.pop(key, None)
                        if rt.db:
                            await self.root.run_sync(rt.dispose)
                        raise
                    finally:
                        rt.requests -= 1
            if ((expected and expected != rt.workspace_id)
                    or (generation is not None and generation != rt.generation)):
                await self.collect()
                raise ApiError(409, 'SCOPE_CHANGED', '项目已更换')
            sid = uuid.uuid4().hex
            self.sessions[sid] = tab = Tab(rt, remote)
            if self._timer is None or self._timer.done():
                self._timer = asyncio.create_task(self._sweep())
            return tab.describe(sid)

    def lookup(self, sid: str, remote: bool) -> Tab:
        """Validate scope and expiration, including sessions superseded by handoff."""
        tab = self.sessions.get(sid)
        now = time.monotonic()
        if not tab or tab.remote != remote or tab.expires < now:
            raise ApiError(409, 'STALE_SESSION', '项目会话已失效，请重新打开')
        tab.expires = now + _TTL
        if tab.pending_until <= now:
            tab.ticket = tab.view = ''
        return tab

    @asynccontextmanager
    async def use(self, sid: str, remote: bool, write: bool, *, prompts: bool = True,
                  refresh_model: bool = False, cancelling: bool = False):
        """Pin one runtime through all awaited work and propagate its prompt snapshot."""
        from llm_client import bind_request_context
        tab = self.lookup(sid, remote)
        if write and tab.ticket:
            raise ApiError(409, 'MOVING', '标签正在移动')
        rt = tab.runtime
        if write and not cancelling and rt.workspace_id in rt.project_manager.catalog.duplicates:
            raise ApiError(409, 'DUPLICATE_PROJECT', '项目标识重复，请重新导入副本')
        rt.requests += 1
        tab.writes += int(write)
        token = binding.set((rt.current_project, rt.workspace_id, rt.generation))
        request_token = _request_sid.set(sid)
        try:
            context = dict(project_id=rt.workspace_id, generation=rt.generation)
            if ((prompts or refresh_model) and rt.model_revision != self.model_revision and rt.requests == 1
                    and not self.busy(self.key(rt.current_project))):
                revision = self.model_revision
                await rt.db_call(rt.refresh_translator)
                rt.model_revision = revision
            with bind_selection(rt):
                if prompts:
                    import prompt_store
                    from services.translation_targets import from_db
                    try:
                        context.update(await rt.db_call(prompt_store.request_snapshot, rt.db))
                    except ValueError as exc:
                        # 只在失败后复核语言，保留模型准入的原始快照边界。
                        try:
                            await rt.db_call(from_db, rt.db)
                        except ValueError as target:
                            raise ApiError(409, 'BAD_TARGET', '项目或语言已变化，请打开原项目并核对语言') from target
                        raise ApiError(409, 'BAD_PROMPTS', '项目提示词配置无效，请先修复后再运行') from exc
                with bind_request_context(extra=context):
                    yield rt
        finally:
            _request_sid.reset(request_token)
            binding.reset(token)
            rt.requests -= 1
            tab.writes -= int(write)


def _needs_snapshot(rest: list[str], method: str) -> bool:
    # 读请求不启动模型。跨项目导入候选在业务接口独立校验目标语言。
    if method in ('GET', 'HEAD', 'OPTIONS'):
        return False
    if rest[:1] == ['drafts'] or rest in (['names', 'language'], ['names', 'language', 'confirm-target']):
        return False
    # 编辑与重置在项目锁内重新读覆盖并比对版本，预览与模型确认仍需严格快照。
    if rest[:1] == ['prompts'] and (method == 'PUT' or rest[-1] == 'reset'):
        return False
    return True


class OpenTab(BaseModel):
    name: str = ''
    project_id: str = ''
    generation: int | None = Field(default=None, ge=1)


class Move(BaseModel):
    view: str = Field(default='', max_length=2_000_000)


class Claim(BaseModel):
    token: str = Field(min_length=32, max_length=100)


def _remote(request: Request) -> bool:
    return bool(request.scope.get('rt_lan'))


def _issue_cookie(response: Response, sid: str, tab: Tab):
    response.set_cookie('rt-tab', tab.secret, httponly=True, samesite='strict', secure=tab.remote,
                        path='/api/sessions/' + sid)
    response.headers['Cache-Control'] = 'no-store'


def _clear_cookie(response: Response, sid: str, remote: bool):
    response.delete_cookie('rt-tab', path='/api/sessions/' + sid, secure=remote,
                           httponly=True, samesite='strict')


@router.post('/sessions')
async def open_tab(body: OpenTab, request: Request, response: Response, state: AppState = Depends(get_state)):
    ws = state.workspaces
    name = body.name
    if not name and body.project_id:
        catalog = state.project_manager.catalog
        name, identity = await state.run_sync(catalog.resolve, body.project_id, '', write=False)
        if identity != body.project_id:
            raise ApiError(409, 'SCOPE_CHANGED', '项目已更换')
    info = await ws.open(name, _remote(request), body.project_id, body.generation)
    from .api.session import _project_update_status
    tab = ws.sessions[info['sid']]
    try:
        info.update(await _project_update_status(tab.runtime))
    except BaseException:
        ws.sessions.pop(info['sid'], None)
        await ws.collect()
        raise
    _issue_cookie(response, info['sid'], ws.sessions[info['sid']])
    return info


@router.delete('/sessions/{sid}')
async def close_tab(sid: str, request: Request, response: Response, state: AppState = Depends(get_state)):
    ws = state.workspaces
    if sid in ws.sessions:
        tab = ws.lookup(sid, _remote(request))
        if tab.writes or tab.ticket:
            raise ApiError(409, 'PROJECT_BUSY', '请等待操作完成')
        del ws.sessions[sid]
        tab.runtime._prompt_tickets.pop(sid, None)
    _clear_cookie(response, sid, _remote(request))
    await ws.collect()
    return {'closed': True}


@router.post('/sessions/{sid}/renew')
async def renew(sid: str, request: Request, state: AppState = Depends(get_state)):
    from .api.session import _project_update_status
    async with state.workspaces.use(sid, _remote(request), False, prompts=False) as rt:
        return dict(state.workspaces.lookup(sid, _remote(request)).describe(sid),
                    **await _project_update_status(rt))


from . import workspace_transfers as handoff


@router.post('/sessions/{sid}/transfer')
async def prepare_transfer(sid: str, request: Request, response: Response,
                           state: AppState = Depends(get_state),
                           move: handoff.Destination | Move | None = None):
    response.headers['Cache-Control'] = 'no-store'
    return await handoff.prepare(state.workspaces, sid, _remote(request), move.view if move else '',
                                 getattr(move, 'target', ''), _TRANSFER_TTL,
                                 permits=request.app.state.upload_permits)


@router.post('/sessions/{sid}/abort')
async def abort_transfer(sid: str, request: Request, state: AppState = Depends(get_state),
                         body: handoff.Abort | None = None):
    return await handoff.abort(state.workspaces, sid, _remote(request), body)


@router.get('/transfers/{key}')
async def transfer_status(key: str, request: Request, response: Response, state: AppState = Depends(get_state)):
    response.headers['Cache-Control'] = 'no-store'
    return await handoff.status(state.workspaces, key, _remote(request))


@router.post('/transfers/preview')
async def preview(body: Claim, request: Request, response: Response, state: AppState = Depends(get_state)):
    response.headers['Cache-Control'] = 'no-store'
    return await handoff.preview(state.workspaces, _remote(request), body.token)


@router.post('/transfers/{key}/claim')
async def claim_preview(key: str, body: handoff.Ticket, request: Request, response: Response,
                        state: AppState = Depends(get_state)):
    response.headers['Cache-Control'] = 'no-store'
    return await handoff.preview(state.workspaces, _remote(request), body.token,
                                 key, body.target, body.proof)


async def _claim_session(request, response, state, **options):
    old, tab, result = await handoff.commit(state.workspaces, _remote(request), **options)
    if old:
        _clear_cookie(response, old, tab.remote)
    _issue_cookie(response, result['sid'], tab)
    return result


@router.post('/transfers/claim')
async def claim(body: Claim, request: Request, response: Response, state: AppState = Depends(get_state)):
    return await _claim_session(request, response, state, token=body.token)


@router.post('/transfers/{key}/commit')
async def commit_transfer(key: str, body: handoff.Proof, request: Request, response: Response,
                          state: AppState = Depends(get_state)):
    return await _claim_session(request, response, state, key=key, proof=body.proof)


@router.post('/transfers/{key}/recover')
async def recover_transfer(key: str, body: handoff.Proof, request: Request, response: Response,
                           state: AppState = Depends(get_state)):
    return await _claim_session(request, response, state, key=key, proof=body.proof, recover=True)


async def resume_from_home(job_id: str, request: Request, state: AppState = Depends(get_state)):
    """Resolve the durable owner and check its generation before resuming."""
    from .api.jobs import resume_job
    job = await state.run_sync(state.app_db.get_job, job_id)
    if not job:
        raise ApiError(404, 'JOB_NOT_FOUND', '任务不存在或已被清理')
    if (job['owner_kind'] != 'project' or not job['project_id'] or not job['project']
            or not job['generation']):
        raise ApiError(409, 'SCOPE_CHANGED', '项目已变化，请打开原项目并核对范围')
    ws = state.workspaces
    remote = _remote(request)
    session = await ws.open(job['project'], remote, job['project_id'], job['generation'])
    sid = session['sid']
    try:
        async with ws.use(sid, remote, True) as rt:
            return await resume_job(job_id, rt)
    finally:
        ws.sessions.pop(sid, None)
        await ws.collect()


def _draft_path(parts: list[str]) -> str:
    if parts == ['drafts'] or (len(parts) == 2 and parts[0] == 'drafts'
                               and parts[1] not in ('', '.', '..')):
        return '/api/' + '/'.join(parts)
    raise ApiError(404, 'NOT_FOUND', '接口不存在')


class WorkspaceMiddleware:
    """Resolve explicit project routes before parsing bodies or acquiring DB resources."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get('path', '')
        if scope['type'] != 'http' or not path.startswith('/api/'):
            return await self.app(scope, receive, send)
        root = getattr(scope['app'].state, 'app_state', None)
        if not root or not hasattr(root, 'workspaces'):
            return await self.app(scope, receive, send)
        conn = HTTPConnection(scope)
        write = scope['method'] not in ('GET', 'HEAD', 'OPTIONS')
        ws = root.workspaces
        remote = bool(scope.get('rt_lan'))
        relative = path[5:]
        started = False

        async def respond(message):
            nonlocal started
            if message['type'] == 'http.response.start':
                started = True
                if relative.startswith(('sessions', 'home/', 'transfers/', 'bootstrap')):
                    if not any(k == b'cache-control' for k, _ in message['headers']):
                        message['headers'].append((b'cache-control', b'no-store'))
                if (write and message['status'] < 300 and
                        (relative == 'configs' or relative.startswith('configs/') and
                         not (scope['method'] == 'POST' and relative in ('configs/test', 'configs/models')))):
                    await ws.models_changed()
            await send(message)

        try:
            if relative.startswith(('sessions', 'home/', 'transfers/', 'quota/', 'prompts', 'bootstrap', 'jobs/')):
                origin = conn.headers.get('origin')
                if (conn.headers.get('sec-fetch-site') == 'cross-site' or
                        (origin and origin != str(conn.base_url).rstrip('/'))):
                    raise ApiError(403, 'BAD_ORIGIN', '请从应用页面操作')
            parts = relative.split('/')
            if parts[0] in ('drafts', 'current', 'session'):
                raise ApiError(404, 'CLIENT_UPGRADE_REQUIRED',
                               '请升级客户端。GET /api/projects 获取 project_id 和 generation，'
                               'POST /api/sessions 创建会话，保留 Cookie 并使用 /api/sessions/{sid}/… 。'
                               '主页草稿使用 /api/home/drafts。')
            if relative.startswith('sessions/'):
                _, sid, *rest = parts
                tab = ws.sessions.get(sid)
                if tab and conn.cookies.get('rt-tab') != tab.secret:
                    raise ApiError(409, 'STALE_SESSION', '项目会话已失效，请重新打开')
                tail = '/'.join(rest)
                if tail.endswith('/failed-batches/retry'):
                    raise ApiError(404, 'NOT_FOUND', '接口不存在')
                if (tail not in ('renew', 'transfer', 'abort')
                        and not (not rest and scope['method'] == 'DELETE')):
                    nested = dict(scope, rt_sid=sid, rt_tab=tab)
                    if rest and rest[0] == 'drafts':
                        nested['path'] = _draft_path(rest)
                    cancelling = (scope['method'] == 'POST' and len(rest) == 3
                                  and rest[0] == 'jobs' and rest[2] == 'cancel')
                    need_prompts = not cancelling and _needs_snapshot(rest, scope['method'])
                    async with ws.use(sid, remote, write, prompts=need_prompts, cancelling=cancelling,
                                      refresh_model=not rest or tail in ('model-binding', 'translate-options')) as rt:
                        nested['rt_state'] = rt
                        return await self.app(nested, receive, respond)
            if relative.startswith('home/'):
                home_path = _draft_path(parts[1:])
                return await self.app(dict(scope, path=home_path, rt_state=ProjectState(root)), receive, respond)
            if len(parts) == 8 and parts[0] == 'jobs' and parts[2] == 'questions' and parts[4:6] == ['embedded', 'rows']:
                # A home review may outlive its tab. Scheduled reviews resolve their
                # own runtime in _review_runtime, with no fallback to another project.
                job = root.jobs.get(parts[1])
                rt = ws.runtimes.get(ws.key(job.owner.project)) if job and job.owner.project else None
                if not rt or (rt.workspace_id, rt.generation) != (job.owner.project_id, job.owner.generation):
                    return await self.app(dict(scope, rt_state=ProjectState(root)), receive, respond)
                rt.requests += 1
                try:
                    return await self.app(dict(scope, rt_state=rt), receive, respond)
                finally:
                    rt.requests -= 1
            if parts[0] == 'prompts':
                from llm_client import bind_request_context
                from prompt_store import get_global_overrides
                with bind_request_context(extra={'prompt_layers': ({}, get_global_overrides())}):
                    return await self.app(dict(scope, rt_state=ProjectState(root)), receive, respond)
            if write and len(parts) >= 2 and parts[0] == 'projects' and (
                    (len(parts) == 2 and scope['method'] in ('DELETE', 'PATCH')) or
                    (len(parts) == 3 and parts[2] in ('update', 'update-zip'))):
                guard = ws.maintain(parts[1], scope['method'])
                if ('x-operation-id' in conn.headers and
                        conn.headers.get('content-type', '').partition(';')[0].strip().lower() != 'multipart/form-data'):
                    # OperationMiddleware verifies origin, owner, target path, query and body first.
                    return await self.app(dict(scope, rt_maintenance=guard), receive, respond)
                async with guard:
                    return await self.app(scope, receive, respond)
            if write and conn.headers.get('content-type', '').startswith('multipart/form-data'):
                if root._relocation_lock.locked():
                    raise ApiError(409, 'PROJECT_BUSY', '数据目录正在迁移')
                ws.uploads += 1
                try:
                    return await self.app(scope, receive, respond)
                finally:
                    ws.uploads -= 1
            return await self.app(scope, receive, respond)
        except ApiError as exc:
            if started:
                raise
            response = JSONResponse({'error': {'code': exc.code, 'message': exc.message}},
                                    status_code=exc.status, headers={'X-Error-ID': uuid.uuid4().hex})
            await response(scope, receive, send)
