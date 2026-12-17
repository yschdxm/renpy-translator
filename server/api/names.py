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
    val = await state.db_call(state.db.validated_name_policies) if hasattr(state.db, 'validated_name_policies') else {}
    active_policies = val.get('active_policies', {})
    paused_policy_ids = {p['character_id'] for p in val.get('paused_policies', ())}
    active_identity_map = val.get('active_identity_map', {})
    paused_group_ids = {mid for pg in val.get('paused_groups', ()) for mid in pg.get('member_ids', ())}
    rows = []
    for c in characters:
        if c['is_placeholder']:
            continue
        cn = c['cn_name'] or ''
        cid = int(c['id'])
        primary_id = active_identity_map.get(cid)
        rows.append({
            'id': cid,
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
            'policy_mode': active_policies.get(cid, 'auto'),
            'policy_paused': cid in paused_policy_ids,
            'identity_primary_id': primary_id,
            'identity_is_primary': primary_id == cid if primary_id else False,
            'identity_paused': cid in paused_group_ids,
        })
    counts = await state.db_call(state.db.get_char_dict_count)
    profiles = await state.db_call(state.db.get_all_profiles)
    return {'rows': rows, 'total': counts['total'],
            'translated': counts['translated'], 'analyzed': len(profiles)}


class UpdateNameIn(BaseModel):
    cn_name: str
    variable: str = ''
    character_id: int | None = None
    expected_display_name: str | None = None
    group_action: Literal['', 'sync', 'ungroup'] = ''
    group_digest: str = ''


def _display_matches(display_name: str, cur_dn: str, cur_var: str) -> bool:
    """P1-1：当前显示名非空时必须严格匹配 cur_dn；仅当当前显示名为空时允许以变量名兜底。"""
    if not display_name:
        return True
    if cur_dn:
        return display_name == cur_dn
    return display_name == cur_var


def _resolve_target_char(
    db,
    display_name: str,
    variable: str = '',
    character_id: int | None = None,
    expected_display_name: str | None = None,
) -> tuple[int | None, str]:
    """统一解析更新目标角色，确保组校验与实际写入指向完全同一条记录。

    - 显式传 character_id：必须存在，且若同时传 variable 必须一致；cur_dn 非空时严格核对 cur_dn；
    - 显式传 variable：仅按变量精确查找，不存在直接拒绝，且 cur_dn 非空时严格核对 cur_dn；
    - 未传任何身份标识：仅按 cur_dn（或无显示名时的 cur_var）唯一匹配；多条同名拒绝；
      以变量名指向有显示名的角色时拒绝（BAD_CHARACTER_TARGET）；未找到直接拒绝。
    """
    chars = db.get_characters()
    by_id = {int(c['id']): c for c in chars if c.get('id')}
    if character_id is not None:
        c = by_id.get(int(character_id))
        if not c:
            return None, 'CHAR_NOT_FOUND'
        cur_var = (c.get('variable') or '')
        cur_dn = (c.get('display_name') or '')
        if variable and cur_var != variable:
            return None, 'BAD_CHARACTER_TARGET'
        if expected_display_name is not None and cur_dn != expected_display_name:
            return None, 'BAD_CHARACTER_TARGET'
        if display_name and not _display_matches(display_name, cur_dn, cur_var):
            return None, 'BAD_CHARACTER_TARGET'
        return int(c['id']), ''
    if variable:
        for c in chars:
            if (c.get('variable') or '') == variable:
                cur_var = (c.get('variable') or '')
                cur_dn = (c.get('display_name') or '')
                if expected_display_name is not None and cur_dn != expected_display_name:
                    return None, 'BAD_CHARACTER_TARGET'
                if display_name and not _display_matches(display_name, cur_dn, cur_var):
                    return None, 'BAD_CHARACTER_TARGET'
                return int(c['id']), ''
        # 显式提供变量名但找不到时直接拒绝，绝不回退按 display_name 误改另一同名角色
        return None, 'CHAR_NOT_FOUND'
    matched = [
        c for c in chars
        if (c.get('display_name') or '') == display_name
        or (not (c.get('display_name') or '') and (c.get('variable') or '') == display_name)
    ]
    if len(matched) > 1:
        return None, 'AMBIGUOUS_CHARACTER_TARGET'
    if len(matched) == 1:
        cur_dn = (matched[0].get('display_name') or '')
        if expected_display_name is not None and cur_dn != expected_display_name:
            return None, 'BAD_CHARACTER_TARGET'
        return int(matched[0]['id']), ''
    if any((c.get('variable') or '') == display_name for c in chars):
        return None, 'BAD_CHARACTER_TARGET'
    return None, 'CHAR_NOT_FOUND'


