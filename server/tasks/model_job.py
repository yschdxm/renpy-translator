"""为图谱、导出和审查任务固定执行项目与模型。"""
import asyncio
import logging
from collections.abc import Awaitable, Callable
from contextlib import AbstractContextManager, nullcontext
from typing import Any

from ..errors import ApiError
from ..jobs.registry import Job
from ..model_admission import check_selection, verify_selection
from ..scheduler import ProjectRuntime
from ..state import AppState


async def start_model_job(
    state: AppState | ProjectRuntime, kind: str, label: str, payload: dict,
    body: Callable[[Job, Any], Awaitable[Any]], *,
    prompt_check: Callable[[Any], Awaitable[AbstractContextManager]] | None = None,
) -> dict[str, str]:
    """前台任务独占模型快照。定时上下文和外部注入的独立翻译器由原持有者释放。"""
    project, db = state.current_project, state.db
    translator = state.translator
    owned = False

    def check_project():
        check_selection(state)
        if state.db is not db or state.current_project != project:
            raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')

    def freeze():
        check_project()
        frozen, _ = state.build_frozen_translator()
        if frozen is None or frozen is translator or frozen is state.translator:
            raise ValueError('没有独立的模型快照')
        return frozen

    def release():
        if owned:
            try:
                getattr(translator, '_llm', translator).close()
            except Exception as exc:
                logging.getLogger(__name__).warning('模型快照释放失败 %s', type(exc).__name__)

    async def run(job):
        try:
            return await body(job, translator)
        finally:
            release()

    if (translator is not None and not isinstance(state, ProjectRuntime)
            and hasattr(state, 'build_frozen_translator')):
        try:
            # 等待工作线程交还快照后再响应启动请求取消，避免遗留连接。
            task = asyncio.create_task(state.db_call(freeze))
            try:
                translator = await asyncio.shield(task)
            except asyncio.CancelledError:
                translator = await task
                owned = True
                release()
                raise
            owned = True
        except ApiError:
            raise
        except Exception as exc:
            raise ApiError(500, 'MODEL_FREEZE_FAILED', '无法锁定模型配置，请检查模型后重新发起') from exc

    try:
        check_project()
        context = await prompt_check(translator) if prompt_check else nullcontext()
        with context:
            await verify_selection(state)
            check_project()
            job = state.jobs.create(kind, label, payload, run, exclusive=True)
    except BaseException:
        release()
        raise
    return {'job_id': job.id}
