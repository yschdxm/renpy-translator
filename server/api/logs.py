"""日志 API：持久化应用日志与兼容旧客户端的内存缓冲"""
import io
import json
import platform
import zipfile
from collections import deque
from typing import Literal

from fastapi.responses import Response

from ..version import app_version

from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends

from ..deps import get_state
from ..errors import ApiError
from ..local_access import local_only
from ..state import AppState

router = APIRouter(tags=['logs'], dependencies=[Depends(local_only)])


@router.get('/logs')
async def get_logs(limit: int = 200, panel: str = '',
                   state: AppState = Depends(get_state)):
    # 翻译工作线程在 append，事件循环线程 list() 迭代偶发
    # 'deque mutated during iteration'；抓到 RuntimeError 重试取快照即可
    for _ in range(3):
        try:
            entries = list(state.log_buffer)
            break
        except RuntimeError:
            continue
    else:
        entries = []
    if panel:
        entries = [e for e in entries if e['panel'] == panel]
    return entries[-limit:]


@router.get('/logs/history', include_in_schema=False)
async def history(response: Response, cursor: str = '', state: AppState = Depends(get_state)) -> dict:
    response.headers['Cache-Control'] = 'no-store'
    try:
        return await state.run_sync(state.logger.history, cursor)
    except OSError as exc:
        raise ApiError(503, 'LOG_UNAVAILABLE', '日志加载失败') from exc


class Retention(BaseModel):
    days: int = Field(strict=True, ge=1, le=3650)


@router.put('/logs/retention', include_in_schema=False)
async def retention(req: Retention, state: AppState = Depends(get_state)) -> dict:
    def save():
        state.app_db.set_setting('log_retention_days', str(req.days))
        state.logger.set_retention(req.days)
        return state.logger.status()

    return await state.db_call(save)


class ClientFault(BaseModel):
    id: str = Field(pattern='^[a-f0-9]{12}$')
    source: Literal['vue', 'window', 'promise', 'boot']
    type: str = Field(pattern=r'^\w{1,60}$')
    frame: str = Field(default='', pattern=r'^[\w.:-]{0,160}$')


@router.post('/logs/client')
async def client_fault(fault: ClientFault, state: AppState = Depends(get_state)):
    from logger import begin_trace, end_trace
    token = begin_trace(fault.id)
    try:
        state.logger.error(f'{fault.source} {fault.type} {fault.frame}', panel='web',
                           event=f'client.{fault.source} {fault.type}')
    finally:
        end_trace(token)
    return {'id': fault.id}


@router.get('/logs/status', include_in_schema=False)
async def log_status(state: AppState = Depends(get_state)):
    return state.logger.status()


@router.put('/logs/verbose', include_in_schema=False)
async def set_verbose(enabled: bool, state: AppState = Depends(get_state)):
    state.logger.set_verbose(enabled)
    return state.logger.status()


def build_report(logger):
    """仅导出结构化诊断字段，绝不复制日志文件、数据库或自由文本。"""
    errors = deque(maxlen=100)
    folder = logger.status()['path']
    if folder:
        from pathlib import Path
        from datetime import date, timedelta
        cutoff = str(date.today() - timedelta(days=logger.retention_days - 1))
        for name in [*logger.file_handler.archives(), 'app.log']:
            try:
                with (Path(folder) / name).open(encoding='utf-8', errors='replace') as stream:
                    for line in stream:
                        try:
                            row = json.loads(line)
                        except ValueError:
                            continue
                        if not isinstance(row, dict) or row.get('level') not in ('ERROR', 'CRITICAL'):
                            continue
                        if str(row.get('time', cutoff))[:10] < cutoff:
                            continue
                        errors.append({key: row[key] for key in (
                            'time', 'level', 'id', 'module', 'frames', 'exception', 'event'
                        ) if key in row})
            except OSError:
                continue
    data = dict(version=app_version(), system=platform.system(), python=platform.python_version(),
                production=logger.production, errors=list(errors))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('diagnostics.json', json.dumps(data, ensure_ascii=False, indent=2))
    return buffer.getvalue()


@router.get('/logs/report', include_in_schema=False)
async def export_report(state: AppState = Depends(get_state)):
    return Response(await state.run_sync(build_report, state.logger), media_type='application/zip',
                    headers={'Content-Disposition': 'attachment; filename="diagnostics.zip"',
                             'Cache-Control': 'no-store'})
