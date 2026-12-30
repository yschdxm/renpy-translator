import re
from collections import Counter

from ..target_prompts import checked
from .model_job import start_model_job


class _ExportLog:
    """导出服务同时回调统计、脚本样例和诊断。任务回放只保留阶段和汇总。"""

    def __init__(self, job):
        self.job = job
        self.repairs = Counter()

    def flush(self):
        if self.repairs:
            self.job.emit_log('，'.join(f'{label} {n} 条' for label, n in self.repairs.items()))
            self.repairs.clear()

    def __call__(self, message):
        text = message.strip()
        if re.fullmatch(r'编译校验（第 \d+/\d+ 轮）\.\.\.', text):
            self.flush()
            self.job.emit_stage(text)
        elif match := re.fullmatch(r'发现 (\d+) 处报错，开始自动修复:', text):
            self.job.emit_stage(f'正在自动修复 {match[1]} 处编译报错...')
        elif text.startswith('修复译文:'):
            self.repairs['修复译文'] += 1
        elif text.startswith('放弃该条翻译'):
            self.repairs['回退原文'] += 1
        elif text.startswith('放弃该处翻译'):
            self.repairs['跳过内嵌翻译'] += 1
        elif text.startswith('反编译文件 '):
            self.repairs['回退原始字节码'] += 1
        elif text.startswith('译文存在编译错误需要自动修复，但尚未配置模型'):
            self.job.emit_log('未配置模型，无法自动修复译文')
        elif text.startswith('无法修复的报错，且不在翻译文件内'):
            self.repairs['翻译文件外的编译报错'] += 1
        elif text == '重新填充导出的翻译文件...':
            self.flush()
            self.job.emit_stage('正在重新填充翻译文件...')
        elif text in ('填充对话翻译...', '填充字符串翻译...'):
            self.job.emit_stage('正在' + text)
        elif text == '编译校验通过' or re.fullmatch(
                r'(?:翻译字典|对话翻译|字符串翻译|菜单 tooltip 拆分条目|角色名翻译): \d+ (?:条|个角色)', text):
            self.job.emit_log(text.replace(': ', ' '))
        elif match := re.match(
                r'^(?:⚠ |警告: )?(译文检查：\d+ 条需核对|标记校验拦截 \d+ 条译文|'
                r'\d+ 条译文未能写入翻译文件|\d+ 条未定位旧译文缺少翻译层标识|'
                r'术语表/人名表有 \d+ 条与已译条目同名且译名不同|'
                r'\d+ 处(?:包裹定位|f-string 改写定位/派生|!t 改写定位)失败|'
                r'保留 \d+ 个反编译文件|已移除 \d+ 个反编译产生的 \.rpy|'
                r'已清理 \d+ 组重复 old 条目|已为 \d+ 处界面文本添加翻译标记)', text):
            self.job.emit_log(match[1])
        elif text.startswith('警告：未找到可添加'):
            self.job.emit_log('未找到可添加语言切换按钮的位置，请检查游戏菜单')
        elif text.startswith('复制字体失败'):
            self.repairs['字体复制失败'] += 1
        elif text.startswith('清理反编译文件失败'):
            self.job.emit_log('清理反编译文件失败')


