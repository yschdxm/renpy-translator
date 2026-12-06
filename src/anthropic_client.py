"""Anthropic 官方 SDK 与现有多供应商调用链之间的协议适配。"""
import json
from types import SimpleNamespace

import anthropic


class AnthropicAdapter:
    """把 OpenAI 风格请求/响应映射到 Anthropic Messages SDK。"""

    def __init__(self, api_key: str, base_url='https://api.anthropic.com',
                 timeout=20, client=None):
        self._models_timeout = timeout
        self._client = client or anthropic.Anthropic(
            api_key=api_key, base_url=base_url, max_retries=0,
            timeout=timeout,
            http_client=anthropic.DefaultHttpxClient(follow_redirects=False))
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        model = kwargs.get('model') or 'claude-opus-5-5'
        params = self._request_params(kwargs)
        # Opus/Sonnet 5.5 使用官方服务端拒答回退；其他模型走普通流式接口。
        use_fallback = model in ('claude-opus-5-5', 'claude-sonnet-5-5')
        messages_api = self._client.beta.messages if use_fallback else self._client.messages
        if use_fallback:
            params['betas'] = ['server-side-fallback-2026-07-01']
            params['fallbacks'] = 'default'
        try:
            with messages_api.stream(**params) as stream:
                message = stream.get_final_message()
        except anthropic.APITimeoutError as e:
            raise TimeoutError(str(e)) from e
        except anthropic.APIConnectionError as e:
            raise ConnectionError(str(e)) from e
        return self._response(message)

    def list_models(self) -> list[str]:
        try:
            result = self._client.models.list(
                lifecycle=['active'], limit=1000,
                timeout=self._models_timeout)
        except anthropic.APITimeoutError as e:
            raise TimeoutError(str(e)) from e
        except anthropic.APIConnectionError as e:
            raise ConnectionError(str(e)) from e
        return sorted({m.id for m in result.data if getattr(m, 'id', '')})

    def _request_params(self, kwargs: dict) -> dict:
        system_parts = []
        messages = []
        for message in kwargs.get('messages') or []:
            role = message.get('role') if isinstance(message, dict) else getattr(message, 'role', '')
            if role == 'system':
                content = message.get('content') if isinstance(message, dict) else getattr(message, 'content', '')
                if content:
                    system_parts.append(str(content))
            else:
                messages.append(self._convert_message(message))

        params = {
            'model': kwargs.get('model') or 'claude-opus-5-5',
            'max_tokens': kwargs.get('max_tokens') or 16000,
            'messages': messages,
        }
        if system_parts:
            params['system'] = '\n\n'.join(system_parts)
        if kwargs.get('timeout') is not None:
            params['timeout'] = kwargs['timeout']
        tools = []
        for item in kwargs.get('tools') or []:
            function = item.get('function', {})
            tools.append({
                'name': function.get('name', ''),
                'description': function.get('description', ''),
                'input_schema': function.get('parameters', {}),
                'eager_input_streaming': True,
            })
        if tools:
            params['tools'] = tools
            # 当前 Claude 模型不强制调用工具，由提示词与 schema 引导。
            params['tool_choice'] = {'type': 'auto'}
        thinking = (kwargs.get('extra_body') or {}).get('thinking')
        if isinstance(thinking, dict) and thinking.get('type') == 'enabled':
            params['thinking'] = {'type': 'adaptive'}
        # temperature/top_p/top_k 在当前 Messages API 上会被拒绝，不转发。
        return params

    def _convert_message(self, message) -> dict:
        if not isinstance(message, dict):
            raw = getattr(message, '_anthropic_content', None)
            if raw is not None:
                return {'role': 'assistant', 'content': raw}
            message = {
                'role': getattr(message, 'role', 'user'),
                'content': getattr(message, 'content', ''),
                'tool_calls': getattr(message, 'tool_calls', []),
            }

        role = message.get('role', 'user')
        if role == 'tool':
            return {
                'role': 'user',
                'content': [{
                    'type': 'tool_result',
                    'tool_use_id': message.get('tool_call_id', ''),
                    'content': message.get('content', ''),
                }],
            }
        if role == 'assistant' and message.get('tool_calls'):
            blocks = []
            if message.get('content'):
                blocks.append({'type': 'text', 'text': message['content']})
            for call in message['tool_calls']:
                function = call.get('function', {})
                arguments = function.get('arguments', '{}')
                blocks.append({
                    'type': 'tool_use', 'id': call.get('id', ''),
                    'name': function.get('name', ''),
                    'input': json.loads(arguments) if isinstance(arguments, str) else arguments,
                })
            return {'role': 'assistant', 'content': blocks}
        return {'role': role, 'content': message.get('content', '')}

    def _response(self, message):
        stop_reason = getattr(message, 'stop_reason', None)
        if stop_reason == 'max_tokens':
            from llm_client import FatalAPIError
            raise FatalAPIError(
                400, 'Claude 输出达到 max_tokens，工具调用可能被截断，请调大该值后重试')

        refused = stop_reason == 'refusal'
        text = None if refused else ''.join(
            block.text for block in message.content
            if getattr(block, 'type', '') == 'text')
        calls = []
        if not refused:
            for block in message.content:
                if getattr(block, 'type', '') != 'tool_use':
                    continue
                calls.append(SimpleNamespace(
                    id=block.id, type='function',
                    function=SimpleNamespace(
                        name=block.name,
                        arguments=json.dumps(block.input, ensure_ascii=False),
                    )))
        view = SimpleNamespace(
            role='assistant', content=text, tool_calls=calls,
            _anthropic_content=message.content,
        )
        usage = getattr(message, 'usage', None)

        def model_dump():
            serialized_calls = []
            for call in calls:
                serialized_calls.append({
                    'id': call.id, 'type': 'function',
                    'function': {
                        'name': call.function.name,
                        'arguments': call.function.arguments,
                    },
                })
            message_payload = {
                'role': 'assistant', 'content': text,
                'tool_calls': serialized_calls,
            }
            return {
                'choices': [{'message': message_payload}],
                'usage': {
                    'prompt_tokens': getattr(usage, 'input_tokens', 0),
                    'completion_tokens': getattr(usage, 'output_tokens', 0),
                    'prompt_cache_hit_tokens': getattr(
                        usage, 'cache_read_input_tokens', 0),
                    'prompt_cache_miss_tokens': getattr(
                        usage, 'cache_creation_input_tokens', 0),
                },
            }

        return SimpleNamespace(
            choices=[SimpleNamespace(message=view)], model_dump=model_dump)
