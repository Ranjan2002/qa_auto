"""Configuration composition for the Browser Engine.

Loads :class:`BrowserSettings` from an optional file (JSON / TOML / YAML),
layered under environment variables and explicit overrides. Precedence, lowest
to highest: file → environment (handled by pydantic-settings) → overrides.
"""

from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Any

from ..models.config_models import BrowserSettings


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
    if not path.is_file():
        raise FileNotFoundError(f"Configuration file not found: {path}")

    suffix = path.suffix.lower()
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
    elif suffix == ".toml":
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    elif suffix in {".yaml", ".yml"}:
        try:
            import yaml  # type: ignore[import-untyped]
        except ModuleNotFoundError as exc:  # pragma: no cover - optional dep
            raise RuntimeError(
                "YAML configuration requires the optional 'yaml' extra "
                "(pip install mirrormind[yaml])."
            ) from exc
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    else:
        raise ValueError(f"Unsupported configuration format: {suffix!r}")

    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"Configuration root must be a mapping, got {type(data).__name__}")
    return data


def load_browser_settings(
    config_file: str | Path | None = None,
    *,
    overrides: dict[str, Any] | None = None,
) -> BrowserSettings:
    """Build a validated :class:`BrowserSettings` instance.

    Environment variables (``MIRRORMIND_BROWSER_*``) are always applied by
    ``pydantic-settings``. File contents seed defaults; ``overrides`` win.
    """
    file_data: dict[str, Any] = {}
    if config_file is not None:
        file_data = _load_file(Path(config_file))

    combined = _deep_merge(file_data, overrides or {})
    return BrowserSettings(**combined)


__all__ = ["load_browser_settings"]