def _update_name_atomic(db, display_name: str, req: UpdateNameIn) -> dict:
    """在单次锁/事务内完成角色身份校验、同名组校验与译名写入，避免并发刷新导致的身份错位。"""
    from services.name_policy import apply_group_rename

    lock = getattr(db, '_lock', None)
    ctx = lock if lock is not None else None

    def _run():
        target_id, err_code = _resolve_target_char(
            db, display_name, req.variable, req.character_id, req.expected_display_name,
        )
        if err_code == 'BAD_CHARACTER_TARGET':
            raise ApiError(400, 'BAD_CHARACTER_TARGET', '角色 ID、变量名或显示名不一致，请刷新后重试')
        if err_code == 'AMBIGUOUS_CHARACTER_TARGET':
            raise ApiError(409, 'AMBIGUOUS_CHARACTER_TARGET', '存在多个同名角色，请提供变量名或角色 ID')
        if err_code == 'CHAR_NOT_FOUND' or target_id is None:
            raise ApiError(404, 'CHAR_NOT_FOUND', '目标角色或变量不存在，请刷新角色列表后重试')

        if req.group_action:
            if not req.group_digest:
                raise ApiError(409, 'GROUP_DIGEST_REQUIRED', '缺少同名组确认摘要，请重新预览并确认后再提交')
            try:
                res = apply_group_rename(
                    db, target_id, cn_name=req.cn_name, group_action=req.group_action,
                    expected_digest=req.group_digest, require_digest=True,
                )
            except ValueError as exc:
                raise ApiError(409, 'GROUP_RENAME_CONFLICT', str(exc)) from exc
            return {'ok': True, '_group_action': req.group_action, **res}

        with db._transaction():
            db._conn.execute('BEGIN IMMEDIATE')
            # 事务内二次核对目标角色身份与激活同名组状态
            target_id2, err2 = _resolve_target_char(
                db, display_name, req.variable, req.character_id, req.expected_display_name,
            )
            if err2 or target_id2 != target_id:
                raise ApiError(400, 'BAD_CHARACTER_TARGET', '角色身份已变化，请刷新后重试')
            if hasattr(db, 'validated_name_policies'):
                val = db.validated_name_policies()
                if target_id in val.get('active_identity_map', {}):
                    raise ApiError(
                        409, 'GROUP_ACTION_REQUIRED',
                        '该角色属于已确认同名组，请选择“同步全部成员”或“解组后仅改此人”',
                    )
            db._conn.execute(
                'UPDATE characters SET cn_name=? WHERE id=?',
                (req.cn_name, target_id),
            )
        return {'ok': True}

    if ctx is not None:
        with ctx:
            return _run()
    return _run()


@router.patch('/{display_name}')
async def update_name(display_name: str, req: UpdateNameIn,
                      state: AppState = Depends(require_project)):
    res = await state.db_call(_update_name_atomic, state.db, display_name, req)
    gact = res.pop('_group_action', '')
    if gact:
        state.logger.info(
            f'人名已保存（组操作 {gact}）: {display_name} -> {req.cn_name}',
            panel='names',
        )
    else:
        state.logger.info(f'人名已保存: {display_name} -> {req.cn_name}', panel='names')
    return res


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
    group_action: Literal['', 'sync', 'ungroup'] = ''
    group_digest: str = ''
    expected_identities: dict[str, dict[str, str]] | None = None


