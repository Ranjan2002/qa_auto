"""Configuration for the Explorer.

Every knob is declared and validated. Overridable from the environment with the
``MIRRORMIND_EXPLORER_`` prefix and ``__`` nested delimiter, e.g.::

    MIRRORMIND_EXPLORER_MAX_PAGES=20
    MIRRORMIND_EXPLORER_FINGERPRINT__INCLUDE_HOST=true
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

WaitUntil = Literal["load", "domcontentloaded", "networkidle", "commit"]


class FingerprintConfig(BaseModel):
    """How page fingerprints are computed (controls duplicate detection)."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    include_host: bool = Field(
        default=False,
        description="Include the URL host in the fingerprint. Off makes "
        "fingerprints comparable across mirrored apps (original vs clone).",
    )
    include_query_keys: bool = Field(
        default=True,
        description="Include sorted query-parameter *keys* (never values).",
    )
    collapse_numeric_segments: bool = Field(
        default=True,
        description="Treat /product/123 and /product/456 as the same template.",
    )
    use_dom_skeleton: bool = Field(
        default=True,
        description="Fold a coarse tag-count histogram into the fingerprint.",
    )


class ExplorerConfig(BaseSettings):
    """Top-level, environment-aware Explorer configuration."""

    model_config = SettingsConfigDict(
        env_prefix="MIRRORMIND_EXPLORER_",
        env_nested_delimiter="__",
        extra="ignore",
        validate_assignment=True,
    )

    max_pages: int = Field(default=50, ge=1, le=10_000)
    max_depth: int = Field(default=3, ge=0, le=100)
    same_origin_only: bool = True
    follow_links: bool = True
    wait_until: WaitUntil = "load"
    navigation_timeout_ms: int | None = Field(default=None, ge=0, le=600_000)
    max_text_length: int = Field(default=160, ge=0, le=5_000)

    include_url_patterns: tuple[str, ...] = Field(
        default=(),
        description="If non-empty, only URLs matching one of these regexes are visited.",
    )
    exclude_url_patterns: tuple[str, ...] = Field(
        default=(
            r"/logout\b",
            r"/signout\b",
            r"/sign-out\b",
            r"/delete\b",
            r"/remove\b",
            r"/destroy\b",
        ),
        description="URLs matching any of these regexes are never navigated to. "
        "A generic safety denylist (not app-specific logic); tune or clear freely.",
    )

    fingerprint: FingerprintConfig = Field(default_factory=FingerprintConfig)


__all__ = ["ExplorerConfig", "FingerprintConfig"]
