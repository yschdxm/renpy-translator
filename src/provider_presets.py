"""OpenAI 兼容服务商预设与模型能力适配。

预设同时约束官方端点、默认模型和思考参数。第三方网关即使承载同名模型，
也不会自动套用官方参数；显式 custom 保留原有通用行为。
"""
import copy
from urllib.parse import urlsplit


def _model(model_id: str, max_context: int = 128,
           thinking_modes=None) -> dict:
    return {
        'id': model_id,
        'max_context': max_context,
        'thinking_modes': thinking_modes or ['default'],
    }


_PRESETS = [
    {
        'id': 'deepseek', 'name': 'DeepSeek',
        'api_base': 'https://api.deepseek.com',
        'api_key_url': 'https://platform.deepseek.com/api_keys',
        'models_url': 'https://api.deepseek.com/models',
        'models': [
            _model('deepseek-flash', thinking_modes=['default', 'enabled', 'disabled']),
            _model('deepseek-v4-pro', thinking_modes=['default', 'enabled', 'disabled']),
        ],
        'thinking_style': 'thinking_object',
        'thinking_modes': ['default'],
    },
    {
        'id': 'dashscope', 'name': '阿里云百炼',
        'api_base': 'https://dashscope.aliyuncs.com/compatible-mode/v1',
        'api_key_url': 'https://bailian.console.aliyun.com/',
        'models_url': 'https://dashscope.aliyuncs.com/compatible-mode/v1/models',
        'models': [
            _model('qwen3.8-flash', thinking_modes=['default', 'enabled', 'disabled']),
            _model('qwen4-max', thinking_modes=['default', 'enabled', 'disabled']),
            _model('qwen3.8-max', thinking_modes=['default', 'enabled', 'disabled']),
        ],
        'thinking_style': 'dashscope',
        'thinking_modes': ['default'],
    },
    {
        'id': 'bigmodel', 'name': '智谱 GLM',
        'api_base': 'https://open.bigmodel.cn/api/paas/v4',
        'api_key_url': 'https://open.bigmodel.cn/usercenter/apikeys',
        'models_url': 'https://open.bigmodel.cn/api/paas/v4/models',
        'models': [
            _model('glm-5.4', thinking_modes=['default', 'enabled']),
            _model('glm-5.3-flash', thinking_modes=['default', 'enabled']),
        ],
        'thinking_style': 'thinking_object',
        'thinking_modes': ['default'],
    },
    {
        'id': 'kimi-cn', 'name': 'Kimi 国内',
        'api_base': 'https://api.moonshot.cn/v1',
        'api_key_url': 'https://platform.kimi.com/console/api-keys',
        'models_url': 'https://api.moonshot.cn/v1/models',
        'models': [_model('kimi-k3.1-pro'), _model('kimi-k3')],
        'thinking_style': '', 'thinking_modes': ['default'],
    },
    {
        'id': 'kimi-global', 'name': 'Kimi 国际',
        'api_base': 'https://api.moonshot.ai/v1',
        'api_key_url': 'https://platform.kimi.ai/console/api-keys',
        'models_url': 'https://api.moonshot.ai/v1/models',
        'models': [_model('kimi-k3.1-pro'), _model('kimi-k3')],
        'thinking_style': '', 'thinking_modes': ['default'],
    },
    {
        'id': 'minimax', 'name': 'MiniMax',
        'api_base': 'https://api.minimax.cn/v1',
        'api_key_url': 'https://platform.minimaxi.com/docs/guides/quickstart-preparation',
        'models_url': 'https://api.minimax.cn/v1/models',
        'models': [
            _model('MiniMax-M4', thinking_modes=['default', 'enabled']),
            _model('MiniMax-M3.1-Flash', thinking_modes=['default', 'enabled']),
            _model('MiniMax-M3', thinking_modes=['default', 'enabled', 'disabled']),
        ],
        'thinking_style': 'minimax', 'thinking_modes': ['default'],
    },
    {
        'id': 'volcengine', 'name': '火山方舟',
        'api_base': 'https://ark.cn-beijing.volces.com/api/v3',
        'api_key_url': 'https://console.volcengine.com/ark/region:cn-beijing/apikey',
        'models_url': 'https://ark.cn-beijing.volces.com/api/v3/models',
        'models': [
            _model('doubao-seed-2.1-pro'),
            _model('doubao-seed-2.1-lite'),
        ],
        'thinking_style': '', 'thinking_modes': ['default'],
    },
    {
        'id': 'siliconflow', 'name': '硅基流动',
        'api_base': 'https://api.siliconflow.cn/v1',
        'api_key_url': 'https://cloud.siliconflow.cn/account/ak',
        'models_url': 'https://api.siliconflow.cn/v1/models',
        'models': [], 'thinking_style': '', 'thinking_modes': ['default'],
    },
    {
        'id': 'openrouter', 'name': 'OpenRouter',
        'api_base': 'https://openrouter.ai/api/v1',
        'api_key_url': 'https://openrouter.ai/settings/keys',
        'models_url': 'https://openrouter.ai/api/v1/models',
        'models': [], 'thinking_style': '', 'thinking_modes': ['default'],
    },
    {
        'id': 'openai', 'name': 'OpenAI',
        'api_base': 'https://api.openai.com/v1',
        'api_key_url': 'https://platform.openai.com/api-keys',
        'models_url': 'https://api.openai.com/v1/models',
        'models': [], 'thinking_style': '', 'thinking_modes': ['default'],
    },
    {
        'id': 'gemini', 'name': 'Google Gemini',
        'api_base': 'https://generativelanguage.googleapis.com/v1beta/openai/',
        'api_key_url': 'https://aistudio.google.com/app/apikey',
        'models_url': 'https://generativelanguage.googleapis.com/v1beta/openai/models',
        'independent_output_limit': True,
        'models': [_model('gemini-2.5-flash', 1000)], 'thinking_style': '', 'thinking_modes': ['default'],
    },
    {
        'id': 'xai', 'name': 'xAI Grok',
        'api_base': 'https://api.x.ai/v1',
        'api_key_url': 'https://console.x.ai/',
        'models_url': 'https://api.x.ai/v1/models',
        'models': [_model('grok-4.7')],
        'thinking_style': '', 'thinking_modes': ['default'],
    },
    {
        'id': 'mistral', 'name': 'Mistral AI',
        'api_base': 'https://api.mistral.ai/v1',
        'api_key_url': 'https://console.mistral.ai/api-keys',
        'models_url': 'https://api.mistral.ai/v1/models',
        'models': [
            _model('mistral-medium-3.5'), _model('mistral-large-latest'),
        ],
        'thinking_style': '', 'thinking_modes': ['default'],
    },
    {
        'id': 'baidu', 'name': '百度千帆',
        'api_base': 'https://qianfan.baidubce.com/v2',
        'api_key_url': 'https://console.bce.baidu.com/qianfan/ais/console/application',
        'models_url': 'https://qianfan.baidubce.com/v2/models',
        'models': [], 'thinking_style': '', 'thinking_modes': ['default'],
    },
    {
        'id': 'hunyuan', 'name': '腾讯混元 TokenHub',
        'api_base': 'https://tokenhub.tencentmaas.com/v1',
        'api_key_url': 'https://console.cloud.tencent.com/tokenhub',
        'models_url': 'https://tokenhub.tencentmaas.com/v1/models',
        'models': [_model('hy4'), _model('hy4-flash')],
        'thinking_style': '', 'thinking_modes': ['default'],
    },
    {
        'id': 'stepfun', 'name': '阶跃星辰',
        'api_base': 'https://api.stepfun.com/v1',
        'api_key_url': 'https://platform.stepfun.com/account/api-keys',
        'models_url': 'https://api.stepfun.com/v1/models',
        'models': [
            _model('step-5'), _model('step-3.7-flash'),
            _model('step-3.5-flash'),
        ],
        'thinking_style': '', 'thinking_modes': ['default'],
    },
    {
        'id': '01ai', 'name': '零一万物',
        'api_base': 'https://api.lingyiwanwu.com/v1',
        'api_key_url': 'https://platform.lingyiwanwu.com/apikeys',
        'models_url': 'https://api.lingyiwanwu.com/v1/models',
        'models': [_model('yi-lightning')],
        'thinking_style': '', 'thinking_modes': ['default'],
    },
    {
        'id': 'cohere', 'name': 'Cohere',
        'api_base': 'https://api.cohere.ai/compatibility/v1',
        'api_key_url': 'https://dashboard.cohere.com/api-keys',
        'models_url': 'https://api.cohere.ai/compatibility/v1/models',
        'models': [_model('command-a-plus-05-2026')],
        'thinking_style': '', 'thinking_modes': ['default'],
    },
    {
        'id': 'anthropic', 'name': 'Anthropic Claude',
        'api_base': 'https://api.anthropic.com',
        'api_key_url': 'https://console.anthropic.com/settings/keys',
        'models_url': 'https://api.anthropic.com/v1/models',
        'models': [
            _model('claude-opus-5-5'), _model('claude-sonnet-5-5'),
            _model('claude-haiku-5-5'),
        ],
        'thinking_style': '', 'thinking_modes': ['default'],
        'protocol': 'anthropic', 'temperature_managed': True,
    },
    {
        'id': 'mimo', 'name': '小米 MiMo',
        'api_base': 'https://api.xiaomimimo.com/v1',
        'api_key_url': 'https://mimo.mi.com/docs/zh-CN/api/chat/openai-api',
        'models_url': 'https://api.xiaomimimo.com/v1/models',
        'models': [
            _model('mimo-v2.6-flash', thinking_modes=['default', 'enabled', 'disabled']),
            _model('mimo-v2.6-pro', thinking_modes=['default', 'enabled', 'disabled']),
            _model('mimo-v2.6-pro-ultraspeed', thinking_modes=['default', 'enabled', 'disabled']),
            _model('mimo-v2.5-pro', thinking_modes=['default', 'enabled', 'disabled']),
            _model('mimo-v2.5', thinking_modes=['default', 'enabled', 'disabled']),
        ],
        'thinking_style': 'thinking_object',
        'thinking_modes': ['default'],
        'auth_style': 'api-key', 'temperature_managed': True,
    },
]


