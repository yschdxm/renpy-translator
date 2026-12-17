"""服务商预设解析与思考参数适配（不打网络）"""


def _pp():
    import provider_presets
    return provider_presets


def test_deepseek_base_url_variants_resolve_same_provider():
    pp = _pp()
    for base in (
        'https://api.deepseek.com',
        'https://api.deepseek.com/',
        'https://api.deepseek.com/v1',
        'HTTPS://API.DEEPSEEK.COM/v1/',
    ):
        assert pp.resolve_provider('', base)['id'] == 'deepseek'


def test_explicit_custom_never_infers_official_provider():
    pp = _pp()
    assert pp.resolve_provider(
        'custom', 'https://api.deepseek.com/v1') is None


def test_saved_provider_mismatching_base_is_custom():
    pp = _pp()
    assert pp.resolve_provider(
        'deepseek', 'https://dashscope.aliyuncs.com/compatible-mode/v1') is None


def test_dashscope_qwen_uses_enable_thinking_boolean():
    pp = _pp()
    base = 'https://dashscope.aliyuncs.com/compatible-mode/v1'
    assert pp.thinking_extra_body('', base, 'qwen3.8-flash', 'enabled') == {
        'enable_thinking': True}
    assert pp.thinking_extra_body('', base, 'qwen3.8-flash', 'disabled') == {
        'enable_thinking': False}


def test_deepseek_uses_thinking_object_with_v1_base():
    pp = _pp()
    assert pp.thinking_extra_body(
        '', 'https://api.deepseek.com/v1', 'deepseek-flash', 'enabled') == {
            'thinking': {'type': 'enabled'}}


def test_deepseek_unverified_model_only_follows_default():
    pp = _pp()
    base = 'https://api.deepseek.com/v1'
    assert pp.thinking_modes('', base, 'future-unverified-model') == ['default']
    assert pp.thinking_extra_body(
        '', base, 'future-unverified-model', 'enabled') is None


def test_minimax_adaptive_and_m3_disabled():
    pp = _pp()
    base = 'https://api.minimax.cn/v1'
    assert pp.thinking_extra_body('', base, 'MiniMax-M4', 'enabled') == {
        'thinking': {'type': 'adaptive'}}
    assert pp.thinking_extra_body('', base, 'MiniMax-M3', 'disabled') == {
        'thinking': {'type': 'disabled'}}
    assert pp.thinking_modes('', base, 'MiniMax-M4') == ['default', 'enabled']


def test_unverified_models_only_follow_default():
    pp = _pp()
    for base, model in (
        ('https://openrouter.ai/api/v1', 'qwen/qwen3.8-flash'),
        ('https://api.siliconflow.cn/v1', 'Qwen/Qwen3-8B'),
        ('https://api.moonshot.cn/v1', 'kimi-k3.1-pro'),
    ):
        assert pp.thinking_modes('', base, model) == ['default']
        assert pp.thinking_extra_body('', base, model, 'enabled') is None


def test_custom_keeps_legacy_generic_thinking_object():
    pp = _pp()
    assert pp.thinking_extra_body(
        'custom', 'https://gateway.example/v1', 'any-model', 'enabled') == {
            'thinking': {'type': 'enabled'}}


def test_expanded_provider_metadata():
    pp = _pp()
    presets = {p['id']: p for p in pp.list_provider_presets()}
    expected_bases = {
        'openai': 'https://api.openai.com/v1',
        'gemini': 'https://generativelanguage.googleapis.com/v1beta/openai/',
        'xai': 'https://api.x.ai/v1',
        'mistral': 'https://api.mistral.ai/v1',
        'baidu': 'https://qianfan.baidubce.com/v2',
        'hunyuan': 'https://tokenhub.tencentmaas.com/v1',
        'stepfun': 'https://api.stepfun.com/v1',
        '01ai': 'https://api.lingyiwanwu.com/v1',
        'cohere': 'https://api.cohere.ai/compatibility/v1',
        'anthropic': 'https://api.anthropic.com',
        'mimo': 'https://api.xiaomimimo.com/v1',
    }
    assert expected_bases.keys() <= presets.keys()
    for provider_id, base in expected_bases.items():
        assert presets[provider_id]['api_base'] == base
        assert presets[provider_id]['models_url']
        assert pp.thinking_modes('', base, 'unverified-model') == ['default']
    assert presets['xai']['models'][0]['id'] == 'grok-4.7'
    assert presets['mimo']['models'][0]['id'] == 'mimo-v2.6-flash'
    assert presets['anthropic']['models'][0]['id'] == 'claude-opus-5-5'
    assert pp.thinking_modes(
        'anthropic', 'https://api.anthropic.com', 'claude-opus-5-5') == ['default']


