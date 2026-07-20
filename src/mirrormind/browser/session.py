"""Session objects: pages (tabs) and contexts (isolated incognito sessions).

``PageSession`` is the workhorse — it owns one Playwright page and composes the
action executor, state collector and event recorders behind a single, cohesive,
strongly-typed surface. ``BrowserContextSession`` owns a Playwright context and
manages the lifecycle of the pages within it.
"""

from __future__ import annotations

import uuid
from pathlib import Path
from types import TracebackType
from typing import Self

from playwright.async_api import BrowserContext, Page, Response

from ..models.browser_models import (
    AccessibilitySnapshot,
    ConsoleMessageRecord,
    Cookie,
    NetworkExchange,
    ScreenshotResult,
    StorageSnapshot,
)
from ..models.config_models import CaptureConfig, ScreenshotFormat, TimeoutConfig
from ..utils.logging import Logger
from .capture.collector import StateCollector
from .capture.recorders import ConsoleRecorder, NetworkRecorder
from .exceptions import PageClosedError
from .interactions.actions import ActionExecutor, ElementState, LoadState, MouseButton, WaitUntil
from .resilience import ResilientExecutor


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


class PageSession:
    """A single browser tab with full action and capture capabilities."""

    def __init__(
        self,
        page: Page,
        *,
        session_id: str,
        capture_config: CaptureConfig,
        executor: ResilientExecutor,
        logger: Logger,
    ) -> None:
        self._page = page
        self._id = session_id
        self._log = logger.bind(page_id=session_id)
        self._closed = False

        self._actions = ActionExecutor(page, executor, self._log)
        self._collector = StateCollector(page, page.context, executor, self._log)
        self._console = ConsoleRecorder(capture_config.max_console_messages, self._log)
        self._network = NetworkRecorder(capture_config, self._log)
        self._capture_console = capture_config.capture_console
        self._capture_network = capture_config.capture_network

        page.on("close", self._on_close)

    def _start_recording(self) -> None:
        if self._capture_console:
            self._console.attach(self._page)
        if self._capture_network:
            self._network.attach(self._page)

    def _on_close(self, _page: Page) -> None:
        self._closed = True

    def _ensure_open(self) -> None:
        if self._closed or self._page.is_closed():
            raise PageClosedError("Page is closed", url=self._safe_url())

    def _safe_url(self) -> str | None:
        try:
            return self._page.url
        except Exception:  # noqa: BLE001 - defensive; url access on a dead page
            return None

    # ------------------------------------------------------------------ identity

    @property
    def id(self) -> str:
        return self._id

    @property
    def raw_page(self) -> Page:
        """Escape hatch to the underlying Playwright page (advanced use)."""
        return self._page

    @property
    def is_closed(self) -> bool:
        return self._closed or self._page.is_closed()

    # ------------------------------------------------------------------ navigation

    async def open(
        self, url: str, *, wait_until: WaitUntil = "load", timeout_ms: int | None = None
    ) -> Response | None:
        self._ensure_open()
        return await self._actions.goto(url, wait_until=wait_until, timeout_ms=timeout_ms)

    async def back(
        self, *, wait_until: WaitUntil = "load", timeout_ms: int | None = None
    ) -> Response | None:
        self._ensure_open()
        return await self._actions.go_back(wait_until=wait_until, timeout_ms=timeout_ms)

    async def forward(
        self, *, wait_until: WaitUntil = "load", timeout_ms: int | None = None
    ) -> Response | None:
        self._ensure_open()
        return await self._actions.go_forward(wait_until=wait_until, timeout_ms=timeout_ms)

    async def reload(
        self, *, wait_until: WaitUntil = "load", timeout_ms: int | None = None
    ) -> Response | None:
        self._ensure_open()
        return await self._actions.reload(wait_until=wait_until, timeout_ms=timeout_ms)

    # ------------------------------------------------------------------ interaction

    async def click(
        self,
        selector: str,
        *,
        button: MouseButton = "left",
        click_count: int = 1,
        timeout_ms: int | None = None,
    ) -> None:
        self._ensure_open()
        await self._actions.click(
            selector, button=button, click_count=click_count, timeout_ms=timeout_ms
        )

    async def double_click(self, selector: str, *, timeout_ms: int | None = None) -> None:
        self._ensure_open()
        await self._actions.double_click(selector, timeout_ms=timeout_ms)

    async def right_click(self, selector: str, *, timeout_ms: int | None = None) -> None:
        self._ensure_open()
        await self._actions.right_click(selector, timeout_ms=timeout_ms)

    async def hover(self, selector: str, *, timeout_ms: int | None = None) -> None:
        self._ensure_open()
        await self._actions.hover(selector, timeout_ms=timeout_ms)

    async def type(
        self,
        selector: str,
        text: str,
        *,
        delay_ms: float = 0.0,
        clear_first: bool = False,
        timeout_ms: int | None = None,
    ) -> None:
        self._ensure_open()
        await self._actions.type(
            selector, text, delay_ms=delay_ms, clear_first=clear_first, timeout_ms=timeout_ms
        )

    async def clear(self, selector: str, *, timeout_ms: int | None = None) -> None:
        self._ensure_open()
        await self._actions.clear(selector, timeout_ms=timeout_ms)

    async def press(
        self, key: str, *, selector: str | None = None, timeout_ms: int | None = None
    ) -> None:
        self._ensure_open()
        await self._actions.press(key, selector=selector, timeout_ms=timeout_ms)

    async def drag_and_drop(
        self, source: str, target: str, *, timeout_ms: int | None = None
    ) -> None:
        self._ensure_open()
        await self._actions.drag_and_drop(source, target, timeout_ms=timeout_ms)

    async def upload_file(
        self,
        selector: str,
        files: str | Path | list[str | Path],
        *,
        timeout_ms: int | None = None,
    ) -> None:
        self._ensure_open()
        await self._actions.upload_file(selector, files, timeout_ms=timeout_ms)

    async def scroll(
        self,
        *,
        delta_x: float = 0.0,
        delta_y: float = 0.0,
        selector: str | None = None,
        timeout_ms: int | None = None,
    ) -> None:
        self._ensure_open()
        await self._actions.scroll(
            delta_x=delta_x, delta_y=delta_y, selector=selector, timeout_ms=timeout_ms
        )

    async def wait_for(
        self,
        *,
        selector: str | None = None,
        state: ElementState = "visible",
        load_state: LoadState | None = None,
        url: str | None = None,
        milliseconds: float | None = None,
        timeout_ms: int | None = None,
    ) -> None:
        self._ensure_open()
        await self._actions.wait_for(
            selector=selector,
            state=state,
            load_state=load_state,
            url=url,
            milliseconds=milliseconds,
            timeout_ms=timeout_ms,
        )

    # ------------------------------------------------------------------ capture

    async def screenshot(
        self,
        *,
        image_format: ScreenshotFormat = ScreenshotFormat.PNG,
        quality: int | None = None,
        timeout_ms: int | None = None,
    ) -> ScreenshotResult:
        self._ensure_open()
        return await self._collector.screenshot(
            full_page=False, image_format=image_format, quality=quality, timeout_ms=timeout_ms
        )

    async def full_page_screenshot(
        self,
        *,
        image_format: ScreenshotFormat = ScreenshotFormat.PNG,
        quality: int | None = None,
        timeout_ms: int | None = None,
    ) -> ScreenshotResult:
        self._ensure_open()
        return await self._collector.screenshot(
            full_page=True, image_format=image_format, quality=quality, timeout_ms=timeout_ms
        )

    async def html(self, *, timeout_ms: int | None = None) -> str:
        self._ensure_open()
        return await self._collector.html(timeout_ms=timeout_ms)

    async def accessibility_tree(
        self, *, interesting_only: bool = True, timeout_ms: int | None = None
    ) -> AccessibilitySnapshot:
        self._ensure_open()
        return await self._collector.accessibility_tree(
            interesting_only=interesting_only, timeout_ms=timeout_ms
        )

    async def title(self, *, timeout_ms: int | None = None) -> str:
        self._ensure_open()
        return await self._collector.title(timeout_ms=timeout_ms)

    @property
    def url(self) -> str:
        return self._page.url

    async def cookies(self, *, timeout_ms: int | None = None) -> list[Cookie]:
        self._ensure_open()
        return await self._collector.cookies(timeout_ms=timeout_ms)

    async def local_storage(self, *, timeout_ms: int | None = None) -> StorageSnapshot:
        self._ensure_open()
        return await self._collector.local_storage(timeout_ms=timeout_ms)

    async def session_storage(self, *, timeout_ms: int | None = None) -> StorageSnapshot:
        self._ensure_open()
        return await self._collector.session_storage(timeout_ms=timeout_ms)

    def console_messages(self) -> list[ConsoleMessageRecord]:
        return self._console.messages()

    def clear_console(self) -> None:
        self._console.clear()

    async def network_activity(self) -> list[NetworkExchange]:
        return await self._network.exchanges()

    def clear_network(self) -> None:
        self._network.clear()

    # ------------------------------------------------------------------ lifecycle

    async def close(self) -> None:
        if self._closed:
            return
        self._log.info("page.close")
        await self._network.drain()
        self._console.detach()
        self._network.detach()
        if not self._page.is_closed():
            await self._page.close()
        self._closed = True

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()