def list_provider_presets() -> list[dict]:
    """返回预设副本，调用方不得修改注册表。"""
    presets = copy.deepcopy(_PRESETS)
    for preset in presets:
        provider = preset['id']
        preset['cache'] = {
            'mode': _CACHE_MODES[provider],
            'protocol': preset.get('protocol', 'openai'),
            'independent_output': bool(preset.get('independent_output_limit')),
        }
        for model in preset['models']:
            policy = explicit_cache_policy(provider, preset['api_base'], model['id'])
            if policy:
                model['explicit_cache'] = policy
    return presets


def _base_key(api_base: str) -> str:
    raw = (api_base or '').strip()
    if not raw:
        return ''
    parts = urlsplit(raw if '://' in raw else f'https://{raw}')
    scheme = parts.scheme.lower()
    host = (parts.hostname or '').lower()
    try:
        port = parts.port
    except ValueError:
        return ''
    default_port = (scheme == 'https' and port == 443) or (scheme == 'http' and port == 80)
    netloc = host if port is None or default_port else f'{host}:{port}'
    return f'{scheme}://{netloc}{parts.path.rstrip("/")}'


def _base_matches(preset_base: str, actual_base: str, provider_id: str) -> bool:
    expected = _base_key(preset_base)
    actual = _base_key(actual_base)
    if provider_id == 'deepseek':
        suffix = '/v1'
        return actual in (expected, expected + suffix)
    return actual == expected


