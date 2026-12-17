"""在线模型目录：请求约束、解析与错误处理（无真实网络）"""
import asyncio
import json

import httpx
import pytest

from config_manager import ConfigManager, ModelConfig
from server.api import configs as configs_api


class FakeClient:
    response = None
    calls = []
    follow_redirects = None

    def __init__(self, *, timeout, follow_redirects):
        type(self).follow_redirects = follow_redirects

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def get(self, url, headers):
        type(self).calls.append((url, headers))
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def _response(status, payload):
    request = httpx.Request('GET', 'https://provider.test/models')
    if status == 200:
        return httpx.Response(status, json=payload, request=request)
    return httpx.Response(status, json=payload, request=request)


def _patch_client(monkeypatch, response):
    FakeClient.response = response
    FakeClient.calls = []
    monkeypatch.setattr('model_catalog.httpx.Client', FakeClient)


def test_fetch_model_ids_parses_sorts_and_dedupes(monkeypatch):
    _patch_client(monkeypatch, _response(200, {
        'data': [{'id': 'z-model'}, {'id': 'a-model'},
                 {'id': 'z-model'}, {'name': 'missing-id'}],
    }))
    from model_catalog import fetch_model_ids
    result = fetch_model_ids(
        'openrouter', 'https://openrouter.ai/api/v1', 'secret-key')
    assert result == ['a-model', 'z-model']
    assert FakeClient.follow_redirects is False
    url, headers = FakeClient.calls[0]
    assert url == 'https://openrouter.ai/api/v1/models'
    assert headers['Authorization'] == 'Bearer secret-key'


@pytest.mark.parametrize(('status', 'match'), [
    (401, 'API Key'), (403, 'API Key'), (404, '模型列表'), (405, '模型列表'),
])
def test_fetch_model_ids_status_errors(monkeypatch, status, match):
    _patch_client(monkeypatch, _response(status, {'error': 'denied'}))
    from model_catalog import fetch_model_ids, ModelCatalogError
    with pytest.raises(ModelCatalogError, match=match) as exc:
        fetch_model_ids('custom', 'https://provider.test/v1', 'secret-key')
    assert 'secret-key' not in str(exc.value)


def test_fetch_model_ids_timeout(monkeypatch):
    _patch_client(monkeypatch, httpx.TimeoutException('slow'))
    from model_catalog import fetch_model_ids, ModelCatalogError
    with pytest.raises(ModelCatalogError, match='超时'):
        fetch_model_ids('custom', 'https://provider.test/v1', 'key')


def test_fetch_model_ids_rejects_redirect(monkeypatch):
    _patch_client(monkeypatch, _response(302, {}))
    from model_catalog import fetch_model_ids, ModelCatalogError
    with pytest.raises(ModelCatalogError, match='重定向'):
        fetch_model_ids('custom', 'https://provider.test/v1', 'key')
    assert len(FakeClient.calls) == 1


def test_fetch_model_ids_rejects_bad_shape(monkeypatch):
    _patch_client(monkeypatch, _response(200, {'data': [{'name': 'x'}]}))
    from model_catalog import fetch_model_ids, ModelCatalogError
    with pytest.raises(ModelCatalogError, match='返回格式'):
        fetch_model_ids('custom', 'https://provider.test/v1', 'key')


def test_update_config_rejects_silent_rename_and_keeps_active(tmp_path):
    """编辑路径名与表单名不一致时拒绝，避免激活项静默失效。"""
    cm = ConfigManager(str(tmp_path / 'config'))
    cm.add_config(ModelConfig(
        name='active-config', api_base='https://api.deepseek.com',
        api_key='saved', model='deepseek-flash', provider='deepseek'))
    cm.set_active('active-config')

    class State:
        config_manager = cm

        async def run_sync(self, fn, *args):
            return fn(*args)

        def refresh_translator(self):
            pass

    req = configs_api.ConfigIn(
        name='DeepSeek', provider='deepseek',
        api_base='https://api.deepseek.com', model='deepseek-flash',
        max_context=131072, max_tokens=8192)
    with pytest.raises(configs_api.ApiError, match='名称不能修改'):
        asyncio.run(configs_api.update_config('active-config', req, State()))
    assert cm.get_active_config().name == 'active-config'


