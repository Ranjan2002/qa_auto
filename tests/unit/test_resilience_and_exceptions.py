"""Unit tests for ResilientExecutor error-mapping and the exception hierarchy."""

from __future__ import annotations

import pytest
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from mirrormind.browser.exceptions import (
    ActionError,
    ActionTimeoutError,
    BrowserError,
    CaptureError,
    NavigationError,
)
from mirrormind.browser.resilience import ResilientExecutor
from mirrormind.models import RetryConfig, TimeoutConfig
from mirrormind.utils.logging import get_logger


def _executor() -> ResilientExecutor:
    retry = RetryConfig(max_attempts=1, initial_delay_s=0.0, jitter=False)
    return ResilientExecutor(retry, TimeoutConfig(), get_logger("test"))


async def test_success_passthrough() -> None:
    async def factory() -> str:
        return "value"

    result = await _executor().execute(factory, operation="noop")
    assert result == "value"


async def test_playwright_error_maps_to_error_type() -> None:
    async def factory() -> None:
        raise PlaywrightError("boom")

    with pytest.raises(NavigationError) as info:
        await _executor().execute(
            factory, operation="open", error_type=NavigationError, url="http://x"
        )
    assert info.value.action == "open"
    assert info.value.url == "http://x"
    assert isinstance(info.value.__cause__, PlaywrightError)


async def test_timeout_error_maps_to_action_timeout() -> None:
    async def factory() -> None:
        raise PlaywrightTimeoutError("slow")

    with pytest.raises(ActionTimeoutError) as info:
        await _executor().execute(factory, operation="click", selector="#a")
    assert info.value.selector == "#a"
    assert info.value.timeout_ms is not None


async def test_capture_error_type_is_honoured() -> None:
    async def factory() -> None:
        raise PlaywrightError("nope")

    with pytest.raises(CaptureError):
        await _executor().execute(factory, operation="html", error_type=CaptureError)


def test_exception_str_includes_context() -> None:
    err = ActionError("failed", action="click", selector="#btn")
    rendered = str(err)
    assert "failed" in rendered
    assert "click" in rendered
    assert "#btn" in rendered


def test_exception_hierarchy() -> None:
    assert issubclass(NavigationError, BrowserError)
    assert issubclass(ActionTimeoutError, ActionError)
    assert issubclass(CaptureError, BrowserError)
