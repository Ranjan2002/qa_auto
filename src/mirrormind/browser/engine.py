"""Playwright browser-process lifecycle and context factory.

``BrowserEngine`` is the low-level adapter over Playwright: it starts/stops the
driver, launches the chosen browser (Chromium / Firefox / WebKit) and builds
isolated contexts from :class:`ContextConfig`. It holds no notion of "active"
page or high-level orchestration — that belongs to :class:`BrowserController`.
"""

from __future__ import annotations

from typing import Any

from playwright.async_api import (
    Browser,
    BrowserContext,
    Error as PlaywrightError,
    Playwright,
    async_playwright,
)

from ..models.config_models import BrowserType, ContextConfig, LaunchConfig
from ..utils.logging import Logger
from .exceptions import BrowserLaunchError, BrowserNotStartedError, ContextError
from .stealth.normalizer import StealthNormalizer


class BrowserEngine:
    """Owns the Playwright driver and the launched browser process."""

    def __init__(self, launch_config: LaunchConfig, logger: Logger) -> None:
        self._config = launch_config
        self._log = logger.bind(browser=launch_config.browser.value)
        self._stealth = StealthNormalizer(self._log)
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None

    @property
    def is_running(self) -> bool:
        return self._browser is not None and self._browser.is_connected()

    @property
    def browser_type(self) -> BrowserType:
        return self._config.browser

    async def start(self) -> None:
        if self.is_running:
            return
        self._log.info("engine.start", headless=self._config.headless)
        try:
            self._playwright = await async_playwright().start()
            launcher = getattr(self._playwright, self._config.browser.value)
            self._browser = await launcher.launch(**self._build_launch_options())
        except PlaywrightError as exc:
            await self._safe_shutdown()
            raise BrowserLaunchError(f"Failed to launch {self._config.browser.value}: {exc}") from exc
        except Exception as exc:  # noqa: BLE001 - normalize any startup failure
            await self._safe_shutdown()
            raise BrowserLaunchError(f"Failed to launch {self._config.browser.value}: {exc}") from exc
        self._log.info("engine.started")

    def _build_launch_options(self) -> dict[str, Any]:
        options: dict[str, Any] = {
            "headless": self._config.headless,
            "timeout": self._config.launch_timeout_ms,
        }
        if self._config.slow_mo_ms > 0:
            options["slow_mo"] = self._config.slow_mo_ms
        if self._config.args:
            options["args"] = list(self._config.args)
        if self._config.ignore_default_args:
            options["ignore_default_args"] = list(self._config.ignore_default_args)
        if self._config.executable_path is not None:
            options["executable_path"] = self._config.executable_path
        if self._config.channel is not None:
            options["channel"] = self._config.channel
        if self._config.downloads_path is not None:
            options["downloads_path"] = self._config.downloads_path
        if self._config.proxy is not None:
            options["proxy"] = self._config.proxy.to_playwright()
        return options

    async def new_context(self, config: ContextConfig) -> BrowserContext:
        if self._browser is None:
            raise BrowserNotStartedError("Engine must be started before creating a context")
        try:
            context = await self._browser.new_context(**self._build_context_options(config))
        except PlaywrightError as exc:
            raise ContextError(f"Failed to create browser context: {exc}") from exc

        if config.apply_stealth:
            await self._stealth.apply(context)
        return context

    def _build_context_options(self, config: ContextConfig) -> dict[str, Any]:
        options: dict[str, Any] = {
            "viewport": config.viewport.to_playwright(),
            "ignore_https_errors": config.ignore_https_errors,
            "color_scheme": config.color_scheme.value,
            "reduced_motion": config.reduced_motion.value,
            "device_scale_factor": config.device_scale_factor,
            "is_mobile": config.is_mobile,
            "has_touch": config.has_touch,
            "offline": config.offline,
            "java_script_enabled": config.java_script_enabled,
        }
        if config.user_agent is not None:
            options["user_agent"] = config.user_agent
        if config.locale is not None:
            options["locale"] = config.locale
        if config.timezone_id is not None:
            options["timezone_id"] = config.timezone_id
        if config.proxy is not None:
            options["proxy"] = config.proxy.to_playwright()
        if config.permissions:
            options["permissions"] = list(config.permissions)
        if config.extra_http_headers:
            options["extra_http_headers"] = dict(config.extra_http_headers)
        if config.base_url is not None:
            options["base_url"] = config.base_url
        if config.storage_state_path is not None:
            options["storage_state"] = config.storage_state_path
        if config.record_har_path is not None:
            options["record_har_path"] = config.record_har_path
        return options

    async def _safe_shutdown(self) -> None:
        if self._browser is not None:
            try:
                await self._browser.close()
            except Exception:  # noqa: BLE001 - best-effort teardown
                self._log.warning("engine.browser_close_failed")
            self._browser = None
        if self._playwright is not None:
            try:
                await self._playwright.stop()
            except Exception:  # noqa: BLE001 - best-effort teardown
                self._log.warning("engine.playwright_stop_failed")
            self._playwright = None

    async def stop(self) -> None:
        self._log.info("engine.stop")
        await self._safe_shutdown()


__all__ = ["BrowserEngine"]
