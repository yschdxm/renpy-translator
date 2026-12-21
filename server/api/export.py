"""游戏导出 API：统计信息 + 导出任务"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..deps import require_project
from ..errors import ApiError
from ..state import AppState

router = APIRouter(prefix='/current/export', tags=['export'])


@router.get('/info')
async def export_info(state: AppState = Depends(require_project)):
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


async def start_export_game(state, include_shell: bool = True,
                           language_switch: str = 'inline'):
    """启动导出游戏任务（state 可为 AppState 或项目运行时）"""
    # 未翻译/翻译不完全也允许导出（未译条目保持原文），由任务日志与前端提醒
    counts = {
        'dialogue': await state.db_call(state.db.get_dialogue_count),
        'ui': await state.db_call(state.db.get_ui_text_count),
        'names': await state.db_call(state.db.get_char_dict_count),
    }
    untranslated = {k: v['total'] - v['translated'] for k, v in counts.items()}

    project_dir = state.project_manager.project_dir(state.current_project)
    # 引擎目录在项目根的 game/ 子目录下，版本探测必须基于它
    game_work_dir = project_dir / 'game'

    async def body(job):
        import tempfile
        from pathlib import Path
        from services.game_export import (
            ExportCancelled, GameExporter, load_decompiled_manifest,
            zip_directory)
        from services.game_pipeline import record_sdk_usage
        from services.original_rpyc import restore_original_rpyc
        from .projects import _exports_dir
        from ..jobs import JobCancelled
        from ..sdk_download import ensure_sdk
        # 清单损坏提前拦下：认不出反编译产物就不能继续（详见
        # load_decompiled_manifest），不必等校验做完才失败
        for key in ('decompiled_rpy_files', 'kept_decompiled_files'):
            await state.db_call(load_decompiled_manifest, state.db, key)
        # 按游戏引擎版本精确取用 SDK，缺失就在任务内下载；取不到精确版本
        # 时退回同大版本并告警，再无路可走才让任务失败
        sdk_path = await ensure_sdk(
            state, game_work_dir, job, action='导出',
            # 下载映射到 0~1%（导出从 1% 起报），进度不回退
            progress=lambda p, t: job.emit_progress(p * 0.01, t))
        await state.db_call(record_sdk_usage, state.db, game_work_dir, sdk_path)
        exporter = GameExporter(state.project_manager, state.db, state.logger)

        n_left = sum(untranslated.values())
        if n_left:
            job.emit_log(
                f'提醒：还有 {n_left} 条未翻译'
                f'（对话 {untranslated["dialogue"]} / 字符串 {untranslated["ui"]}'
                f' / 人名 {untranslated["names"]}），导出包中这些内容将保持原文')

        # 导出组装在临时目录完成（与导入/导出项目包一致），
        # 不再在项目下留 output/ 目录；最终产物只有 zip 包
        zip_path = None
        try:
            with tempfile.TemporaryDirectory(prefix='export-') as tmp:
                work_dir = Path(tmp) / 'out'

                def _export(start=.01, end=.75):
                    # 取消时 exporter 抛 ExportCancelled（cancel_event 已置位），
                    # 由 registry 统一归一化为 cancelled
                    return exporter.export(
                        state.current_project,
                        log=lambda msg: job.emit_log(msg),
                        progress=lambda v, t: job.emit_progress(start + v * (end - start), t),
                        export_dir=work_dir,
                        cancel_event=job.cancel_event,
                        language_switch=language_switch,
                    )

                result = await state.run_sync(_export)
                job.check_cancelled()
                if not result['success']:
                    raise RuntimeError(result['message'])

                # 编译校验 + 自愈（译文修复需模型；内嵌拆除不需要）
                from services.export_healer import ExportHealer
                healer = ExportHealer(state.db, state.translator, str(project_dir),
                                      sdk_path, state.logger, exporter)
                for attempt in range(1, 3):
                    job.check_cancelled()
                    job.emit_progress(.75 if attempt == 1 else .88, '正在校验导出结果…')
                    status = await healer.validate_and_heal(
                        work_dir, log=job.emit_log,
                        cancel_check=job.check_cancelled,
                        cancel_event=job.cancel_event)
                    if status == 'ok':
                        break
                    if status == 'reexport' and attempt < 2:
                        job.emit_log('译文自动修复后需要重新导出，正在重新组装')
                        result = await state.run_sync(lambda: _export(.78, .88))
                        job.check_cancelled()
                        if not result['success']:
                            raise RuntimeError(result['message'])
                        continue
                    raise RuntimeError(
                        '导出后的编译校验未通过，自动修复未能解决。'
                        '请打开任务日志查看报错译文，修订后重新导出')

                # 反编译源码留到校验之后才移除（校验用的 SDK 可能比编译项目
                # 字节码的 SDK 旧），随后还原游戏原始 .rpyc。两者任一失败则
                # 任务失败，不产出 zip——绝不能让 SDK 重编的字节码、反编译
                # 源码或旁路备份文件进包
                job.emit_progress(.90, '正在还原游戏原始文件…')
                await state.run_sync(exporter.drop_decompiled_sources,
                                     work_dir, job.emit_log)
                decompiled = await state.db_call(
                    load_decompiled_manifest, state.db, 'decompiled_rpy_files')
                stats = await state.run_sync(
                    restore_original_rpyc, work_dir, job.emit_log,
                    len(decompiled))
                job.emit_log(f"已还原 {stats['restored']} 个游戏原始 .rpyc")

                # 打包为 {项目名}-translated.zip（exports/{项目名}/ 下，与项目包同目录）
                # 带壳导出：工程落进 .app 壳的 Contents/Resources/autorun，
                # zip 根即 Xxx.app（解压可双击）；无壳/不带壳则直接打包工程
                pack_root = work_dir
                shell_src = project_dir / 'app-shell'
                if include_shell and shell_src.exists():
                    job.emit_progress(.92, '正在组装应用壳…')
                    from services.game_export import assemble_app_shell

                    def _assemble():
                        return assemble_app_shell(
                            work_dir, shell_src,
                            f'{state.current_project}.app')

                    pack_root = await state.run_sync(_assemble)
                    job.emit_log('已组装 macOS 应用壳（解压后可双击运行）')

                exports_dir = _exports_dir(state, state.current_project)
                zip_path = exports_dir / f'{state.current_project}-translated.zip'
                job.emit_log(f'打包导出结果: {zip_path.name}')

                def _zip():
                    zip_directory(
                        pack_root, zip_path,
                        progress=lambda v, t: job.emit_progress(
                            0.94 + v * 0.05, t),
                        cancel_event=job.cancel_event)

                await state.run_sync(_zip)
                job.emit_log(f'导出包: {zip_path}')
                result['package'] = str(zip_path)
                result['package_name'] = zip_path.name
                result['message'] = f'导出包: {zip_path}'
                job.emit_progress(1.0, '导出完成（编译校验通过）')
                return result
        except (JobCancelled, ExportCancelled):
            # 删除半成品 zip，避免被当成完整导出包下载
            # （ExportCancelled 由 registry 归一化为 cancelled，此处先清现场）
            if zip_path is not None:
                zip_path.unlink(missing_ok=True)
            raise

    job = state.jobs.create('export.game', f'导出游戏（{state.current_project}）',
                            {}, body, exclusive=True)
    return {'job_id': job.id}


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
