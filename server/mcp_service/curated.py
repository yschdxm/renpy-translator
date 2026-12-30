"""精选工具集（默认模式）：项目工具需要同一连接显式取得的句柄。

统一经 bridge.api_call 走 /api/*；长任务 start_* 返回 {job_id}，
配套 wait_job / answer_job / cancel_job。危险工具需 confirm=true。
"""
from __future__ import annotations

import asyncio
import time
from typing import Any, Callable, Literal
from urllib.parse import quote

from fastapi import FastAPI
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from .answers import ANSWER_RULES, confirmation_hint
from .bridge import ApiBridgeError, api_call, public_base_url, renew_waiting_project
from .generate import tool_name

ContentTypes = Literal['dialogue', 'ui']

TERMINAL = ('succeeded', 'failed', 'cancelled', 'interrupted')


def answer_hint(full: bool) -> str:
    if full:
        name = tool_name('post', '/api/jobs/{job_id}/answer')
        return (f'调用 {name}，传入 job_id、operation_id 和 body={{question_id, answer}}，'
                '再调用 wait_job。每次新回答使用新的 32 位小写十六进制 operation_id，重试沿用原编号。')
    return '调用 answer_job，传入 job_id、question_id 和 answer，再调用 wait_job。'


def wait_description(full: bool) -> str:
    return (
        '等待任务至终态、超时或待输入（默认最多等 60 秒，timeout_seconds=0 只取快照）。'
        '终态返回 {status, result, error, recent_logs}。'
        'waiting_input 返回 {status, question:{question_id,type,payload}}。'
        f'{answer_hint(full)}'
        '超时返回 {timed_out:true, progress, stage}，可再次调用续等。'
        f'{ANSWER_RULES}')


def _require_confirm(confirm: bool, action_desc: str) -> None:
    if not confirm:
        raise ToolError(
            f'这是危险操作：{action_desc}。确认要执行请重试并传 confirm=true。')


def _segment(value: str) -> str:
    if not value or value in ('.', '..') or '/' in value or chr(92) in value:
        raise ToolError('参数无效')
    return quote(value, safe='')


def _session(sid: str) -> str:
    return '/api/sessions/' + _segment(sid)


async def _call(app: FastAPI, method: str, path: str, *,
                params: dict | None = None, body: Any = None, operation_id: str | None = None) -> Any:
    try:
        data = await api_call(app, method, path, params=params, json_body=body, operation_id=operation_id)
    except ApiBridgeError as e:
        msg = f'[{e.code}] {e.message}'
        if e.detail:
            msg += f'（{e.detail[:300]}）'
        raise ToolError(msg) from e
    # list 会被 SDK 拆成多条 TextContent（客户端只读 content[0] 会丢数据）
    # 统一包一层，保证 Agent 一次拿到完整 JSON
    if isinstance(data, list):
        return {'items': data}
    return data


def _pkg_abs(state: Any, file_name: str, project: str) -> str:
    """导出产物绝对路径（同机 agent 直读；与 projects._exports_dir 同布局）"""
    from pathlib import Path
    try:
        safe = ''.join(c for c in project
                       if c.isalnum() or c in '._- ').strip()
        return str(Path(state.root) / 'exports' / safe / file_name)
    except Exception:
        return ''