def test_default_timeout_and_context_budget():
    from config_manager import ModelConfig
    from server.api.configs import ConfigIn
    from translator import TranslationConfig

    # v2 不再为新建模型配置自动填入虚构的上下文或输出上限
    for config in (ModelConfig(name='default'), ConfigIn(name='default')):
        assert config.max_context is None
        assert config.max_tokens is None
    assert TranslationConfig().max_context is None


def test_builtin_provider_ids():
    pp = _pp()
    ids = {p['id'] for p in pp.list_provider_presets()}
    assert ids == {
        'deepseek', 'dashscope', 'bigmodel', 'kimi-cn', 'kimi-global',
        'minimax', 'volcengine', 'siliconflow', 'openrouter',
        'openai', 'gemini', 'xai', 'mistral', 'baidu', 'hunyuan',
        'stepfun', '01ai', 'cohere', 'anthropic', 'mimo',
    }


def test_old_config_without_provider_loads_and_resolves_on_save(tmp_path):
    import json
    from config_manager import ConfigManager
    from server.api.configs import ConfigIn, _to_model_config

    config_dir = tmp_path / 'config'
    config_dir.mkdir()
    (config_dir / 'models.json').write_text(json.dumps({
        'active': 'old',
        'models': [{
            'name': 'old', 'api_base': 'https://api.deepseek.com/v1',
            'api_key': '***', 'model': 'deepseek-chat',
        }],
    }), encoding='utf-8')
    loaded = ConfigManager(str(config_dir)).load_all_configs()
    assert loaded[0].provider == ''

    saved = _to_model_config(ConfigIn(
        name='old', provider=loaded[0].provider,
        api_base=loaded[0].api_base, model=loaded[0].model))
    assert saved.provider == 'deepseek'


def test_mimo_auth_and_thinking():
    from llm_client import LLMClient
    from translator import TranslationConfig

    cfg = TranslationConfig(
        api_key='mimo-key', provider='mimo',
        api_base='https://api.xiaomimimo.com/v1',
        model='mimo-v2.6-flash', thinking='enabled')
    llm = LLMClient(cfg)
    assert llm.client.default_headers['api-key'] == 'mimo-key'
    pp = _pp()
    assert pp.thinking_extra_body(
        'mimo', cfg.api_base, cfg.model, 'enabled') == {
            'thinking': {'type': 'enabled'}}


def test_llm_client_uses_provider_preset_for_qwen():
    from llm_client import LLMClient
    from translator import TranslationConfig

    class Completions:
        def __init__(self):
            self.kwargs = None

        def create(self, **kwargs):
            self.kwargs = kwargs
            return type('R', (), {
                'choices': [type('Ch', (), {
                    'message': type('M', (), {'content': 'ok'})()})()],
                'model_dump': lambda self: {},
            })()

    cfg = TranslationConfig(
        api_key='offline-test-key',
        api_base='https://dashscope.aliyuncs.com/compatible-mode/v1',
        model='qwen3.8-flash', thinking='enabled')
    llm = LLMClient(cfg)
    completions = Completions()
    llm.client = type('C', (), {
        'chat': type('X', (), {'completions': completions})()})()
    assert llm.chat_completion([{'role': 'user', 'content': 'hi'}]) == 'ok'
    assert completions.kwargs['extra_body'] == {'enable_thinking': True}
