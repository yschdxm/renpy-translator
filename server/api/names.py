"""人名 API：列表/改名/单条翻译+分析/批量任务/画像"""
import asyncio
from contextlib import ExitStack

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field, PositiveInt, model_validator
from typing import Literal

from db.character_repo import CharacterSelectionChanged, PartialNameGroup, character_revision
from services.translation_quality import name_notes
from services.review_plan import ReviewIn, ReviewPageIn
from ..target_prompts import checked, name_templates
from ..deps import editing, require_project
from ..tasks.model_job import start_model_job
from ..model_admission import check_selection
from ..errors import ApiError
from ..state import AppState

from ..tasks.names import (
    _max_context_tokens,
    _MODES,
    start_names_all,
)

router = APIRouter(prefix='/current/names', tags=['names'])


@router.get('')
async def list_names(state: AppState = Depends(require_project)):
    """全部角色（人名数量级小，前端本地分页）"""
    db = state.db
    data = await state.db_call(db.quality_snapshot, 'name')
    characters = data.characters
    val = data.policies
    counts = await state.db_call(db.get_char_dict_count)
    flagged = await state.run_sync(name_notes, data)
    if db is not state.db:
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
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
            'revision': character_revision(c),
            'keep_original': c.get('keep_original', False),
            'variable': c['variable'] or '',
            # 无显示名角色（泛指形参/玩家命名主角）original 留空——
            # UI 已有变量名列；翻译时前端以 variable 回传
            'original': c['display_name'] or '',
            'translated': cn,
            'name_note': cid in flagged,
            'lines': c['lines_count'],
            'name_done': bool(cn.strip() or c.get('keep_original')),
            'analyzed': bool(c['profile_json']),
            # 动态名（dynamic=True 或由 kind 继承）：说话人名由运行时变量
            # 决定，导出不会汉化；别名是同一名字变量的其他取值
            'is_dynamic': bool(c.get('is_dynamic')),
            'dynamic_source_var': c.get('dynamic_source_var') or '',
            'has_hidden_state': bool(c.get('has_hidden_state')),
            'has_player_input': bool(c.get('has_player_input')),
            'aliases': c.get('aliases') or [],
            'policy_mode': active_policies.get(cid, 'auto'),
            'policy_paused': cid in paused_policy_ids,
            'identity_primary_id': primary_id,
            'identity_is_primary': primary_id == cid if primary_id else False,
            'identity_paused': cid in paused_group_ids,
        })
    return {'rows': rows, 'total': counts['total'],
            'translated': counts['translated'], 'analyzed': sum(r['analyzed'] for r in rows)}


class ClearTarget(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: int = Field(strict=True, gt=0, le=2**63 - 1)
    revision: str = Field(min_length=1, max_length=64)


class ClearNamesIn(BaseModel):
    model_config = ConfigDict(extra='forbid')
    project: str = Field(min_length=1)
    field: Literal['translation', 'analysis']
    targets: list[ClearTarget] = Field(min_length=1, max_length=100000)

    @model_validator(mode='after')
    def distinct(self):
        if len({t.id for t in self.targets}) != len(self.targets):
            raise ValueError('角色不能重复')
        return self


@router.post('/clear')
async def clear_names(req: ClearNamesIn, state: AppState = Depends(require_project)) -> dict:
    """单条和跨页清除共用显式范围及任务占用检查。"""
    db = state.db
    targets = {t.id: t.revision for t in req.targets}

    def write():
        if state.db is not db or req.project != state.current_project:
            raise CharacterSelectionChanged
        return db.clear_character_fields(targets, req.field)

    try:
        with ExitStack() as stack:
            for cid in targets:
                stack.enter_context(state.jobs.claim_one(req.project, 'names', cid))
            return {'updated': await state.db_call(write)}
    except PartialNameGroup as exc:
        raise ApiError(409, 'GROUP_ACTION_REQUIRED', '请选中同名组的全部成员后再清除翻译。') from exc
    except (CharacterSelectionChanged, ApiError) as exc:
        raise ApiError(409, 'SCOPE_CHANGED', '角色已变化或正在处理，请刷新后重试。') from exc


class UpdateNameIn(BaseModel):
    cn_name: str
    variable: str = ''
    character_id: int | None = None
    expected_display_name: str | None = None
    expected_revision: str | None = None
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
    expected_revision: str | None = None,
) -> tuple[int | None, str]:
    """统一解析更新目标角色，确保组校验与实际写入指向完全同一条记录。

    - 显式传 character_id：必须存在，且若同时传 variable 必须一致；cur_dn 非空时严格核对 cur_dn；
    - 显式传 variable：仅按变量精确查找，不存在直接拒绝，且 cur_dn 非空时严格核对 cur_dn；
    - 未传任何身份标识：仅按 cur_dn（或无显示名时的 cur_var）唯一匹配；多条同名拒绝；
      以变量名指向有显示名的角色时拒绝（BAD_CHARACTER_TARGET）；未找到直接拒绝。
    """
    chars = db.get_characters()
    by_id = {int(c['id']): c for c in chars if c.get('id')}
    if expected_revision is not None and (character_id not in by_id or
                                          character_revision(by_id[character_id]) != expected_revision):
        raise ApiError(409, 'SCOPE_CHANGED', '角色已变化或正在处理，请刷新后重试。')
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
            db, display_name, req.variable, req.character_id, req.expected_display_name, req.expected_revision,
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
                db, display_name, req.variable, req.character_id, req.expected_display_name, req.expected_revision,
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
                      state: AppState = Depends(editing('names.edit', '保存人名'))):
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


@router.post('/{display_name}/translate')
async def translate_one(display_name: str, req: TranslateOneIn,
                        state: AppState = Depends(require_project)):
    """单条翻译/分析（同步；分段台词时可能较久）。mode 见 TranslateOneIn"""
    if req.mode not in _MODES:
        raise ApiError(400, 'BAD_MODE', f'不支持的操作模式：{req.mode}')
    db, project = state.db, state.current_project
    from services.translation_commit import TranslationChanged
    from llm_client import bind_request_context
    original = await state.db_call(db.single_character_snapshot, display_name, req.variable)
    if (not original or db is not state.db or not _display_matches(
            display_name, original['display_name'], original['variable'])):
        raise ApiError(409, 'SCOPE_CHANGED', '角色已变化或正在处理，请刷新后重试。')
    with state.jobs.claim_one(project, 'names', original['id']):
        if hasattr(state, 'require_model_ready'):
            await state.run_sync(state.require_model_ready)
        max_context = await _max_context_tokens(state)
        check_selection(state)
        service = state.get_name_service(max_context_tokens=max_context)
        # 服务实例随项目会话缓存复用：清掉上次批量任务的残留状态
        # （取消标记与指向已结束 job 的 hooks），理由见 begin_single()
        service.begin_single()
        revision = character_revision(original)

        def before_send():
            current = db.single_character_snapshot(display_name, req.variable)
            if not current or character_revision(current) != revision:
                raise TranslationChanged()

        with (await checked(state, *name_templates(req.mode)),
              bind_request_context(extra={'quality_guard': before_send})):
            try:
                ok = await service.translate_and_analyze(
                    display_name, variable=req.variable or None, mode=req.mode, original=original)
            except TranslationChanged as exc:
                raise ApiError(409, 'SCOPE_CHANGED', '角色已变化，请刷新后重试') from exc
            if not ok:
                raise ApiError(422, 'INCOMPLETE_NAME', '角色处理未完成，请检查模型输出格式和上下文设置')
            c = await state.db_call(state.db.get_character_by_name, display_name)
            profile = await state.db_call(state.db.get_profile, display_name)
    return {'cn_name': (c['cn_name'] if c else '') or '', 'profile': profile}


