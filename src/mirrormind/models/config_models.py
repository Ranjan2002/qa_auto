"""Pydantic configuration schema for the Browser Engine.

Everything that shapes browser behaviour is declared here and is fully
validated. :class:`BrowserSettings` is a ``pydantic-settings`` model, so any
field can be overridden from the environment using the ``MIRRORMIND_BROWSER_``
prefix and ``__`` as the nested delimiter, e.g.::

    MIRRORMIND_BROWSER_LAUNCH__HEADLESS=false
    MIRRORMIND_BROWSER_CONTEXT__LOCALE=fr-FR
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class BrowserType(StrEnum):
    """Playwright browser engine identifiers."""

    CHROMIUM = "chromium"
    FIREFOX = "firefox"
    WEBKIT = "webkit"


class ColorScheme(StrEnum):
    LIGHT = "light"
    DARK = "dark"
    NO_PREFERENCE = "no-preference"


class ReducedMotion(StrEnum):
    REDUCE = "reduce"
    NO_PREFERENCE = "no-preference"


class ScreenshotFormat(StrEnum):
    PNG = "png"
    JPEG = "jpeg"


class _StrictModel(BaseModel):
    """Base for config value objects: forbid unknown keys, validate on assign."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True, frozen=False)


class ProxyConfig(_StrictModel):
    server: str = Field(..., description="Proxy URL, e.g. http://host:port or socks5://host:port")
    username: str | None = None
    password: str | None = None
    bypass: str | None = Field(
        default=None,
        description="Comma-separated hosts that bypass the proxy.",
    )

    def to_playwright(self) -> dict[str, str]:
        options: dict[str, str] = {"server": self.server}
        if self.username is not None:
            options["username"] = self.username
        if self.password is not None:
            options["password"] = self.password
        if self.bypass is not None:
            options["bypass"] = self.bypass
        return options


class ViewportConfig(_StrictModel):
    width: int = Field(default=1280, ge=1, le=10_000)
    height: int = Field(default=720, ge=1, le=10_000)

    def to_playwright(self) -> dict[str, int]:
        return {"width": self.width, "height": self.height}


class RetryConfig(_StrictModel):
    """Exponential-backoff retry policy applied to every browser action."""

    max_attempts: int = Field(default=3, ge=1, le=20)
    initial_delay_s: float = Field(default=0.25, ge=0.0, le=60.0)
    backoff_factor: float = Field(default=2.0, ge=1.0, le=10.0)
    max_delay_s: float = Field(default=8.0, ge=0.0, le=120.0)
    jitter: bool = True


class TimeoutConfig(_StrictModel):
    """Timeouts in milliseconds, matching Playwright's unit convention."""

    default_timeout_ms: int = Field(default=30_000, ge=0, le=600_000)
    navigation_timeout_ms: int = Field(default=30_000, ge=0, le=600_000)
    action_timeout_ms: int = Field(default=30_000, ge=0, le=600_000)


class CaptureConfig(_StrictModel):
    """Controls which runtime signals are recorded and their bounds."""

    capture_console: bool = True
    capture_network: bool = True
    capture_response_bodies: bool = True
    max_console_messages: int = Field(default=2_000, ge=0)
    max_network_entries: int = Field(default=2_000, ge=0)
    max_response_body_bytes: int = Field(default=2_000_000, ge=0)
    response_body_content_types: tuple[str, ...] = Field(
        default=(
            "text/",
            "application/json",
            "application/xml",
            "application/javascript",
            "application/xhtml+xml",
        ),
        description="Content-type prefixes whose response bodies are captured.",
    )


class LaunchConfig(_StrictModel):
    """Browser-process launch options."""

    browser: BrowserType = BrowserType.CHROMIUM
    headless: bool = True
    slow_mo_ms: float = Field(default=0.0, ge=0.0, le=60_000.0)
    args: tuple[str, ...] = ()
    ignore_default_args: tuple[str, ...] = ()
    executable_path: str | None = None
    channel: str | None = Field(
        default=None,
        description="Browser channel, e.g. 'chrome' or 'msedge' (Chromium only).",
    )
    downloads_path: str | None = None
    proxy: ProxyConfig | None = None
    launch_timeout_ms: int = Field(default=30_000, ge=0, le=600_000)

    @model_validator(mode="after")
    def _validate_channel(self) -> LaunchConfig:
        if self.channel is not None and self.browser is not BrowserType.CHROMIUM:
            raise ValueError("`channel` is only supported for the Chromium browser type")
        return self


class ContextConfig(_StrictModel):
    """Browser-context options. Each context is an isolated, incognito session."""

    viewport: ViewportConfig = Field(default_factory=ViewportConfig)
    user_agent: str | None = None
    locale: str | None = "en-US"
    timezone_id: str | None = None
    proxy: ProxyConfig | None = None
    ignore_https_errors: bool = False
    color_scheme: ColorScheme = ColorScheme.LIGHT
    reduced_motion: ReducedMotion = ReducedMotion.REDUCE
    device_scale_factor: float = Field(default=1.0, gt=0.0, le=5.0)
    is_mobile: bool = False
    has_touch: bool = False
    offline: bool = False
    java_script_enabled: bool = True
    permissions: tuple[str, ...] = ()
    extra_http_headers: dict[str, str] = Field(default_factory=dict)
    base_url: str | None = None
    storage_state_path: str | None = Field(
        default=None,
        description="Path to a saved storage state to seed a non-incognito context.",
    )
    record_har_path: str | None = None
    apply_stealth: bool = Field(
        default=True,
        description="Inject scripts that reduce obvious automation fingerprints.",
    )


class BrowserSettings(BaseSettings):
    """Top-level, environment-aware configuration for the Browser Engine."""

    model_config = SettingsConfigDict(
        env_prefix="MIRRORMIND_BROWSER_",
        env_nested_delimiter="__",
        extra="ignore",
        validate_assignment=True,
    )

    launch: LaunchConfig = Field(default_factory=LaunchConfig)
    context: ContextConfig = Field(default_factory=ContextConfig)
    retry: RetryConfig = Field(default_factory=RetryConfig)
    timeout: TimeoutConfig = Field(default_factory=TimeoutConfig)
    capture: CaptureConfig = Field(default_factory=CaptureConfig)

    log_level: str = "INFO"
    log_json: bool = False


__all__ = [
    "BrowserSettings",
    "BrowserType",
    "CaptureConfig",
    "ColorScheme",
    "ContextConfig",
    "LaunchConfig",
    "ProxyConfig",
    "ReducedMotion",
    "RetryConfig",
    "ScreenshotFormat",
    "TimeoutConfig",
    "ViewportConfig",
]
