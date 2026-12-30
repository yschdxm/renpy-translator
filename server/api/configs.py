"""配置 API：模型配置 CRUD、连接测试、SDK 路径/下载、数据目录迁移"""
import shutil
from contextlib import nullcontext
from dataclasses import asdict
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends
from llm_client import FatalAPIError
from pydantic import BaseModel, StrictBool
from model_catalog import ModelCatalogError, fetch_model_ids
from provider_presets import explicit_cache_policy, list_provider_presets, resolve_provider

from ..deps import get_state
from ..errors import ApiError
from ..state import AppState

router = APIRouter(tags=['configs'])


class ConfigIn(BaseModel):
    name: str
    api_base: str = 'https://api.openai.com/v1'
    api_key: str = ''
    provider: str = ''
    model: str = 'gpt-3.5-turbo'
    temperature: Optional[float] = None  # None=不发参数（跟随模型默认）
    max_tokens: Optional[int] = None     # 单次最大输出（整数 Token，必填）
    max_context: Optional[int] = None    # 上下文窗口（整数 Token，必填）
    thinking: str = 'default'  # default/enabled/disabled
    explicit_cache: StrictBool = False  # 省略时保留同配置（端点/模型/账号未变）；显式传入必须为严格 bool
    # 兼容旧客户端字段（仅兼容读取，不再控制运行）
    context_lines: Optional[int] = None
    timeout: Optional[int] = None
    batch_lines: Optional[int] = None


class ModelListIn(BaseModel):
    name: str = ''
    provider: str = ''
    api_base: str
    api_key: str = ''


_THINKING_VALUES = ('default', 'enabled', 'disabled')


def _validate(req: 'ConfigIn'):
    from config_manager import validate_model_capacity
    try:
        validate_model_capacity(
            req.max_context, req.max_tokens,
            provider=req.provider, api_base=req.api_base)
    except ValueError as e:
        raise ApiError(400, 'BAD_CAPACITY', str(e)) from e
    if req.thinking not in _THINKING_VALUES:
        raise ApiError(400, 'BAD_THINKING',
                       '思考模式仅支持：模型默认、开启、关闭')
    if req.temperature is not None and req.temperature < 0:
        raise ApiError(400, 'BAD_TEMPERATURE', '温度不能为负数（留空为模型默认）')


def _resolve_explicit_cache(
    req: ConfigIn, *, provider: str, api_base: str, api_key: str,
    old_cfg=None, inherit_allowed: bool = False,
) -> bool:
    if 'explicit_cache' in req.model_fields_set:
        enabled = req.explicit_cache
        if enabled and not explicit_cache_policy(provider, api_base, req.model):
            raise ApiError(
                400, 'EXPLICIT_CACHE_UNSUPPORTED',
                '当前服务商、端点或模型不支持显式缓存',
            )
        return enabled
    if not inherit_allowed or old_cfg is None:
        return False
    old_preset = resolve_provider(
        getattr(old_cfg, 'provider', ''), getattr(old_cfg, 'api_base', ''))
    new_preset = resolve_provider(provider, api_base)
    old_pid = old_preset['id'] if old_preset else 'custom'
    new_pid = new_preset['id'] if new_preset else 'custom'
    # 同一已验证型号只能匹配注册表内唯一的官方地址，拒绝从代理或含查询串的端点继承。
    same_endpoint = old_pid == new_pid and explicit_cache_policy(
        old_pid, old_cfg.api_base, old_cfg.model) is not None
    same_model = (getattr(old_cfg, 'model', '') or '').strip() == (req.model or '').strip()
    same_account = getattr(old_cfg, 'api_key', '') == api_key
    if not (same_endpoint and same_model and same_account):
        return False
    if not bool(getattr(old_cfg, 'explicit_cache', False)):
        return False
    return explicit_cache_policy(provider, api_base, req.model) is not None


def _mask(cfg, active_name: str = '') -> dict:
    from config_manager import check_model_config_ready
    d = asdict(cfg)
    preset = resolve_provider(d.get('provider', ''), d['api_base'])
    d['provider'] = preset['id'] if preset else 'custom'
    d['explicit_cache'] = bool(getattr(cfg, 'explicit_cache', False))
    d['api_key'] = '***' if cfg.api_key else ''
    d['is_active'] = cfg.name == active_name
    ok, err = check_model_config_ready(cfg)
    d['capacity_valid'] = ok
    d['capacity_error'] = err
    return d


def _to_model_config(req: ConfigIn, old_cfg=None, *, explicit_cache: bool = False):
    from config_manager import ModelConfig
    preset = resolve_provider(req.provider, req.api_base)
    # 保留旧配置中的 context_lines 供未打开项目做一次性迁移
    legacy_cl = req.context_lines
    if legacy_cl is None and old_cfg is not None:
        legacy_cl = getattr(old_cfg, 'context_lines', None)
    return ModelConfig(
        name=req.name.strip(), api_base=req.api_base, api_key=req.api_key,
        provider=preset['id'] if preset else 'custom',
        model=req.model, temperature=req.temperature,
        max_tokens=req.max_tokens, max_context=req.max_context,
        thinking=req.thinking,
        explicit_cache=explicit_cache,
        context_lines=legacy_cl,
        timeout=req.timeout if req.timeout is not None else getattr(old_cfg, 'timeout', None),
        batch_lines=req.batch_lines if req.batch_lines is not None else getattr(old_cfg, 'batch_lines', None),
    )


