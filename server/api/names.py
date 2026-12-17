"""人名 API：列表/改名/单条翻译+分析/批量任务/画像"""
import asyncio

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from typing import Literal

from ..deps import require_project
from ..errors import ApiError
from ..state import AppState

router = APIRouter(prefix='/current/names', tags=['names'])


async def _max_context_tokens(state: AppState) -> int:
    provider = state.translation_service.config_provider \
        if state.translation_service else None
    if provider:
        cfg = await state.db_call(provider)
        if cfg and cfg[0]:
            return int(cfg[0])
    t = getattr(state, 'translator', None)
    mc = getattr(getattr(t, 'config', None), 'max_context', None)
    return int(mc) if mc else 8192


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
            'id': c['id'],
            'keep_original': c.get('keep_original', False),
            'variable': c['variable'] or '',
            # 无显示名角色（泛指形参/玩家命名主角）original 留空——
            # UI 已有变量名列；翻译时前端以 variable 回传
            'original': c['display_name'] or '',
            'translated': cn,
            'lines': c['lines_count'],
            'name_done': bool(cn.strip() or c.get('keep_original')),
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
    if hasattr(state, 'require_model_ready'):
        await state.run_sync(state.require_model_ready)
    service = state.get_name_service(max_context_tokens=await _max_context_tokens(state))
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
    if hasattr(rt, 'require_model_ready'):
        await rt.run_sync(rt.require_model_ready)
    service = rt.get_name_service(max_context_tokens=await _max_context_tokens(rt))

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


class KeepNamesIn(BaseModel):
    enabled: bool = True
    untranslated_only: bool = True
    ids: list[int] | None = None


@router.post('/keep-original-all')
async def keep_original_all(req: KeepNamesIn = KeepNamesIn(),
                            state: AppState = Depends(require_project)):
    updated = await state.db_call(state.db.keep_original_names, req.enabled,
                                  req.untranslated_only, req.ids)
    if req.ids is None:
        await state.db_call(state.db.set_meta, 'keep_new_names', '1' if req.enabled else '0')
    return {'updated': updated}


class BindHistoryIn(BaseModel):
    digest: str = ''
    legacy_ids: list[int] | None = None


@router.post('/bind-history')
async def bind_history(req: BindHistoryIn, state: AppState = Depends(require_project)):
    try:
        return await state.db_call(state.db.bind_history, req.digest, req.legacy_ids)
    except ValueError as exc:
        raise ApiError(409, 'STALE_PREVIEW', str(exc)) from exc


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


class ReviewIn(BaseModel):
    deep: bool = False
    pending: bool = False
    keys: list[str] | None = None
    smart: bool = False


class ReviewPageIn(ReviewIn):
    rescan: bool = False
    selection: bool = False
    result_keys: list[str] | None = None
    tab: Literal['', 'ready', 'check', 'conflict', 'ignore', 'more', 'done'] = ''
    kind: Literal['', 'dialogue', 'ui'] = ''
    confidence: str = ''
    status: str = ''
    search: str = ''
    page: int = Field(1, ge=1)
    size: int = Field(30, ge=1, le=100)


@router.post('/review/page')
async def review_page(req: ReviewPageIn, state: AppState = Depends(require_project)):
    from services.name_review import page
    return await state.run_sync(page, state.db, req)


@router.post('/review/list')
async def review_list(req: ReviewIn, state: AppState = Depends(require_project)):
    from services.name_review import scan
    return await state.run_sync(scan, state.db, req.pending, req.deep)


@router.post('/review/start')
async def review_start(req: ReviewIn, state: AppState = Depends(require_project)):
    from services.name_review import review
    if not state.translator:
        raise ApiError(409, 'NO_TRANSLATOR', '请先配置模型')
    db, translator = state.db, state.translator

    async def body(job):
        return await state.run_sync(review, db, translator, 'deep' if req.deep and not req.smart else 'smart',
                                    req.pending, set(req.keys) if req.keys is not None else None, job, req.deep)

    job = state.jobs.create('names.review', '人名关联审查', {}, body, exclusive=True)
    return {'job_id': job.id}


class ReviewChange(BaseModel):
    key: str
    fingerprint: str
    links: list[dict] = []
    ignore: bool = False
    undo_ignore: bool = False
    undo_processed: bool = False
    proposed: dict[int, str] = {}


class ApplyReviewIn(BaseModel):
    changes: list[ReviewChange] = []
    pending: bool = False
    deep: bool = False
    query: ReviewPageIn | None = None
    digest: str = ''


@router.post('/review/apply')
async def review_apply(req: ApplyReviewIn, state: AppState = Depends(require_project)):
    changes = [c.model_dump() for c in req.changes]
    if req.query:
        if changes or req.query.pending != req.pending or req.query.deep != req.deep:
            raise ApiError(400, 'BAD_SELECTION', '批量确认范围不一致')
    elif not changes or len({c.key for c in req.changes}) != len(changes):
        raise ApiError(400, 'BAD_SELECTION', '请选择不重复的条目')
    try:
        updated = await state.db_call(state.db.apply_reviews, changes, req.pending, req.deep,
                                      req.query, req.digest)
    except ValueError as exc:
        raise ApiError(409, 'BAD_BINDING', str(exc)) from exc
    return {'updated': updated}


class AddReviewName(BaseModel):
    name: str


@router.post('/review/add')
async def add_review_name(req: AddReviewName, state: AppState = Depends(require_project)):
    from services.name_template import RESERVED
    name = req.name.strip()
    if not name or len(name) > 100 or RESERVED.search(name) or any(c in name for c in '[]{}\r\n'):
        raise ApiError(400, 'BAD_NAME', '请填写有效的角色名')
    def add():
        if any(c['display_name'] == name for c in state.db.get_characters()):
            raise ApiError(409, 'DUPLICATE_NAME', '同名角色已存在')
        state.db.insert_characters([{'display_name': name}])
    await state.db_call(add)
    return {'ok': True}


@router.get('/review/count')
async def review_count(state: AppState = Depends(require_project)):
    from services.name_review import group
    db = state.db
    def count():
        from collections import Counter
        counts = Counter(group(r) for r in db.review_index(True, True).values())
        return {'count': counts['check'], 'conflict': counts['conflict']}
    return await state.run_sync(count)