class TranslateAllIn(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    mode: str = 'both'
    ids: list[PositiveInt] | None = Field(default=None, min_length=1)
    project: str | None = None
    expected_identities: dict[str, dict[str, str]] | None = None

    @model_validator(mode='after')
    def validate_selection(self) -> 'TranslateAllIn':
        # 只有省略选区才是旧版全量请求，显式 null 或空列表不能扩大范围。
        if self.model_fields_set - {'mode'}:
            if not self.ids or not self.project or len(set(self.ids)) != len(self.ids):
                raise ValueError('请重新选择项目中的角色')
        return self


@router.post('/translate-all')
async def translate_all(req: TranslateAllIn = TranslateAllIn(),
                        state: AppState = Depends(require_project)):
    return await start_names_all(state, req.mode, ids=req.ids, project=req.project,
                                 expected_identities=req.expected_identities)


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
                            state: AppState = Depends(editing('names.structure', '修改人名关联'))):
    return await state.db_call(_keep_original_atomic, state.db, req)


class BindHistoryIn(BaseModel):
    digest: str = ''
    legacy_ids: list[int] | None = None


@router.post('/bind-history')
async def bind_history(req: BindHistoryIn, state: AppState = Depends(editing('names.structure', '修改人名关联'))):
    try:
        return await state.db_call(state.db.bind_history, req.digest, req.legacy_ids)
    except ValueError as exc:
        raise ApiError(409, 'STALE_PREVIEW', str(exc)) from exc


class _RefreshCharactersDB:
    """仅统计本次管线交给仓库合并的角色，不重复解析源码或改动共享连接。"""

    def __init__(self, db):
        self.db = db
        self.extracted = 0

    def __getattr__(self, name):
        return getattr(self.db, name)

    def insert_characters(self, characters):
        # 和 CharacterRepo.insert_characters 一致，优先按变量去重，无变量才按显示名。
        identities = {(row['variable'], '') if row.get('variable') else ('', row['display_name'])
                      for row in characters if row.get('variable') or row.get('display_name')}
        self.db.insert_characters(characters)
        self.extracted = len(identities)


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
            db = _RefreshCharactersDB(state.db)
            dialogues = db.get_all_dialogues()
            job.emit_log(f'已读取 {len(dialogues)} 条对话，正在解析游戏源码与翻译模板')
            refresh_characters(
                game_work_dir, db, dialogues, reset_counts=True,
                phases=lambda value, text: job.emit_progress(value * .95, text),
                cancel=job.cancel_event)
            return db.extracted
        job.emit_log('正在读取项目对话')
        try:
            extracted = await state.run_sync(_run)
        except ParseCancelled:
            job.check_cancelled()   # 取消事件已置位 → JobCancelled
            raise
        job.emit_log('已合并角色并更新台词数，正在统计人名翻译情况')
        counts = await state.db_call(state.db.get_char_dict_count)
        summary = (f"完成: {extracted} 个角色，项目中可翻译人名 {counts['total']} 个，"
                   f"待翻译 {counts['untranslated']} 个")
        state.logger.info(f'角色重新提取{summary}', panel='names')
        job.emit_progress(1.0, summary)
        return {**counts, 'extracted': extracted}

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


def _readiness_snapshot(state: AppState, db) -> dict:
    """读取人名数据准备状态与后台任务运行态（纯只读，不扫磁盘内容）。"""
    from services.name_readiness import check_name_readiness_fast
    from services.name_template import VALID_RULESETS

    info = check_name_readiness_fast(db) if hasattr(db, 'get_name_data_state') else {
        'needs_prepare': False, 'reasons': [], 'generation': 0, 'status': 'ready',
        'last_success_generation': 0, 'last_success_at': '', 'last_error': '',
        'ruleset': 'v3', 'ruleset_origin': 'default', 'ruleset_revision': 1,
        'coverage': {}, 'issues': [], 'stats': {}, 'components': {},
    }
    active = None
    db_path = getattr(db, 'db_path', None)
    if (hasattr(state, 'name_prep') and state.name_prep is not None
            and db_path and str(db_path) != ':memory:'):
        active = state.name_prep.get_active(db_path)
    preparing = active is not None
    events = db.get_name_ruleset_events(limit=10) if hasattr(db, 'get_name_ruleset_events') else []
    cur_rs_rev = int(info.get('ruleset_revision') or 1)
    latest_revertible = next(
        (
            e for e in events
            if int(e.get('ruleset_revision') or 0) == cur_rs_rev
            and e.get('reverted_event_id') is None
            and (e.get('before_ruleset') or '') in VALID_RULESETS
            and e.get('after_ruleset') == str(info.get('ruleset') or '')
            and e.get('before_ruleset') != e.get('after_ruleset')
        ),
        None,
    )
    return {
        'status': 'preparing' if preparing else info['status'],
        'persisted_status': info['status'],
        'preparing': preparing,
        'stale': bool(preparing or info['needs_prepare']),
        'needs_prepare': bool(info['needs_prepare']),
        'reasons': info.get('reasons') or [],
        'job_id': active['job_id'] if active else '',
        'generation': int(info.get('generation') or 0),
        'last_success_generation': int(info.get('last_success_generation') or 0),
        'last_success_at': info.get('last_success_at') or '',
        'last_error': info.get('last_error') or '',
        'ruleset': info.get('ruleset') or 'v3',
        'ruleset_origin': info.get('ruleset_origin') or '',
        'ruleset_revision': cur_rs_rev,
        'latest_revertible_ruleset_event': latest_revertible,
        'coverage': info.get('coverage') or {},
        'issues': info.get('issues') or [],
        'stats': info.get('stats') or {},
        'components': info.get('components') or {},
    }


def _project_game_dir(state: AppState):
    from pathlib import Path
    pm = getattr(state, 'project_manager', None)
    cur = getattr(state, 'current_project', '')
    if pm and cur:
        return Path(pm.project_dir(cur)) / 'game'
    db_path = getattr(getattr(state, 'db', None), 'db_path', None)
    if db_path and str(db_path) != ':memory:':
        return Path(db_path).parent / 'game'
    return None


@router.get('/readiness')
async def get_name_readiness(state: AppState = Depends(require_project)):
    """获取当前项目人名数据准备状态、数据代际、规则来源与可回退事件。"""
    return await state.run_sync(_readiness_snapshot, state, state.db)


@router.post('/rescan', status_code=202)
async def rescan_name_data(response: Response, state: AppState = Depends(require_project)):
    """统一重新扫描入口：合并或启动项目级后台强制核验任务，立即返回 202 与 job_id。"""
    from services.name_readiness import ensure_name_data
    db = state.db
    db_path = getattr(db, 'db_path', None)
    gdir = _project_game_dir(state)
    snap = await state.run_sync(_readiness_snapshot, state, db)
    if (hasattr(state, 'schedule_name_preparation')
            and db_path and str(db_path) != ':memory:'):
        try:
            task_info = state.schedule_name_preparation(
                db_path,
                game_work_dir=gdir,
                trigger='rescan',
                force_verify=True,
                subscriber='ui',
                start_generation=int(snap.get('generation') or 0),
                project_label=getattr(state, 'current_project', ''),
            )
        except RuntimeError as exc:
            raise ApiError(409, 'PROJECT_BUSY', str(exc)) from exc
        response.status_code = 202
        return {
            'job_id': task_info['job_id'],
            'project_id': task_info['project_id'],
            'generation': task_info['generation'],
            'reused': bool(task_info['reused']),
            'state': 'preparing',
        }
    res = await state.run_sync(
        lambda: ensure_name_data(db, 'rescan', game_work_dir=gdir, force_verify=True)
    )
    from services.name_snapshot import save_scan
    await state.run_sync(lambda: save_scan(db, force=True))
    response.status_code = 202
    return {
        'job_id': '',
        'project_id': ':memory:',
        'generation': int(res.get('generation') or 0),
        'reused': False,
        'state': res.get('state') or 'ready',
    }


