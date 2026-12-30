"""配置管理器 - 负责模型配置的持久化存储、版本迁移与容量校验"""

import base64
import json
import os
import tempfile
import uuid
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import List, Optional

CONFIG_VERSION = 2
TOKENS_PER_K = 1024
TOKENS_PER_M = 1024 * 1024
MAX_TOKEN_LIMIT = 100_000_000
MIN_SHARED_REQUEST_HEADROOM = 256
LEGACY_MAX_TOKENS_SENTINEL = 1000


@dataclass
class ModelConfig:
    """单个模型配置（v2：max_context 与 max_tokens 均以整数 Token 存储）"""
    name: str  # 配置名称，如 "GPT-4", "Claude"
    api_base: str = "https://api.openai.com/v1"
    api_key: str = ""
    provider: str = ''
    model: str = "gpt-3.5-turbo"
    temperature: Optional[float] = None  # None=不发参数（跟随模型默认）
    max_tokens: Optional[int] = None     # 单次最大输出（整数 Token，发起生成前必填）
    max_context: Optional[int] = None    # 上下文窗口（整数 Token，发起生成前必填）
    # 思考模式：default=不发参数（跟随模型默认）；enabled/disabled=显式开/关
    thinking: str = 'default'
    # 显式上下文缓存：仅在官方预设端点与模型明确支持时允许开启（默认关闭）
    explicit_cache: bool = False
    # 以下字段仅用于旧版配置兼容读取与未打开项目的一次性迁移，不再控制运行
    context_lines: Optional[int] = None
    timeout: Optional[int] = None
    batch_lines: Optional[int] = None
    sdk_path: str = ""  # Ren'Py SDK 路径（历史字段兼容）
    config_id: str = ""


_MODEL_CONFIG_FIELDS = {f.name for f in fields(ModelConfig)}


def _is_valid_positive_int(value) -> bool:
    return type(value) is int and 1 <= value <= MAX_TOKEN_LIMIT


def is_independent_output_limit(provider: str = '', api_base: str = '') -> bool:
    """检查模型服务是否采用输入窗口与输出上限独立计费/限额规则。"""
    from provider_presets import resolve_provider
    preset = resolve_provider(provider, api_base)
    return bool(preset and preset.get('independent_output_limit'))


def validate_model_capacity(max_context, max_tokens, *,
                            provider: str = '', api_base: str = '') -> None:
    """严格校验模型上下文窗口与最大输出长度（整数 Token）。

    校验失败抛出 ValueError，消息明确指出具体字段与可操作原因。
    """
    if max_context is None:
        raise ValueError('请填写「上下文窗口」（整数 Token，不可留空）')
    if type(max_context) is not int:
        raise ValueError('「上下文窗口」必须为正整数 Token')
    if max_context <= 0:
        raise ValueError('「上下文窗口」必须大于 0')
    if max_context > MAX_TOKEN_LIMIT:
        raise ValueError(f'「上下文窗口」超出允许上限（最大 {MAX_TOKEN_LIMIT:,} Tokens）')

    if max_tokens is None:
        raise ValueError('请填写「最大输出长度」（整数 Token，不可留空）')
    if type(max_tokens) is not int:
        raise ValueError('「最大输出长度」必须为正整数 Token')
    if max_tokens <= 0:
        raise ValueError('「最大输出长度」必须大于 0')
    if max_tokens > MAX_TOKEN_LIMIT:
        raise ValueError(f'「最大输出长度」超出允许上限（最大 {MAX_TOKEN_LIMIT:,} Tokens）')

    if is_independent_output_limit(provider, api_base):
        if max_context < MIN_SHARED_REQUEST_HEADROOM:
            raise ValueError(
                f'「上下文窗口」过小（至少需要 {MIN_SHARED_REQUEST_HEADROOM} Tokens 以容纳最小请求）')
        return

    # 共享输入+输出窗口：最大输出必须小于窗口，且为最小请求预留足够空间
    if max_tokens >= max_context:
        raise ValueError('「最大输出长度」必须小于「上下文窗口」')
    if max_context - max_tokens < MIN_SHARED_REQUEST_HEADROOM:
        raise ValueError(
            f'「上下文窗口」减去「最大输出长度」至少需保留 {MIN_SHARED_REQUEST_HEADROOM} Tokens 以容纳最小请求')


def check_model_config_ready(cfg: Optional[ModelConfig]) -> tuple[bool, str]:
    """检查模型配置是否可直接发起生成；返回 (ok, error_message)。"""
    if cfg is None:
        return False, '请先配置并激活模型'
    try:
        validate_model_capacity(
            cfg.max_context, cfg.max_tokens,
            provider=getattr(cfg, 'provider', ''),
            api_base=getattr(cfg, 'api_base', ''),
        )
    except ValueError as exc:
        return False, f'模型配置「{cfg.name}」不完整或无效：{exc}，请前往「模型配置」补全'
    return True, ''


