"""提示词目录、离线预览和分层版本管理。旧客户端仍可保存带警告的模板。"""
import hashlib
import json

from fastapi import APIRouter, Depends
from typing import Literal
from pydantic import BaseModel

import prompt_history
from prompt_protocols import protected_entries
import prompt_store as ps
from ..deps import get_state
from ..errors import ApiError
from ..state import AppState

router = APIRouter(prefix='/prompts', tags=['prompts'])


def _layers(state):
    if getattr(state, 'workspace_id', ''):
        project, damaged = prompt_history.project_layer(state.db)
    else:
        project, damaged = ps.get_project_overrides() if state.db is not None else {}, ''
    return {'global': ps.get_global_overrides(), 'project': project}, damaged


def _template_locale(value: str | None) -> str:
    locale = ps.ui_locale() if value is None else value
    if locale not in ps.TARGETS:
        raise ApiError(400, 'BAD_TEMPLATE_LOCALE', '不支持的模板语言')
    return locale


def _revision(state, layers, locale, damaged=''):
    # 别的语言可以独立编辑，共享语言规则仍参与冲突检查。
    keys = {ps.storage_key(pid, locale) for pid in ps.REGISTRY}
    visible = {scope: {k: v for k, v in layer.items() if k in keys}
               for scope, layer in layers.items()}
    raw = json.dumps([state.current_project, locale, visible], sort_keys=True) + damaged
    return hashlib.sha256(raw.encode()).hexdigest()


def _check_pid(pid, *, write=False):
    if pid in ps.REGISTRY:
        return
    if pid not in protected_entries():
        raise ApiError(404, 'NO_PROMPT', f'未知提示词: {pid}')
    if write:
        raise ApiError(403, 'READ_ONLY', '系统保护规则不可修改')


def _impact(pid, d):
    if pid.startswith('name_review.'):
        return '修改会改变人名审查缓存签名，后续审查可能重新请求模型。'
    if pid.startswith('screener.'):
        return '影响内嵌字符串的翻译候选与判决缓存。'
    if pid in ('dialogue.system', 'ui.system', 'dialogue.batch_user'):
        return '影响批量翻译及重试。自定义时保留原排版，不自动拆分固定指令。'
    if pid in ('ui.context', 'ui.user', 'dialogue.user'):
        return '仅在单条翻译和单条纠错时使用，批量请求单独组装。'
    if pid == 'analysis.system':
        return '影响人物、风格、审查、关系、场景和导出修复等分析调用。'
    if pid.startswith('retry.'):
        return '只影响失败条目的后续纠错请求。'
    return d.cache_note or d.description


def _kind(pid):
    if pid.startswith(('name_review.', 'name_advice.', 'screener.', 'relation.')) or pid in (
            'dialogue.batch_user', 'scene.summary', 'export.fix', 'name.translate_analyze'):
        return 'protocol'
    return 'business'


@router.get('')
async def list_prompts(state: AppState = Depends(get_state), template_locale: str | None = None):
    locale = _template_locale(template_locale)

    def read():
        # 与保存和项目切换互斥，保证来源、覆盖和 revision 来自同一快照。
        from llm_client import bind_request_context
        layers, damaged = _layers(state)
        with ps.using_language(locale), bind_request_context(extra={
            'prompt_layers': (layers['project'], layers['global']),
        }):
            return _catalog(state, locale, layers, damaged)

    catalog = await state.db_call(read)
    return {**catalog, 'ui_locale': ps.ui_locale()}


