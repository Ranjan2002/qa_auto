"""Unit tests for runtime data models and the configuration loader."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from mirrormind.config import load_browser_settings
from mirrormind.models import BrowserType, Cookie, ScreenshotFormat, ScreenshotResult


def test_cookie_round_trip() -> None:
    raw = {
        "name": "sid",
        "value": "abc",
        "domain": "example.com",
        "path": "/",
        "httpOnly": True,
        "secure": True,
        "sameSite": "Lax",
    }
    cookie = Cookie.from_playwright(raw)
    assert cookie.http_only is True
    assert cookie.same_site == "Lax"
    payload = cookie.to_playwright()
    assert payload["httpOnly"] is True
    assert payload["sameSite"] == "Lax"
    assert payload["domain"] == "example.com"


def test_screenshot_result_save(tmp_path: Path) -> None:
    result = ScreenshotResult(data=b"\x89PNG-bytes", format=ScreenshotFormat.PNG, full_page=True)
    assert result.size_bytes == len(b"\x89PNG-bytes")
    out = result.save(tmp_path / "shot.png")
    assert out.read_bytes() == b"\x89PNG-bytes"


def test_loader_reads_json_and_applies_overrides(tmp_path: Path) -> None:
    config = tmp_path / "config.json"
    config.write_text(
        json.dumps({"launch": {"browser": "firefox", "headless": False}}),
        encoding="utf-8",
    )
    settings = load_browser_settings(
        config, overrides={"launch": {"headless": True}, "log_level": "WARNING"}
    )
    assert settings.launch.browser is BrowserType.FIREFOX
    assert settings.launch.headless is True  # override wins over file
    assert settings.log_level == "WARNING"


def test_loader_reads_toml(tmp_path: Path) -> None:
    config = tmp_path / "config.toml"
    config.write_text('log_level = "ERROR"\n[timeout]\naction_timeout_ms = 5000\n', encoding="utf-8")
    settings = load_browser_settings(config)
    assert settings.log_level == "ERROR"
    assert settings.timeout.action_timeout_ms == 5000


def test_loader_missing_file() -> None:
    with pytest.raises(FileNotFoundError):
        load_browser_settings("/nonexistent/path/config.json")


def test_loader_unsupported_format(tmp_path: Path) -> None:
    config = tmp_path / "config.ini"
    config.write_text("nope", encoding="utf-8")
    with pytest.raises(ValueError):
        load_browser_settings(config)
