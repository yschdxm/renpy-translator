"""模型调用前校验项目及旧模板。票据只绑定当前会话，选择随项目保存。"""
import hashlib
import json
import secrets
import time

from llm_client import bind_request_context, get_request_context
import prompt_store as ps
from services.translation_targets import from_db
from .errors import ApiError

_KEY = 'target_prompt_decisions'
_MAX_TICKETS = 64
_TICKET_SECONDS = 300


def name_templates(mode):
    keys = []
    if mode in ('name', 'both'):
        keys.extend(('name.system', 'name.user'))
    if mode in ('analyze', 'both'):
        keys.extend(('name.analyze_only', 'name.continue', 'name.merge'))
    if mode == 'both':
        keys.append('name.translate_analyze')
    return keys


def _inspect(db, project, keys):
    identity = db.get_meta('translation_project_id')
    generation = int(db.get_meta('workspace_generation') or 0)
    request = get_request_context()
    if (request.get('project_id', identity) != identity or request.get('generation', generation) != generation
            or (identity and generation < 1) or (not identity and generation)):
        raise ApiError(409, 'SCOPE_CHANGED', '项目身份或版本已变化，请重新打开')
    target = from_db(db)
    context = ps.request_snapshot(db)
    # 未登记的独立库可以离线检查内置模板，不能签发确认票据或构造项目模型。
    if identity:
        context.update(project_id=identity, generation=generation)
    saved = json.loads(db.get_meta(_KEY) or '{}')
    if not isinstance(saved, dict):
        raise ValueError('项目提示词确认记录无效')
    pending = []
    with bind_request_context(extra=context):
        for key in keys:
            template = ps.localized(key, ps.ui_locale())
            body, source = ps.effective(key)
            if source == 'default':
                continue
            missing = [name for name in template.placeholders
                       if name.startswith('target_language') and not any(
                           f'[[{name}]]' in line or f'[[?{name}]]' in line
                           for line in body.splitlines() if not ps._is_comment(line))]
            if not missing:
                continue
            fields = [identity, project, target.locale,
                      target.layer, ps.storage_key(key, ps.ui_locale()), source, template.version, body]
            digest = hashlib.sha256(json.dumps(fields).encode()).hexdigest()
            if saved.get(ps.storage_key(key, ps.ui_locale())) != digest:
                pending.append(dict(id=key, name=template.name, source=source,
                                    missing=missing, digest=digest))
    return context, saved, pending


async def checked(state, *keys):
    """创建任务或单次调用前绑定同一份已校验快照。"""
    db, project = state.db, state.current_project
    try:
        context, _, pending = await state.db_call(_inspect, db, project, keys)
    except ValueError as exc:
        raise ApiError(409, 'TARGET_INVALID', str(exc)) from exc
    if (state.db is not db or state.current_project != project
            or (not context.get('project_id') and (pending or getattr(state, 'workspace_id', '')))):
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
    if pending:
        ticket = secrets.token_hex(16)
        if not hasattr(state, '_base'):  # 后台执行不产生可操作票据
            tickets = state.target_prompt_tickets
            if len(tickets) >= _MAX_TICKETS:
                tickets.pop(next(iter(tickets)), None)
            tickets[ticket] = (db, keys, pending, context['project_id'], context['generation'],
                               time.monotonic() + _TICKET_SECONDS)
        target = ps.resolve(context['target_lang'])
        detail = dict(ticket=ticket, project=project, target=target.name,
                      items=[{k: v for k, v in item.items() if k != 'digest'} for item in pending])
        raise ApiError(409, 'PROMPT_CONFIRM_REQUIRED',
                       f'请打开项目「{project}」确认旧提示词是否适用于{target.name}，本次未发送请求',
                       json.dumps(detail, ensure_ascii=False))
    return bind_request_context(extra=context)


def confirm(state, req):
    """在 db_lock 内重新核对内容；先持久化成功再撤销票据。"""
    tickets = state.target_prompt_tickets
    previous = tickets.get(req.ticket)
    stale = ApiError(409, 'PROMPT_CHANGED', '项目或提示词已变化，请重新操作')
    if not previous:
        raise stale
    db, keys, expected, identity, generation, expires = previous
    if state.db is not db or req.project != state.current_project or time.monotonic() >= expires:
        raise stale
    try:
        context, saved, pending = _inspect(db, req.project, keys)
    except ValueError as exc:
        raise stale from exc
    if (not pending or pending != expected or context['project_id'] != identity
            or context['generation'] != generation):
        raise stale
    locale = context['template_locale']
    if req.choice == 'builtin':
        # 使用项目级副本屏蔽全局旧模板，历史由 save_project 保留。
        project = context['prompt_layers'][0].copy()
        project.update({ps.storage_key(row['id'], locale): ps.localized(row['id'], locale).default_text
                        for row in pending})
        state.save_project_prompts(project)
    elif req.choice == 'continue':
        saved.update({ps.storage_key(row['id'], locale): row['digest'] for row in pending})
        db.set_meta_many({_KEY: json.dumps(saved)})
    tickets.pop(req.ticket, None)
    return {'ok': True}
