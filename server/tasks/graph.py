import re
from pathlib import Path
from ..errors import ApiError
from ..state import AppState
from .model_job import start_model_job


def _source_root(state: AppState) -> Path:
    """当前项目的源码根（game/game 存在则下钻），与构建时基准一致"""
    from embedded_strings import resolve_source_root
    game_root = state.project_manager.project_dir(state.current_project) / 'game'
    return resolve_source_root(game_root)


def _cache_dir(state: AppState) -> Path:
    return (state.project_manager.project_dir(state.current_project)
            / 'graph_cache')


async def start_story_build(state, incremental: bool = False,
                            engine_render: bool = False):
    """启动剧情图构建任务（state 可为 AppState 或项目运行时）"""
    game_root = (state.project_manager.project_dir(state.current_project)
                 / 'game')
    cache_dir = _cache_dir(state)

    async def body(job, translator):
        if translator is None:
            job.emit_log('未配置模型，跳过 AI 场景标题生成')
        elif incremental:
            job.emit_log('增量更新，仅为缺少标题的场景生成标题')

        def progress(value, text):
            if value == 1:
                return  # 保存成功的计数和完成阶段由任务体统一报告
            if text.startswith('正在合成场景缩略图'):
                # 复用数也随文件变化，加量词使其和文件计数一起采样。
                text = re.sub(r'复用 (\d+)\)', r'复用 \1 个)', text)
            job.emit_progress(value, text)

        def _build():
            from services.story_graph import build_story_graph
            return build_story_graph(
                state.db, str(game_root), str(cache_dir),
                translator=translator,
                progress=progress, cancel_event=job.cancel_event,
                incremental=incremental, engine_render=engine_render)
        # 构建是纯 CPU/IO 同步流程，放线程池跑
        result = await state.run_sync(_build)
        job.check_cancelled()
        job.emit_log(f"剧情图已保存，节点 {result['nodes']} 个，连线 {result['edges']} 条，"
                     f"场景 {result['scenes']} 个，含缩略图的节点 {result['thumbs']} 个")
        job.emit_progress(1.0, '完成')
        return result

    return await start_model_job(
        state, 'graph.story-build', '增量更新剧情图' if incremental else '构建剧情图',
        {'_project': state.current_project}, body)


async def start_relations_build(state, engine_render: bool = False):
    """启动关系图构建任务（state 可为 AppState 或项目运行时）"""
    if state.translator is None:
        raise ApiError(409, 'NO_MODEL', '请先在模型配置页添加并启用模型，再构建关系图')

    async def body(job, translator):
        def progress(value, text):
            if value < 1:
                job.emit_progress(value * .89 if engine_render else value, text)

        def _build():
            from services.relation_graph import build_relations as _b
            return _b(state.db, translator, state.current_project,
                      progress=progress,
                      cancel_event=job.cancel_event)
        result = await state.run_sync(_build)
        job.check_cancelled()
        job.emit_log(f"关系数据已保存，角色 {result['characters']} 个，推断关系 {result['relations']} 条，"
                     f"同场关系 {result['cooccur']} 条，阵营标注 {result['factions']} 个")
        if engine_render:
            # 引擎立绘（实验）：关系图开关开启时同步重渲头像
            job.emit_progress(0.9, '正在渲染引擎立绘...')
            rendered = await state.run_sync(_engine_avatars, state, job)
            job.emit_log(f'已保存引擎立绘 {rendered} 张')
        job.emit_progress(1.0, '完成')
        return result

    return await start_model_job(state, 'graph.relations-build', '构建人物关系图谱',
                                  {'_project': state.current_project}, body)


def _engine_avatars(state: AppState, job) -> int:
    """引擎渲染全部角色立绘（头像任务-only 沙盒）"""
    from render_sandbox import (build_avatar_jobs, build_jobs,
                                harvest_avatars, run_sandbox)
    from scene_composer import ImageResolver

    from services.transfer_progress import subprogress
    resolver = ImageResolver(str(_source_root(state)), subprogress(job.emit_progress, .9, .92))
    chars = [c for c in state.db.get_characters()
             if not c['is_placeholder'] and c['variable']]
    for i, c in enumerate(chars, 1):
        c['image_tag'] = resolver.char_image_tags.get(
            c['variable'], '') or (
            c['variable'] if resolver.resolve_tag_variants(
                c['variable']) else '')
        if i % 20 == 0 or i == len(chars):
            job.emit_progress(.92 + .01 * i / len(chars), f'正在匹配角色立绘... ({i}/{len(chars)})')
    jobs = build_avatar_jobs(chars)
    job.emit_progress(.93, f'正在运行引擎渲染... ({len(jobs)} 个任务)')
    results = run_sandbox(str(_source_root(state)), jobs, timeout=900,
                          progress=subprogress(job.emit_progress, .93, .98), cancel_event=job.cancel_event)
    job.emit_progress(.98, '正在收集引擎立绘...')
    job.check_cancelled()
    rendered = harvest_avatars(results, str(_cache_dir(state)),
                               subprogress(job.emit_progress, .98, .99), job.cancel_event)
    job.check_cancelled()
    if rendered:
        current = state.db.get_char_avatars()
        current.update(rendered)
        state.db.replace_char_avatars(current)
    return len(rendered)