async def start_export_game(state, include_shell: bool = True,
                           language_switch: str = 'inline', *, targets=None, android=None, supplements=None):
    """启动导出游戏任务（state 可为 AppState 或项目运行时）"""
    # 未翻译/翻译不完全也允许导出（未译条目保持原文），由任务日志与前端提醒
    db = state.db
    counts = {
        'dialogue': await state.db_call(db.get_dialogue_count),
        'ui': await state.db_call(db.get_ui_text_count),
        'names': await state.db_call(db.get_char_dict_count),
    }
    if state.db is not db:
        from ..errors import ApiError
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
    untranslated = {k: v['total'] - v['translated'] for k, v in counts.items()}

    project_dir = state.project_manager.project_dir(state.current_project)
    # 引擎目录在项目根的 game/ 子目录下，版本探测必须基于它
    game_work_dir = project_dir / 'game'

    async def body(job, translator):
        import tempfile
        from pathlib import Path
        from services.game_export import (
            GameExporter, load_decompiled_manifest,
            zip_directory)
        from services.game_pipeline import record_sdk_usage
        from services.original_rpyc import restore_original_rpyc
        from services.transfer_progress import subprogress
        from .projects import _exports_dir
        from ..sdk_download import ensure_sdk
        log = _ExportLog(job)
        # Android 包含工具下载、构建和签名。沿用前置阶段的相对顺序，
        # 将原本占 95% 的准备流程压到 45%，与失败平台重试的交接点一致。
        package_start = .45 if targets and 'android' in targets else .95

        def preparation(value, text):
            job.emit_progress(value * (package_start / .95), text)

        preparation(0, '正在检查反编译文件清单...')
        # 清单损坏提前拦下：认不出反编译产物就不能继续（详见
        # load_decompiled_manifest），不必等校验做完才失败
        for key in ('decompiled_rpy_files', 'kept_decompiled_files'):
            await state.db_call(load_decompiled_manifest, state.db, key)
        # 按游戏引擎版本精确取用 SDK，缺失就在任务内下载；取不到精确版本
        # 时退回同大版本并告警，再无路可走才让任务失败
        sdk_path = await ensure_sdk(
            state, game_work_dir, job, action='导出',
            progress=lambda p, t: preparation(p * 0.01, t))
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
        with tempfile.TemporaryDirectory(prefix='export-') as tmp:
            work_dir = Path(tmp) / 'out'
            from services.game_fonts import freeze_fonts
            exporter.frozen_fonts, fonts = await state.run_sync(
                freeze_fonts, Path(tmp) / 'fonts', job.check_cancelled)

            def _export(start=.01, end=.75):
                preparation(start, '正在组装导出文件...' if start == .01 else '正在重新组装导出文件...')
                # 取消时 exporter 抛 ExportCancelled（cancel_event 已置位），
                # 由 registry 统一归一化为 cancelled
                return exporter.export(
                    state.current_project,
                    log=log,
                    progress=lambda v, t: preparation(start + v * (end - start), t),
                    export_dir=work_dir,
                    cancel_event=job.cancel_event,
                    language_switch=language_switch,
                )

            if targets:
                from .platforms import scope_version
                before_export = await state.db_call(scope_version, state.db)
            result = await state.run_sync(_export)
            log.flush()
            if targets and before_export != await state.db_call(scope_version, state.db):
                raise RuntimeError('组装期间项目内容已改变，请重新导出')
            job.check_cancelled()
            if not result['success']:
                raise RuntimeError(result['message'])

            # 编译校验 + 自愈（译文修复需模型；内嵌拆除不需要）
            from services.export_healer import ExportHealer
            healer = ExportHealer(state.db, translator, str(project_dir),
                                  sdk_path, state.logger, exporter)
            for attempt in range(1, 3):
                job.check_cancelled()
                preparation(.75 if attempt == 1 else .88, f'正在校验导出结果... (第 {attempt} 次)')
                try:
                    status = await healer.validate_and_heal(
                        work_dir, log=log,
                        cancel_check=job.check_cancelled,
                        cancel_event=job.cancel_event)
                finally:
                    log.flush()
                if status == 'ok':
                    break
                if status == 'reexport' and attempt < 2:
                    if targets:
                        before_export = await state.db_call(scope_version, state.db)
                    result = await state.run_sync(lambda: _export(.78, .88))
                    log.flush()
                    if targets and before_export != await state.db_call(scope_version, state.db):
                        raise RuntimeError('重新组装期间项目内容已改变，请重新导出')
                    job.check_cancelled()
                    if not result['success']:
                        raise RuntimeError(result['message'])
                    continue
                raise RuntimeError(
                    '导出后的编译校验未通过，自动修复未能解决。'
                    '请查看任务日志中的校验结果，修订后重新导出')

            # 反编译源码留到校验之后才移除（校验用的 SDK 可能比编译项目
            # 字节码的 SDK 旧），随后还原游戏原始 .rpyc。两者任一失败则
            # 任务失败，不产出 zip——绝不能让 SDK 重编的字节码、反编译
            # 源码或旁路备份文件进包
            preparation(.90, '正在还原游戏原始文件...')
            await state.run_sync(exporter.drop_decompiled_sources,
                                 work_dir, log)
            decompiled = await state.db_call(
                load_decompiled_manifest, state.db, 'decompiled_rpy_files')
            edits = Path(tmp) / 'edits'
            compile_error = False
            if targets and 'android' in targets:
                from services.platform_export import changed_bytecode
                try:
                    await state.run_sync(changed_bytecode, game_work_dir / 'game',
                                         work_dir / 'game', edits, job.check_cancelled,
                                         subprogress(preparation, .90, .905))
                except ValueError:
                    compile_error = True
            stats = await state.run_sync(
                restore_original_rpyc, work_dir, job.emit_log,
                decompiled_files=decompiled, check=job.check_cancelled,
                progress=subprogress(preparation, .905, .91))
            job.emit_log(f"已还原 {stats['restored']} 个游戏原始 .rpyc")

            if targets:
                from .platforms import cache_path, content_version, snapshot, publish
                preparation(.91, f'正在保存导出快照... ({len(targets)} 个平台)')
                folder = cache_path(state, job.id)
                android_options = dict(android or {})
                project_id = await state.db_call(state.db.get_meta, 'translation_project_id')
                generation = int(await state.db_call(state.db.get_meta, 'workspace_generation') or 1)
                if not project_id:
                    raise RuntimeError('项目标识缺失，请重新打开项目')
                if 'android' in targets:
                    locale = await state.db_call(state.db.get_meta, 'translation_target_locale') or 'zh-Hans'
                    android_options.update(project_id=project_id, locale=locale)
                info = dict(project=state.current_project, batch=job.id, pending=list(targets),
                            project_id=project_id, generation=generation, fonts=fonts, revision=0,
                            sdk=str(Path(sdk_path).resolve()), source_root=str(game_work_dir),
                            published={}, supplements=supplements or {}, language_switch=language_switch, android=android_options,
                            compile_error=compile_error, db=await state.db_call(content_version, state.db))
                manifests = await state.run_sync(snapshot, folder, work_dir, edits, game_work_dir,
                                                 job.check_cancelled, info, preparation)
                return await publish(state, job, folder, info, start=package_start, manifests=manifests)

            # 打包为 {项目名}-translated.zip（exports/{项目名}/ 下，与项目包同目录）
            # 带壳导出：工程落进 .app 壳的 Contents/Resources/autorun，
            # zip 根即 Xxx.app（解压可双击）；无壳/不带壳则直接打包工程
            pack_root = work_dir
            shell_src = project_dir / 'app-shell'
            with_shell = include_shell and shell_src.exists()
            if with_shell:
                job.emit_progress(.92, '正在组装应用壳...')
                from services.game_export import assemble_app_shell, validate_app_shell

                def _assemble():
                    app = assemble_app_shell(
                        work_dir, shell_src,
                        f'{state.current_project}.app', check=job.check_cancelled,
                        progress=subprogress(job.emit_progress, .92, .94))
                    validate_app_shell(app)
                    return app

                pack_root = await state.run_sync(_assemble)
                job.emit_log('已组装 macOS 应用壳（解压后可双击运行）')

            exports_dir = _exports_dir(state, state.current_project)
            zip_path = exports_dir / f'{state.current_project}-translated.zip'
            job.emit_progress(.94, '正在打包导出结果...')

            # 同目录暂存，取消或写盘失败时上一次完整包仍可用。
            def _zip():
                with tempfile.TemporaryDirectory(dir=exports_dir) as staging:
                    staged = Path(staging) / zip_path.name
                    zip_directory(
                        pack_root, staged, include_root=with_shell,
                        progress=lambda v, t: job.emit_progress(
                            0.94 + v * 0.05, t),
                        cancel_event=job.cancel_event)
                    job.check_cancelled()
                    staged.replace(zip_path)

            await state.run_sync(_zip)
            result['package'] = str(zip_path)
            result['package_name'] = zip_path.name
            result['message'] = f'导出包: {zip_path}'
            job.emit_progress(1.0, '导出完成，已生成游戏 ZIP 包（编译校验通过）')
            return result

    payload = {'_project': state.current_project}
    if targets:
        payload['platforms'] = targets
    return await start_model_job(
        state, 'export.game', f'导出游戏（{state.current_project}）', payload, body,
        prompt_check=lambda model: checked(state, *(['export.fix'] if model is not None else [])))