@router.post('/review/page')
async def review_page(req: ReviewPageIn, state: AppState = Depends(require_project)):
    from services.name_review import page
    from services.name_readiness import ensure_name_data
    db = state.db
    db_path = getattr(db, 'db_path', None)
    gdir = _project_game_dir(state)
    from services.name_snapshot import read_summary, save_scan
    readiness = await state.run_sync(_readiness_snapshot, state, db)
    summary = await state.run_sync(read_summary, db)
    if state.db is not db:
        raise ApiError(409, 'STALE_SCOPE', '项目已切换，请重新打开审查')
    job_id = readiness.get('job_id') or ''
    first = not summary['scanned']
    # 规则升级还要重建未锁定的原文模板，不能只刷新列表后把旧模板当成最新结果。
    upgrade = readiness['generation'] > 0 and 'analysis_component_stale' in readiness['reasons']
    refresh = (req.background_refresh and summary['stale'] and req.pending and req.deep
               and hasattr(state, 'schedule_name_preparation') and db_path and str(db_path) != ':memory:')
    if req.rescan or ((first or refresh or upgrade) and not job_id):
        trigger = 'rescan' if req.rescan or upgrade else ('refresh_review' if refresh else 'before_use')
        if (hasattr(state, 'schedule_name_preparation')
                and db_path and str(db_path) != ':memory:'):
            try:
                task = state.schedule_name_preparation(
                    db_path, game_work_dir=gdir, trigger=trigger, force_verify=req.rescan,
                    subscriber='ui', start_generation=readiness['generation'],
                    project_label=getattr(state, 'current_project', ''),
                )
                job_id = task['job_id']
            except RuntimeError as exc:
                raise ApiError(409, 'PROJECT_BUSY', str(exc)) from exc
        else:
            await state.run_sync(lambda: ensure_name_data(
                db, trigger, game_work_dir=gdir, force_verify=req.rescan))
            summary = await state.run_sync(lambda: save_scan(db, force=True))
            readiness = await state.run_sync(_readiness_snapshot, state, db)
    preparing = bool(job_id)
    if preparing:
        # 不在旧版分页请求中重复扫描，后台任务完成后客户端会重取。
        data = dict(chosen=[], rows=[], counts={}, buckets={}, reason_counts={},
                    proposed={}, ai_count=0, smart_count=0, tab=req.tab or 'ready',
                    page=1, total=0, digest='')
    else:
        # 非默认范围只计算当前列表，避免全量快照替换当前索引后再重建一次。
        if summary['stale'] and req.pending and req.deep:
            # 用户改动了项目内的数据。只刷新库内分类，不重新解析源码。
            try:
                from services.name_snapshot import refresh_stale_scan
                summary = await state.run_sync(refresh_stale_scan, db)
            except ValueError as exc:
                raise ApiError(409, 'STALE_SCOPE', str(exc)) from exc
        from services.name_discovery import processed_names
        records = await state.run_sync(processed_names, db, req)
        data = await state.run_sync(page, db, req.model_copy(update={'rescan': False}), processed_names=records)
    data['role_issues'] = None if summary['stale'] else summary['role_issues']
    data['discovery_words'] = None if summary['stale'] else summary['discovery_words']
    stale = bool(preparing or summary['stale'])
    data['readiness'] = {
        **readiness,
        'scanned': summary['scanned'],
        'preparing': preparing,
        'stale': stale,
        'job_id': job_id,
    }
    data['preparing'] = preparing
    data['stale'] = stale
    data['job_id'] = job_id
    data['generation'] = int(readiness.get('generation') or 0)
    return data


@router.post('/review/list')
async def review_list(req: ReviewIn, state: AppState = Depends(require_project)):
    from services.name_review import scan
    return await state.run_sync(scan, state.db, req.pending, req.deep)


def _name_review_guard(state, db, generation, policy_revision, target_language):
    """校验排队、模型请求和写回期间项目及已提交的人名数据版本。"""
    def check():
        if state.db is not db:
            raise ApiError(409, 'STALE_SCOPE', '当前项目已切换，请重新预览')
        prep = getattr(state, 'name_prep', None)
        path = getattr(db, 'db_path', None)
        if prep is not None and path and str(path) != ':memory:':
            active = prep.get_active(path)
            if active is not None:
                raise ApiError(409, 'NAME_DATA_PREPARING', '人名数据正在准备，请完成后重新预览')
        current = db.get_name_data_state() if hasattr(db, 'get_name_data_state') else {}
        if (current.get('status') == 'failed'
                or int(current.get('generation') or 0) != generation
                or (hasattr(db, 'get_name_policy_meta')
                    and int(db.get_name_policy_meta()['revision']) != policy_revision)
                or (hasattr(db, 'get_meta')
                    and (db.get_meta('tl_target_language') or 'chinese').strip() != target_language)
                or state.db is not db):
            raise ApiError(409, 'STALE_SCOPE', '人名数据或策略已改变，请重新扫描并重新预览')
    return check


@router.post('/review/start')
async def review_start(req: ReviewIn, state: AppState = Depends(editing('review.prepare', '准备人名审查'))):
    from services.name_review import review
    if not state.translator:
        raise ApiError(409, 'NO_TRANSLATOR', '请先配置模型')
    db = state.db
    def snapshot():
        return (_readiness_snapshot(state, db), db.get_name_policy_meta()['revision'],
                (db.get_meta('tl_target_language') or 'chinese').strip())
    snap, revision, layer = await state.run_sync(snapshot)
    if snap.get('preparing'):
        raise ApiError(
            409,
            'NAME_DATA_PREPARING',
            '人名数据正在后台准备或重扫，请等待完成后再启动 AI 审查',
            {'job_id': snap.get('job_id')},
        )
    guard = _name_review_guard(state, db, snap['generation'], revision, layer)
    await state.run_sync(guard)

    async def body(job, translator):
        from .name_dispatch import _Phase, _log_review_result
        mode = 'deep' if req.deep and not req.smart else 'smart'
        scope = f'选中 {len(set(req.keys))} 条' if req.keys is not None else '当前范围'
        job.emit_log(f'正在核对{scope}的人名关联，准备{"深度" if mode == "deep" else "智能"}审查')
        result = await state.run_sync(review, db, translator, mode,
                                      req.pending, set(req.keys) if req.keys is not None else None,
                                      _Phase(job), req.deep, guard=guard)
        _log_review_result(job, result)
        job.emit_progress(1., f"人名审查完成，已保存 {result['reviewed']} 条")
        return result

    return await start_model_job(state, 'names.review', '人名关联审查', {}, body)


class ReviewChange(BaseModel):
    key: str
    fingerprint: str
    links: list[dict] = []
    positions: list[dict] | None = None
    partial_save: bool = False
    restore_event: int | None = Field(None, gt=0)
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


@router.get('/review/history/{kind}/{row_id}')
async def review_history(kind: Literal['dialogue', 'ui'], row_id: int,
                         state: AppState = Depends(require_project)):
    return await state.db_call(state.db.name_decision_history, kind, row_id)


