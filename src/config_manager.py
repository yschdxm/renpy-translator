"""配置管理器 - 负责配置的持久化存储"""

import json
import os
import base64
from pathlib import Path
from typing import Optional, List, Dict
from dataclasses import asdict, dataclass


@dataclass
class ModelConfig:
    """单个模型配置"""
    name: str  # 配置名称，如 "GPT-4", "Claude"
    api_base: str = "https://api.openai.com/v1"
    api_key: str = ""
    provider: str = ''
    model: str = "gpt-3.5-turbo"
    temperature: Optional[float] = None  # None=不发参数（跟随模型默认）
    # None=不发 max_tokens（跟随模型默认上限，避免截断输出）；显式设置才作为安全上限发送
    max_tokens: Optional[int] = None
    context_lines: int = 3
    timeout: int = 600
    max_context: int = 128  # 单批请求预算（单位K，非模型能力上限）
    batch_lines: int = 100  # 批次翻译每批最大句数
    # 思考模式：default=不发参数（跟随模型默认）；enabled/disabled=显式开/关
    # （DeepSeek V4 / GLM / 豆包等同一形状的 thinking 参数；V4 默认即思考，
    #  必须显式发 disabled 才能关）
    thinking: str = 'default'
    sdk_path: str = ""  # Ren'Py SDK 路径


class ConfigManager:
    """配置管理器"""

    def __init__(self, config_dir: str = None):
        # 默认配置目录
        if config_dir is None:
            from rt_home import home
            config_dir = str(home() / "config")

        self.config_dir = Path(config_dir)
        self.config_file = self.config_dir / "models.json"
        self.config_dir.mkdir(parents=True, exist_ok=True)

        # 当前选中的配置名称
        self.active_config_name: str = ""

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

    def load_all_configs(self) -> List[ModelConfig]:
        """加载所有模型配置"""
        if not self.config_file.exists():
            return []

        try:
            with open(self.config_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            configs = []
            for item in data.get("models", []):
                # 解码API Key
                if "api_key_encoded" in item:
                    item["api_key"] = self._decode_api_key(item["api_key_encoded"])
                item.pop("api_key_encoded", None)
                # 旧默认值 1000 是历史默认而非用户选择：迁移为「不设上限」，
                # 免得存量配置继续被 1000 截断输出（显式设置过的仍保留）
                if item.get("max_tokens") == 1000:
                    item["max_tokens"] = None
                configs.append(ModelConfig(**item))

            self.active_config_name = data.get("active", "")
            return configs

        except Exception as e:
            print(f"加载配置失败: {e}")
            return []

    def save_all_configs(self, configs: List[ModelConfig], active_name: str = "") -> bool:
        """保存所有模型配置"""
        try:
            models_data = []
            for config in configs:
                item = asdict(config)
                # 编码API Key
                if item.get("api_key"):
                    item["api_key_encoded"] = self._encode_api_key(item["api_key"])
                    item["api_key"] = "***"
                models_data.append(item)

            data = {
                "models": models_data,
                "active": active_name or self.active_config_name
            }

            with open(self.config_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            self.active_config_name = data["active"]
            return True

        except Exception as e:
            print(f"保存配置失败: {e}")
            return False

    def add_config(self, config: ModelConfig) -> bool:
        """添加新配置（尚无激活配置时自动激活新配置）"""
        configs = self.load_all_configs()

        # 检查是否重名
        for c in configs:
            if c.name == config.name:
                return False

        configs.append(config)
        active = self.active_config_name or config.name
        return self.save_all_configs(configs, active_name=active)

    def update_config(self, name: str, config: ModelConfig) -> bool:
        """更新指定配置"""
        configs = self.load_all_configs()

        for i, c in enumerate(configs):
            if c.name == name:
                configs[i] = config
                return self.save_all_configs(configs)

        return False

    def delete_config(self, name: str) -> bool:
        """删除指定配置"""
        configs = self.load_all_configs()
        configs = [c for c in configs if c.name != name]
        return self.save_all_configs(configs)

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
        configs = self.load_all_configs()  # 同时载入 active_config_name
        for c in configs:
            if c.name == self.active_config_name:
                return c
        return None
