"""RuntimeConfig — environment/file-driven runtime configuration."""

from __future__ import annotations

import json
import tomllib
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ExecutionMode(StrEnum):
    CONTINUE_ON_ERROR = "continue_on_error"
    FAIL_FAST = "fail_fast"


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class BrowserConfig(_Section):
    engine: str = "chromium"
    headless: bool = True
    default_timeout_ms: int = Field(default=30_000, ge=0)


class ExecutionConfig(_Section):
    mode: ExecutionMode = ExecutionMode.CONTINUE_ON_ERROR
    action_timeout_ms: int = Field(default=30_000, ge=0)
    stop_on_first_bug: bool = False


class ComparisonConfig(_Section):
    enabled: bool = True
    visual_threshold: float = Field(default=0.02, ge=0.0, le=1.0)


class ReportingConfig(_Section):
    formats: tuple[str, ...] = ("json",)
    output_dir: str = "reports"


class LimitsConfig(_Section):
    max_pages: int = Field(default=200, ge=1)
    max_plans: int = Field(default=5_000, ge=1)
    max_actions: int = Field(default=100_000, ge=1)
    max_runtime_seconds: float = Field(default=3_600.0, gt=0.0)


class LoggingConfig(_Section):
    level: str = "INFO"
    json_logs: bool = False


class RetriesConfig(_Section):
    max_attempts: int = Field(default=2, ge=1, le=20)
    initial_delay_s: float = Field(default=0.2, ge=0.0)
    backoff_factor: float = Field(default=2.0, ge=1.0)
    max_delay_s: float = Field(default=5.0, ge=0.0)


class ParallelismConfig(_Section):
    parallel_sessions: bool = True
    max_concurrency: int = Field(default=4, ge=1)


class RuntimeConfig(BaseSettings):
    """Top-level runtime configuration (env prefix ``MIRRORMIND_RUNTIME_``)."""

    model_config = SettingsConfigDict(
        env_prefix="MIRRORMIND_RUNTIME_",
        env_nested_delimiter="__",
        extra="ignore",
        validate_assignment=True,
    )

    browser: BrowserConfig = Field(default_factory=BrowserConfig)
    execution: ExecutionConfig = Field(default_factory=ExecutionConfig)
    comparison: ComparisonConfig = Field(default_factory=ComparisonConfig)
    reporting: ReportingConfig = Field(default_factory=ReportingConfig)
    limits: LimitsConfig = Field(default_factory=LimitsConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    retries: RetriesConfig = Field(default_factory=RetriesConfig)
    parallelism: ParallelismConfig = Field(default_factory=ParallelismConfig)


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        existing = merged.get(key)
        if isinstance(existing, dict) and isinstance(value, dict):
            merged[key] = _deep_merge(existing, value)
        else:
            merged[key] = value
    return merged


def _load_file(path: Path) -> dict[str, Any]:
    suffix = path.suffix.lower()
    text = path.read_text(encoding="utf-8")
    if suffix == ".json":
        data = json.loads(text)
    elif suffix == ".toml":
        data = tomllib.loads(text)
    elif suffix in {".yaml", ".yml"}:
        try:
            import yaml  # type: ignore[import-untyped]
        except ModuleNotFoundError as exc:  # pragma: no cover
            raise RuntimeError("YAML config requires the optional 'yaml' extra") from exc
        data = yaml.safe_load(text)
    else:
        raise ValueError(f"Unsupported configuration format: {suffix!r}")
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError("Configuration root must be a mapping")
    return data


def load_runtime_config(
    config_file: str | Path | None = None,
    *,
    overrides: dict[str, Any] | None = None,
) -> RuntimeConfig:
    file_data: dict[str, Any] = {}
    if config_file is not None:
        path = Path(config_file)
        if not path.is_file():
            raise FileNotFoundError(f"Configuration file not found: {path}")
        file_data = _load_file(path)
    combined = _deep_merge(file_data, overrides or {})
    return RuntimeConfig(**combined)


__all__ = [
    "BrowserConfig",
    "ComparisonConfig",
    "ExecutionConfig",
    "ExecutionMode",
    "LimitsConfig",
    "LoggingConfig",
    "ParallelismConfig",
    "ReportingConfig",
    "RetriesConfig",
    "RuntimeConfig",
    "load_runtime_config",
]