def _keep_original_atomic(db, req: KeepNamesIn) -> dict:
    """单事务内完成身份快照校验、同名组校验与保留原名写入，防止旧界面误改身份已变的角色。"""
    from services.name_policy import apply_group_rename

    if req.group_action:
        if not req.ids or len(req.ids) != 1:
            raise ApiError(
                400, 'BAD_GROUP_ACTION',
                '同名组操作仅支持单个角色；多选时请同时勾选同组全部成员或逐个操作',
            )
        if not req.group_digest:
            raise ApiError(409, 'GROUP_DIGEST_REQUIRED', '缺少同名组确认摘要，请重新预览并确认后再提交')
        try:
            res = apply_group_rename(
                db, req.ids[0],
                keep_original=req.enabled, group_action=req.group_action,
                expected_digest=req.group_digest, require_digest=True,
            )
        except ValueError as exc:
            raise ApiError(409, 'GROUP_RENAME_CONFLICT', str(exc)) from exc
        return {'updated': len(res['updated_ids']), **res}

    if req.ids is not None:
        with db._transaction():
            db._conn.execute('BEGIN IMMEDIATE')
            chars = db.get_characters()
            by_id = {int(c['id']): c for c in chars if c.get('id')}
            # P2-2：写入前校验提交的角色身份快照（display_name / variable），防止过期页面误改已换身份的角色
            snapshots = req.expected_identities or {}
            if set(snapshots) != {str(cid) for cid in req.ids}:
                raise ApiError(400, 'BAD_CHARACTER_TARGET', '角色身份快照与选中范围不一致，请刷新列表后重试')
            for cid in req.ids:
                snap = snapshots[str(cid)]
                c = by_id.get(cid)
                if not c:
                    raise ApiError(404, 'CHAR_NOT_FOUND', '目标角色不存在，请刷新角色列表后重试')
                if any(snap.get(field) != (c.get(field) or '') for field in ('display_name', 'variable')):
                    raise ApiError(400, 'BAD_CHARACTER_TARGET', '角色身份快照不完整或已变化，请刷新列表后重试')

            if req.ids and hasattr(db, 'validated_name_policies'):
                val = db.validated_name_policies()
                selected_set = {int(i) for i in req.ids}
                for members in val.get('active_groups', {}).values():
                    mset = set(members)
                    if (selected_set & mset) and not (mset <= selected_set):
                        raise ApiError(
                            409, 'GROUP_ACTION_REQUIRED',
                            '所选角色包含已确认同名组的部分成员，请选择“同步全部成员”或先解组',
                        )

            updated = db.keep_original_names(req.enabled, req.untranslated_only, req.ids)
            return {'updated': updated}

    updated = db.keep_original_names(req.enabled, req.untranslated_only, None)
    db.set_meta('keep_new_names', '1' if req.enabled else '0')
    return {'updated': updated}


@router.post('/keep-original-all')
async def keep_original_all(req: KeepNamesIn = KeepNamesIn(),
                            state: AppState = Depends(require_project)):
    return await state.db_call(_keep_original_atomic, state.db, req)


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
    reason_code: str = ''
    action_scope: str = ''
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
    from services.name_review import group, build_discovery_summary
    from services.name_policy import build_role_report
    db = state.db
    def count():
        from collections import Counter
        rows = list(db.review_index(True, True).values())
        counts = Counter(group(r) for r in rows)
        occurrence_check = sum(
            1 for r in rows
            if group(r) == 'check' and r.get('action_scope') == 'occurrence'
        )
        role_check = sum(
            1 for r in rows
            if group(r) == 'check' and r.get('action_scope') == 'role'
        )
        disc = build_discovery_summary(rows)
        report = build_role_report(db)
        return {
            'count': counts['check'],
            'conflict': counts['conflict'],
            'occurrence_check': occurrence_check,
            'role_check': role_check,
            'role_issues': report['role_issues_count'],
            'discovery_words': disc['word_count'],
            'discovery_rows': disc['row_count'],
        }
    return await state.run_sync(count)


class DiscoveryIn(BaseModel):
    pending: bool = True
    kind: Literal['', 'dialogue', 'ui'] = ''
    search: str = ''


