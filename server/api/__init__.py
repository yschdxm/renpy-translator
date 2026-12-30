"""API 路由聚合"""
import os

from fastapi import APIRouter, Request

from . import preferences, backups, quota, drafts
from . import quality, api_logs, configs, embedded, export, export_texts, font_config, fonts, glossary, graph, import_texts, jobs, logs, mcp_admin, names, projects, prompts, review, scheduled, session, system, texts, translate_options, updates
from ..version import app_version as _app_version
from rt_home import home as _rt_home

router = APIRouter()


@router.get('/health')
async def health(request: Request):
    # 数据根自愈旗标（启动器 rt_home.ensure_usable_home 置位）：
    # 前端心跳拿到后弹应用内警告，而不是让启动器崩在外置错误框里
    changes = {}
    identity = {}
    if not request.scope.get('rt_lan'):
        state = request.app.state
        workspaces = getattr(getattr(state, 'app_state', None), 'workspaces', None)
        if workspaces is not None:
            identity = {'data_root_id': workspaces.data_root_id, 'service_id': workspaces.service_id}
        if pair := getattr(state, 'local_ports', None):
            if pair[0] != pair[1]:
                changes['local'] = {'port': pair[0], 'actual_port': pair[1]}
        lan = getattr(state, 'lan', None)
        if lan and lan.actual_port and lan.actual_port != lan.settings.port:
            changes['lan'] = {'port': lan.settings.port, 'actual_port': lan.actual_port,
                              'host': lan.settings.host}
    return {'ok': True, 'version': _app_version(), **identity,
            'home': str(_rt_home()), **({'port_changes': changes} if changes else {}),
            'home_broken': os.environ.get('RT_HOME_BROKEN') or None,
            'home_recreated': os.environ.get('RT_HOME_RECREATED') or None}


@router.get('/health/deep')
async def health_deep():
    """深度健康检查：验证惰性加载的重依赖在打包环境可用

    CI 冒烟用——普通 /health 只证明进程起来了，openai/tiktoken 这类
    首次使用才初始化的依赖（tiktoken_ext 插件元数据缺失曾导致打包后崩）
    需要真实触发一次才能暴露问题。
    """
    import openai  # noqa: F401
    import tiktoken
    # openpyxl/python-docx 仅文本导出用到（python-docx 依赖包内模板
    # 数据文件，打包漏收集时 Document() 必崩，这里真实触发一次）
    import openpyxl  # noqa: F401
    from docx import Document
    import anthropic
    from anthropic_client import AnthropicAdapter
    # 构造即验证 SDK/传输层与子模块完整，不发送网络请求
    AnthropicAdapter('health-check')
    enc = tiktoken.get_encoding('cl100k_base')
    return {'ok': True, 'version': _app_version(),
            'checks': {'openai': getattr(openai, '__version__', 'unknown'),
                       'anthropic_sdk': getattr(anthropic, '__version__', 'unknown'),
                       'anthropic_adapter': True,
                       'tiktoken_cl100k_base': enc.n_vocab > 0,
                       'openpyxl': getattr(openpyxl, '__version__', 'unknown'),
                       'python_docx': bool(Document())}}


router.include_router(preferences.router)
router.include_router(drafts.router)
router.include_router(quota.router)
router.include_router(backups.router)
router.include_router(session.router)
router.include_router(projects.router)
router.include_router(configs.router)
router.include_router(logs.router)
router.include_router(api_logs.router)
session.include_scoped(router, jobs.router)
session.include_scoped(router, texts.router)
session.include_scoped(router, translate_options.router)
router.include_router(scheduled.router)
session.include_scoped(router, names.router)
session.include_scoped(router, quality.router)
router.include_router(fonts.router)
session.include_scoped(router, font_config.router)
session.include_scoped(router, prompts.router)
session.include_scoped(router, glossary.router)
session.include_scoped(router, embedded.router)
session.include_scoped(router, export.router)
session.include_scoped(router, export_texts.router)
session.include_scoped(router, import_texts.router)
session.include_scoped(router, graph.router)
router.include_router(system.router)
router.include_router(updates.router)
router.include_router(mcp_admin.router)

session.include_scoped(router, review.router)
