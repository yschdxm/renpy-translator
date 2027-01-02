"""协程上下文只传不可变项目身份，不用于选择数据库。"""
from contextvars import ContextVar

binding: ContextVar[tuple[str, str, int] | None] = ContextVar('project_binding', default=None)


def current_project() -> str | None:
    """Return the bound project name for task registration."""
    item = binding.get()
    return item[0] if item else None


def current_identity() -> tuple[str, int] | None:
    """Return the persistent project ID and data generation when bound."""
    item = binding.get()
    return item[1:] if item else None
