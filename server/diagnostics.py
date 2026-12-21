"""模型调用轨迹与脱敏。记录不依赖应用日志级别或前端生命周期。"""
from datetime import datetime

from logger import redact

_SENSITIVE = {'apikey', 'xapikey', 'authorization', 'proxyauthorization', 'cookie',
              'setcookie', 'password', 'accesstoken', 'refreshtoken', 'secret',
              'extraheaders', 'headers', 'authtoken', 'clientsecret'}


def safe_value(obj):
    if hasattr(obj, 'model_dump'):
        obj = obj.model_dump()
    if isinstance(obj, dict):
        return {k: safe_value(v) for k, v in obj.items()
                if str(k).lower().replace('_', '').replace('-', '') not in _SENSITIVE}
    if isinstance(obj, (list, tuple)):
        return [safe_value(v) for v in obj]
    if obj is None or isinstance(obj, (int, float, bool)):
        return obj
    return redact(str(obj))


def record_call(db, request, response, task_type, meta=None):
    meta = meta or {}
    request = safe_value(request or {})
    response = safe_value(response or {})
    details = {k: meta[k] for k in (
        'stage', 'batch_size', 'ttfb_ms', 'tool_rounds', 'retry_reason', 'finish_reason',
        'streamed', 'request_id', 'job_id', 'provider', 'send_id', 'batch_id'
    ) if meta.get(k) is not None}
    db.insert_api_log_entry(dict(
        ts=datetime.now().isoformat(sep=' ', timespec='seconds'),
        ok=bool(meta.get('ok', True)), duration_ms=meta.get('duration_ms'),
        attempt=meta.get('attempt', 1), error=redact(meta.get('error') or ''),
        task_type=task_type, model=request.get('model', ''),
        usage=response.get('usage') or {}, request=request, response=response,
        meta=safe_value(details)))