@router.post('/review/apply')
async def review_apply(req: ApplyReviewIn, state: AppState = Depends(editing('names.structure', '修改人名关联'))):
    for change in req.changes:
        if change.restore_event and (change.links or change.positions is not None or change.proposed
                                     or change.partial_save or change.ignore or change.undo_ignore
                                     or change.undo_processed):
            raise ApiError(400, 'BAD_SELECTION', '撤销历史不能与其他决定同时提交')
        if (change.ignore or change.undo_ignore or change.undo_processed) and (
                change.positions is not None or change.partial_save):
            raise ApiError(400, 'BAD_SELECTION', '忽略或撤销不能同时提交位置决定')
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
    discovery: bool = False


@router.post('/review/add')
async def add_review_name(req: AddReviewName, state: AppState = Depends(editing('names.structure', '修改人名关联'))):
    from services.name_template import RESERVED
    name = req.name.strip()
    if not name or len(name) > 100 or RESERVED.search(name) or any(c in name for c in '[]{}\r\n'):
        raise ApiError(400, 'BAD_NAME', '请填写有效的角色名')
    if req.discovery:
        return await _process_discovery(state, name, 'add')
    def add():
        if any(c['display_name'] == name for c in state.db.get_characters()):
            raise ApiError(409, 'DUPLICATE_NAME', '同名角色已存在')
        state.db.insert_characters([{'display_name': name}])
    await state.db_call(add)
    return {'ok': True}


@router.get('/review/count')
async def review_count(state: AppState = Depends(require_project)):
    """概览与管理页只读最近扫描的统计。"""
    from services.name_snapshot import read_summary
    db = state.db

    def count():
        summary = read_summary(db)
        info = _readiness_snapshot(state, db)
        from services.name_matching.resources import LANGUAGE_PACKS, base_language
        profile = db.build_language_config()
        code = profile.project_language or 'und'
        pack = LANGUAGE_PACKS.get(base_language(code))
        return {
            **summary,
            'language_summary': {
                'source': pack.name_zh if pack and code != 'und' else '未确定',
                'mode': profile.mode,
                'layer': db.get_meta('tl_target_language') or '',
            },
            'generation': info['generation'], 'readiness': info,
            'ruleset': info['ruleset'], 'ruleset_origin': info['ruleset_origin'],
            'latest_revertible_ruleset_event': info['latest_revertible_ruleset_event'],
            'preparing': info['preparing'], 'job_id': info['job_id'],
            'stale': summary['stale'] or info['preparing'],
        }
    return await state.run_sync(count)


class DiscoveryIn(BaseModel):
    pending: bool = True
    include_sentences: bool = False
    compact: bool = False
    kind: Literal['', 'dialogue', 'ui'] = ''
    search: str = ''


@router.post('/review/discovery')
async def review_discovery(req: DiscoveryIn = DiscoveryIn(),
                           state: AppState = Depends(require_project)):
    """独立未知专名发现汇总视图（零模型调用）。"""
    from services.name_review import build_discovery_summary
    from services.name_review_positions import serialize_discovery_spans
    db = state.db
    def _run():
        rows = db.review_index(req.pending, True)
        summary = build_discovery_summary(rows.values(), search=req.search, kind=req.kind)
        if req.compact:
            summary['compact'] = True
            for item in summary['items']:
                item['samples'] = item['samples'][:1]
                item.pop('files', None)
            summary['sentences'] = {}
        elif req.include_sentences:
            # 同一句中出现多个候选时，正文只返回一次。按行保留重复命中次数与真实码点位置。
            from collections import Counter
            sentences = {}
            for item in summary['items']:
                item.pop('files', None)
                item.pop('samples', None)
                for key in item['row_keys']:
                    if key not in sentences:
                        row = rows[key]
                        sentences[key] = dict(
                            original=row['original'],
                            kind=row['kind'],
                            speaker=row.get('speaker', ''),
                            hits=Counter(w.casefold() for w in row['discovery_refs']),
                            spans=serialize_discovery_spans(
                                row['original'], row.get('unknown_spans'),
                            ),
                        )
            summary['sentences'] = sentences
        summary['dismissed'] = db.get_dismissed_discovery_words()
        return summary
    return await state.run_sync(_run)


class ReviewExamplesIn(BaseModel):
    keys: list[str] = Field(min_length=1, max_length=30)
    pending: bool = True


@router.post('/review/examples')
async def review_examples(req: ReviewExamplesIn, state: AppState = Depends(require_project)):
    """Resolve only the visible examples, with the same position data as the review page."""
    from services.name_review import _strip_private
    db = state.db

    def load():
        index = db.review_index(req.pending, True)
        names = db.name_templates()
        return [_strip_private(index[key], names=names) for key in dict.fromkeys(req.keys)
                if key in index]

    rows = await state.run_sync(load)
    if state.db is not db:
        raise ApiError(409, 'STALE_SCOPE', '项目已切换，请重新打开例句')
    return rows


@router.get('/short-names/diagnostics')
async def get_short_name_diagnostics(
    pending: bool = True,
    search: str = '',
    source_lang: str = '',
    state: AppState = Depends(require_project),
):
    """G1 只读短称与全名冲突诊断（不生成新标记、不提供批量绑定）。"""
    from services.name_review import build_short_name_diagnostics

    def _run():
        db = state.db
        rows = list(db.review_index(pending, True).values())
        names = db.name_templates()
        return build_short_name_diagnostics(rows, names, search=search, source_lang=source_lang)
    return await state.run_sync(_run)


class DiscoveryWordIn(BaseModel):
    word: str


@router.post('/review/discovery/dismiss')
async def dismiss_discovery(req: DiscoveryWordIn, state: AppState = Depends(editing('names.structure', '修改人名关联'))):
    word = req.word.strip()
    if not word:
        raise ApiError(400, 'BAD_WORD', '请提供有效词条')
    return await _process_discovery(state, word, 'dismiss')


@router.post('/review/discovery/restore')
async def restore_discovery(req: DiscoveryWordIn, state: AppState = Depends(editing('names.structure', '修改人名关联'))):
    word = req.word.strip()
    if not word:
        raise ApiError(400, 'BAD_WORD', '请提供有效词条')
    from services.name_discovery import restore
    restored = await state.db_call(restore, state.db, word)
    return {'ok': True, 'restored': restored}


@router.post('/review/discovery/to-glossary')
async def discovery_to_glossary(req: DiscoveryWordIn, state: AppState = Depends(editing('names.structure', '修改人名关联'))):
    """将发现的未知专名转为术语候选，并标为非人名以免重复提示。"""
    from services.name_template import RESERVED
    word = req.word.strip()
    if not word or len(word) > 100 or RESERVED.search(word):
        raise ApiError(400, 'BAD_WORD', '请提供有效词条')

    return await _process_discovery(state, word, 'to-glossary')


async def _process_discovery(state, word, kind):
    from services.name_discovery import process
    try:
        return await state.db_call(process, state.db, word, kind)
    except ValueError as exc:
        raise ApiError(409, 'DISCOVERY_CHANGED', str(exc)) from exc


class DiscoveryUndoIn(BaseModel):
    action_id: int


