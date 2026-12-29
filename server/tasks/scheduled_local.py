"""指定项目的本地任务。启动时不构造翻译器，也不借用前台连接。"""
from typing import TYPE_CHECKING

from .. import originals
from ..errors import ApiError

if TYPE_CHECKING:
    from ..state import AppState


def start_local_scan(state: 'AppState', name: str, *, parent_id: str = '') -> dict:
    """登记本地扫描并返回任务 ID。仅更新后派生的扫描传父 ID，登记冲突向调用方抛出。

    任务自己打开并释放项目连接，写入候选和规则判定，不应用提取结果。
    """
    async def body(job):
        from services.embedded_pipeline import EmbeddedPipeline

        def stage(step, label):
            job.check_cancelled()
            job.emit_progress(step / 10, label)

        job.check_cancelled()
        db = await state.run_sync(state.project_manager.open_project, name)
        if db is None:
            raise RuntimeError('项目不存在')
        try:
            pipe = EmbeddedPipeline(db, None, str(state.project_manager.project_dir(name)),
                                    None, state.logger)
            rows = await pipe.scan_and_merge(on_stage=stage)
            job.check_cancelled()
            pending = sum(row['ai_keep'] == -1 for row in rows)
            job.emit_progress(.4, f'合并后候选 {len(rows)} 条，待本地筛选 {pending} 条')
            if pending:
                await pipe.screen_undecided(
                    rows, skip_ai_prescreen=True, cancel_event=job.cancel_event,
                    on_progress=lambda phase, n, total: job.emit_progress(
                        .4 + .4 * n / max(total, 1), f'本地规则初筛（不调用模型） · {phase}... ({int(n)}/{total})'),
                    on_saved=lambda n, total: job.emit_progress(
                        .8 + .19 * n / total, f'本地规则初筛（不调用模型） · 保存判定... ({n}/{total})'))
            job.check_cancelled()
            undecided = sum(row['ai_keep'] == -1 for row in rows)
            job.emit_progress(1, f'本地扫描完成，已筛选 {pending} 条，仍未判定 {undecided} 条')
            return {'count': len(rows)}
        finally:
            await state.run_sync(db.close)

    job = state.jobs.create('embedded.auto', f'自动扫描内嵌文本 · {name}',
                            {'name': name, '_parent': parent_id}, body)
    return {'job_id': job.id}


async def start_linked_backup_verify(state: 'AppState', name: str) -> dict:
    """在启动保护期读取当前关联，关闭项目连接后登记校验，返回任务 ID。

    缺项目或无关联时拒绝启动。只更新备份目录中的校验状态，不展开文件。
    """
    def current_key():
        db = state.project_manager.open_project(name)
        if db is None:
            raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {name}')
        try:
            return db.get_meta('original_backup')
        finally:
            db.close()

    # 读取与登记间不能穿插补备份，否则校验的可能已经是历史版本。
    # 退出短占用后到 create 之间没有 await，实际任务接管同一类占用。
    with state.jobs.reserve('backup.verify', '读取原游戏备份关联', name):
        key = await state.db_call(current_key)
    if not key:
        raise ApiError(409, 'NO_BACKUP', '目标项目未关联原游戏备份，请先在游戏备份页补充备份')
    return start_backup_verify(state, key, name=name)


def start_backup_verify(state: 'AppState', key: str, *, name: str = '') -> dict:
    """按应用备份目录的内容 ID 登记校验，返回任务 ID。可选项目名只用于展示。

    任务更新校验状态，不解压或替换文件。资源冲突由注册表拒绝。
    """
    async def body(job):
        job.check_cancelled()
        job.emit_progress(0, '正在读取备份记录...')
        await state.run_sync(originals.verify, state, key, job)
        job.emit_progress(1, '原游戏备份校验通过')
        return {'verified': True}

    label = f'校验原游戏备份 · {name}' if name else '校验原游戏备份'
    job = state.jobs.create('backup.verify', label, {'name': name} if name else {}, body)
    return {'job_id': job.id}
