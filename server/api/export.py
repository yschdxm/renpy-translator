"""游戏导出 API：统计信息 + 导出任务"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..deps import require_project
from ..errors import ApiError
from ..state import AppState

from ..tasks.export import (
    start_export_game,
)

router = APIRouter(prefix='/current/export', tags=['export'])


@router.get('/info')
async def export_info(state: AppState = Depends(require_project)):
    from services.translation_targets import target_info
    from .projects import _exports_dir
    from services.game_export import (game_has_language_switch,
                                      language_inline_available,
                                      scan_markup_issues,
                                      scan_override_conflicts)
    from services.original_rpyc import has_original_backup
    d = await state.db_call(state.db.get_dialogue_count)
    u = await state.db_call(state.db.get_ui_text_count)
    n = await state.db_call(state.db.get_char_dict_count)
    total = d['total'] + u['total'] + n['total']
    translated = d['translated'] + u['translated'] + n['translated']
    # 标记校验前置与同名冲突前置均为只读扫描，放 run_sync 执行（内部 DB 查询自带 db._lock），
    # 避免持有全局 db_lock 阻塞 /api/session、/api/current/names 等高频页面读取
    markup_issues = await state.run_sync(scan_markup_issues, state.db)
    override_conflicts = await state.run_sync(scan_override_conflicts, state.db)
    layer_summary = await state.run_sync(
        lambda: state.db.get_tl_layer_summary() if hasattr(state.db, 'get_tl_layer_summary') else {}
    )
    project_dir = state.project_manager.project_dir(state.current_project)
    # 旧项目前置提示：有反编译脚本却没有原始字节码备份——导出包只能带
    # SDK 重编的字节码（任务日志里同样会提示）
    decompiled_meta = await state.db_call(
        state.db.get_meta, 'decompiled_rpy_files')
    legacy_no_backup = bool(decompiled_meta) and not await state.run_sync(
        has_original_backup, project_dir / 'game')
    return {
        'dialogue': d, 'ui': u, 'names': n,
        'total': total, 'translated': translated,
        'percent': (100 if translated >= total else min(99.9, round(translated / total * 100, 1))) if total else 0,
        'target': await state.db_call(target_info, state.db),
        'markup_issues': markup_issues,
        'override_conflicts': override_conflicts,
        'layer_summary': layer_summary,
        'legacy_no_backup': legacy_no_backup,
        # 导出产物只有 exports/{项目名}/{项目名}-translated.zip
        'exports_dir': str(_exports_dir(state, state.current_project)),
        # macOS 来源项目建项时快照了 .app 壳：导出可选套壳产出可双击 .app
        'has_shell': (project_dir / 'app-shell').exists(),
        # 游戏里有没有可注入内嵌语言按钮的设置界面（没有则界面置灰该选项）
        'language_inline_available': await state.run_sync(
            language_inline_available, project_dir / 'game'),
        # 游戏是否自带语言切换按钮（自带则界面置灰浮标与默认中文）
        'language_native_switch': await state.run_sync(
            game_has_language_switch, project_dir / 'game'),
    }


@router.get('/markup-issues')
async def list_markup_issues(state: AppState = Depends(require_project)):
    """标记违规条目完整清单（导出页逐条修订对话框用）"""
    from services.game_export import iter_markup_issues
    rows = await state.db_call(
        lambda: list(iter_markup_issues(state.db)))
    return {'rows': rows}


@router.get('/override-conflicts')
async def list_conflicts(state: AppState = Depends(require_project)):
    """同名冲突完整清单（导出页逐条修订对话框用）"""
    from services.game_export import list_override_conflicts
    rows = await state.db_call(list_override_conflicts, state.db)
    return {'rows': rows}


class MarkupCheckIn(BaseModel):
    kind: str      # dialogue | ui
    id: int


@router.post('/markup-check')
async def markup_check_one(req: MarkupCheckIn,
                           state: AppState = Depends(require_project)):
    """单条复核：修订保存/AI重译后确认该条是否还有违规（免去全量重扫）"""
    import markup_check
    if req.kind == 'dialogue':
        row = await state.db_call(state.db.get_dialogue, req.id)
    elif req.kind == 'ui':
        row = await state.db_call(state.db.get_ui_text, req.id)
    else:
        raise ApiError(400, 'BAD_KIND', f'未知类型: {req.kind}')
    if not row:
        raise ApiError(404, 'NOT_FOUND', f'条目不存在: {req.id}')
    probs = markup_check.check_pair(
        row.get('original_text') or '', row.get('translated_text') or '')
    return {'problems': probs,
            'translated_text': row.get('translated_text') or ''}


class ExportGameReq(BaseModel):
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
    return await start_export_game(state, include_shell, language_switch)
