import asyncio
import shutil
import tempfile
import zipfile
from pathlib import Path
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
        from ..jobs import JobCancelled
        project_dir = state.project_manager.project_dir(name)
        db_file = project_dir / 'project.db'
        if not db_file.exists():
            raise RuntimeError('项目数据库不存在')

        export_path = _exports_dir(state, name) / f'{name}-project.zip'
        copy_task = None  # 后台复制任务句柄（except 分支要消费其异常）

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_project = Path(temp_dir) / name
                temp_project.mkdir()

                job.check_cancelled()
                job.emit_progress(0.1, '正在备份项目数据...')
                await state.run_sync(
                    clone_sqlite_readonly, db_file, temp_project / 'project.db')

                game_dir = project_dir / 'game'
                if game_dir.exists():
                    job.emit_progress(0.1, '正在统计游戏文件...')
                    copy_progress = {'current': 0, 'total': 0, 'done': False}

                    def _copy_game():
                        try:
                            total = sum(1 for _ in game_dir.rglob('*') if _.is_file())
                            copy_progress['total'] = total
                            job.emit_progress(0.1, f'正在复制游戏文件... (0/{total})')
                            for root, dirs, files in __import__('os').walk(game_dir):
                                rel = Path(root).relative_to(game_dir)
                                dst = temp_project / 'game' / rel
                                dst.mkdir(parents=True, exist_ok=True)
                                for f in files:
                                    job.check_cancelled()
                                    shutil.copy2(Path(root) / f, dst / f)
                                    copy_progress['current'] += 1
                        finally:
                            copy_progress['done'] = True

                    copy_task = asyncio.create_task(state.run_sync(_copy_game))
                    while not copy_progress['done']:
                        job.check_cancelled()
                        total, current = copy_progress['total'], copy_progress['current']
                        if total > 0:
                            job.emit_progress(0.1 + (current / total) * 0.4,
                                              f'正在复制游戏文件... ({current}/{total})')
                        await asyncio.sleep(0.3)
                    await copy_task
                    job.emit_progress(0.5, f"已复制 {copy_progress['current']} 个游戏文件")
                else:
                    job.emit_log('项目中没有游戏目录，仅打包项目数据库')

                job.check_cancelled()
                job.emit_progress(0.6, '正在打包项目...')

                def _create_zip():
                    all_files = []
                    for root, dirs, files in __import__('os').walk(temp_project):
                        for f in files:
                            all_files.append(
                                (Path(root) / f, Path(root).relative_to(temp_dir)))
                    total = len(all_files) or 1
                    with zipfile.ZipFile(staged, 'w', zipfile.ZIP_DEFLATED) as zf:
                        for i, (file_path, arc_dir) in enumerate(all_files, 1):
                            job.check_cancelled()
                            zf.write(file_path, arc_dir / file_path.name)
                            if i % 10 == 0 or i == total:
                                job.emit_progress(
                                    0.6 + (i / total) * 0.38,
                                    f'正在打包项目... ({i}/{total})')
                    return len(all_files)

                with tempfile.TemporaryDirectory(dir=export_path.parent) as staging:
                    staged = Path(staging) / export_path.name
                    packed = await state.run_sync(_create_zip)
                    job.check_cancelled()
                    staged.replace(export_path)
        except JobCancelled:
            # 后台复制任务可能因临时目录已清理而失败：消费其异常，
            # 避免 'Task exception was never retrieved' 噪音
            if copy_task is not None and not copy_task.cancelled():
                try:
                    await copy_task
                except Exception:
                    pass
            raise

        job.emit_progress(1.0, f'项目包导出成功，已打包 {packed} 个文件')
        return {'file': export_path.name, 'path': str(export_path)}

    job = state.jobs.create('project.export-zip', f'导出项目包 {name}', {'_project': name}, body,
                            exclusive=True)
    return {'job_id': job.id}
