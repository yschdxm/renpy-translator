"""模型调用轨迹与脱敏。记录不依赖应用日志级别或前端生命周期。"""
from datetime import datetime

from logger import redact

_SENSITIVE = {'apikey', 'xapikey', 'authorization', 'proxyauthorization', 'cookie',
              'setcookie', 'password', 'accesstoken', 'refreshtoken', 'secret',
              'extraheaders', 'headers', 'authtoken', 'clientsecret', 'token', 'xauthtoken',
              'secretkey', 'privatekey', 'idtoken', 'sessiontoken', 'sessionid',
              'openaiapikey', 'anthropicapikey', 'xgoogapikey', 'bearer', 'credential', 'credentials'}


def safe_value(obj):
    if hasattr(obj, 'model_dump'):
        obj = obj.model_dump()
    if isinstance(obj, dict):
        return {redact(k) if isinstance(k, str) else k: safe_value(v) for k, v in obj.items()
                if str(k).lower().replace('_', '').replace('-', '') not in _SENSITIVE}
    if isinstance(obj, (list, tuple)):
        return [safe_value(v) for v in obj]
    if obj is None or isinstance(obj, (int, float, bool)):
        return obj
    return redact(str(obj))


def _normalize_label(value, default: str = 'unknown') -> str:
    if isinstance(value, str):
        text = value.strip()
        if text:
            return text
    return default


def _has_write_field(usage: dict) -> bool:
    # 显式 null 或非法数量仍是未知，不能套用协议省略写入字段时的口径。
    return any(isinstance(part, dict) and ('cache_creation_input_tokens' in part or
                                         'cache_write_tokens' in part)
               for part in (usage, usage.get('prompt_tokens_details'), usage.get('input_tokens_details')))


def record_call(db, request, response, task_type, meta=None):
    meta = meta or {}
    request = safe_value(request or {})
    response = safe_value(response or {})
    if not isinstance(request, dict):
        request = {}
    if not isinstance(response, dict):
        response = {}
    details = {k: meta[k] for k in (
        'stage', 'batch_size', 'ttfb_ms', 'tool_rounds', 'retry_reason', 'finish_reason',
        'streamed', 'request_id', 'job_id', 'provider', 'send_id', 'batch_id',
        'first_text_ms', 'config', 'project', 'project_id', 'price', 'status'
    ) if meta.get(k) is not None}
    details['provider'] = _normalize_label(details.get('provider'), 'unknown')
    model = next((name.strip() for part in (request, response, meta)
                  if isinstance(name := part.get('model'), str) and name.strip()), '')
    usage = response.get('usage') if isinstance(response.get('usage'), dict) else {}
    db.insert_api_log_entry(dict(
        ts=meta.get('started_at') or datetime.now().astimezone().isoformat(),
        ok=bool(meta.get('ok', True)), duration_ms=meta.get('duration_ms'),
        attempt=meta.get('attempt', 1), error=redact(meta.get('error') or ''),
        task_type=_normalize_label(task_type, 'unknown'), model=model,
        usage=usage, request=request, response=response,
        read_only_cache=meta.get('read_only_cache') is True and not _has_write_field(usage),
        previous_attempts=meta.get('previous_attempts', []), meta=safe_value(details)))
