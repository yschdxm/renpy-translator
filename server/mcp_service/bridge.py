"""ASGI 自调用桥：MCP 工具经 httpx ASGITransport 调本应用的 /api/* 路由。

保留 FastAPI 依赖注入（require_project 等守卫）、Pydantic 校验与
ApiError 错误信封——与 WebUI 走完全相同的链路，不直接 import handler。
"""
from __future__ import annotations

import hashlib
import json
import re
from contextvars import ContextVar
from typing import Any

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from ..errors import ApiError


connection: ContextVar[str | None] = ContextVar('mcp_connection', default=None)


class ApiBridgeError(Exception):
    """REST 调用失败：携带状态码与错误信封"""

    def __init__(self, status: int, code: str, message: str, detail: str = '') -> None:
        super().__init__(f'[{code}] {message}')
        self.status = status
        self.code = code
        self.message = message
        self.detail = detail


def _parse_error(status: int, body: Any) -> ApiBridgeError:
    if isinstance(body, dict) and isinstance(body.get('error'), dict):
        err = body['error']
        return ApiBridgeError(status, str(err.get('code', 'ERROR')),
                              str(err.get('message', '')), str(err.get('detail', '')))
    text = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)
    return ApiBridgeError(status, 'HTTP_ERROR', f'HTTP {status}: {text[:500]}')


async def release_connection(state, owner):
    """Only detach the view. A registered background job keeps its own lifetime."""
    if owner:
        ws = state.workspaces
        for sid, tab in list(ws.sessions.items()):
            if tab.mcp == owner:
                del ws.sessions[sid]
        await ws.collect()


def renew_waiting_project(state, job: dict) -> None:
    """等待全局任务不携带 sid。仅续租本连接已打开的同一项目、同一代次。"""
    owner = connection.get()
    if not owner or job.get('owner_kind') != 'project' or not job.get('project_id'):
        return
    ws = state.workspaces
    for sid, tab in ws.sessions.items():
        if (tab.mcp != owner or tab.remote or tab.runtime.workspace_id != job['project_id']
                or tab.runtime.generation != job.get('generation')):
            continue
        try:
            ws.lookup(sid, False)
        except ApiError as exc:
            if exc.code != 'STALE_SESSION':
                raise


def _scope(app: FastAPI, client: AsyncClient, path: str, operation_id: str | None) -> None:
    """A transport may own multiple handles. Never infer one from the last call."""
    owner = connection.get()
    if path == '/api/sessions' and not owner:
        raise ApiBridgeError(409, 'NO_SESSION', '请重新连接')
    if path.startswith('/api/sessions/'):
        sid = path.split('/')[3]
        tab = app.state.app_state.workspaces.sessions.get(sid)
        if not owner or not tab or tab.mcp != owner:
            raise ApiBridgeError(409, 'STALE_SESSION', '项目会话已失效，请重新打开')
        client.cookies.set('rt-tab', tab.secret, path='/api/sessions/' + sid)
    if operation_id is not None:
        if not owner or not re.fullmatch('[0-9a-f]{32}', operation_id):
            raise ApiBridgeError(400, 'BAD_OPERATION', '操作编号无效')
        client.cookies.set('rt-operations', hashlib.sha256(('mcp:' + owner).encode()).hexdigest())
        client.headers['X-Operation-ID'] = operation_id


async def api_call(app: FastAPI, method: str, path: str, *,
                   params: dict[str, Any] | None = None,
                   json_body: Any = None, operation_id: str | None = None) -> Any:
    """调本应用路由，返回解析后的 JSON（或非 JSON 时的文本）。

    status>=400 → 抛 ApiBridgeError。
    """
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url='http://mcp-bridge',
                           timeout=300.0) as client:
        _scope(app, client, path, operation_id)
        resp = await client.request(method.upper(), path,
                                    params=params, json=json_body)
    text = resp.text
    body: Any
    try:
        body = resp.json() if text else None
    except ValueError:
        body = text
    if resp.status_code >= 400:
        raise _parse_error(resp.status_code, body)
    if path == '/api/sessions':
        app.state.app_state.workspaces.sessions[body['sid']].mcp = connection.get()
    return body


def public_base_url(app: FastAPI) -> str:
    """对外可达的本机基址（Agent 同机访问用）"""
    import os
    port = os.environ.get('PORT', '7861')
    return f'http://127.0.0.1:{port}'
