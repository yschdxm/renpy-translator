"""用户主动触发的 OpenAI 兼容模型目录读取。"""
import httpx

from provider_presets import resolve_provider


class ModelCatalogError(Exception):
    """模型目录不可用；消息可直接展示给用户，不含 API Key。"""


def _models_url(provider_id: str, api_base: str) -> str:
    preset = resolve_provider(provider_id, api_base)
    if preset and preset.get('models_url'):
        return preset['models_url']
    return (api_base or '').strip().rstrip('/') + '/models'


def fetch_model_ids(provider_id: str, api_base: str, api_key: str,
                    timeout: float = 20) -> list[str]:
    """读取并整理模型 ID；只访问用户选定的模型目录地址。"""
    preset = resolve_provider(provider_id, api_base)
    if preset and preset.get('protocol') == 'anthropic':
        try:
            # SDK 构建大量模型类型，普通启动和其它供应商无需加载。
            from anthropic_client import AnthropicAdapter
            return AnthropicAdapter(
                api_key, base_url=api_base, timeout=timeout).list_models()
        except Exception as e:
            code = getattr(e, 'status_code', None)
            if code in (401, 403):
                raise ModelCatalogError('API Key 无效或没有模型列表权限') from e
            if code in (404, 405):
                raise ModelCatalogError('该接口不支持获取模型列表，请手动输入模型 ID') from e
            if isinstance(e, TimeoutError):
                raise ModelCatalogError('获取模型列表超时，请稍后重试') from e
            raise ModelCatalogError(
                f'获取模型列表失败（HTTP {code}）' if code
                else '获取模型列表失败，请检查网络连接') from e

    url = _models_url(provider_id, api_base)
    if not url.startswith(('http://', 'https://')):
        raise ModelCatalogError('请先填写有效的 API Base URL')
    try:
        headers = {'Authorization': f'Bearer {api_key}'}
        if preset and preset.get('auth_style') == 'api-key':
            headers['api-key'] = api_key
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            response = client.get(url, headers=headers)
    except httpx.TimeoutException as e:
        raise ModelCatalogError('获取模型列表超时，请稍后重试') from e
    except httpx.RequestError as e:
        raise ModelCatalogError('获取模型列表失败，请检查网络连接') from e

    if 300 <= response.status_code < 400:
        raise ModelCatalogError('模型列表地址返回重定向，已停止请求，请检查 Base URL')
    if response.status_code in (401, 403):
        raise ModelCatalogError('API Key 无效或没有模型列表权限')
    if response.status_code in (404, 405):
        raise ModelCatalogError('该接口不支持获取模型列表，请手动输入模型 ID')
    if response.status_code >= 400:
        raise ModelCatalogError(
            f'获取模型列表失败（HTTP {response.status_code}）')
    try:
        payload = response.json()
        data = payload.get('data') if isinstance(payload, dict) else None
        if not isinstance(data, list):
            raise ValueError('data is not a list')
        ids = sorted(
            {item['id'].strip() for item in data
             if isinstance(item, dict) and isinstance(item.get('id'), str)
             and item['id'].strip()},
            key=str.lower,
        )
        if data and not ids:
            raise ValueError('no model ids')
        return ids
    except (ValueError, TypeError, AttributeError) as e:
        raise ModelCatalogError('模型列表返回格式错误，请手动输入模型 ID') from e
