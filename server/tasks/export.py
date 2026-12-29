from ..target_prompts import checked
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

    async def body(job):
        import tempfile
        from pathlib import Path
        from services.game_export import (
            GameExporter, load_decompiled_manifest,
            zip_directory)
        from services.game_pipeline import record_sdk_usage
        from services.original_rpyc import restore_original_rpyc
        from .projects import _exports_dir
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

            if targets:
                from .platforms import scope_version
                before_export = await state.db_call(scope_version, state.db)
            result = await state.run_sync(_export)
            if targets and before_export != await state.db_call(scope_version, state.db):
                raise RuntimeError('组装期间项目内容已改变，请重新导出')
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
                    if targets:
                        before_export = await state.db_call(scope_version, state.db)
                    result = await state.run_sync(lambda: _export(.78, .88))
                    if targets and before_export != await state.db_call(scope_version, state.db):
                        raise RuntimeError('重新组装期间项目内容已改变，请重新导出')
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
            edits = Path(tmp) / 'edits'
            compile_error = False
            if targets and 'android' in targets:
                from services.platform_export import changed_bytecode
                try:
                    await state.run_sync(changed_bytecode, game_work_dir / 'game',
                                         work_dir / 'game', edits)
                except ValueError:
                    compile_error = True
            stats = await state.run_sync(
                restore_original_rpyc, work_dir, job.emit_log,
                decompiled_files=decompiled)
            job.emit_log(f"已还原 {stats['restored']} 个游戏原始 .rpyc")

            if targets:
                from .platforms import cache_path, content_version, snapshot, publish
                folder = cache_path(state, job.id)
                android_options = dict(android or {})
                if 'android' in targets:
                    import uuid
                    def android_identity():
                        key = state.db.get_meta('translation_project_id')
                        if not key:
                            key = uuid.uuid4().hex
                            state.db.set_meta('translation_project_id', key)
                        return key, state.db.get_meta('translation_target_locale') or 'zh-Hans'
                    identity, locale = await state.db_call(android_identity)
                    android_options.update(project_id=identity, locale=locale)
                info = dict(project=state.current_project, batch=job.id, pending=list(targets),
                            sdk=str(Path(sdk_path).resolve()), source_root=str(game_work_dir),
                            published={}, supplements=supplements or {}, language_switch=language_switch, android=android_options,
                            compile_error=compile_error, db=await state.db_call(content_version, state.db))
                await state.run_sync(snapshot, folder, work_dir, edits, game_work_dir,
                                     job.check_cancelled, info)
                return await publish(state, job, folder, info)

            # 打包为 {项目名}-translated.zip（exports/{项目名}/ 下，与项目包同目录）
            # 带壳导出：工程落进 .app 壳的 Contents/Resources/autorun，
            # zip 根即 Xxx.app（解压可双击）；无壳/不带壳则直接打包工程
            pack_root = work_dir
            shell_src = project_dir / 'app-shell'
            with_shell = include_shell and shell_src.exists()
            if with_shell:
                job.emit_progress(.92, '正在组装应用壳…')
                from services.game_export import assemble_app_shell, validate_app_shell

                def _assemble():
                    app = assemble_app_shell(
                        work_dir, shell_src,
                        f'{state.current_project}.app')
                    validate_app_shell(app)
                    return app

                pack_root = await state.run_sync(_assemble)
                job.emit_log('已组装 macOS 应用壳（解压后可双击运行）')

            exports_dir = _exports_dir(state, state.current_project)
            zip_path = exports_dir / f'{state.current_project}-translated.zip'
            job.emit_log(f'打包导出结果: {zip_path.name}')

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
            job.emit_log(f'导出包: {zip_path}')
            result['package'] = str(zip_path)
            result['package_name'] = zip_path.name
            result['message'] = f'导出包: {zip_path}'
            job.emit_progress(1.0, '导出完成（编译校验通过）')
            return result

    with await checked(state, *(['export.fix'] if state.translator else [])):
        payload = {'_project': state.current_project}
        if targets:
            payload['platforms'] = targets
        job = state.jobs.create('export.game', f'导出游戏（{state.current_project}）',
                                payload, body, exclusive=True)
    return {'job_id': job.id}
