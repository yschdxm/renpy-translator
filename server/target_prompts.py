"""模型调用前校验项目及旧模板。票据只绑定当前会话，选择随项目保存。"""
import hashlib
import json
import secrets
import uuid

from llm_client import bind_request_context
import prompt_store as ps
from services.translation_targets import from_db
from .errors import ApiError

_KEY = 'target_prompt_decisions'


def name_templates(mode):
    keys = []
    if mode in ('name', 'both'):
        keys.extend(('name.system', 'name.user'))
    if mode in ('analyze', 'both'):
        keys.extend(('name.analyze_only', 'name.continue', 'name.merge'))
    if mode == 'both':
        keys.append('name.translate_analyze')
    return keys


def _inspect(db, project, keys, identity=None):
    target = from_db(db)
    context = ps.request_snapshot(db)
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
            fields = [identity or db.get_meta('translation_project_id'), project, target.locale,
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
    if state.db is not db or state.current_project != project:
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
    if pending:
        ticket = secrets.token_hex(16)
        if not hasattr(state, '_base'):  # 后台执行不产生可操作票据
            state.pending_target_prompt = (ticket, db, keys, pending)
        target = ps.resolve(context['target_lang'])
        detail = dict(ticket=ticket, project=project, target=target.name,
                      items=[{k: v for k, v in item.items() if k != 'digest'} for item in pending])
        raise ApiError(409, 'PROMPT_CONFIRM_REQUIRED',
                       f'请打开项目「{project}」确认旧提示词是否适用于{target.name}，本次未发送请求',
                       json.dumps(detail, ensure_ascii=False))
    return bind_request_context(extra=context)


def confirm(state, req):
    """在 db_lock 内重新核对内容；先持久化成功再撤销票据。"""
    previous = getattr(state, 'pending_target_prompt', None)
    stale = ApiError(409, 'PROMPT_CHANGED', '项目或提示词已变化，请重新操作')
    if (not previous or req.ticket != previous[0] or state.db is not previous[1]
            or req.project != state.current_project):
        raise stale
    try:
        context, saved, pending = _inspect(state.db, req.project, previous[2])
    except ValueError as exc:
        raise stale from exc
    if not pending or pending != previous[3]:
        raise stale
    locale = context['template_locale']
    if req.choice == 'builtin':
        # 使用项目级副本屏蔽全局旧模板，历史由 save_project 保留。
        project = context['prompt_layers'][0].copy()
        project.update({ps.storage_key(row['id'], locale): ps.localized(row['id'], locale).default_text
                        for row in pending})
        state.save_project_prompts(project)
    elif req.choice == 'continue':
        updates = {}
        if not state.db.get_meta('translation_project_id'):
            # 首次单条请求也固定项目身份，避免后续批量任务分配 ID 后重复询问。
            identity = updates['translation_project_id'] = uuid.uuid4().hex
            _, _, pending = _inspect(state.db, req.project, previous[2], identity)
        saved.update({ps.storage_key(row['id'], locale): row['digest'] for row in pending})
        updates[_KEY] = json.dumps(saved)
        state.db.set_meta_many(updates)
    state.pending_target_prompt = None
    return {'ok': True}