@router.post('/review/discovery/undo')
async def undo_discovery(req: DiscoveryUndoIn, state: AppState = Depends(editing('names.structure', '修改人名关联'))):
    from services.name_discovery import undo
    try:
        return await state.db_call(undo, state.db, req.action_id)
    except ValueError as exc:
        raise ApiError(409, 'DISCOVERY_CHANGED', str(exc)) from exc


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
async def policy_apply(req: PolicyOpsIn, state: AppState = Depends(editing('names.structure', '修改人名关联'))):
    from services.name_policy import apply_policy_changes
    try:
        return await state.run_sync(apply_policy_changes, state.db, req.operations, req.digest)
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
async def policy_undo_apply(req: PolicyUndoIn, state: AppState = Depends(editing('names.structure', '修改人名关联'))):
    from services.name_policy import apply_policy_undo
    try:
        return await state.run_sync(apply_policy_undo, state.db, req.history_id, req.digest)
    except ValueError as exc:
        raise ApiError(409, 'POLICY_UNDO_CONFLICT', str(exc)) from exc


class RulesetRevertIn(BaseModel):
    event_id: int | None = None
    digest: str = ''


@router.post('/ruleset/revert/preview')
async def ruleset_revert_preview(req: RulesetRevertIn = RulesetRevertIn(),
                                 state: AppState = Depends(require_project)):
    from services.name_policy import preview_ruleset_revert
    return await state.run_sync(preview_ruleset_revert, state.db, req.event_id)


@router.post('/ruleset/revert/apply')
async def ruleset_revert_apply(req: RulesetRevertIn, state: AppState = Depends(editing('names.structure', '修改人名关联'))):
    from services.name_policy import apply_ruleset_revert
    try:
        return await state.run_sync(apply_ruleset_revert, state.db, req.event_id, req.digest)
    except ValueError as exc:
        raise ApiError(409, 'RULESET_REVERT_CONFLICT', str(exc)) from exc


class RenameCheckIn(BaseModel):
    character_id: int


@router.post('/policy/rename-check')
async def policy_rename_check(req: RenameCheckIn, state: AppState = Depends(require_project)):
    from services.name_policy import check_group_rename_impact
    return await state.run_sync(check_group_rename_impact, state.db, req.character_id)


# ==================== 源语言配置与模板层审计（零模型调用） ====================

class LegacyTargetIn(BaseModel):
    project: str
    layer: str
    locale: str


@router.post('/language/confirm-target', include_in_schema=False)
async def confirm_legacy_target(req: LegacyTargetIn, state: AppState = Depends(editing('language.edit', '修改语言或翻译层'))):
    from services.translation_targets import confirm_legacy, target_info
    db = state.db

    def apply():
        if db is not state.db or state.current_project != req.project:
            raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新核对')
        try:
            confirm_legacy(db, req.layer, req.locale)
        except ValueError as exc:
            raise ApiError(409, 'TARGET_CHANGED', str(exc)) from exc
        state._set_project_prompts(db)
        return target_info(db)

    return await state.db_call(apply)


@router.get('/language')
async def get_language_settings(state: AppState = Depends(require_project)):
    """获取当前项目的源语言配置、离线检测摘要与 40 语种清单（优先复用已保存快照，避免重复扫全表）。"""
    from services.name_matching.language import detect_project_language_profiles
    from services.translation_targets import target_info
    from services.name_matching.resources import LANGUAGE_PACKS, base_language, list_supported_languages

    def _run():
        db = state.db
        profiles = db.get_source_language_profiles() if hasattr(db, 'get_source_language_profiles') else []
        cfg = db.build_language_config() if hasattr(db, 'build_language_config') else None
        prof_map = {(p['scope_type'], p['scope_key']): p for p in profiles}
        proj_p = prof_map.get(('project', ''))
        if proj_p and proj_p.get('detected_lang'):
            def _zh_name(code: str) -> str:
                if not code or code == 'und':
                    return '未确定'
                pk = LANGUAGE_PACKS.get(base_language(code))
                return pk.name_zh if pk else code
            p_lang = proj_p.get('detected_lang') or 'und'
            ui_p = prof_map.get(('bucket', 'ui'), {})
            eng_p = prof_map.get(('bucket', 'engine_ui'), {})
            eng_lang = eng_p.get('detected_lang') or 'en'
            ui_lang = ui_p.get('detected_lang') or 'und'
            parts = [f'正文主要为{_zh_name(p_lang)}']
            if eng_lang != 'und' and base_language(eng_lang) != base_language(p_lang):
                parts.append(f'公共界面含{_zh_name(eng_lang)}')
            elif ui_lang != 'und' and base_language(ui_lang) != base_language(p_lang):
                parts.append(f'界面文本含{_zh_name(ui_lang)}')
            detected = {
                'project': {
                    'language': p_lang,
                    'confidence': 'high' if p_lang != 'und' else 'none',
                    'candidates': proj_p.get('candidates') or [],
                    'evidence': proj_p.get('evidence') or [],
                },
                'ui': {'language': ui_lang, 'candidates': ui_p.get('candidates') or [], 'evidence': ui_p.get('evidence') or []},
                'engine_ui': {'language': eng_lang, 'candidates': eng_p.get('candidates') or [], 'evidence': eng_p.get('evidence') or []},
                'summary': '，'.join(parts),
                'detector_version': proj_p.get('detector_version') or '',
            }
        else:
            # 未保存检测结果时使用轻量化抽样 + 缓存，避免每次打开设置面板全表扫描 12 万行阻塞 DB 锁
            cache_stamp = (id(getattr(db, '_conn', None)), getattr(db, '_review_epoch', 0))
            cached_det = getattr(db, '_detected_lang_cache', None)
            if cached_det and cached_det[0] == cache_stamp:
                detected = cached_det[1]
            else:
                raw_dlg, raw_ui = [], []
                with db._lock:
                    if db._conn is None:
                        db.connect()
                    cur = db._conn.cursor()
                    cur.row_factory = None
                    try:
                        cur.execute("SELECT file_path, original_text FROM dialogues ORDER BY id LIMIT 600")
                        raw_dlg = cur.fetchall()
                        cur.execute("SELECT file_path, original_text FROM ui_texts ORDER BY id LIMIT 400")
                        raw_ui = cur.fetchall()
                    finally:
                        cur.close()
                sample_rows = [
                    {'kind': 'dialogue', 'file': f, 'original': o} for f, o in raw_dlg
                ] + [
                    {'kind': 'ui', 'file': f, 'original': o} for f, o in raw_ui
                ]
                known = [c['display_name'] for c in db.get_characters() if c.get('display_name')]
                detected = detect_project_language_profiles(sample_rows, known_names=known)
                if hasattr(db, '_detected_lang_cache'):
                    db._detected_lang_cache = (cache_stamp, detected)
        return {
            'mode': cfg.mode if cfg else 'auto',
            'project_language': cfg.project_language if cfg else 'und',
            'ui_language': cfg.ui_language if cfg else 'und',
            'engine_ui_language': cfg.engine_ui_language if cfg else 'en',
            'file_overrides': dict(cfg.file_overrides) if cfg else {},
            'scene_overrides': dict(cfg.scene_overrides) if cfg else {},
            'row_overrides': dict(cfg.row_overrides) if cfg else {},
            'profiles': profiles,
            'detected': detected,
            'tl_target_language': db.get_meta('tl_target_language') or '',
            'target': target_info(db),
            'supported_languages': list_supported_languages(),
        }
    return await state.run_sync(_run)


