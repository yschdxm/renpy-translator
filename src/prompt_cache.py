"""在最终发送边界选择供应商缓存协议。禁止缓存译文或修改调用方的消息。"""
import hashlib
import json
import threading
import uuid

from provider_presets import cache_provider, explicit_cache_policy
from token_budget import count_tokens


def _scope(config, ctx, task, prefix, tools):
    # 使用不可读摘要，路由键不携带项目路径、密钥、模板或正文。
    fields = [config.api_base, config.model, hashlib.sha256((getattr(config, 'api_key', '') or '').encode()).hexdigest(), getattr(config, 'cache_project', ''),
              getattr(config, 'usage_project_id', ''), getattr(config, 'quota_revision', None),
              ctx.get('generation'), ctx.get('cache_scope'), ctx.get('source_lang'),
              ctx.get('target_lang'), task, prefix, tools]
    raw = json.dumps(fields, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(raw.encode()).hexdigest()


class PromptCache:
    """每个模型快照独立持有远端资源。无显式开关时仅允许无写入操作的路由提示。"""

    def __init__(self):
        self._lock = threading.Lock()
        self._resources = None

    def close(self) -> None:
        """释放当前实例持有的远端缓存，删除失败由服务端 TTL 回收。"""
        with self._lock:
            cache, self._resources = self._resources, None
        if cache is not None:
            cache.close()

    def prepare(self, config, kwargs: dict, ctx: dict, task: str, cancel_event=None) -> str:
        """只改写本次调用的 kwargs，返回所用的扩展字段，未启用时返回空串。"""
        args = (getattr(config, 'provider', ''), getattr(config, 'api_base', ''), config.model)
        provider = cache_provider(*args)
        messages = kwargs['messages']
        if not provider or not messages or task == 'test':
            return ''
        first = messages[0]
        if not isinstance(first, dict) or first.get('role') != 'system':
            return ''
        text = first.get('content')
        if not isinstance(text, str) or not text:
            return ''
        prefix = getattr(text, 'cache_prefix', text)
        tools = kwargs.get('tools')
        if provider in ('openai', 'mistral', 'volcengine') and prefix:
            kwargs['prompt_cache_key'] = _scope(config, ctx, task, prefix, tools)
            return 'prompt_cache_key'
        if getattr(config, 'explicit_cache', False) is not True:
            return ''
        policy = explicit_cache_policy(*args)
        if not policy or not prefix or count_tokens(prefix) < policy['min_tokens']:
            return ''
        if provider == 'gemini':
            # cachedContent 已含系统指令，不能同时提交 system 和 tools。
            if (prefix != text or len(messages) < 2
                    or any(isinstance(m, dict) and m.get('role') == 'system' for m in messages[1:])
                    or kwargs.get('tool_choice') not in (None, 'auto')):
                return ''
            declarations = [t['function'] for t in tools or []
                            if t.get('type') == 'function' and 'function' in t]
            if len(declarations) != len(tools or []):
                return ''
            from gemini_cache import GeminiCache
            quota = getattr(config, 'quota', None)

            def reserve():
                from llm_client import _usage_snapshot
                return quota.acquire(config, ctx, cancel_event, uuid.uuid4().hex, 'cache_create',
                                     0, lambda: _usage_snapshot(config, config.model))

            with self._lock:
                if self._resources is None:
                    self._resources = GeminiCache(management=quota.management) if quota else GeminiCache()
                cache = self._resources
            name = cache.acquire(_scope(config, ctx, task, prefix, tools), config.api_key,
                                 config.model, prefix, cancel_event, declarations=declarations,
                                 reserve=reserve if quota else None)
            kwargs.pop('tools', None)
            kwargs.pop('tool_choice', None)
            kwargs['messages'] = messages[1:]
            kwargs.setdefault('extra_body', {})['extra_body'] = {'google': {'cached_content': name}}
            return 'cached_content'
        blocks = [{'type': 'text', 'text': prefix, 'cache_control': {'type': 'ephemeral'}}]
        if len(prefix) < len(text):
            blocks.append({'type': 'text', 'text': text[len(prefix):]})
        if provider == 'anthropic':
            kwargs['_cache_prefix'] = blocks
        else:
            kwargs['messages'] = [dict(first, content=blocks), *messages[1:]]
        return 'cache_control'
