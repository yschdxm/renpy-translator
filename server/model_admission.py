"""请求准备阶段的模型选择。只比较原项目和实际生效配置，不锁住其他项目。"""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from functools import wraps

from .errors import ApiError


@dataclass(frozen=True)
class Selection:
    project_id: str
    generation: int
    binding_revision: int
    model: tuple | None
    edit_revision: int


_selection: ContextVar[Selection | None] = ContextVar('request_model_selection', default=None)


def _version(config):
    if config is None:
        return None
    # 端点和凭据变更会递增撤销代次。不要在请求上下文复制凭据。
    return (config.config_id, config.quota_revision, config.model, config.temperature,
            config.max_context, config.max_tokens, config.thinking, config.explicit_cache)


def _revision(state, config):
    revisions = getattr(state.config_manager, 'edit_revisions', {})
    return revisions.get(getattr(config, 'config_id', ''), 0)


def _live(state):
    config = getattr(state.translator, 'config', None)
    return Selection(state.workspace_id, state.generation, state.binding_revision,
                     _version(config) if getattr(config, 'config_id', '') else None,
                     _revision(state, config))


@contextmanager
def bind_selection(state):
    """首次等待之前取得当前标签的选择。嵌套进入其他项目时单独绑定。"""
    token = _selection.set(_live(state))
    try:
        yield
    finally:
        _selection.reset(token)


def check_selection(state, frozen=None) -> None:
    """在冻结和登记前核对实际配置，已登记任务继续使用独立快照。"""
    initial = _selection.get()
    if initial is None or not getattr(state, 'workspace_id', ''):
        return
    if initial != _live(state) or (frozen is not None and initial != Selection(
            frozen.usage_project_id, frozen.usage_generation, frozen.binding_revision,
            _version(frozen), _revision(state, frozen))):
        raise ApiError(409, 'SCOPE_CHANGED', '项目或模型配置已变化，请刷新后重新选择')


def preserve_selection(start):
    """直接调用任务入口时也要在首次等待前绑定，嵌套调用沿用原选择。"""
    @wraps(start)
    async def wrapped(rt, *args, **kwargs):
        if not getattr(rt, 'workspace_id', '') or _selection.get() is not None:
            return await start(rt, *args, **kwargs)
        with bind_selection(rt):
            return await start(rt, *args, **kwargs)
    return wrapped


async def verify_selection(state):
    """提示词检查可能长时间等待。任务登记前从持久层核对身份、绑定与实际选择。"""
    initial = _selection.get()
    if initial is None or not getattr(state, 'workspace_id', ''):
        return
    check_selection(state)
    if initial.model is None:
        return

    def verify():
        with state._config_lock:
            cfg = state._current_model_config()
            if cfg is None:
                raise ApiError(409, 'SCOPE_CHANGED', '模型配置已变化，请刷新后重新选择')
            check_selection(state, state._build_translation_config(cfg))

    await state.db_call(verify)
    check_selection(state)