@router.get('/configs')
async def list_configs(state: AppState = Depends(get_state)):
    cm = state.config_manager
    configs = await state.run_sync(cm.load_all_configs)
    return [_mask(c, cm.active_config_name) for c in configs]


@router.get('/config-presets')
async def list_config_presets():
    """内置服务商预设；不含任何用户凭据。"""
    return list_provider_presets()


@router.post('/configs/models')
async def list_model_catalog(req: ModelListIn, state: AppState = Depends(get_state)):
    """用户主动获取模型目录；掩码 Key 从同名已保存配置回退。"""
    api_key = req.api_key
    provider, api_base = req.provider, req.api_base
    if api_key == '***':
        old = await state.run_sync(
            state.config_manager.get_config_by_name, req.name.strip())
        if not old or not old.api_key:
            raise ApiError(400, 'MASKED_KEY', '该配置尚未保存过 API Key，请先输入再获取')
        api_key = old.api_key
        # 掩码回退只允许使用已保存端点，防止凭据随伪造地址外发
        provider, api_base = old.provider, old.api_base
    if not api_key:
        raise ApiError(400, 'EMPTY_KEY', '请先填写 API Key')

    def fetch():
        quota = getattr(state, 'quota', None)
        with quota.management() if quota is not None else nullcontext():
            return fetch_model_ids(provider, api_base, api_key)

    try:
        models = await state.run_sync(fetch)
    except FatalAPIError as e:
        raise ApiError(429, 'QUOTA_BUSY', str(e)) from e
    except ModelCatalogError as e:
        raise ApiError(502, 'MODEL_CATALOG_FAILED', str(e)) from e
    return {'models': models}


@router.post('/configs/{name}/activate')
async def activate_config(name: str, state: AppState = Depends(get_state)):
    """激活指定模型配置（全局生效，所有项目共用）"""
    ok = await state.config_call(lambda: state.config_manager.set_active(name))
    if not ok:
        raise ApiError(404, 'NOT_FOUND', f'配置不存在: {name}')
    await state.run_sync(state.refresh_translator)
    return {'ok': True}


@router.get('/configs/{name}/key')
async def reveal_key(name: str, state: AppState = Depends(get_state)):
    """读取配置的真实 API Key（编辑表单回显用；列表接口仍只给掩码）"""
    cfg = await state.run_sync(state.config_manager.get_config_by_name, name)
    if not cfg:
        raise ApiError(404, 'NOT_FOUND', f'配置不存在: {name}')
    return {'api_key': cfg.api_key}


@router.post('/configs')
async def add_config(req: ConfigIn, state: AppState = Depends(get_state)):
    _validate(req)
    if not req.name.strip():
        raise ApiError(400, 'BAD_NAME', '配置名称不能为空')

    def add():
        if state.config_manager.get_config_by_name(req.name.strip()):
            raise ApiError(409, 'NAME_EXISTS', f'配置已存在: {req.name}')
        explicit_cache = _resolve_explicit_cache(
            req, provider=req.provider, api_base=req.api_base, api_key=req.api_key)
        return state.config_manager.add_config(_to_model_config(req, explicit_cache=explicit_cache))

    ok = await state.config_call(add)
    if not ok:
        raise ApiError(500, 'SAVE_FAILED', '配置保存失败')
    await state.run_sync(state.refresh_translator)
    return {'ok': True}


@router.put('/configs/{name}')
async def update_config(name: str, req: ConfigIn,
                        state: AppState = Depends(get_state)):
    _validate(req)
    if req.name.strip() != name:
        raise ApiError(400, 'RENAME_NOT_ALLOWED', '配置名称不能修改')

    def update():
        old = state.config_manager.get_config_by_name(name)
        if not old:
            return False
        effective_key = old.api_key if req.api_key == '***' else req.api_key
        explicit_cache = _resolve_explicit_cache(
            req, provider=req.provider, api_base=req.api_base, api_key=effective_key,
            old_cfg=old, inherit_allowed=True)
        cfg = _to_model_config(req, old_cfg=old, explicit_cache=explicit_cache)
        cfg.api_key = effective_key
        saved = state.config_manager.update_config(name, cfg)
        if saved and (cfg.provider, cfg.api_base, cfg.api_key) != (old.provider, old.api_base, old.api_key):
            if quota := getattr(state, 'quota', None):
                quota.invalidate(name)
        if saved and (cfg.provider, cfg.api_base) != (old.provider, old.api_base):
            state.retire_config_prices(name)
        return saved

    ok = await state.config_call(update)
    if not ok:
        raise ApiError(404, 'NOT_FOUND', f'配置不存在: {name}')
    # 保存后立即刷新当前会话的翻译器，否则仍持旧 key 调用 LLM
    await state.run_sync(state.refresh_translator)
    return {'ok': True}


