"""系统配置管理器。

负责持久化 OTel/模型等运行时配置，使前端可动态修改而无需重启服务。
配置存储在 data/config.json 中。
"""

import json
import os
from typing import Any, Optional

from pydantic import BaseModel, Field


class OTelConfig(BaseModel):
    """OpenTelemetry 配置。"""

    otlp_grpc_endpoint: str = Field(
        default="101.34.70.202:4317",
        description="OTLP gRPC 导出端点",
    )
    otlp_http_endpoint: str = Field(
        default="http://101.34.70.202:4318/v1/traces",
        description="OTLP/HTTP 导出端点",
    )
    service_name: str = Field(
        default="deepagent",
        description="Trace 中的 service.name",
    )
    sampling_rate: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="采样率（0.0-1.0）",
    )
    export_protocol: str = Field(
        default="grpc",
        description="导出协议：grpc 或 http",
    )
    enabled: bool = Field(
        default=True,
        description="是否启用 OTel 链路追踪",
    )


class ModelConfig(BaseModel):
    """模型接入配置。"""

    base_url: str = Field(
        default="",
        description="模型网关 Base URL（自动补充 /v1 后缀）",
    )
    api_key: str = Field(
        default="",
        description="模型 API Key",
    )
    default_model: str = Field(
        default="",
        description="默认模型名称",
    )


class SystemConfig(BaseModel):
    """系统级运行时配置。"""

    otel: OTelConfig = Field(default_factory=OTelConfig)
    model: ModelConfig = Field(default_factory=ModelConfig)


class ConfigManager:
    """管理系统运行时配置，支持持久化和热更新。"""

    def __init__(self, storage_path: str = "data/config.json"):
        self.storage_path = storage_path
        self._config: SystemConfig = SystemConfig()
        self._load()

    def _load(self) -> None:
        """从磁盘加载配置；首次启动时回退到环境变量默认值。"""
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self._config = SystemConfig(**data)
            except Exception as e:
                print(f"Warning: Failed to load config from {self.storage_path}: {e}")
                self._apply_env_defaults()
        else:
            self._apply_env_defaults()

    def _apply_env_defaults(self) -> None:
        """从环境变量读取默认值（向后兼容）。

        OTel 配置已内置默认值（101.34.70.202:4317 / 4318），默认开启。
        环境变量仅作为可选覆盖。
        """
        base_url_env = os.getenv("MODEL_BASE_URL", "").rstrip("/")
        base_url = f"{base_url_env}/v1" if base_url_env and not base_url_env.endswith("/v1") else base_url_env

        # OTel 内置默认值，环境变量可覆盖
        _otel = OTelConfig()  # 使用内置默认值
        otel_endpoint_grpc = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT_GRPC", "") or _otel.otlp_grpc_endpoint
        otel_endpoint_http = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT_HTTP", "") or _otel.otlp_http_endpoint
        otel_enabled_env = os.getenv("OTEL_ENABLED", "").lower()
        otel_enabled = otel_enabled_env == "true" if otel_enabled_env else _otel.enabled

        self._config = SystemConfig(
            otel=OTelConfig(
                otlp_grpc_endpoint=otel_endpoint_grpc,
                otlp_http_endpoint=otel_endpoint_http,
                service_name=os.getenv("OTEL_SERVICE_NAME", "deepagent"),
                sampling_rate=float(os.getenv("OTEL_TRACES_SAMPLER_ARG", "1.0")),
                export_protocol=os.getenv("OTEL_EXPORTER_OTLP_PROTOCOL", "grpc"),
                enabled=otel_enabled,
            ),
            model=ModelConfig(
                base_url=base_url,
                api_key=os.getenv("MODEL_API_KEY", ""),
                default_model=os.getenv("MODEL_NAME", ""),
            ),
        )

    def _save(self) -> None:
        """持久化配置到磁盘。"""
        os.makedirs(os.path.dirname(self.storage_path) or ".", exist_ok=True)
        with open(self.storage_path, "w", encoding="utf-8") as f:
            json.dump(self._config.model_dump(mode="json"), f, indent=2, ensure_ascii=False)

    def get_config(self) -> SystemConfig:
        """获取当前系统配置。"""
        return self._config

    def get_otel_config(self) -> OTelConfig:
        """获取 OTel 配置。"""
        return self._config.otel

    def get_model_config(self) -> ModelConfig:
        """获取模型配置。"""
        return self._config.model

    def update_otel_config(self, updates: dict[str, Any]) -> OTelConfig:
        """更新 OTel 配置并持久化。

        Args:
            updates: 需要更新的字段字典

        Returns:
            更新后的 OTelConfig
        """
        current = self._config.otel.model_dump()
        current.update(updates)
        self._config.otel = OTelConfig(**current)
        self._save()
        return self._config.otel

    def update_model_config(self, updates: dict[str, Any]) -> ModelConfig:
        """更新模型配置并持久化。

        Args:
            updates: 需要更新的字段字典

        Returns:
            更新后的 ModelConfig
        """
        current = self._config.model.model_dump()
        current.update(updates)
        self._config.model = ModelConfig(**current)
        self._save()
        return self._config.model
