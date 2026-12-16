"""当前版本号：发版单一来源是 pyproject.toml（CI tag 与之同步 bump）"""
import re
from functools import lru_cache


def parse_version(value: str) -> tuple[int, ...] | None:
    """解析 v0.5.5 / 0.5.5；开发版本或空值返回 None。"""
    m = re.fullmatch(r'[vV]?(\d+(?:\.\d+)*)', (value or '').strip())
    if not m:
        return None
    return tuple(int(p) for p in m.group(1).split('.'))


# 仅在项目副本需要重新从原游戏提取数据时推进此版本。
# 0.5.12 起保留资源包布局。数据库变动由 ProjectDatabase 本地迁移。
PROJECT_LAYOUT_VERSION = (0, 5, 12)


def project_update_needed(project_version: str, current_version: str) -> bool:
    """是否可能使用旧资源布局。仅作提示，不影响打开或翻译。"""
    current = parse_version(current_version)
    if current is None or current < PROJECT_LAYOUT_VERSION:
        return False
    if not project_version:
        return True
    project = parse_version(project_version)
    return project is not None and project < PROJECT_LAYOUT_VERSION


@lru_cache(maxsize=1)
def app_version() -> str:
    """版本号：importlib.metadata 优先（uv/pip 安装态），解析 pyproject.toml
    兜底（源码直接运行 / PyInstaller 冻结——spec 把 pyproject 打进 _MEIPASS，
    否则冻结态 dist 元数据不可用只能得到 unknown）。

    lru_cache：/health 是高频探测端点，版本号进程内不变，避免每次重复
    importlib 查询/磁盘 IO。
    """
    try:
        from importlib.metadata import version
        return version('renpy-translator')
    except Exception:
        pass
    try:
        import sys
        import tomllib
        from pathlib import Path
        base = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[1]))
        with (base / 'pyproject.toml').open('rb') as f:
            return tomllib.load(f)['project']['version']
    except Exception:
        return 'unknown'