@router.delete('/configs/{name}')
async def delete_config(name: str, state: AppState = Depends(get_state)):
    def delete():
        if not state.config_manager.delete_config(name):
            raise ApiError(404, 'NOT_FOUND', f'配置不存在: {name}')
        if quota := getattr(state, 'quota', None):
            quota.invalidate(name)
        state.retire_config_prices(name)

    await state.config_call(delete)
    await state.run_sync(state.refresh_translator)
    return {'ok': True}


@router.post('/configs/test')
async def test_config(req: ConfigIn, state: AppState = Depends(get_state)):
    """测试连接（用表单里的配置临时建翻译器；api_key='***' 时回退用已保存的 key）"""
    _validate(req)
    quota = getattr(state, 'quota', None)
    revision = await state.run_sync(quota.revision, req.name.strip()) if quota else None
    api_key = req.api_key
    provider, api_base = req.provider, req.api_base
    if api_key == '***':
        old = await state.run_sync(
            state.config_manager.get_config_by_name, req.name.strip())
        if not old or not old.api_key:
            raise ApiError(400, 'MASKED_KEY', '该配置尚未保存过 API Key，请先输入再测试')
        api_key = old.api_key
        # 掩码回退只允许使用已保存端点，防止凭据随伪造地址外发
        provider, api_base = old.provider, old.api_base
    explicit_cache = _resolve_explicit_cache(
        req, provider=provider, api_base=api_base, api_key=api_key)
    from translator import AITranslator, TranslationConfig
    config = TranslationConfig(
        api_base=api_base, api_key=api_key, model=req.model,
        provider=provider, temperature=req.temperature,
        max_tokens=req.max_tokens, max_context=req.max_context,
        thinking=req.thinking, explicit_cache=explicit_cache,
        config_name=req.name.strip(),
        quota=quota, quota_revision=revision,
        usage_snapshot=state.price_reader(req.name.strip(), provider, api_base)
        if hasattr(state, 'price_reader') else None,
    )

    def probe():
        # 资源生命周期归同一个工作线程，协程取消不应与创建/关闭客户端竞争。
        translator = AITranslator(config)
        translator.api_log_callback = state._on_api_log
        try:
            return translator.test_connection()
        finally:
            if llm := getattr(translator, '_llm', None):
                llm.close()

    result = await quota.run_probe(probe) if quota else await state.run_sync(probe)
    if not result.get('success'):
        err = result.get('error') or '未知错误'
        raise ApiError(502, 'TEST_FAILED',
                       f'连接测试失败：{err}。请检查 API 地址、API Key 与网络连接后重试')
    return result


# ---- 全局设置（sdk_path 等，存 data/app.db settings 表） ----

@router.get('/settings')
async def get_settings(state: AppState = Depends(get_state)):
    # 只读展示：SDK 固定从默认目录 tools/ 扫描，不支持自定义路径
    paths = await state.run_sync(state.sdk_paths)
    sdks = await state.run_sync(state.list_all_sdks)
    from rt_home import exe_dir, home
    from services.android_tools import inventory
    android = await state.run_sync(inventory, home())
    return {'sdk_path_8': paths.get(8, ''), 'sdk_path_7': paths.get(7, ''),
            'sdks': sdks, 'android': android,
            'data_dir': str(home()), 'exe_dir': str(exe_dir())}


# ---- 数据目录迁移 ----

class DataDirIn(BaseModel):
    path: str


@router.put('/settings/data-dir')
async def migrate_data_dir(req: DataDirIn, state: AppState = Depends(get_state)):
    """迁移数据目录并切换（应用内自定义；长时间操作，前端显示迁移中模态）

    有被占用文件残留时自动重启服务：重启后旧句柄释放，启动流程完成清理。
    """
    if not req.path.strip():
        raise ApiError(400, 'EMPTY_PATH', '数据目录不能为空')
    result = await state.relocate_home(Path(req.path.strip()))
    if result.get('leftover'):
        from .system import schedule_restart
        result['restarting'] = True
        schedule_restart(state)
    return result


class SdkDownloadIn(BaseModel):
    version: str = '8.5.3'


@router.post('/settings/sdk/download')
async def download_sdk(req: SdkDownloadIn, state: AppState = Depends(get_state)):
    """一键下载 Ren'Py SDK 到默认目录（任务：流式下载进度 → 解压 → 校验）

    下载/解压循环都响应取消；关键步骤同时写服务端日志（开发控制台可见）。
    """
    import re
    if not re.fullmatch(r'\d+\.\d+\.\d+', req.version):
        raise ApiError(400, 'BAD_VERSION', '版本号格式应为 x.y.z（如 8.5.3）')
    from ..sdk_download import make_download_body
    job = state.jobs.create(
        'settings.sdk-download', f'下载 Ren\'Py SDK {req.version}',
        {'version': req.version}, make_download_body(state, req.version),
        exclusive=True)
    return {'job_id': job.id}