def _catalog(state, locale, layers, damaged):
    prompts = []
    for pid in ps.REGISTRY:
        d = ps.localized(pid, locale)
        key = ps.storage_key(pid, locale)
        text, source = ps.effective(pid)
        prompts.append({
            'id': pid, 'category': d.category, 'name': d.name,
            'description': d.description, 'default_text': d.default_text,
            'global_override': layers['global'].get(key),
            'project_override': layers['project'].get(key),
            'effective_text': text, 'source': source,
            'placeholders': [
                {'token': k, 'desc': v} for k, v in d.placeholders.items()],
            'contract_anchors': list(d.contract_anchors),
            'value_titles': d.value_titles,
            'cache_note': d.cache_note, 'version': d.version, 'kind': _kind(pid),
            'impact': _impact(pid, d),
            'required': ps.required_tokens(pid),
        })
    for pid, (name, desc, text) in protected_entries().items():
        prompts.append(dict(id=pid, category='系统保护', name=name, description=desc,
                            default_text=text, effective_text=text, source='default',
                            global_override=None, project_override=None, placeholders=[],
                            contract_anchors=[], cache_note='', version=1, kind='protected',
                            impact=desc, required=[]))
    return {'prompts': prompts, 'categories': list(dict.fromkeys(p['category'] for p in prompts)),
            'has_project': state.db is not None, 'project': state.current_project,
            'template_locale': locale,
            'damaged': bool(damaged), 'revision': _revision(state, layers, locale, damaged)}


class TargetConfirmation(BaseModel):
    project: str
    ticket: str
    choice: Literal['continue', 'builtin', 'cancel']


@router.post('/confirm-target', include_in_schema=False)
async def confirm_target(req: TargetConfirmation, state: AppState = Depends(get_state)):
    from ..target_prompts import confirm
    return await state.db_call(confirm, state, req)


class PromptDraft(BaseModel):
    text: str
    target_locale: str | None = None
    template_locale: str | None = None


@router.post('/{pid}/preview')
async def preview(pid: str, req: PromptDraft, state: AppState = Depends(get_state)):
    from prompt_preview import preview_request
    _check_pid(pid)
    if req.target_locale is not None and req.target_locale not in ps.TARGETS:
        raise ApiError(400, 'BAD_TARGET', '不支持的预览语言')
    locale = _template_locale(req.template_locale)

    def render():
        with ps.using_language(locale):
            return preview_request(pid, req.text, req.target_locale)

    return await state.run_sync(render)


def _check_scope(scope, *, both=False):
    if scope not in ('global', 'project') and not (both and scope == 'both'):
        raise ApiError(400, 'BAD_SCOPE', '保存范围无效，仅支持全局、项目')


@router.get('/{pid}/history')
async def history(pid: str, scope: str, project: str | None = None,
                  state: AppState = Depends(get_state), template_locale: str | None = None):
    _check_pid(pid)
    _check_scope(scope)
    locale = _template_locale(template_locale)

    def read():
        if scope == 'global':
            data = prompt_history.read_file(state._prompts_config_path()).get('history', {})
        else:
            _check_project(state, project)
            data = prompt_history.project_history(state.db)
        rows = data.get(ps.storage_key(pid, locale), []) if pid in ps.REGISTRY else []
        return {'template_locale': locale, 'history': rows}

    return await state.db_call(read)


class PromptResetIn(BaseModel):
    scope: str = 'both'
    template_locale: str | None = None
    expected: str | None = None
    project: str | None = None
    revision: str | None = None


class PromptSaveIn(PromptResetIn):
    scope: str
    text: str


def _check_project(state, project):
    if state.db is None:
        raise ApiError(400, 'NEED_PROJECT', '未打开项目，无法保存项目级覆盖')
    if project is not None and state.current_project != project:
        raise ApiError(409, 'PROJECT_CHANGED', '项目已切换，请重新加载提示词')