def resolve_provider(provider_id: str, api_base: str) -> dict | None:
    """解析有效预设；显式 custom 和 ID/地址不一致均视为自定义。"""
    provider_id = (provider_id or '').strip()
    if provider_id == 'custom':
        return None
    if provider_id:
        preset = next((p for p in _PRESETS if p['id'] == provider_id), None)
        if preset and _base_matches(preset['api_base'], api_base, provider_id):
            return preset
        return None
    return next(
        (p for p in _PRESETS if _base_matches(p['api_base'], api_base, p['id'])),
        None,
    )


def _model_capability(preset: dict, model: str) -> dict | None:
    model = (model or '').strip()
    return next((m for m in preset['models'] if m['id'] == model), None)


def thinking_modes(provider_id: str, api_base: str, model: str) -> list[str]:
    """该端点/模型允许用户选择的思考模式。"""
    preset = resolve_provider(provider_id, api_base)
    if not preset:
        return ['default', 'enabled', 'disabled']  # 自定义保持原行为
    capability = _model_capability(preset, model)
    if capability:
        return list(capability['thinking_modes'])
    return list(preset.get('thinking_modes', ['default']))


def thinking_extra_body(provider_id: str, api_base: str, model: str,
                        thinking: str) -> dict | None:
    """构造思考扩展参数；未验证模型或 default 返回 None。"""
    if thinking == 'default':
        return None
    preset = resolve_provider(provider_id, api_base)
    if not preset:
        return {'thinking': {'type': thinking}}  # 自定义保持原行为
    if thinking not in thinking_modes(provider_id, api_base, model):
        return None

    style = preset.get('thinking_style', '')
    if style == 'dashscope':
        if not (model or '').lower().startswith('qwen'):
            return None
        return {'enable_thinking': thinking == 'enabled'}
    if style == 'minimax':
        flag = 'disabled' if thinking == 'disabled' else 'adaptive'
        return {'thinking': {'type': flag}}
    if style == 'thinking_object':
        return {'thinking': {'type': thinking}}
    return None