@router.post('/review/discovery')
async def review_discovery(req: DiscoveryIn = DiscoveryIn(),
                           state: AppState = Depends(require_project)):
    """独立未知专名发现汇总视图（零模型调用）。"""
    from services.name_review import build_discovery_summary
    def _run():
        rows = list(state.db.review_index(req.pending, True).values())
        summary = build_discovery_summary(rows, search=req.search, kind=req.kind)
        summary['dismissed'] = state.db.get_dismissed_discovery_words()
        return summary
    return await state.run_sync(_run)


class DiscoveryWordIn(BaseModel):
    word: str


@router.post('/review/discovery/dismiss')
async def dismiss_discovery(req: DiscoveryWordIn, state: AppState = Depends(require_project)):
    word = req.word.strip()
    if not word:
        raise ApiError(400, 'BAD_WORD', '请提供有效词条')
    await state.db_call(state.db.dismiss_discovery_word, word)
    return {'ok': True}


@router.post('/review/discovery/restore')
async def restore_discovery(req: DiscoveryWordIn, state: AppState = Depends(require_project)):
    word = req.word.strip()
    if not word:
        raise ApiError(400, 'BAD_WORD', '请提供有效词条')
    restored = await state.db_call(state.db.restore_discovery_word, word)
    return {'ok': True, 'restored': restored}


@router.post('/review/discovery/to-glossary')
async def discovery_to_glossary(req: DiscoveryWordIn, state: AppState = Depends(require_project)):
    """将发现的未知专名转为术语候选，并标为非人名以免重复提示。"""
    from services.name_template import RESERVED
    word = req.word.strip()
    if not word or len(word) > 100 or RESERVED.search(word):
        raise ApiError(400, 'BAD_WORD', '请提供有效词条')

    def _add():
        existing = state.db.get_glossary()
        created = False
        if not any(k.casefold() == word.casefold() for k in existing):
            state.db.add_glossary_term(word, '', term_type='other', source='discovery')
            created = True
        state.db.dismiss_discovery_word(word)
        return {'ok': True, 'created': created}

    return await state.db_call(_add)


@router.get('/policy/report')
async def policy_report(state: AppState = Depends(require_project)):
    """项目级角色使用统计、系统建议、同名组与暂停告警（仅本地计算）。"""
    from services.name_policy import build_role_report
    return await state.run_sync(build_role_report, state.db)


class PolicyOpsIn(BaseModel):
    operations: list[dict] = Field(default_factory=list)
    digest: str = ''


@router.post('/policy/preview')
async def policy_preview(req: PolicyOpsIn, state: AppState = Depends(require_project)):
    from services.name_policy import preview_policy_changes
    return await state.run_sync(preview_policy_changes, state.db, req.operations)


@router.post('/policy/apply')
async def policy_apply(req: PolicyOpsIn, state: AppState = Depends(require_project)):
    from services.name_policy import apply_policy_changes
    try:
        return await state.db_call(apply_policy_changes, state.db, req.operations, req.digest)
    except ValueError as exc:
        raise ApiError(409, 'POLICY_CONFLICT', str(exc)) from exc


class PolicyUndoIn(BaseModel):
    history_id: int | None = None
    digest: str = ''


@router.post('/policy/undo/preview')
async def policy_undo_preview(req: PolicyUndoIn = PolicyUndoIn(),
                              state: AppState = Depends(require_project)):
    from services.name_policy import preview_policy_undo
    return await state.run_sync(preview_policy_undo, state.db, req.history_id)


@router.post('/policy/undo/apply')
async def policy_undo_apply(req: PolicyUndoIn, state: AppState = Depends(require_project)):
    from services.name_policy import apply_policy_undo
    try:
        return await state.db_call(apply_policy_undo, state.db, req.history_id, req.digest)
    except ValueError as exc:
        raise ApiError(409, 'POLICY_UNDO_CONFLICT', str(exc)) from exc


class RenameCheckIn(BaseModel):
    character_id: int


@router.post('/policy/rename-check')
async def policy_rename_check(req: RenameCheckIn, state: AppState = Depends(require_project)):
    from services.name_policy import check_group_rename_impact
    return await state.run_sync(check_group_rename_impact, state.db, req.character_id)
