"""提示词历史只随所在作用域持久化，不记录原文、预览请求或自动生成的默认副本。"""
import json
from datetime import datetime, timezone

from config_manager import _atomic_write_json

LIMIT = 10


def read_file(path):
    if not path.exists():
        return {}
    data = json.loads(path.read_text('utf8'))
    if not isinstance(data, dict) or not all(isinstance(data.get(key, {}), dict)
                                             for key in ('overrides', 'history')):
        raise ValueError('提示词配置损坏，请先备份并修复配置文件')
    return data


def _updated(history, before, after):
    from prompt_store import REGISTRY
    result = history.copy()
    now = datetime.now(timezone.utc).isoformat()
    for pid, old in before.items():
        if pid in REGISTRY and old != after.get(pid) and isinstance(old, str):
            entry = {'version': REGISTRY[pid].version, 'saved_at': now, 'text': old}
            result[pid] = [entry, *history.get(pid, [])[:LIMIT - 1]]
    return result


def restore_file(path, snapshot):
    _atomic_write_json(path, snapshot)


def save_file(path, overrides):
    data = read_file(path)
    history = _updated(data.get('history', {}), data.get('overrides', {}), overrides)
    if history:
        data['history'] = history
    data['overrides'] = overrides
    _atomic_write_json(path, data)


def project_history(db):
    return json.loads(db.get_meta('prompt_history') or '{}')


def save_project(db, overrides):
    raw = db.get_meta('prompt_overrides') or '{}'
    backup = {}
    try:
        before = json.loads(raw)
        if not isinstance(before, dict):
            raise ValueError
    except ValueError:
        # 旧库可能有损坏的覆盖，保留原文后允许修复。
        before = {}
        backup['prompt_overrides_damaged'] = raw
    history = _updated(project_history(db), before, overrides)
    db.set_meta_many({
        **backup,
        'prompt_overrides': json.dumps(overrides, ensure_ascii=False),
        'prompt_history': json.dumps(history, ensure_ascii=False),
    })