# 当前协议可用的优化方式。unknown 仍使用稳定公共前缀，不猜测网关行为。
_CACHE_MODES = {
    'deepseek': 'automatic', 'dashscope': 'marker', 'bigmodel': 'automatic',
    'kimi-cn': 'automatic', 'kimi-global': 'automatic', 'minimax': 'automatic',
    'volcengine': 'routing', 'siliconflow': 'unknown', 'openrouter': 'unknown',
    'openai': 'routing', 'gemini': 'resource', 'xai': 'automatic',
    'mistral': 'routing', 'baidu': 'unknown', 'hunyuan': 'unknown',
    'stepfun': 'unknown', '01ai': 'unknown', 'cohere': 'unknown',
    'anthropic': 'marker', 'mimo': 'unknown',
}


def cache_provider(provider: str, base_url: str, model: str) -> str:
    """仅给确认过的 HTTPS 官方端点及型号发送扩展字段。"""
    parts = urlsplit(base_url or '')
    if parts.scheme != 'https' or parts.username is not None or parts.query or parts.fragment:
        return ''
    preset = resolve_provider(provider, base_url)
    if not preset:
        return ''
    if not model or model.strip() != model:
        return ''
    if preset['id'] == 'openai' and model in {
        'gpt-4.1', 'gpt-4.1-mini', 'gpt-4.1-nano', 'gpt-4o', 'gpt-4o-mini',
        'gpt-5', 'gpt-5-mini', 'gpt-5-nano', 'gpt-5.1', 'gpt-5.2', 'gpt-5.4',
    }:
        return 'openai'
    return preset['id'] if _model_capability(preset, model) else ''


def explicit_cache_policy(provider: str, base_url: str, model: str) -> dict | None:
    """返回显式缓存的最低估算长度、有效秒数和费用提示。未核实返回 None。"""
    key = cache_provider(provider, base_url, model)
    if key == 'dashscope':
        return dict(min_tokens=1024, ttl_seconds=300,
                    pricing='写入与命中分别计费，写入可能高于普通输入。按北京区该模型的显式缓存价格计算。')
    if key == 'anthropic':
        return dict(min_tokens=512, ttl_seconds=300,
                    pricing='5 分钟写入按普通输入的 1.25 倍计费，读取按 0.1 倍计费。')
    if key == 'gemini':
        return dict(min_tokens=2048, ttl_seconds=300,
                    pricing='仅用于整段固定的系统指令与兼容工具。远端保存内容，按缓存读取量及存储时长计费。')
    return None
