"""任务登记时冻结归属。用于冲突检查的规范目录不作为对外项目名。"""
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import sqlite3

from ..errors import ApiError
from ..workspace_context import current_identity, current_project


@dataclass(frozen=True)
class Owner:
    owner_kind: str
    project: str = ''
    project_id: str = ''
    generation: int | None = None


def project_owner(name: str, key: str) -> Owner:
    """优先读请求快照。无会话的定时与独立任务只读目标库，绝不生成身份。"""
    if current_project() == name and (identity := current_identity()):
        return Owner('project', name, *identity)
    path = Path(key) / 'project.db'
    if path.is_absolute() and path.parent.name not in ('', '.', '..'):
        try:
            with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=0)) as conn:
                meta = dict(conn.execute(
                    "SELECT key,value FROM project_meta WHERE key IN "
                    "('translation_project_id','workspace_generation')"))
            if meta.get('translation_project_id'):
                return Owner('project', name, meta['translation_project_id'],
                             int(meta.get('workspace_generation') or 1))
        except (OSError, sqlite3.Error, ValueError):
            pass  # 旧库、目标尚未发布或身份不可读，仅保留名称供主页查看。
    return Owner('project', name)


def resolve_owner(kind: str, payload: dict, claimed: str | None, scheduled: str,
                  legacy: Callable[[], str], key: Callable[[str], str]) -> Owner:
    """提取服务端声明的目标。仅已知用 name 指定目录的任务可使用该字段。"""
    name = payload.pop('_project', None)
    if kind in ('project.create', 'project.import'):
        return Owner('pending', name or payload.get('name', ''))
    if kind in ('settings.sdk-download', 'backup.verify') and not scheduled:
        return Owner('application')
    if claimed:
        if (name and key(name) != key(claimed)) or (
                current_project() and not scheduled and key(current_project()) != key(claimed)):
            raise ApiError(409, 'SCOPE_CHANGED', '条目占用与任务项目不符')
        name = claimed
    elif kind == 'names.prepare' and payload.get('project_key'):
        name = Path(payload['project_key']).parent.name
    elif name is None and kind in ('project.update', 'project.delete', 'backup.attach', 'embedded.auto'):
        name = payload.get('name')
    if scheduled:
        if name and key(name) != key(scheduled):
            raise ApiError(409, 'SCOPE_CHANGED', '定时任务项目已变化')
        name = scheduled
    if name is None:
        name = current_project() or legacy()
    return project_owner(name, key(name)) if name else Owner('application')


def request_scope(state) -> dict:
    """显式项目只能访问当前身份和代次。主页可以管理未打开项目的待答任务。"""
    if not getattr(state, 'workspace_id', ''):
        return {}
    identity = current_identity() or (state.workspace_id, getattr(state, 'generation', None))
    return dict(project_id=identity[0], generation=identity[1])
