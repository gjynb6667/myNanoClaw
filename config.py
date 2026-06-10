from __future__ import annotations

import json
import os
from dataclasses import dataclass


@dataclass(slots=True)
class NanoClawConfig:
    api_key: str = ""
    base_url: str = "https://api.siliconflow.cn/v1"
    model: str = "Pro/THUDM/GLM-4-32B"
    models: dict = None  # {"main": "...", "subagent": "...", "cheap": "..."}
    workspace: str = "."
    max_iterations: int = 32
    identity_file: str = "identity.md"
    # 飞书配置
    feishu_app_id: str = ""
    feishu_app_secret: str = ""
        # QQ 配置
    qq_app_id: str = ""
    qq_app_secret: str = ""
        # Web 配置
    web_enabled: bool = True
    web_host: str = "0.0.0.0"
    web_port: int = 8080
    mcp_servers: dict = None

def load_config(config_path: str = "config.json") -> NanoClawConfig:
    """
    从 JSON 文件加载配置，并用环境变量覆盖敏感字段。

    规则：
    - 配置文件不存在时，直接使用默认配置；
    - 配置文件存在时，只覆盖 dataclass 中已有字段；
    - 环境变量 NANOCLAW_API_KEY 优先级最高。
    """

    config = NanoClawConfig()

    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                        # 加载多模型配置
            if "models" in data:
                config.models = data["models"]
                # 如果没有单独的 model 字段，用 models.main
                if "model" not in data and "main" in config.models:
                    config.model = config.models["main"]
                        # 加载飞书配置
            feishu = data.get("feishu", {})
            if feishu.get("app_id"):
                config.feishu_app_id = feishu["app_id"]
            if feishu.get("app_secret"):
                config.feishu_app_secret = feishu["app_secret"]
                            # 加载 QQ 配置
            qq = data.get("qq", {})
            if qq.get("app_id"):
                config.qq_app_id = qq["app_id"]
            if qq.get("app_secret"):
                config.qq_app_secret = qq["app_secret"]
                            # 加载 Web 配置
            web = data.get("web", {})
            if "enabled" in web:
                config.web_enabled = web["enabled"]
            if web.get("host"):
                config.web_host = web["host"]
            if web.get("port"):
                config.web_port = web["port"]
            mcp_servers = data.get("mcp_servers", None)
            if isinstance(mcp_servers, dict):
                config.mcp_servers = mcp_servers
        except Exception:
            data = {}

        if isinstance(data, dict):
            for field_name in config.__dataclass_fields__:
                if field_name in data:
                    setattr(config, field_name, data[field_name])

    env_api_key = os.getenv("NANOCLAW_API_KEY")
    if env_api_key:
        config.api_key = env_api_key

    if isinstance(config.base_url, str):
        config.base_url = config.base_url.strip().strip("`").strip()

    return config