def _write(state, pid, req, locale, text=None):
    """在同一把 db_lock 内比对、更新并发布，避免并发保存丢掉其他条目。"""
    if hasattr(state, 'workspace_id') and req.scope != ('project' if state.workspace_id else 'global'):
        raise ApiError(409, 'BAD_SCOPE', '请确认编辑作用域')
    layers, damaged = _layers(state)
    key = ps.storage_key(pid, locale) if pid is not None else None
    if req.scope != 'global' and (text is not None or req.project is not None):
        _check_project(state, req.project)
    if (((damaged or req.revision is not None) and req.revision != _revision(state, layers, locale, damaged))
            or ('expected' in req.model_fields_set and req.scope in layers
                and req.expected != layers[req.scope].get(key))):
        raise ApiError(409, 'PROMPT_CHANGED', '提示词已在其他窗口修改，请重新加载后再操作')

    changes = {}
    for scope, old in layers.items():
        if req.scope not in (scope, 'both') or (scope == 'project' and state.db is None):
            continue
        updated = old.copy()
        if text is not None:
            updated[key] = text
        elif pid is None:
            for registered in ps.REGISTRY:
                if not registered.startswith('target.'):
                    updated.pop(ps.storage_key(registered, locale), None)
        else:
            updated.pop(key, None)
        if updated != old or (scope == 'project' and damaged):
            changes[scope] = updated
    if 'global' in changes:
        if 'project' in changes:
            previous = state._prompts_config_path()
            snapshot = prompt_history.read_file(previous)
        state.save_global_prompts(changes['global'])
    if 'project' in changes:
        try:
            state.save_project_prompts(changes['project'])
        except Exception:
            if 'global' in changes:
                prompt_history.restore_file(previous, snapshot)
                ps.set_global_overrides(layers['global'])
            raise


@router.put('/{pid}')
async def save_prompt(pid: str, req: PromptSaveIn, state: AppState = Depends(get_state)):
    _check_pid(pid, write=True)
    _check_scope(req.scope)
    if not req.text.strip():
        raise ApiError(400, 'EMPTY_TEXT', '提示词不能为空，请使用「恢复默认」')
    locale = _template_locale(req.template_locale)
    with ps.using_language(locale):
        warnings = ps.warnings_for(pid, req.text)
        required = ps.required_tokens(pid)
    # 仅保留旧版仅传 scope/text 的警告式保存契约。新版必填项不能改成可选段落。
    legacy = req.model_fields_set <= {'scope', 'text'} and locale == 'zh-Hans'
    if not legacy and _kind(pid) == 'protocol':
        body = '\n'.join(line for line in req.text.splitlines() if not ps._is_comment(line))
        missing = [token for token in required if token not in body]
        errors = [w['message'] for w in warnings if w['kind'] != 'missing_placeholder']
        if errors or missing:
            raise ApiError(400, 'BAD_PROTOCOL', '请检查协议模板中的必填变量与固定标记')
    with state.jobs.reserve('prompt.edit', '保存提示词', state.current_project):
        await state.db_call(_write, state, pid, req, locale, req.text)
    state.logger.info(f'提示词已保存: {pid}（{req.scope}）', panel='projects')
    return {'ok': True, 'warnings': warnings}


@router.post('/{pid}/reset')
async def reset_prompt(pid: str, req: PromptResetIn | None = None,
                       state: AppState = Depends(get_state)):
    _check_pid(pid, write=True)
    req = req or PromptResetIn()
    _check_scope(req.scope, both=True)
    with state.jobs.reserve('prompt.edit', '恢复提示词', state.current_project):
        await state.db_call(_write, state, pid, req, _template_locale(req.template_locale))
    state.logger.info(f'提示词已恢复默认: {pid}（{req.scope}）', panel='projects')
    return {'ok': True}


@router.post('/reset')
async def reset_all(state: AppState = Depends(get_state), req: PromptResetIn | None = None):
    req = req or PromptResetIn()
    _check_scope(req.scope, both=True)
    locale = _template_locale(req.template_locale)
    with state.jobs.reserve('prompt.edit', '恢复提示词', state.current_project):
        await state.db_call(_write, state, None, req, locale)
    state.logger.info(f'已恢复 {locale} 提示词默认值（保留共享语言规则）', panel='projects')
    return {'ok': True}
