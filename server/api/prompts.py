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
    return {'global': ps.get_global_overrides(),
            'project': ps.get_project_overrides() if state.db is not None else {}}


def _revision(state, layers):
    raw = json.dumps([state.current_project, layers], sort_keys=True)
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
async def list_prompts(state: AppState = Depends(get_state)):
    layers = _layers(state)
    prompts = []
    for pid, d in ps.REGISTRY.items():
        text, source = ps.effective(pid)
        prompts.append({
            'id': pid, 'category': d.category, 'name': d.name,
            'description': d.description, 'default_text': d.default_text,
            'global_override': layers['global'].get(pid),
            'project_override': layers['project'].get(pid),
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
    return {'prompts': prompts, 'categories': [*ps._CATEGORIES, '系统保护'],
            'has_project': state.db is not None, 'project': state.current_project,
            'revision': _revision(state, layers)}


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


@router.post('/{pid}/preview')
async def preview(pid: str, req: PromptDraft, state: AppState = Depends(get_state)):
    from prompt_preview import preview_request
    _check_pid(pid)
    if req.target_locale is not None and req.target_locale not in ps.TARGETS:
        raise ApiError(400, 'BAD_TARGET', '不支持的预览语言')
    return await state.run_sync(preview_request, pid, req.text, req.target_locale)


def _check_scope(scope, *, both=False):
    if scope not in ('global', 'project') and not (both and scope == 'both'):
        raise ApiError(400, 'BAD_SCOPE', '保存范围无效，仅支持全局、项目')


@router.get('/{pid}/history')
async def history(pid: str, scope: str, project: str | None = None,
                  state: AppState = Depends(get_state)):
    _check_pid(pid)
    _check_scope(scope)

    def read():
        if scope == 'global':
            data = prompt_history.read_file(state._prompts_config_path()).get('history', {})
        else:
            _check_project(state, project)
            data = prompt_history.project_history(state.db)
        return {'history': data.get(pid, [])}

    return await state.db_call(read)


class PromptResetIn(BaseModel):
    scope: str = 'both'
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


def _write(state, pid, req, text=None):
    """在同一把 db_lock 内比对、更新并发布，避免并发保存丢掉其他条目。"""
    layers = _layers(state)
    if req.scope != 'global' and (text is not None or req.project is not None):
        _check_project(state, req.project)
    if ((req.revision is not None and req.revision != _revision(state, layers))
            or ('expected' in req.model_fields_set and req.scope in layers
                and req.expected != layers[req.scope].get(pid))):
        raise ApiError(409, 'PROMPT_CHANGED', '提示词已在其他窗口修改，请重新加载后再操作')

    changes = {}
    for scope, old in layers.items():
        if req.scope not in (scope, 'both') or (scope == 'project' and state.db is None):
            continue
        updated = old.copy()
        if text is not None:
            updated[pid] = text
        elif pid is None:
            updated.clear()
        else:
            updated.pop(pid, None)
        if updated != old:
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
    warnings = ps.warnings_for(pid, req.text)
    if 'expected' in req.model_fields_set and _kind(pid) == 'protocol':
        body = '\n'.join(line for line in req.text.splitlines() if not ps._is_comment(line))
        missing = [token for token in ps.required_tokens(pid) if token not in body]
        errors = [w['message'] for w in warnings if w['kind'] != 'missing_placeholder']
        if errors or missing:
            raise ApiError(400, 'BAD_PROTOCOL', '请检查协议模板中的必填变量与固定标记')
    await state.db_call(_write, state, pid, req, req.text)
    state.logger.info(f'提示词已保存: {pid}（{req.scope}）', panel='projects')
    return {'ok': True, 'warnings': warnings}


@router.post('/{pid}/reset')
async def reset_prompt(pid: str, req: PromptResetIn | None = None,
                       state: AppState = Depends(get_state)):
    _check_pid(pid, write=True)
    req = req or PromptResetIn()
    _check_scope(req.scope, both=True)
    await state.db_call(_write, state, pid, req)
    state.logger.info(f'提示词已恢复默认: {pid}（{req.scope}）', panel='projects')
    return {'ok': True}


@router.post('/reset')
async def reset_all(state: AppState = Depends(get_state), req: PromptResetIn | None = None):
    req = req or PromptResetIn()
    _check_scope(req.scope, both=True)
    await state.db_call(_write, state, None, req)
    if state.db is None:
        ps.clear_project_overrides()
    state.logger.info('全部提示词已恢复默认', panel='projects')
    return {'ok': True}
