import os
import tempfile
import zipfile
from pathlib import Path
from services.transfer_progress import ByteProgress, counted, subprogress
from db.snapshot import clone_sqlite_readonly
from ..errors import ApiError
from ..state import AppState


def _exports_dir(state: AppState, name: str = '') -> Path:
    """导出目录（随数据根）。传 name 时按项目分目录：exports/{name}/

    name 来自路由参数，先做字符白名单校验（与 ProjectManager.project_dir
    一致），防目录穿越（如 '..\\config'）；非法名直接抛 400。
    """
    d = Path(state.root) / 'exports'
    if name:
        safe = ''.join(c for c in name if c.isalnum() or c in '._- ').strip()
        if safe != name or safe in ('.', '..'):
            raise ApiError(400, 'BAD_NAME',
                           '项目名仅支持中文、英文、数字、空格及点、下划线、连字符，'
                           '请修改后重试')
        d = d / name
    d.mkdir(parents=True, exist_ok=True)
    return d


async def start_export_zip(state, name: str):
    """导出项目包任务（state 可为 AppState 或项目运行时，name 为目标项目）"""
    if not state.project_manager.project_exists(name):
        raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {name}')

    async def body(job):
        project_dir = state.project_manager.project_dir(name)
        db_file = project_dir / 'project.db'
        if not db_file.exists():
            raise RuntimeError('项目数据库不存在')

        export_path = _exports_dir(state, name) / f'{name}-project.zip'
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_project = Path(temp_dir) / name
            temp_project.mkdir()
            job.check_cancelled()
            job.emit_progress(0., '正在备份项目数据...')
            pages = subprogress(job.emit_progress, 0., .1)

            def backup(done, total):
                job.check_cancelled()
                counted(pages, '正在备份项目数据', done, total)

            await state.run_sync(clone_sqlite_readonly, db_file, temp_project / 'project.db', backup)
            game_dir = project_dir / 'game'
            if game_dir.exists():
                from services.game_pipeline import copy_game_files
                job.emit_progress(.1, '正在统计游戏文件...')
                stats = dict(current=0, total=0, done=False)

                def copy():
                    copy_game_files(game_dir, temp_project / 'game', stats,
                                    subprogress(job.emit_progress, .1, .5), check=job.check_cancelled)

                await state.run_sync(copy)
                job.emit_progress(.5, f"已复制 {stats['current']} 个游戏文件")
            else:
                job.emit_log('项目中没有游戏目录，仅打包项目数据库')

            def pack():
                files = [Path(root) / f for root, _, names in os.walk(temp_project) for f in names]
                meter = ByteProgress(subprogress(job.emit_progress, .5, .98), '正在打包项目',
                                     sum(p.stat().st_size for p in files))
                with zipfile.ZipFile(staged, 'w', zipfile.ZIP_DEFLATED) as zf:
                    for path in files:
                        job.check_cancelled()
                        info = zipfile.ZipInfo.from_file(path, path.relative_to(temp_dir))
                        info.compress_type = zf.compression
                        with path.open('rb') as src, zf.open(info, 'w') as dst:
                            meter.copy(src, dst, job.check_cancelled)
                meter.finish()
                return len(files)

            job.check_cancelled()
            with tempfile.TemporaryDirectory(dir=export_path.parent) as staging:
                staged = Path(staging) / export_path.name
                packed = await state.run_sync(pack)
                job.check_cancelled()
                staged.replace(export_path)

        job.emit_progress(1.0, f'项目包导出成功，已打包 {packed} 个文件')
        return {'file': export_path.name, 'path': str(export_path)}

    job = state.jobs.create('project.export-zip', f'导出项目包 {name}', {'_project': name}, body,
                            exclusive=True)
    return {'job_id': job.id}