def _atomic_write_json(path: Path, payload: dict) -> None:
    """同目录临时文件 + 原子替换写入 JSON，避免半写损坏配置。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=path.name + '.', suffix='.tmp', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


class ConfigManager:
    """配置管理器"""

    def __init__(self, config_dir: str = None):
        if config_dir is None:
            from rt_home import home
            config_dir = str(home() / "config")

        self.config_dir = Path(config_dir)
        self.config_file = self.config_dir / "models.json"
        self.config_dir.mkdir(parents=True, exist_ok=True)

        # 当前选中的配置名称
        self._load_failed = False
        self.active_config_name: str = ""
        # 仅用于进程内正在准备的请求，防止编辑后改回相同值绕过检查。
        self.edit_revisions: dict[str, int] = {}

    def _encode_api_key(self, api_key: str) -> str:
        """简单编码API Key（Base64）"""
        if not api_key:
            return ""
        return base64.b64encode(api_key.encode("utf-8")).decode("utf-8")

    def _decode_api_key(self, encoded_key: str) -> str:
        """解码API Key"""
        if not encoded_key:
            return ""
        try:
            return base64.b64decode(encoded_key.encode("utf-8")).decode("utf-8")
        except Exception:
            return encoded_key

    def _migrate_v1_item(self, item: dict) -> dict:
        """把旧版（v1）单条模型配置迁移到 v2 语义（仅执行一次）。

        - 旧 max_context 单位为 K（1K = 1024 Tokens），乘 1024 转为整数 Token；
          缺失或非法则置 None（留待用户补全，不伪造容量）。
        - 旧 max_tokens 原值保留，但历史哨兵值 1000 按旧版规则清为 None；
          新版合法的 1000 在 v2 中不再触碰。
        - 保留旧 context_lines（含显式 0）供尚未打开的旧项目首次打开时迁移。
        """
        migrated = dict(item)
        raw_ctx = migrated.get("max_context")
        if type(raw_ctx) is int and raw_ctx > 0:
            converted = raw_ctx * TOKENS_PER_K
            migrated["max_context"] = converted if converted <= MAX_TOKEN_LIMIT else None
        else:
            migrated["max_context"] = None

        raw_out = migrated.get("max_tokens")
        if raw_out == LEGACY_MAX_TOKENS_SENTINEL:
            migrated["max_tokens"] = None
        elif type(raw_out) is int and 1 <= raw_out <= MAX_TOKEN_LIMIT:
            migrated["max_tokens"] = raw_out
        else:
            migrated["max_tokens"] = None

        raw_cl = migrated.get("context_lines")
        if type(raw_cl) is int and raw_cl >= 0:
            migrated["context_lines"] = raw_cl
        else:
            migrated["context_lines"] = None

        return migrated

    def _parse_item(self, raw_item: dict) -> ModelConfig:
        item = dict(raw_item)
        if "api_key_encoded" in item:
            item["api_key"] = self._decode_api_key(item["api_key_encoded"])
        item.pop("api_key_encoded", None)
        filtered = {k: v for k, v in item.items() if k in _MODEL_CONFIG_FIELDS}
        if "explicit_cache" in filtered:
            val = filtered["explicit_cache"]
            filtered["explicit_cache"] = val if type(val) is bool else False
        return ModelConfig(**filtered)

    def load_all_configs(self) -> List[ModelConfig]:
        """为旧配置原子补齐独立 ID，多项目并行首次打开也只能迁移一次。"""
        from services.resource_locks import exclusive
        with exclusive(self.config_file):
            return self._load_locked()

    def _load_locked(self) -> List[ModelConfig]:
        self._load_failed = False
        if not self.config_file.exists():
            self.active_config_name = ""
            return []

        try:
            raw_bytes = self.config_file.read_bytes()
            data = json.loads(raw_bytes.decode("utf-8"))
            if not isinstance(data, dict):
                self._load_failed = True
                return []

            version = data.get("version")
            raw_models = data.get("models", [])
            if not isinstance(raw_models, list):
                self._load_failed = True
                return []

            is_legacy = type(version) is not int or version < CONFIG_VERSION
            if is_legacy:
                backup_file = self.config_dir / "models.v1.bak.json"
                if not backup_file.exists():
                    backup_file.write_bytes(raw_bytes)
                migrated_models = [
                    self._migrate_v1_item(item)
                    for item in raw_models if isinstance(item, dict)
                ]
                migrated_payload = {
                    "version": CONFIG_VERSION,
                    "models": migrated_models,
                    "active": data.get("active", ""),
                }
                data = migrated_payload
                raw_models = migrated_models

            # Preserve opaque fields and encoded keys. A name can be reused in
            # another installation and is never evidence of a shared account.
            changed = is_legacy
            for item in raw_models:
                if isinstance(item, dict) and not item.get('config_id'):
                    item['config_id'] = uuid.uuid4().hex
                    changed = True
            configs = [
                self._parse_item(item)
                for item in raw_models if isinstance(item, dict)
            ]
            if changed:
                _atomic_write_json(self.config_file, data)
            self.active_config_name = data.get("active", "") or ""
            return configs

        except Exception as e:
            self._load_failed = True
            print(f"加载配置失败: {e}")
            return []

    def save_all_configs(self, configs: List[ModelConfig],
                         active_name: Optional[str] = None) -> bool:
        """保存所有模型配置（始终以 v2 格式原子写入；若磁盘上为未备份的 v1 先留回滚副本）。"""
        from services.resource_locks import exclusive
        with exclusive(self.config_file):
            return self._save_locked(configs, active_name)

    def _save_locked(self, configs: List[ModelConfig], active_name: Optional[str]) -> bool:
        try:
            if self.config_file.exists():
                backup_file = self.config_dir / "models.v1.bak.json"
                if not backup_file.exists():
                    try:
                        raw_bytes = self.config_file.read_bytes()
                        existing = json.loads(raw_bytes.decode("utf-8"))
                        ver = existing.get("version") if isinstance(existing, dict) else None
                        if type(ver) is not int or ver < CONFIG_VERSION:
                            backup_file.write_bytes(raw_bytes)
                    except Exception:
                        pass
            models_data = []
            for config in configs:
                if not config.config_id:
                    config.config_id = uuid.uuid4().hex
                item = asdict(config)
                if item.get("api_key"):
                    item["api_key_encoded"] = self._encode_api_key(item["api_key"])
                    item["api_key"] = "***"
                models_data.append(item)

            resolved_active = (
                self.active_config_name if active_name is None else active_name
            )
            data = {
                "version": CONFIG_VERSION,
                "models": models_data,
                "active": resolved_active,
            }

            _atomic_write_json(self.config_file, data)
            self.active_config_name = resolved_active
            return True

        except Exception as e:
            print(f"保存配置失败: {e}")
            return False

    def add_config(self, config: ModelConfig) -> bool:
        """添加新配置（尚无激活配置时自动激活新配置）"""
        configs = self.load_all_configs()
        if self._load_failed:
            return False

        for c in configs:
            if c.name == config.name:
                return False

        config.config_id = uuid.uuid4().hex
        configs.append(config)
        active = self.active_config_name or config.name
        return self.save_all_configs(configs, active_name=active)

    def update_config(self, name: str, config: ModelConfig) -> bool:
        """更新指定配置"""
        configs = self.load_all_configs()

        for i, c in enumerate(configs):
            if c.name == name:
                config.config_id = c.config_id
                configs[i] = config
                saved = self.save_all_configs(configs)
                if saved and c != config:
                    self.edit_revisions[c.config_id] = self.edit_revisions.get(c.config_id, 0) + 1
                return saved

        return False

    def delete_config(self, name: str) -> bool:
        """删除指定配置（若删除的是当前激活项则清空激活状态）"""
        configs = self.load_all_configs()
        new_configs = [c for c in configs if c.name != name]
        if len(new_configs) == len(configs):
            return False
        next_active = "" if self.active_config_name == name else self.active_config_name
        return self.save_all_configs(new_configs, active_name=next_active)

    def get_config_by_id(self, ident: str) -> Optional[ModelConfig]:
        if not isinstance(ident, str) or len(ident) != 32:
            return None
        matches = [c for c in self.load_all_configs() if c.config_id == ident]
        return matches[0] if len(matches) == 1 else None

    def get_config_by_name(self, name: str) -> Optional[ModelConfig]:
        """根据名称获取配置"""
        configs = self.load_all_configs()
        for c in configs:
            if c.name == name:
                return c
        return None

    def get_config_names(self) -> List[str]:
        """获取所有配置名称"""
        configs = self.load_all_configs()
        return [c.name for c in configs]

    def set_active(self, name: str) -> bool:
        """设置当前活跃的配置"""
        configs = self.load_all_configs()
        if name and not any(c.name == name for c in configs):
            return False
        return self.save_all_configs(configs, active_name=name)

    def get_active_config(self) -> Optional[ModelConfig]:
        """获取全局激活的模型配置（未设置/配置已删时返回 None）"""
        configs = self.load_all_configs()
        for c in configs:
            if c.name == self.active_config_name:
                return c
        return None
