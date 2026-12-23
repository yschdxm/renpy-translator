"""不可变的任务范围。仅在应用库保存条目标识和源版本，不复制游戏文本。"""
import hashlib
import json
import uuid

from ..errors import ApiError


def _digest(values):
    return hashlib.sha256(json.dumps(values, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def _version(row):
    return _digest([row.get(key) for key in (
        'id', 'original_text', 'file_path', 'line_number', 'label', 'character',
        'variable', 'display_name', 'source_lang', 'tl_language')])


def _context(db, project, *, create=False):
    identity = db.get_meta('translation_project_id')
    if not identity and create:
        identity = uuid.uuid4().hex
        db.set_meta('translation_project_id', identity)
    context = [identity, project, db.get_meta('tl_target_language') or 'chinese',
               db.get_source_language_profiles()]
    # 旧库保持历史摘要算法，新项目额外绑定目标代码和精确目录。
    locale = db.get_meta('translation_target_locale')
    if locale:
        context.extend(['target-v2', locale, db.get_meta('tl_target_dir')])
    return _digest(context)


def name_actions(row, mode):
    if row.get('is_placeholder'):
        return ''
    name = bool((row.get('display_name') or '').strip()) and not (
        row.get('keep_original') or (row.get('cn_name') or '').strip())
    needs_name = name and mode in ('name', 'both')
    profile = not row.get('profile_json') and mode in ('analyze', 'both')
    if needs_name:
        return 'both' if profile else 'name'
    return 'analyze' if profile else ''


def capture(db, project, content, rows, mode=''):
    entries = {}
    for row in rows:
        action = (row.get('resume_action') or name_actions(row, mode)) if content == 'names' else 'translate'
        if action:
            entries[str(row['id'])] = [_version(row), action]
    return dict(context=_context(db, project, create=True), content=content, mode=mode, entries=entries)


def remaining(db, project, scope):
    if not scope or scope.get('content') not in ('dialogue', 'ui', 'names'):
        raise ApiError(409, 'NO_SCOPE', '未保存原任务范围，请回到原页面重新选择')
    if scope['context'] != _context(db, project):
        raise ApiError(409, 'SCOPE_CHANGED', '项目或语言已变化，请打开原项目并核对语言')
    content = scope['content']
    if content == 'names':
        rows = db.get_characters()
    else:
        rows = db.get_dialogues_filtered() if content == 'dialogue' else db.get_ui_texts_filtered()
    result = []
    for row in rows:
        entry = scope['entries'].get(str(row['id']))
        if not entry or _version(row) != entry[0]:
            continue
        if content == 'names':
            action = name_actions(row, entry[1])
            if action:
                result.append(dict(row, resume_action=action))
        elif not row.get('is_translated') and not (row.get('translated_text') or '').strip():
            result.append(row)
    return result
