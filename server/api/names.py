"""人名 API：列表/改名/单条翻译+分析/批量任务/画像"""
import asyncio

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..deps import require_project
from ..errors import ApiError
from ..state import AppState

router = APIRouter(prefix='/current/names', tags=['names'])


async def _max_context_k(state: AppState) -> int:
    provider = state.translation_service.config_provider \
        if state.translation_service else None
    if not provider:
        return 8
    cfg = await state.db_call(provider)
    return cfg[0] if cfg else 8


@router.get('')
async def list_names(state: AppState = Depends(require_project)):
    """全部角色（人名数量级小，前端本地分页）"""
    characters = await state.db_call(state.db.get_characters)
    rows = []
    for c in characters:
        if c['is_placeholder']:
            continue
        cn = c['cn_name'] or ''
        rows.append({
            'variable': c['variable'] or '',
            # 无显示名角色（泛指形参/玩家命名主角）original 留空——
            # UI 已有变量名列；翻译时前端以 variable 回传
            'original': c['display_name'] or '',
            'translated': cn,
            'lines': c['lines_count'],
            'name_done': bool(cn.strip()),
            'analyzed': bool(c['profile_json']),
            # 动态名（dynamic=True 或由 kind 继承）：说话人名由运行时变量
            # 决定，导出不会汉化；别名是同一名字变量的其他取值
            'is_dynamic': bool(c.get('is_dynamic')),
            'aliases': c.get('aliases') or [],
        })
    counts = await state.db_call(state.db.get_char_dict_count)
    profiles = await state.db_call(state.db.get_all_profiles)
    return {'rows': rows, 'total': counts['total'],
            'translated': counts['translated'], 'analyzed': len(profiles)}


class UpdateNameIn(BaseModel):
    cn_name: str
    variable: str = ''


@router.patch('/{display_name}')
async def update_name(display_name: str, req: UpdateNameIn,
                      state: AppState = Depends(require_project)):
    await state.db_call(
        state.db.update_character_cn_name, display_name, req.cn_name,
        variable=req.variable or None)
    state.logger.info(f'人名已保存: {display_name} -> {req.cn_name}', panel='names')
    return {'ok': True}


class TranslateOneIn(BaseModel):
    variable: str = ''
    # name=仅翻译人名 / analyze=仅分析 / both=翻译+分析
    mode: str = 'both'


_MODES = {'name', 'analyze', 'both'}


@router.post('/{display_name}/translate')
async def translate_one(display_name: str, req: TranslateOneIn,
                        state: AppState = Depends(require_project)):
    """单条翻译/分析（同步；分段台词时可能较久）。mode 见 TranslateOneIn"""
    if req.mode not in _MODES:
        raise ApiError(400, 'BAD_MODE', f'不支持的操作模式：{req.mode}')
    service = state.get_name_service(await _max_context_k(state))
    # 服务实例随项目会话缓存复用：清掉上次批量任务的残留状态
    # （取消标记与指向已结束 job 的 hooks），理由见 begin_single()
    service.begin_single()
    await service.translate_and_analyze(
        display_name, variable=req.variable or None, mode=req.mode)
    c = await state.db_call(state.db.get_character_by_name, display_name)
    profile = await state.db_call(state.db.get_profile, display_name)
    return {'cn_name': (c['cn_name'] if c else '') or '', 'profile': profile}


class TranslateAllIn(BaseModel):
    mode: str = 'both'


async def start_names_all(rt, mode: str):
    """启动人名批量任务（rt 可为 AppState 或项目运行时）"""
    if mode not in _MODES:
        raise ApiError(400, 'BAD_MODE', f'不支持的操作模式：{mode}')
    service = rt.get_name_service(await _max_context_k(rt))

    async def body(job):
        service.on_progress = lambda i, total, text: job.emit_progress(
            i / max(total, 1), text)
        service.on_row_busy = lambda n: job.emit_log(f'开始: {n}')
        # 取消传播：轮询 job.cancel_event → service.stop()（服务内部
        # 分批循环会检查 _cancel；批量任务体内不能随意 raise，会被吞）
        task = asyncio.create_task(service.translate_all(mode=mode))
        while not task.done():
            if job.cancel_event.is_set():
                service.stop()
            await asyncio.sleep(0.3)
        result = await task
        job.check_cancelled()
        job.emit_progress(1.0, '完成')
        return result

    title = {'both': '全部翻译+分析（人名）', 'name': '全部翻译（人名）',
             'analyze': '全部分析（角色）'}[mode]
    job = rt.jobs.create(f'names.translate-all.{mode}', title, {}, body,
                         exclusive=True)
    return {'job_id': job.id}


@router.post('/translate-all')
async def translate_all(req: TranslateAllIn = TranslateAllIn(),
                        state: AppState = Depends(require_project)):
    return await start_names_all(state, req.mode)


@router.post('/keep-original-all')
async def keep_original_all(state: AppState = Depends(require_project)):
    """全部保留原名：未翻译角色的中文名置为原名（人名表出现
    原名→原名，指导对话 AI 正文保留原名；导出侧 cn==en 自动跳过）。
    只填未翻译项，不覆盖已有译文/人工改动。"""
    updated = await state.db_call(state.db.keep_original_names)
    state.logger.info(f'保留原名: {updated} 个角色', panel='names')
    return {'updated': updated}


@router.post('/refresh-characters')
async def refresh_characters_api(state: AppState = Depends(require_project)):
    """重新提取角色（修复引号说话人 display_name 缺失、动态名等历史数据）。

    作为任务运行：大游戏上逐文件解析源码要花时间，进度进任务列表，
    可取消（解析阶段中止，不写库）。不需要 SDK：parse_directory 扫源码
    + tl 模板注释 + DB 对话。insert_characters 按变量名合并，
    cn_name/profile 保留。
    """
    from pathlib import Path
    from renpy_parser import ParseCancelled
    from services.game_pipeline import refresh_characters
    game_work_dir = Path(
        state.project_manager.project_dir(state.current_project)) / 'game'
    if not game_work_dir.exists():
        raise ApiError(400, 'NO_GAME_DIR',
                       f'项目的游戏目录不存在：{game_work_dir}。'
                       '项目可能已损坏，请重新创建项目')

    async def body(job):
        def _run():
            dialogues = state.db.get_all_dialogues()
            refresh_characters(
                game_work_dir, state.db, dialogues, reset_counts=True,
                progress=lambda done, total, _path: job.emit_progress(
                    done / max(total, 1) * 0.95,
                    f'正在解析源码... ({done}/{total})'),
                cancel=job.cancel_event)
        job.emit_log('正在解析游戏源码与 tl 模板...')
        try:
            await state.run_sync(_run)
        except ParseCancelled:
            job.check_cancelled()   # 取消事件已置位 → JobCancelled
            raise
        counts = await state.db_call(state.db.get_char_dict_count)
        state.logger.info(
            f"角色已重新提取: {counts['total']} 个，"
            f"待翻译 {counts['untranslated']}",
            panel='names')
        job.emit_progress(
            1.0, f"完成: {counts['total']} 个角色，"
                 f"待翻译 {counts['untranslated']}")
        return counts

    job = state.jobs.create('names.refresh-characters', '重新提取角色', {},
                            body, exclusive=True)
    return {'job_id': job.id}


@router.get('/{display_name}/profile')
async def get_profile(display_name: str, variable: str = '',
                      state: AppState = Depends(require_project)):
    profile = await state.db_call(state.db.get_profile, display_name)
    if not profile:
        raise ApiError(404, 'NO_PROFILE', '该角色尚未分析')
    return {'profile': profile}
