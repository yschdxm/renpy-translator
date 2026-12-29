from pathlib import Path
from ..errors import ApiError
from ..state import AppState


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
    translator = state.translator  # 无模型时 AI 场景标题阶段自动跳过

    async def body(job):
        def _build():
            from services.story_graph import build_story_graph
            return build_story_graph(
                state.db, str(game_root), str(cache_dir),
                translator=translator,
                progress=job.emit_progress, cancel_event=job.cancel_event,
                incremental=incremental, engine_render=engine_render)
        # 构建是纯 CPU/IO 同步流程，放线程池跑
        result = await state.run_sync(_build)
        job.check_cancelled()
        job.emit_progress(1.0, '完成')
        return result

    job = state.jobs.create(
        'graph.story-build',
        '增量更新剧情图' if incremental else '构建剧情图', {'_project': state.current_project}, body,
        exclusive=True)
    return {'job_id': job.id}


async def start_relations_build(state, engine_render: bool = False):
    """启动关系图构建任务（state 可为 AppState 或项目运行时）"""
    translator = state.translator
    if translator is None:
        raise ApiError(409, 'NO_MODEL', '请先在模型配置页添加并启用模型，再构建关系图')

    async def body(job):
        def _build():
            from services.relation_graph import build_relations as _b
            return _b(state.db, translator, state.current_project,
                      progress=(lambda v, t: job.emit_progress(v * .89, t if v < 1 else '关系数据已保存'))
                      if engine_render else job.emit_progress,
                      cancel_event=job.cancel_event)
        result = await state.run_sync(_build)
        job.check_cancelled()
        if engine_render:
            # 引擎立绘（实验）：关系图开关开启时同步重渲头像
            job.emit_progress(0.9, '正在渲染引擎立绘...')
            await state.run_sync(_engine_avatars, state, job)
        job.emit_progress(1.0, '完成')
        return result

    job = state.jobs.create('graph.relations-build', '构建人物关系图谱', {'_project': state.current_project},
                            body, exclusive=True)
    return {'job_id': job.id}


def _engine_avatars(state: AppState, job):
    """引擎渲染全部角色立绘（头像任务-only 沙盒）"""
    from render_sandbox import (build_avatar_jobs, build_jobs,
                                harvest_avatars, run_sandbox)
    from scene_composer import ImageResolver

    resolver = ImageResolver(str(_source_root(state)))
    chars = [c for c in state.db.get_characters()
             if not c['is_placeholder'] and c['variable']]
    for c in chars:
        c['image_tag'] = resolver.char_image_tags.get(
            c['variable'], '') or (
            c['variable'] if resolver.resolve_tag_variants(
                c['variable']) else '')
    jobs = build_avatar_jobs(chars)
    results = run_sandbox(str(_source_root(state)), jobs, timeout=900)
    rendered = harvest_avatars(results, str(_cache_dir(state)))
    if rendered:
        current = state.db.get_char_avatars()
        current.update(rendered)
        state.db.replace_char_avatars(current)