@router.get('/language/scopes')
async def list_language_scopes(
    kind: str = '',
    q: str = '',
    row_key: str = '',
    limit: int = 60,
    state: AppState = Depends(require_project),
):
    """只读列出可纠正的文件、场景与单行，供概览语言面板按需加载。"""
    from services.name_matching.resources import normalize_bcp47

    wanted_kind = (kind or '').strip().lower()
    if wanted_kind not in ('', 'dialogue', 'ui'):
        raise ApiError(422, 'INVALID_LANGUAGE_SCOPE', 'kind 只能是 dialogue 或 ui')
    needle = (q or '').strip()[:200]
    exact_key = (row_key or '').strip()[:100]
    wanted_limit = max(1, min(int(limit), 200))
    if exact_key and not exact_key.startswith(('dialogue-', 'ui-')):
        raise ApiError(422, 'INVALID_LANGUAGE_SCOPE', 'row_key 必须为 dialogue-<id> 或 ui-<id>')

    def _run():
        db = state.db
        cfg = db.build_language_config()
        profiles = db.get_source_language_profiles() if hasattr(db, 'get_source_language_profiles') else []
        prof = {(p['scope_type'], p['scope_key']): p for p in profiles}
        known = sorted({
            (c.get('display_name') or '').strip() for c in db.get_characters()
            if (c.get('display_name') or '').strip() and not c.get('is_placeholder')
        })

        def _scope(st: str, key: str) -> dict:
            p = prof.get((st, key), {})
            mode = p.get('mode') or 'inherit'
            override = normalize_bcp47(p.get('override_lang') or '') if p.get('override_lang') else ''
            detected = normalize_bcp47(p.get('detected_lang') or 'und') if p.get('detected_lang') else 'und'
            if mode == 'und':
                effective, source = 'und', 'scope_und'
            elif override and override != 'und':
                effective, source = override, 'manual_override'
            elif detected != 'und':
                effective, source = detected, 'auto_detected'
            elif st == 'project':
                effective, source = (cfg.project_language or 'und'), 'project_setting'
            else:
                effective, source = (cfg.project_language or 'und'), 'project_inherited'
            return {
                'override': '' if mode in ('auto', 'inherit') else override,
                # 手工锁定时 detected_lang 也会被写成锁定值，不能再把它当作自动识别结果展示。
                'detected': detected if mode in ('auto', 'inherit') else '',
                'effective': effective,
                'source': source,
                'mode': mode,
                'revision': int(p.get('revision') or 0),
            }

        with db._lock:
            if db._conn is None:
                db.connect()
            conn = db._conn
            file_stats: dict[str, dict] = {}
            scene_stats: dict[str, dict] = {}
            for table, row_kind in (('dialogues', 'dialogue'), ('ui_texts', 'ui')):
                for f, n in conn.execute(
                    f"SELECT COALESCE(file_path, ''), COUNT(*) FROM {table} GROUP BY COALESCE(file_path, '')"
                ).fetchall():
                    if not f:
                        continue
                    item = file_stats.setdefault(f, {'key': f, 'dialogue': 0, 'ui': 0, 'total': 0})
                    item[row_kind] += int(n or 0)
                    item['total'] += int(n or 0)
                for label, n in conn.execute(
                    f"SELECT label, COUNT(*) FROM {table} WHERE COALESCE(label, '')<>'' GROUP BY label"
                ).fetchall():
                    item = scene_stats.setdefault(label, {'key': label, 'dialogue': 0, 'ui': 0, 'total': 0})
                    item[row_kind] += int(n or 0)
                    item['total'] += int(n or 0)

            esc = needle.lower().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
            like = f'%{esc}%'
            row_sets = []
            if exact_key:
                ek_kind, _, ek_id = exact_key.partition('-')
                if wanted_kind and wanted_kind != ek_kind:
                    row_sets = []
                else:
                    tab = 'dialogues' if ek_kind == 'dialogue' else 'ui_texts'
                    spk = 'character' if ek_kind == 'dialogue' else "''"
                    row_sets.append((ek_kind, conn.execute(
                        f"SELECT id, file_path, line_number, label, {spk}, original_text "
                        f"FROM {tab} WHERE id=? AND CAST(id AS TEXT)=?", (int(ek_id) if ek_id.isdigit() else -1, ek_id)
                    ).fetchall()))
            elif needle:
                for tab, row_kind in (('dialogues', 'dialogue'), ('ui_texts', 'ui')):
                    if wanted_kind and wanted_kind != row_kind:
                        continue
                    spk = 'character' if row_kind == 'dialogue' else "''"
                    row_sets.append((row_kind, conn.execute(
                        f"SELECT id, file_path, line_number, label, {spk}, original_text FROM {tab} "
                        "WHERE lower(COALESCE(original_text,'')) LIKE ? ESCAPE '\\' "
                        "OR lower(COALESCE(file_path,'')) LIKE ? ESCAPE '\\' "
                        "OR lower(COALESCE(label,'')) LIKE ? ESCAPE '\\' "
                        "OR CAST(id AS TEXT) LIKE ? ESCAPE '\\' "
                        f"ORDER BY file_path, line_number, id LIMIT ?", (like, like, like, like, wanted_limit)
                    ).fetchall()))

        def _row_payload(row_kind: str, t) -> dict:
            rid, f, line, label, speaker, original = t
            rk = f'{row_kind}-{rid}'
            lang, source = cfg.resolve(
                original or '', kind=row_kind, file_path=f or '', label=label or '',
                row_key=rk, known_names=known,
            )
            p = prof.get(('row', rk), {})
            p_mode = p.get('mode') or 'inherit'
            p_override = p.get('override_lang') or ''
            p_detected = p.get('detected_lang') or ''
            return {
                'row_key': rk, 'kind': row_kind, 'id': int(rid), 'file': f or '',
                'line': int(line or 0), 'label': label or '', 'speaker': speaker or '',
                'original': (original or '')[:180],
                'override': normalize_bcp47(p_override) if p_override and p_mode != 'auto' else '',
                'detected': normalize_bcp47(p_detected) if p_detected and p_mode in ('auto', 'inherit') else '',
                'effective': lang, 'source': source, 'mode': p_mode,
                'revision': int(p.get('revision') or 0),
            }

        rows = sorted(
            (_row_payload(k, t) for k, batch in row_sets for t in batch),
            key=lambda r: (r['file'], r['line'], r['kind'], r['id']),
        )[:wanted_limit if (needle or exact_key) else 0]
        files = []
        for f, item in sorted(file_stats.items(), key=lambda kv: (-kv[1]['total'], kv[0])):
            files.append({**item, **_scope('file', f)})
        scenes = []
        for label, item in sorted(scene_stats.items(), key=lambda kv: (-kv[1]['total'], kv[0])):
            scenes.append({**item, **_scope('scene', label)})
        return {
            'project': _scope('project', ''), 'files': files, 'scenes': scenes, 'rows': rows,
            'row_query': {'kind': wanted_kind, 'q': needle, 'row_key': exact_key, 'limit': wanted_limit},
        }

    return await state.run_sync(_run)


class LanguageDetectIn(BaseModel):
    save: bool = True


