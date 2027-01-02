"""游戏导出 API：统计信息 + 导出任务"""
from typing import Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ..deps import require_project
from ..errors import ApiError
from ..state import AppState
from .export_fonts import (EXPORT_FONT_SAMPLES, build_font_preview, font_revision,
                           mapped_preview_font, read_preview_font)
from .fonts import FONT_MEDIA, FontError, render_font_preview

from ..tasks.export import (
    start_export_game,
)

router = APIRouter(prefix='/current/export', tags=['export'])


@router.get('/info')
async def export_info(state: AppState = Depends(require_project), request: Request = None):
    from services.translation_targets import target_info
    from .projects import _exports_dir
    from services.game_export import (CorruptDecompiledManifest,
                                      game_has_language_switch,
                                      language_inline_available,
                                      load_decompiled_manifest,
                                      export_injections, snapshot_conflicts)
    from services.original_rpyc import has_original_backup
    from services.player_names import player_name_warnings
    project, db = state.current_project, state.db
    project_dir = state.project_manager.project_dir(project)

    def snapshot():
        if state.db is not db:
            raise ApiError(409, 'NO_PROJECT', '请先打开项目')
        try:
            decompiled = load_decompiled_manifest(db)
        except CorruptDecompiledManifest:
            # 预览仍可用，损坏清单由导出任务在组装前拦截并提示修复。
            decompiled = []
        try:
            dropped = set(load_decompiled_manifest(db, 'dropped_decompiled_files'))
        except CorruptDecompiledManifest:
            dropped = set()
        return (db.get_dialogue_count(), db.get_ui_text_count(), db.get_char_dict_count(),
                target_info(db), db.get_meta('font_default'), db.get_meta('font_replacements'),
                decompiled, db.get_meta('source_platform'), db.quality_snapshot(),
                export_injections(db), db.get_tl_layer_summary(), dropped)

    (d, u, n, target, font_default, font_replacements, decompiled, source_platform,
     data, injections, layer_summary, dropped) = await state.db_call(snapshot)
    total = d['total'] + u['total'] + n['total']
    translated = d['translated'] + u['translated'] + n['translated']
    from services.translation_quality import inspect_snapshot
    checks = await state.run_sync(inspect_snapshot, data)
    name_warnings = await state.run_sync(player_name_warnings, project_dir / 'game/game',
                                         data.texts, injections, dropped, target)
    conflicts = await state.run_sync(snapshot_conflicts, data.texts, injections)
    override_conflicts = {'count': len(conflicts), 'samples': conflicts[:20]}
    # 旧项目前置提示：有反编译脚本却没有原始字节码备份——导出包只能带
    # SDK 重编的字节码（任务日志里同样会提示）
    legacy_no_backup = bool(decompiled) and not await state.run_sync(
        has_original_backup, project_dir / 'game', decompiled)
    font_preview = await state.run_sync(
        build_font_preview, project, project_dir / 'game', target['locale'],
        font_default, font_replacements, request.scope['rt_sid'] if request else '')
    if state.db is not db or project != state.current_project:
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
    return {
        'dialogue': d, 'ui': u, 'names': n,
        'total': total, 'translated': translated,
        'percent': (100 if translated >= total else min(99.9, round(translated / total * 100, 1))) if total else 0,
        'target': target,
        'font_preview': font_preview,
        'markup_issues': checks['markup_issues'],
        'quality': checks['quality'],
        'player_name_warnings': name_warnings,
        'override_conflicts': override_conflicts,
        'layer_summary': layer_summary,
        'legacy_no_backup': legacy_no_backup,
        'source_platform': source_platform,
        'exports_dir': str(_exports_dir(state, project)),
        # macOS 来源项目建项时快照了 .app 壳：导出可选套壳产出可双击 .app
        'has_shell': (project_dir / 'app-shell').exists(),
        # 游戏里有没有可注入内嵌语言按钮的设置界面（没有则界面置灰该选项）
        'language_inline_available': await state.run_sync(
            language_inline_available, project_dir / 'game'),
        # 游戏是否自带语言切换按钮（自带则界面置灰浮标与默认中文）
        'language_native_switch': await state.run_sync(
            game_has_language_switch, project_dir / 'game'),
    }