class BrowserContextSession:
    """An isolated, incognito browser context owning one or more pages."""

    def __init__(
        self,
        context: BrowserContext,
        *,
        context_id: str,
        capture_config: CaptureConfig,
        timeout: TimeoutConfig,
        executor: ResilientExecutor,
        logger: Logger,
    ) -> None:
        self._context = context
        self._id = context_id
        self._capture = capture_config
        self._timeout = timeout
        self._executor = executor
        self._log = logger.bind(context_id=context_id)
        self._pages: dict[str, PageSession] = {}
        self._closed = False

    def _ensure_open(self) -> None:
        if self._closed:
            from .exceptions import ContextClosedError

            raise ContextClosedError("Context is closed")

    @property
    def id(self) -> str:
        return self._id

    @property
    def raw_context(self) -> BrowserContext:
        return self._context

    @property
    def is_closed(self) -> bool:
        return self._closed

    @property
    def pages(self) -> list[PageSession]:
        return [p for p in self._pages.values() if not p.is_closed]

    async def new_page(self) -> PageSession:
        self._ensure_open()
        page = await self._context.new_page()
        page.set_default_timeout(self._timeout.default_timeout_ms)
        page.set_default_navigation_timeout(self._timeout.navigation_timeout_ms)

        session_id = _new_id("page")
        session = PageSession(
            page,
            session_id=session_id,
            capture_config=self._capture,
            executor=self._executor,
            logger=self._log,
        )
        session._start_recording()
        self._pages[session_id] = session
        page.on("close", lambda _p: self._pages.pop(session_id, None))
        self._log.info("page.opened", page_id=session_id)
        return session

    async def cookies(self) -> list[Cookie]:
        self._ensure_open()
        raw = await self._context.cookies()
        return [Cookie.from_playwright(item) for item in raw]

    async def add_cookies(self, cookies: list[Cookie]) -> None:
        self._ensure_open()
        await self._context.add_cookies([c.to_playwright() for c in cookies])

    async def clear_cookies(self) -> None:
        self._ensure_open()
        await self._context.clear_cookies()

    async def grant_permissions(
        self, permissions: list[str], *, origin: str | None = None
    ) -> None:
        self._ensure_open()
        await self._context.grant_permissions(permissions, origin=origin)

    async def close(self) -> None:
        if self._closed:
            return
        self._log.info("context.close", open_pages=len(self._pages))
        for session in list(self._pages.values()):
            await session.close()
        self._pages.clear()
        await self._context.close()
        self._closed = True

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()


__all__ = ["BrowserContextSession", "PageSession"]