def register_curated(mcp: MCPServer, app: FastAPI, mode: Callable[[], str]) -> None:
    """把精选工具注册到 MCPServer（@mcp.tool 装饰器）"""

    # ---- 会话 / 项目 ----

    @mcp.tool(description='传 sid 查询该项目会话，省略时仅返回应用状态。')
    async def get_session(sid: str | None = None) -> dict:
        return await _call(app, 'GET', _session(sid) if sid is not None else '/api/bootstrap')

    @mcp.tool(description='列出项目及其 project_id 和 generation。')
    async def list_projects() -> dict:
        return await _call(app, 'GET', '/api/projects')

    @mcp.tool(description='按项目 ID 打开独立会话，返回后续工具需要的 sid。')
    async def open_project(project_id: str, generation: int | None = None) -> dict:
        if not project_id:
            raise ToolError('项目编号无效')
        return await _call(app, 'POST', '/api/sessions',
                           body={'project_id': project_id, 'generation': generation})

    @mcp.tool(description='关闭本连接的指定会话，后台任务继续。')
    async def close_project(sid: str) -> dict:
        return await _call(app, 'DELETE', _session(sid))

    @mcp.tool(description='从游戏目录创建新项目（长任务）。返回 {job_id}，用 wait_job 等待；'
                          '期间可能进入 waiting_input（官中确认问答），用 answer_job 回答。')
    async def create_project(name: str, game_dir: str) -> dict:
        return await _call(app, 'POST', '/api/projects/create',
                           body={'name': name, 'game_dir': game_dir})

    @mcp.tool(description='删除项目（长任务，危险）。必须传 confirm=true。返回 {job_id}。')
    async def delete_project(name: str, project_id: str, generation: int, confirm: bool = False) -> dict:
        _require_confirm(confirm, f'永久删除项目「{name}」及其全部译文数据')
        return await _call(app, 'DELETE', f'/api/projects/{_segment(name)}',
                           params={'project_id': project_id, 'generation': generation})

    # ---- 文本 ----

    @mcp.tool(description='分页浏览对话/UI 文本条目。content_type=dialogue|ui；'
                          'filter_mode: all/untranslated/translated/failed 等；'
                          'page 从 0 开始。')
    async def list_texts(sid: str, content_type: ContentTypes, page: int = 0, size: int = 50,
                         filter_mode: str = 'all', search: str = '',
                         character: str = '') -> dict:
        return await _call(app, 'GET', _session(sid) + f'/texts/{content_type}',
                           params={'page': page, 'size': size,
                                   'filter_mode': filter_mode,
                                   'search': search, 'character': character})

    @mcp.tool(description='单条即时翻译并写回（同步，返回译文）。')
    async def translate_text(sid: str, operation_id: str, content_type: ContentTypes, item_id: str) -> dict:
        return await _call(
            app, 'POST', _session(sid) + f'/texts/{content_type}/{_segment(item_id)}/translate', operation_id=operation_id)

    @mcp.tool(description='批量翻译（长任务）：filter_mode=all 全量，或配合 search/character '
                          '筛选。返回 {job_id}，用 wait_job 等待。')
    async def start_translate_texts(sid: str, operation_id: str, content_type: ContentTypes,
                                    filter_mode: str = 'all', search: str = '',
                                    character: str = '') -> dict:
        return await _call(app, 'POST',
                           _session(sid) + f'/texts/{content_type}/translate-all',
                           body={'filter_mode': filter_mode, 'search': search,
                                 'character': character}, operation_id=operation_id)

    @mcp.tool(description='改写某条译文。请提供 list_texts 对应行的 row_revision、source_version、translated_text（原译文）和 tl_language。')
    async def update_text(sid: str, content_type: ContentTypes, item_id: str, translated_text: str,
                          expected_revision: int, source_version: str, expected_translation: str,
                          tl_language: str) -> dict:
        return await _call(app, 'PATCH',
                           _session(sid) + f'/texts/{content_type}/{_segment(item_id)}',
                           body={'translated_text': translated_text, 'expected_revision': expected_revision,
                                 'source_version': source_version, 'expected_translation': expected_translation,
                                 'tl_language': tl_language})

    @mcp.tool(description='仅重试原任务可验证的未完成条目。返回 {job_id}。')
    async def retry_failed_texts(job_id: str, operation_id: str) -> dict:
        if not job_id.isalnum():
            raise ToolError('任务编号无效')
        return await _call(app, 'POST', f'/api/jobs/{_segment(job_id)}/resume', body={}, operation_id=operation_id)

    # ---- 人名 ----

    @mcp.tool(description='全部角色人名与译名、翻译/分析状态统计。')
    async def list_names(sid: str) -> dict:
        return await _call(app, 'GET', _session(sid) + '/names')

    @mcp.tool(description='人名翻译/角色分析批量任务（长任务）。'
                          'mode: both|name|analyze。返回 {job_id}。')
    async def start_translate_names(sid: str, operation_id: str,
            mode: Literal['both', 'name', 'analyze'] = 'both') -> dict:
        return await _call(app, 'POST', _session(sid) + '/names/translate-all',
                           body={'mode': mode}, operation_id=operation_id)

    # ---- 术语表 ----

    @mcp.tool(description='术语表分页查询（page 从 0 开始）。')
    async def list_glossary(sid: str, page: int = 0, size: int = 50,
                            search: str = '') -> dict:
        return await _call(app, 'GET', _session(sid) + '/glossary',
                           params={'page': page, 'size': size, 'search': search})

    @mcp.tool(description='新增游戏术语。term_type 表示提取来源，ui 为 UI 字符串，dialogue 为对话，term 为未指定。')
    async def add_glossary_term(sid: str, en_term: str, cn_term: str,
                                term_type: Literal['term', 'ui', 'dialogue'] = 'term') -> dict:
        return await _call(app, 'POST', _session(sid) + '/glossary',
                           body={'en_term': en_term, 'cn_term': cn_term,
                                 'term_type': term_type, 'create_only': True})

    # ---- 内嵌预筛 ----

    @mcp.tool(description='内嵌文本提取全管线（长任务，会进入 waiting_input 请求复核）。'
                          '返回 {job_id}；waiting_input 时用 answer_job 回答 '
                          'embedded_review 问题（{action?, chosen_ids, row_ids}）。')
    async def start_embedded_scan(sid: str, operation_id: str) -> dict:
        return await _call(app, 'POST', _session(sid) + '/embedded/scan', operation_id=operation_id)

    @mcp.tool(description='内嵌单句 AI 精判（同步）。')
    async def embedded_refine(sid: str, operation_id: str, row_id: str) -> dict:
        return await _call(app, 'POST', _session(sid) + f'/embedded/refine/{_segment(row_id)}', operation_id=operation_id)

    # ---- 图谱 ----

    @mcp.tool(description='构建剧情图或关系图（长任务）。kind: story|relations。返回 {job_id}。')
    async def start_graph_build(sid: str, operation_id: str,
            kind: Literal['story', 'relations'],
            incremental: bool = False) -> dict:
        if kind == 'story':
            return await _call(app, 'POST', _session(sid) + '/graph/story/build',
                               body={'incremental': incremental}, operation_id=operation_id)
        return await _call(app, 'POST', _session(sid) + '/graph/relations/build', operation_id=operation_id)

    @mcp.tool(description='人物关系与边列表。')
    async def get_relations(sid: str) -> dict:
        return await _call(app, 'GET', _session(sid) + '/graph/relations')

    # ---- 导出 / 导入 ----

    @mcp.tool(description='导出成品游戏 zip（长任务）。返回 {job_id}；'
                          'wait_job 成功后 result 含产物信息（path/download_url）。')
    async def start_export_game(sid: str, operation_id: str, shell: bool = False) -> dict:
        return await _call(app, 'POST', _session(sid) + '/export/game',
                           body={'shell': shell}, operation_id=operation_id)

    @mcp.tool(description='导出译文为 txt/json/xlsx/docx（同步）。'
                          'types: dialogue/ui/names/glossary；返回 file、path（绝对路径）、'
                          'download_url（绝对 URL）、counts。')
    async def export_texts(sid: str,
            types: list[str], format: Literal[
                'txt', 'json', 'xlsx', 'docx', 'tword'] = 'xlsx',
            filename: str = '') -> dict:
        data = await _call(app, 'POST', _session(sid) + '/export/texts',
                           body={'types': types, 'format': format,
                                 'filename': filename})
        if isinstance(data, dict) and data.get('file'):
            state = app.state.app_state
            base = public_base_url(app)
            data['path'] = _pkg_abs(state, data['file'], data['download_url'].split('/')[3])
            data['download_url'] = base + data.get('download_url', '')
        return data

    @mcp.tool(description='预览导入范围，返回条目和 digest，提交时须携带原摘要。')
    async def preview_import_texts(sid: str, source_project: str) -> dict:
        return await _call(app, 'POST', _session(sid) + '/import/from-project/preview',
                           body={'source_project': source_project, 'types': ['dialogue', 'ui']})

    @mcp.tool(description='按预览摘要和已选条目导入译文，必须传 confirm=true。')
    async def import_texts_from_project(sid: str, source_project: str, expected_digest: str,
                                        selections: list[dict[str, str]], confirm: bool = False) -> dict:
        _require_confirm(confirm, f'从「{source_project}」导入译文')
        if not expected_digest or not selections:
            raise ToolError('请先预览并选择条目')
        return await _call(app, 'POST', _session(sid) + '/import/from-project/apply',
                           body={'source_project': source_project, 'types': ['dialogue', 'ui'],
                                 'expected_digest': expected_digest, 'selections': selections})

    # ---- 定时任务 ----

    @mcp.tool(description='定时任务列表（含 next_run_at 与上次状态）。')
    async def list_scheduled_tasks() -> dict:
        return await _call(app, 'GET', '/api/scheduled')

    @mcp.tool(description='立即执行一次指定定时任务（不改变计划）。返回 {job_id}。')
    async def run_scheduled_task(task_id: str, operation_id: str) -> dict:
        return await _call(app, 'POST', f'/api/scheduled/{_segment(task_id)}/run-now', operation_id=operation_id)

    # ---- 任务中心 ----

    @mcp.tool(description=wait_description(False))
    async def wait_job(job_id: str, timeout_seconds: float = 60) -> dict:
        state = app.state.app_state
        deadline = time.monotonic() + max(timeout_seconds, 0)
        last_seq = 0
        logs: list[dict] = []
        progress: dict = {}
        while True:
            try:
                job = await _call(app, 'GET', f'/api/jobs/{_segment(job_id)}')
            except ToolError:
                raise
            # 事件尾（直接读库，绕开 SSE）
            try:
                events = await state.run_sync(state.app_db.get_events, job_id, after_seq=last_seq)
                for ev in events:
                    last_seq = max(last_seq, ev['seq'])
                    if ev['kind'] == 'log':
                        logs.append({'seq': ev['seq'], **(ev.get('data') or {})})
                    elif ev['kind'] in ('progress', 'stage'):
                        progress = {**progress, **(ev.get('data') or {}),
                                    'kind': ev['kind']}
            except Exception:
                events = []
            tail = logs[-20:]
            status = job.get('status')
            if status in TERMINAL:
                return {'status': status, 'result': job.get('result'),
                        'error': job.get('error'), 'progress': job.get('progress'),
                        'stage': job.get('stage'), 'recent_logs': tail}
            renew_waiting_project(state, job)
            if status == 'waiting_input':
                question = job.get('question')
                hint = answer_hint(mode() == 'full')
                if question and question.get('type') == 'confirm':
                    hint += confirmation_hint(question.get('payload') or {})
                return {'status': status, 'question': question, 'hint': hint, 'recent_logs': tail}
            if time.monotonic() >= deadline:
                return {'status': status, 'timed_out': True,
                        'progress': job.get('progress'), 'stage': job.get('stage'),
                        'recent_logs': tail,
                        'hint': '再次调用 wait_job 可继续等待'}
            await asyncio.sleep(0.4)

    @mcp.tool(description='回答任务的 ask 问题（question_id 来自 wait_job 的 question）。' + ANSWER_RULES)
    async def answer_job(job_id: str, question_id: str,
                         answer: dict) -> dict:
        return await _call(app, 'POST', f'/api/jobs/{_segment(job_id)}/answer',
                           body={'question_id': question_id, 'answer': answer})

    @mcp.tool(description='取消运行中的任务（协作式，在飞请求跑完才停）。')
    async def cancel_job(job_id: str) -> dict:
        return await _call(app, 'POST', f'/api/jobs/{_segment(job_id)}/cancel')

    # ---- 诊断 / 设置 ----

    @mcp.tool(description='服务日志与 AI 调用摘要（不含请求和响应正文）。'
                          'panel 可选；task_type 可过滤轨迹类型。')
    async def get_logs(limit: int = 50, panel: str = '',
                       task_type: str = '') -> dict:
        text_log = await _call(app, 'GET', '/api/logs',
                               params={'limit': limit, 'panel': panel})
        api_log: Any = None
        try:
            api_log = await _call(app, 'GET', '/api/logs/api',
                                  params={'limit': min(limit, 200),
                                          'task_type': task_type})
        except ToolError:
            api_log = None
        return {'log': text_log, 'api_log': api_log}

    @mcp.tool(description='模型配置列表（api_key 已掩码，含激活标记）。')
    async def list_model_configs() -> dict:
        return await _call(app, 'GET', '/api/configs')

    @mcp.tool(description='全部提示词模板与生效来源（global/project 覆盖）。')
    async def list_prompts(sid: str | None = None) -> dict:
        base = _session(sid) if sid is not None else '/api'
        return await _call(app, 'GET', base + '/prompts')

    @mcp.tool(description='按 list_prompts 返回的 revision 保存单层覆盖。项目层必须传 sid。')
    async def save_prompt(pid: str, text: str, revision: str, scope: Literal['global', 'project'],
                          sid: str | None = None) -> dict:
        if (scope == 'project') != (sid is not None):
            raise ToolError('请确认编辑作用域')
        base = _session(sid) if sid is not None else '/api'
        return await _call(app, 'PUT', base + '/prompts/' + _segment(pid),
                           body={'scope': scope, 'text': text, 'revision': revision})