def test_anthropic_catalog_uses_sdk_not_bearer_http(monkeypatch):
    import model_catalog

    class Adapter:
        def __init__(self, api_key, base_url, timeout=30):
            assert api_key == 'claude-key'
            assert base_url == 'https://api.anthropic.com'
            assert timeout == 30

        def list_models(self):
            return ['claude-opus-5-5', 'claude-sonnet-5-5']

    monkeypatch.setattr('anthropic_client.AnthropicAdapter', Adapter)
    result = model_catalog.fetch_model_ids(
        'anthropic', 'https://api.anthropic.com', 'claude-key')
    assert result == ['claude-opus-5-5', 'claude-sonnet-5-5']


def test_masked_key_never_goes_to_caller_supplied_endpoint(monkeypatch, tmp_path):
    cm = ConfigManager(str(tmp_path / 'config'))
    cm.add_config(ModelConfig(
        name='qwen', api_base='https://dashscope.aliyuncs.com/compatible-mode/v1',
        api_key='saved-secret', model='qwen3.8-flash', provider='dashscope'))

    class State:
        config_manager = cm

        async def run_sync(self, fn, *args):
            return fn(*args)

    captured = {}

    def fake_fetch(provider, base, key, timeout=20):
        captured.update(provider=provider, base=base, key=key)
        return ['qwen3.8-flash']

    monkeypatch.setattr(configs_api, 'fetch_model_ids', fake_fetch)
    req = configs_api.ModelListIn(
        name='qwen', provider='openrouter',
        api_base='https://attacker.example/v1', api_key='***')
    asyncio.run(configs_api.list_model_catalog(req, State()))
    assert captured == {
        'provider': 'dashscope',
        'base': 'https://dashscope.aliyuncs.com/compatible-mode/v1',
        'key': 'saved-secret',
    }


def test_connection_masked_key_uses_saved_endpoint(monkeypatch, tmp_path):
    cm = ConfigManager(str(tmp_path / 'config'))
    cm.add_config(ModelConfig(
        name='qwen', api_base='https://dashscope.aliyuncs.com/compatible-mode/v1',
        api_key='saved-secret', model='qwen3.8-flash', provider='dashscope'))

    class State:
        config_manager = cm
        _on_api_log = None

        async def run_sync(self, fn, *args):
            return fn(*args)

    captured = {}

    class Translator:
        def __init__(self, config):
            captured.update(config.__dict__)
            self.api_log_callback = None

        def test_connection(self):
            return {'success': True, 'model': self.config.model}

        @property
        def config(self):
            return type('C', (), captured)()

    monkeypatch.setattr('translator.AITranslator', Translator)
    req = configs_api.ConfigIn(
        name='qwen', provider='openrouter',
        api_base='https://attacker.example/v1', model='qwen3.8-flash',
        api_key='***', max_context=131072, max_tokens=8192)
    result = asyncio.run(configs_api.test_config(req, State()))
    assert result['success'] is True
    assert captured['api_base'] == 'https://dashscope.aliyuncs.com/compatible-mode/v1'
    assert captured['provider'] == 'dashscope'
    assert captured['api_key'] == 'saved-secret'


def test_mimo_catalog_sends_api_key_header(monkeypatch):
    _patch_client(monkeypatch, _response(200, {
        'data': [{'id': 'mimo-v2.6-flash'}],
    }))
    from model_catalog import fetch_model_ids
    result = fetch_model_ids(
        'mimo', 'https://api.xiaomimimo.com/v1', 'mimo-key')
    assert result == ['mimo-v2.6-flash']
    _, headers = FakeClient.calls[0]
    assert headers['api-key'] == 'mimo-key'
    assert headers['Authorization'] == 'Bearer mimo-key'


def test_config_presets_and_masked_key(monkeypatch, tmp_path):
    cm = ConfigManager(str(tmp_path / 'config'))
    cm.add_config(ModelConfig(
        name='qwen', api_base='https://dashscope.aliyuncs.com/compatible-mode/v1',
        api_key='saved-secret', model='qwen3.8-flash', provider='dashscope'))

    class State:
        config_manager = cm

        async def run_sync(self, fn, *args):
            return fn(*args)

    captured = {}

    def fake_fetch(provider, base, key, timeout=20):
        captured.update(provider=provider, base=base, key=key)
        return ['qwen3.8-flash']

    monkeypatch.setattr(configs_api, 'fetch_model_ids', fake_fetch)
    req = configs_api.ModelListIn(
        name='qwen', provider='dashscope',
        api_base='https://dashscope.aliyuncs.com/compatible-mode/v1',
        api_key='***')
    result = asyncio.run(configs_api.list_model_catalog(req, State()))
    assert result == {'models': ['qwen3.8-flash']}
    assert captured['key'] == 'saved-secret'

    presets = asyncio.run(configs_api.list_config_presets())
    assert any(p['id'] == 'dashscope' for p in presets)
