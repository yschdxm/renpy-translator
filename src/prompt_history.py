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
    import prompt_store as ps
    result = history.copy()
    now = datetime.now(timezone.utc).isoformat()
    for key, old in before.items():
        if old == after.get(key) or not isinstance(old, str):
            continue
        locale, sep, pid = key.rpartition(':')
        if not sep:
            locale = 'zh-Hans'
        if pid not in ps.REGISTRY or locale not in ps.TARGETS or key != ps.storage_key(pid, locale):
            continue
        entry = {'version': ps.localized(pid, locale).version, 'saved_at': now, 'text': old}
        result[key] = [entry, *history.get(key, [])[:LIMIT - 1]]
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


def project_layer(db) -> tuple[dict[str, str], str]:
    """仅供工作台核对及修复。返回可读覆盖和损坏时的原值，正常时第二项为空。"""
    raw = db.get_meta('prompt_overrides') or '{}'
    try:
        before = json.loads(raw)
    except ValueError:
        return {}, raw
    if not isinstance(before, dict):
        return {}, raw
    valid = {key: value for key, value in before.items() if isinstance(value, str)}
    return valid, raw if len(valid) != len(before) else ''


def save_project(db, overrides):
    before, damaged = project_layer(db)
    backup = {'prompt_overrides_damaged': damaged} if damaged else {}
    history = _updated(project_history(db), before, overrides)
    db.set_meta_many({
        **backup,
        'prompt_overrides': json.dumps(overrides, ensure_ascii=False),
        'prompt_history': json.dumps(history, ensure_ascii=False),
    })
