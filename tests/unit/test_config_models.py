"""Unit tests for the Pydantic configuration schema."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from mirrormind.models import (
    BrowserSettings,
    BrowserType,
    LaunchConfig,
    ProxyConfig,
    ViewportConfig,
)


def test_defaults_are_sane() -> None:
    settings = BrowserSettings()
    assert settings.launch.browser is BrowserType.CHROMIUM
    assert settings.launch.headless is True
    assert settings.context.viewport.width == 1280
    assert settings.retry.max_attempts == 3
    assert settings.timeout.navigation_timeout_ms == 30_000
    assert settings.capture.capture_network is True


def test_proxy_to_playwright_drops_none() -> None:
    proxy = ProxyConfig(server="http://proxy:8080", username="u")
    payload = proxy.to_playwright()
    assert payload == {"server": "http://proxy:8080", "username": "u"}


def test_viewport_to_playwright() -> None:
    assert ViewportConfig(width=800, height=600).to_playwright() == {"width": 800, "height": 600}


def test_channel_only_valid_for_chromium() -> None:
    LaunchConfig(browser=BrowserType.CHROMIUM, channel="chrome")  # ok
    with pytest.raises(ValidationError):
        LaunchConfig(browser=BrowserType.FIREFOX, channel="chrome")


def test_unknown_field_is_rejected() -> None:
    with pytest.raises(ValidationError):
        ViewportConfig(width=1, height=1, depth=8)  # type: ignore[call-arg]


def test_invalid_viewport_bounds() -> None:
    with pytest.raises(ValidationError):
        ViewportConfig(width=0, height=100)


def test_env_override_nested_and_top_level(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MIRRORMIND_BROWSER_LAUNCH__HEADLESS", "false")
    monkeypatch.setenv("MIRRORMIND_BROWSER_CONTEXT__LOCALE", "fr-FR")
    monkeypatch.setenv("MIRRORMIND_BROWSER_LOG_LEVEL", "DEBUG")
    settings = BrowserSettings()
    assert settings.launch.headless is False
    assert settings.context.locale == "fr-FR"
    assert settings.log_level == "DEBUG"