@router.get('/font/{kind}', response_class=Response)
async def export_font(kind: Literal['file', 'preview'], project: str, name: str,
                      locale: str, revision: str, text: str = '',
                      state: AppState = Depends(require_project)):
    """返回当前导出映射中的预览字体或以同一字体渲染的目标文字。"""
    from services.translation_targets import target_info

    db = state.db
    sample = EXPORT_FONT_SAMPLES.get(locale)
    missing = ApiError(404, 'FONT_NOT_FOUND', '没有可预览的字体文件')

    def snapshot():
        if state.db is not db or state.current_project != project or not sample:
            raise missing
        if target_info(db)['locale'] != locale:
            raise missing
        return db.get_meta('font_default'), db.get_meta('font_replacements')

    default, replacements = await state.db_call(snapshot)
    game_root = state.project_manager.project_dir(project) / 'game'

    def read():
        path = mapped_preview_font(game_root, default, replacements)
        if path is None or path.name != name:
            raise missing
        data = read_preview_font(path)
        if data is None or font_revision(data) != revision:
            raise missing
        if kind == 'preview':
            return render_font_preview(data, text or sample), 'image/png'
        return data, FONT_MEDIA[path.suffix.lower()]

    try:
        data, content_type = await state.run_sync(read)
    except FontError as e:
        raise ApiError(e.status, e.code, e.message)
    if state.db is not db:
        raise missing
    return Response(content=data, media_type=content_type,
                    headers={'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'})


@router.get('/markup-issues')
async def list_markup_issues(state: AppState = Depends(require_project)):
    """标记违规条目完整清单（导出页逐条修订对话框用）"""
    from services.game_export import markup_issues_from_rows
    db = state.db
    data = await state.db_call(db.quality_snapshot)
    rows = await state.run_sync(lambda: list(markup_issues_from_rows(data.texts)))
    if state.db is not db:
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
    return {'rows': rows}


@router.get('/override-conflicts')
async def list_conflicts(state: AppState = Depends(require_project)):
    """同名冲突完整清单（导出页逐条修订对话框用）"""
    from services.game_export import export_injections, snapshot_conflicts
    from services.translation_quality import conflict_revisions
    db, project = state.db, state.current_project

    def snapshot():
        if db is not state.db:
            raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
        return db.quality_snapshot(), export_injections(db)

    data, injections = await state.db_call(snapshot)

    def inspect():
        rows = snapshot_conflicts(data.texts, injections)
        conflict_revisions(data, rows)
        return rows

    rows = await state.run_sync(inspect)
    if db is not state.db or project != state.current_project:
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
    return {'project': project, 'rows': rows,
            'model_revision': state.translator.config.model_revision if state.translator else ''}


class MarkupCheckIn(BaseModel):
    kind: str      # dialogue | ui
    id: int


@router.post('/markup-check')
async def markup_check_one(req: MarkupCheckIn,
                           state: AppState = Depends(require_project)):
    """单条复核：修订保存/AI重译后确认该条是否还有违规（免去全量重扫）"""
    from services.translation_quality import safety_problems
    if req.kind == 'dialogue':
        row = await state.db_call(state.db.get_dialogue, req.id)
    elif req.kind == 'ui':
        row = await state.db_call(state.db.get_ui_text, req.id)
    else:
        raise ApiError(400, 'BAD_KIND', f'未知类型: {req.kind}')
    if not row:
        raise ApiError(404, 'NOT_FOUND', f'条目不存在: {req.id}')
    probs = safety_problems(
        row.get('original_text') or '', row.get('translated_text') or '')
    return {'problems': probs,
            'translated_text': row.get('translated_text') or ''}


class AndroidOptions(BaseModel):
    package: str = ''
    identity: str = 'default'
    offline: bool = False
    license: bool = False
    previous_version: int = Field(default=0, ge=0, lt=2100000000)


class ExportGameReq(BaseModel):
    targets: list[Literal['pc', 'mac', 'android']] | None = None
    android: AndroidOptions | None = None
    supplements: dict[Literal['pc', 'mac', 'android'], str] | None = None
    shell: bool = True   # macOS 项目导出套 .app 壳（无壳项目忽略）
    # 语言切换方式：default 只默认中文 / float 浮标 / inline 内嵌按钮
    language_switch: str = 'inline'


@router.post('/game')
async def export_game(req: ExportGameReq | None = None,
                      state: AppState = Depends(require_project)):
    include_shell = True if req is None else req.shell
    language_switch = 'inline' if req is None else req.language_switch
    from services.game_export import LANGUAGE_SWITCH_MODES
    if language_switch not in LANGUAGE_SWITCH_MODES:
        raise ApiError(400, 'BAD_LANGUAGE_SWITCH',
                       f'不支持的语言切换方式: {language_switch}')
    if req and req.targets is not None:
        if not req.targets or len(set(req.targets)) != len(req.targets):
            raise ApiError(400, 'BAD_TARGETS', '请选择不重复的导出平台')
        return await start_export_game(state, include_shell, language_switch,
                                       targets=req.targets, supplements=req.supplements,
                                       android=(req.android or AndroidOptions()).model_dump())
    return await start_export_game(state, include_shell, language_switch)