@router.post('/language/detect')
async def detect_language_api(req: LanguageDetectIn = LanguageDetectIn(),
                              state: AppState = Depends(require_project)):
    """离线零 Token 检测项目源语言；save=True 时仅写入自动检测差异，严格保留已有锁定/人工覆盖。"""
    from services.name_matching.language import plan_language_profile_updates
    db = state.db

    def _run():
        # 与首次扫描使用相同的角色集合。识别只需原文和来源，不需要渲染译文。
        known = sorted({c['display_name'].strip() for c in db.get_characters()
                        if (c.get('display_name') or '').strip() and not c.get('is_placeholder')})
        with db._lock:
            rows = [
                {'kind': kind, 'file': f, 'original': text}
                for table, kind in (('dialogues', 'dialogue'), ('ui_texts', 'ui'))
                for f, text in db._conn.execute(f'SELECT file_path, original_text FROM {table} ORDER BY id')
            ]
        existing = db.get_source_language_profiles() if hasattr(db, 'get_source_language_profiles') else []
        plan = plan_language_profile_updates(rows, known_names=known, existing_profiles=existing)
        if req.save and plan['changed'] and hasattr(db, 'set_source_language_profile'):
            with db.exclusive_transaction() as conn:
                if state.db is not db or db.get_source_language_profiles() != existing:
                    raise ApiError(409, 'STALE_SCOPE', '项目或语言配置已变化，请重新识别')
                for st, sk in plan['deletes']:
                    db._delete_source_language_profile_conn(conn, st, sk)
                for u in plan['upserts']:
                    db._write_source_language_profile_conn(
                        conn,
                        u['scope_type'],
                        u['scope_key'],
                        mode=u['mode'],
                        detected_lang=u['detected_lang'],
                        override_lang=u['override_lang'],
                        candidates=u.get('candidates'),
                        evidence=u.get('evidence'),
                        detector_version=u.get('detector_version', ''),
                    )
            if hasattr(db, 'invalidate_name_caches'):
                db.invalidate_name_caches()
            if hasattr(db, 'refresh_name_sources'):
                db.refresh_name_sources()
        return {**plan['detected'], 'status': plan['status'], 'issues': plan['issues'],
                'changed': bool(req.save and plan['changed'])}
    if req.save:
        with state.jobs.reserve('language.edit', '保存语言检测结果', state.current_project):
            return await state.db_call(_run)
    return await state.run_sync(_run)


class LanguageUpdateIn(BaseModel):
    scope_type: Literal['project', 'file', 'scene', 'row'] = 'project'
    scope_key: str = ''
    mode: Literal['auto', 'locked', 'und'] = 'auto'
    language: str = 'und'
    clear: bool = False
    digest: str = ''


def _preview_language_change(db, req: LanguageUpdateIn) -> dict:
    import hashlib
    import json
    from services.name_matching.language import LanguageConfig
    from services.name_matching.resources import normalize_bcp47
    from services.name_template import NameTemplates

    cur_cfg = db.build_language_config()
    norm_lang = normalize_bcp47(req.language)

    next_file = dict(cur_cfg.file_overrides)
    next_scene = dict(cur_cfg.scene_overrides)
    next_row = dict(cur_cfg.row_overrides)
    next_mode = cur_cfg.mode
    next_proj = cur_cfg.project_language

    if req.scope_type == 'project':
        next_mode = req.mode
        if req.mode == 'und':
            next_proj = 'und'
        elif req.mode == 'auto':
            existing_proj = {
                (p['scope_type'], p['scope_key']): p
                for p in db.get_source_language_profiles()
            }.get(('project', ''), {})
            det_lang = normalize_bcp47(existing_proj.get('detected_lang', 'und'))
            next_proj = det_lang if det_lang != 'und' else norm_lang
        else:
            next_proj = norm_lang
    elif req.scope_type == 'file':
        if req.clear or norm_lang == 'und':
            next_file.pop(req.scope_key, None)
        else:
            next_file[req.scope_key] = norm_lang
    elif req.scope_type == 'scene':
        if req.clear or norm_lang == 'und':
            next_scene.pop(req.scope_key, None)
        else:
            next_scene[req.scope_key] = norm_lang
    elif req.scope_type == 'row':
        if req.clear or norm_lang == 'und':
            next_row.pop(req.scope_key, None)
        else:
            next_row[req.scope_key] = norm_lang

    next_cfg = LanguageConfig(
        mode=next_mode,
        project_language=next_proj,
        ui_language=cur_cfg.ui_language,
        engine_ui_language=cur_cfg.engine_ui_language,
        file_overrides=next_file,
        scene_overrides=next_scene,
        row_overrides=next_row,
        auto_file_profiles=dict(cur_cfg.auto_file_profiles),
        auto_scene_profiles=dict(cur_cfg.auto_scene_profiles),
    )

    chars = db.get_characters()
    val = db.validated_name_policies()
    meta = db.get_name_policy_meta()
    sfs = db.get_name_surface_forms()
    before_t = NameTemplates(
        chars, policies=val['active_policies'], identity_map=val['active_identity_map'],
        distinct_display_names=val['active_distinct_names'], ruleset=meta['ruleset'],
        language_config=cur_cfg, surface_forms=sfs,
    )
    after_t = NameTemplates(
        chars, policies=val['active_policies'], identity_map=val['active_identity_map'],
        distinct_display_names=val['active_distinct_names'], ruleset=meta['ruleset'],
        language_config=next_cfg, surface_forms=sfs,
    )
    rows = db._review_rows(True)
    added = removed = changed = historical_impact = 0
    samples = []
    template_diffs: list[tuple[str, int, str, str, str]] = []
    for r in rows:
        orig = r['original']
        kind = r['kind']
        fpath = r.get('file', '')
        lbl = r.get('label', '')
        rk = f"{kind}-{r['id']}"
        b_an = before_t.analyze(orig, include_unknown=False, kind=kind, file_path=fpath, label=lbl, row_key=rk)
        a_an = after_t.analyze(orig, include_unknown=False, kind=kind, file_path=fpath, label=lbl, row_key=rk)
        if not r.get('dst') and not r.get('_decisions') and int(r.get('reviewed') or 0) == 0:
            old_src = r.get('src') or ''
            if a_an['source_template'] != old_src:
                tbl = 'dialogues' if kind == 'dialogue' else 'ui_texts'
                template_diffs.append((tbl, int(r['id']), orig, old_src, a_an['source_template']))
        if b_an['source_template'] != a_an['source_template'] or len(b_an['unresolved_spans']) != len(a_an['unresolved_spans']):
            changed += 1
            if not b_an['source_template'] and a_an['source_template']:
                added += 1
            elif b_an['source_template'] and not a_an['source_template']:
                removed += 1
            if r.get('dst'):
                historical_impact += 1
            if len(samples) < 12:
                samples.append({
                    'key': rk,
                    'original': orig[:140],
                    'before_lang': b_an['lang'],
                    'after_lang': a_an['lang'],
                    'before_source': b_an['source_template'],
                    'after_source': a_an['source_template'],
                })

    digest = hashlib.sha256(json.dumps({
        'req': req.model_dump(exclude={'digest'}),
        'project_id': db.get_meta('translation_project_id'),
        'generation': db.get_meta('workspace_generation'),
        'cur_mode': cur_cfg.mode,
        'cur_proj': cur_cfg.project_language,
        'cur_ui': cur_cfg.ui_language,
        'cur_eng_ui': cur_cfg.engine_ui_language,
        'cur_files': sorted(cur_cfg.file_overrides.items()),
        'cur_scenes': sorted(cur_cfg.scene_overrides.items()),
        'cur_rows': sorted(cur_cfg.row_overrides.items()),
        'cur_auto_files': sorted(cur_cfg.auto_file_profiles.items()),
        'policy_rev': int(meta['revision']),
        'changed': changed,
        'added': added,
        'removed': removed,
    }, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()

    return {
        'affected_rows': changed,
        'added_auto': added,
        'removed_auto': removed,
        'historical_bound_impact': historical_impact,
        'samples': samples,
        'digest': digest,
        '_template_diffs': template_diffs,
    }


@router.post('/language/preview')
async def preview_language_change(req: LanguageUpdateIn, state: AppState = Depends(require_project)):
    """预览切换项目或文件源语言对人名匹配、新增/撤回与历史绑定的影响。"""
    def _pv():
        res = _preview_language_change(state.db, req)
        res.pop('_template_diffs', None)
        return res
    return await state.run_sync(_pv)


@router.post('/language/apply')
async def apply_language_change(req: LanguageUpdateIn, state: AppState = Depends(editing('language.edit', '修改语言或翻译层'))):
    """锁外校验摘要并计算差异，再在极短独占写事务内应用源语言配置与模板差异。"""
    from services.name_matching.resources import normalize_bcp47

    def _apply():
        db = state.db
        if not (req.digest or '').strip():
            raise ValueError('缺少预览摘要，请先预览语言变更影响后再确认应用')
        with db._lock:
            if db._conn is None:
                db.connect()
            stamp_before = db._review_stamp(True, True)
        pv = _preview_language_change(db, req)
        diffs = pv.pop('_template_diffs', [])
        if pv['digest'] != req.digest:
            raise ValueError('语言配置或项目状态已变化，请重新预览后再应用')
        norm_lang = normalize_bcp47(req.language)
        existing_proj = (
            {
                (p['scope_type'], p['scope_key']): p
                for p in db.get_source_language_profiles()
            }.get(('project', ''), {})
            if req.scope_type == 'project'
            else {}
        )
        with db.exclusive_transaction() as conn:
            if db._review_stamp(True, True) != stamp_before:
                raise ValueError('语言配置或项目状态已变化，请重新预览后再应用')
            if req.scope_type == 'project':
                db._write_source_language_profile_conn(
                    conn,
                    'project',
                    '',
                    mode=req.mode,
                    detected_lang=existing_proj.get('detected_lang', 'und'),
                    override_lang='' if req.mode in ('und', 'auto') else norm_lang,
                    candidates=existing_proj.get('candidates'),
                    evidence=existing_proj.get('evidence'),
                    detector_version=existing_proj.get('detector_version', ''),
                )
            elif req.clear or norm_lang == 'und':
                db._delete_source_language_profile_conn(conn, req.scope_type, req.scope_key)
            else:
                db._write_source_language_profile_conn(
                    conn,
                    req.scope_type,
                    req.scope_key,
                    mode='locked',
                    detected_lang=norm_lang,
                    override_lang=norm_lang,
                )
            db._apply_template_diffs_conn(conn, diffs)
            db._templates = None
            db._detected_lang_cache = None
            db._role_report_cache = None
            db._review_epoch += 1
        return {'ok': True, 'impact': pv}
    try:
        return await state.run_sync(_apply)
    except ValueError as exc:
        raise ApiError(409, 'LANGUAGE_CONFLICT', str(exc)) from exc


@router.get('/layers')
async def get_tl_layers(include_disk: bool = False, state: AppState = Depends(require_project)):
    """获取翻译模板来源层审计信息（区分大小写，零模型调用；默认仅读库内摘要避免同步重扫磁盘）。"""
    from pathlib import Path
    from tl_parser import inspect_tl_layers

    def _run():
        from services.tl_layer_isolation import list_archive_batches
        db = state.db
        db_summary = db.get_tl_layer_summary() if hasattr(db, 'get_tl_layer_summary') else {}
        archive_batches = list_archive_batches(db, limit=20)
        disk_audit = None
        if include_disk:
            pm = getattr(state, 'project_manager', None)
            cur_proj = getattr(state, 'current_project', '')
            if pm and cur_proj:
                tl_root = Path(pm.project_dir(cur_proj)) / 'game' / 'game' / 'tl'
                target_lang = db.get_meta('tl_target_language') or 'chinese'
                cand = tl_root / target_lang
                if not cand.is_dir() and tl_root.is_dir():
                    for sub in sorted(tl_root.iterdir()):
                        if sub.is_dir() and sub.name.lower() == target_lang.lower():
                            cand = sub
                            break
                if cand.is_dir():
                    disk_audit = inspect_tl_layers(cand, Path(pm.project_dir(cur_proj)) / 'game')
        return {
            'db_summary': db_summary,
            'disk_audit': disk_audit,
            'archive_batches': archive_batches,
        }
    return await state.run_sync(_run)


class LayerMigrateIn(BaseModel):
    source_language: str
    target_language: str | None = None
    digest: str = ''


@router.post('/layers/migrate/preview')
async def preview_tl_layer_migration(req: LayerMigrateIn, state: AppState = Depends(require_project)):
    """预览从非目标层（如 Chinese）向活动目标层（如 chinese）迁移已有译文的影响。"""
    def _run():
        pv = state.db.preview_layer_migration(req.source_language, req.target_language)
        return {k: v for k, v in pv.items() if k != '_plan'}
    return await state.run_sync(_run)


@router.post('/layers/migrate/apply')
async def apply_tl_layer_migration(req: LayerMigrateIn, state: AppState = Depends(editing('language.edit', '修改语言或翻译层'))):
    """校验摘要后把非目标层的已译条目安全迁入活动目标层未译条目（不覆盖已有译文或人工绑定）。"""
    try:
        return await state.run_sync(
            state.db.apply_layer_migration,
            req.source_language,
            req.digest,
            req.target_language,
        )
    except ValueError as exc:
        raise ApiError(409, 'LAYER_MIGRATION_CONFLICT', str(exc)) from exc


class LayerArchiveIn(BaseModel):
    target_language: str | None = None
    digest: str = ''


class LayerRestoreIn(BaseModel):
    batch_id: int | None = None
    digest: str = ''


@router.post('/layers/archive/preview')
async def preview_tl_layer_archive(req: LayerArchiveIn = LayerArchiveIn(),
                                   state: AppState = Depends(require_project)):
    """预览将主表中已确认的非活动层旧行归档移出主表的影响（零修改、保留完整恢复快照）。"""
    from services.tl_layer_isolation import preview_layer_archive
    return await state.db_call(preview_layer_archive, state.db, req.target_language)


@router.post('/layers/archive/apply')
async def apply_tl_layer_archive(req: LayerArchiveIn, state: AppState = Depends(editing('language.edit', '修改语言或翻译层'))):
    """单库事务归档主表中的非活动层旧行并校验行数/译文守恒（普通重扫绝不调用）。"""
    from services.tl_layer_isolation import apply_layer_archive
    from ..project_layers import apply_layer_change
    try:
        return await apply_layer_change(state, apply_layer_archive, req.digest, req.target_language)
    except ValueError as exc:
        raise ApiError(409, 'LAYER_ARCHIVE_CONFLICT', str(exc)) from exc


@router.post('/layers/restore/preview')
async def preview_tl_layer_restore(req: LayerRestoreIn = LayerRestoreIn(),
                                   state: AppState = Depends(require_project)):
    """预览从归档批次恢复非活动层旧行（检查 ID 占用与关联冲突，禁止覆盖新数据）。"""
    from services.tl_layer_isolation import preview_layer_restore
    return await state.db_call(preview_layer_restore, state.db, req.batch_id)


@router.post('/layers/restore/apply')
async def apply_tl_layer_restore(req: LayerRestoreIn, state: AppState = Depends(editing('language.edit', '修改语言或翻译层'))):
    """校验摘要后单库事务原样恢复归档批次（含原 ID、模板、绑定与关联引用）。"""
    from services.tl_layer_isolation import apply_layer_restore
    from ..project_layers import apply_layer_change
    try:
        return await apply_layer_change(state, apply_layer_restore, req.batch_id, req.digest)
    except ValueError as exc:
        raise ApiError(409, 'LAYER_RESTORE_CONFLICT', str(exc)) from exc
