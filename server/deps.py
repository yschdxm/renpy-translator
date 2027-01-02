"""FastAPI 依赖：状态获取与项目守卫"""
from collections.abc import AsyncIterator, Callable

from fastapi import Depends, Request

from .errors import ApiError
from .state import AppState


def get_state(request: Request) -> AppState:
    return request.scope.get('rt_state') or request.app.state.app_state


def require_project(request: Request) -> AppState:
    """需要已打开项目的路由守卫；未打开 → 409（响亮失败）"""
    state = get_state(request)
    if getattr(state, 'db', None) is None:
        raise ApiError(409, 'NO_PROJECT', '请先打开项目')
    return state


def editing(kind: str, label: str, *, shared: bool = False) -> Callable[..., AsyncIterator[AppState]]:
    """写接口在事件循环内登记占用，覆盖校验、等待和落库，正常或异常返回后释放。

    默认保护当前项目。shared 用于没有前台项目也能增删的全局资源。
    """
    async def guard(state: AppState = Depends(get_state if shared else require_project)) -> AsyncIterator[AppState]:
        with state.jobs.reserve(kind, label, '' if shared else state.current_project):
            yield state

    return guard
