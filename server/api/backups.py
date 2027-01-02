"""原游戏备份管理，和项目包导入/导出分离。"""
import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel

from .. import originals
from ..deps import get_state
from ..errors import ApiError
from ..state import AppState
from ..tasks.scheduled_local import start_backup_verify
from .preferences import preferences
from .projects import _save_upload

router = APIRouter(prefix='/backups', tags=['backups'])


@router.get('')
async def listing(state: AppState = Depends(get_state)):
    return await state.run_sync(originals.inventory, state, preferences(state))


class Source(BaseModel):
    game_dir: str
    version: str = ''


@router.post('/estimate')
async def estimate(req: Source, state: AppState = Depends(get_state)):
    custom = preferences(state).directory
    try:
        size = await state.run_sync(originals.estimate, req.game_dir, originals.folder(state, custom))
        return {'size': size, 'free': shutil.disk_usage(custom or state.root).free}
    except (OSError, ValueError) as e:
        raise ApiError(400, 'BAD_SOURCE', str(e)) from e


@router.post('/{key}/verify')
async def verify(key: str, state: AppState = Depends(get_state)):
    return start_backup_verify(state, key)


class Removal(BaseModel):
    ids: list[str]
    confirm_linked: bool = False


@router.post('/delete')
async def delete(req: Removal, state: AppState = Depends(get_state)):
    if state.app_db.list_jobs(active_only=True):
        raise ApiError(409, 'BUSY', '请等待正在运行的任务完成后再清理')
    with state.jobs.reserve('backup.delete', '清理备份', code='BUSY'):
        return await _delete_backups(req, state)


async def _delete_backups(req: Removal, state: AppState) -> dict:
    data = await listing(state)
    if not req.confirm_linked and (data['unreadable'] or any(
        r['id'] in req.ids and (r['current'] or r['history']) for r in data['items']
    )):
        raise ApiError(409, 'LINKED', '关联状态发生变化，请刷新后确认删除')
    try:
        await state.run_sync(originals.remove, state, req.ids)
    except (OSError, ValueError) as e:
        raise ApiError(400, 'DELETE_FAILED', str(e)) from e
    return {'ok': True}


@router.post('/attach/{name}')
async def attach(name: str, game_dir: str = Form(''), version: str = Form(''),
                 file: UploadFile | None = File(None), state: AppState = Depends(get_state)):
    """老项目补备份，仅更改关联，不重建项目。"""
    def check_project():
        if not state.project_manager.project_exists(name):
            raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {name}')

    check_project()
    if not game_dir and not file:
        raise ApiError(400, 'NO_SOURCE', '请提供原游戏目录或 ZIP')
    work = Path(tempfile.mkdtemp(dir=state.temp_dir))
    try:
        if file:
            await _save_upload(file, work / 'input.zip')
            check_project()
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise

    async def body(job):
        from services.project_creation import extract_game_zip
        try:
            source = game_dir
            if file:
                job.emit_progress(0, '正在解压原游戏包...')
                from services.transfer_progress import subprogress
                source = await state.run_sync(
                    extract_game_zip, work / 'input.zip', work / 'game-input',
                    check=job.check_cancelled, byte_progress=subprogress(job.emit_progress, 0., .2),
                    label='正在解压原游戏包')
            job.emit_progress(.2 if file else 0, '正在检查原游戏目录...')
            key = await state.run_sync(originals.archive, state, source, name,
                                       preferences(state).directory, job,
                                       version or (Path(file.filename or 'ZIP').stem if file else ''),
                                       start=.2 if file else 0, end=.95)
            def bind():
                job.check_cancelled()
                db = state.project_manager.open_project(name)
                if not db:
                    raise ValueError('项目不存在')
                try:
                    job.check_cancelled()
                    originals.link(db, key)
                finally:
                    db.close()
            job.emit_progress(.95, '正在关联原游戏备份...')
            await state.run_sync(bind)
            job.emit_progress(1, '已关联原游戏备份')
            return {'id': key}
        finally:
            await state.run_sync(shutil.rmtree, work, True)
    try:
        return {'job_id': state.jobs.create('backup.attach', f'备份原游戏 {name}', {'name': name}, body).id}
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise
