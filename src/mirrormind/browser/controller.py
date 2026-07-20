"""BrowserController — the public facade of the Browser Engine.

This is the single entry point downstream modules use. It orchestrates the
:class:`BrowserEngine` (process + contexts), tracks contexts and an "active"
page for ergonomic single-target scripting, and exposes convenience proxies for
every action and capture that delegate to the active page.

Multi-context / multi-tab / incognito scenarios are supported explicitly via
:meth:`new_context`, :meth:`new_incognito_context` and :meth:`new_page`, which
return :class:`BrowserContextSession` / :class:`PageSession` objects the caller
can drive independently and concurrently.
"""

from __future__ import annotations

import uuid
from pathlib import Path
from types import TracebackType
from typing import Self

from playwright.async_api import Response

from ..models.browser_models import (
    AccessibilitySnapshot,
    ConsoleMessageRecord,
    Cookie,
    NetworkExchange,
    ScreenshotResult,
    StorageSnapshot,
)
from ..models.config_models import BrowserSettings, ContextConfig, ScreenshotFormat
from ..utils.logging import Logger, configure_logging, get_logger
from .engine import BrowserEngine
from .exceptions import BrowserNotStartedError, ContextError
from .interactions.actions import ElementState, LoadState, MouseButton, WaitUntil
from .resilience import ResilientExecutor
from .session import BrowserContextSession, PageSession


class BrowserController:
    """Facade over the browser engine, contexts, pages, actions and captures."""

    def __init__(
        self,
        settings: BrowserSettings | None = None,
        *,
        logger: Logger | None = None,
        setup_logging: bool = True,
    ) -> None:
        self._settings = settings or BrowserSettings()
        if setup_logging:
            configure_logging(level=self._settings.log_level, json_logs=self._settings.log_json)
        self._log = logger or get_logger("mirrormind.browser")
        self._engine = BrowserEngine(self._settings.launch, self._log)
        self._executor = ResilientExecutor(
            self._settings.retry, self._settings.timeout, self._log
        )
        self._contexts: dict[str, BrowserContextSession] = {}
        self._active_context_id: str | None = None
        self._active_page: PageSession | None = None
        self._started = False

    # ------------------------------------------------------------------ lifecycle

    @property
    def settings(self) -> BrowserSettings:
        return self._settings

    @property
    def is_started(self) -> bool:
        return self._started and self._engine.is_running

    async def start(self) -> None:
        await self._engine.start()
        self._started = True
        self._log.info("controller.started")

    async def shutdown(self) -> None:
        self._log.info("controller.shutdown", open_contexts=len(self._contexts))
        for context in list(self._contexts.values()):
            try:
                await context.close()
            except Exception:  # noqa: BLE001 - teardown must not raise
                self._log.warning("controller.context_close_failed", context_id=context.id)
        self._contexts.clear()
        self._active_context_id = None
        self._active_page = None
        await self._engine.stop()
        self._started = False

    async def __aenter__(self) -> Self:
        await self.start()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.shutdown()

    def _ensure_started(self) -> None:
        if not self._started:
            raise BrowserNotStartedError("BrowserController.start() must be called first")

    # ------------------------------------------------------------------ contexts / pages

    @property
    def contexts(self) -> list[BrowserContextSession]:
        return list(self._contexts.values())

    @property
    def active_context(self) -> BrowserContextSession | None:
        if self._active_context_id is None:
            return None
        return self._contexts.get(self._active_context_id)

    @property
    def active_page(self) -> PageSession | None:
        return self._active_page

    async def new_context(
        self, config: ContextConfig | None = None, *, make_active: bool = True
    ) -> BrowserContextSession:
        self._ensure_started()
        cfg = config or self._settings.context
        raw = await self._engine.new_context(cfg)
        context_id = f"ctx-{uuid.uuid4().hex[:12]}"
        session = BrowserContextSession(
            raw,
            context_id=context_id,
            capture_config=self._settings.capture,
            timeout=self._settings.timeout,
            executor=self._executor,
            logger=self._log,
        )
        self._contexts[context_id] = session
        if make_active:
            self._active_context_id = context_id
        self._log.info("controller.context_created", context_id=context_id)
        return session

    async def new_incognito_context(
        self, config: ContextConfig | None = None, *, make_active: bool = True
    ) -> BrowserContextSession:
        """Create a guaranteed-fresh, isolated context (no seeded storage state).

        Playwright contexts are already mutually isolated; this simply ensures no
        ``storage_state`` is loaded, giving a clean incognito session.
        """
        base = config or self._settings.context
        incognito = base.model_copy(update={"storage_state_path": None})
        return await self.new_context(incognito, make_active=make_active)

    async def new_page(
        self, context: BrowserContextSession | None = None, *, make_active: bool = True
    ) -> PageSession:
        self._ensure_started()
        target = context or self.active_context
        if target is None:
            target = await self.new_context()
        if target.is_closed:
            raise ContextError("Cannot open a page on a closed context", url=None)
        page = await target.new_page()
        if make_active:
            self._active_page = page
        return page

    async def close_context(self, context: BrowserContextSession) -> None:
        await context.close()
        self._contexts.pop(context.id, None)
        if self._active_context_id == context.id:
            self._active_context_id = next(iter(self._contexts), None)
        if self._active_page is not None and self._active_page.is_closed:
            self._active_page = None

    async def _require_page(self) -> PageSession:
        self._ensure_started()
        if self._active_page is None or self._active_page.is_closed:
            await self.new_page()
        assert self._active_page is not None  # noqa: S101 - new_page sets it
        return self._active_page

    # ------------------------------------------------------------------ navigation proxies

    async def open(
        self, url: str, *, wait_until: WaitUntil = "load", timeout_ms: int | None = None
    ) -> Response | None:
        page = await self._require_page()
        return await page.open(url, wait_until=wait_until, timeout_ms=timeout_ms)

    async def back(
        self, *, wait_until: WaitUntil = "load", timeout_ms: int | None = None
    ) -> Response | None:
        page = await self._require_page()
        return await page.back(wait_until=wait_until, timeout_ms=timeout_ms)

    async def forward(
        self, *, wait_until: WaitUntil = "load", timeout_ms: int | None = None
    ) -> Response | None:
        page = await self._require_page()
        return await page.forward(wait_until=wait_until, timeout_ms=timeout_ms)

    async def reload(
        self, *, wait_until: WaitUntil = "load", timeout_ms: int | None = None
    ) -> Response | None:
        page = await self._require_page()
        return await page.reload(wait_until=wait_until, timeout_ms=timeout_ms)

    # ------------------------------------------------------------------ interaction proxies

    async def click(
        self,
        selector: str,
        *,
        button: MouseButton = "left",
        click_count: int = 1,
        timeout_ms: int | None = None,
    ) -> None:
        page = await self._require_page()
        await page.click(selector, button=button, click_count=click_count, timeout_ms=timeout_ms)

    async def double_click(self, selector: str, *, timeout_ms: int | None = None) -> None:
        page = await self._require_page()
        await page.double_click(selector, timeout_ms=timeout_ms)

    async def right_click(self, selector: str, *, timeout_ms: int | None = None) -> None:
        page = await self._require_page()
        await page.right_click(selector, timeout_ms=timeout_ms)

    async def hover(self, selector: str, *, timeout_ms: int | None = None) -> None:
        page = await self._require_page()
        await page.hover(selector, timeout_ms=timeout_ms)

    async def type(
        self,
        selector: str,
        text: str,
        *,
        delay_ms: float = 0.0,
        clear_first: bool = False,
        timeout_ms: int | None = None,
    ) -> None:
        page = await self._require_page()
        await page.type(
            selector, text, delay_ms=delay_ms, clear_first=clear_first, timeout_ms=timeout_ms
        )

    async def clear(self, selector: str, *, timeout_ms: int | None = None) -> None:
        page = await self._require_page()
        await page.clear(selector, timeout_ms=timeout_ms)

    async def press(
        self, key: str, *, selector: str | None = None, timeout_ms: int | None = None
    ) -> None:
        page = await self._require_page()
        await page.press(key, selector=selector, timeout_ms=timeout_ms)

    async def drag_and_drop(
        self, source: str, target: str, *, timeout_ms: int | None = None
    ) -> None:
        page = await self._require_page()
        await page.drag_and_drop(source, target, timeout_ms=timeout_ms)

    async def upload_file(
        self,
        selector: str,
        files: str | Path | list[str | Path],
        *,
        timeout_ms: int | None = None,
    ) -> None:
        page = await self._require_page()
        await page.upload_file(selector, files, timeout_ms=timeout_ms)

    async def scroll(
        self,
        *,
        delta_x: float = 0.0,
        delta_y: float = 0.0,
        selector: str | None = None,
        timeout_ms: int | None = None,
    ) -> None:
        page = await self._require_page()
        await page.scroll(delta_x=delta_x, delta_y=delta_y, selector=selector, timeout_ms=timeout_ms)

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
        page = await self._require_page()
        await page.wait_for(
            selector=selector,
            state=state,
            load_state=load_state,
            url=url,
            milliseconds=milliseconds,
            timeout_ms=timeout_ms,
        )

    # ------------------------------------------------------------------ capture proxies

    async def screenshot(
        self,
        *,
        image_format: ScreenshotFormat = ScreenshotFormat.PNG,
        quality: int | None = None,
        timeout_ms: int | None = None,
    ) -> ScreenshotResult:
        page = await self._require_page()
        return await page.screenshot(
            image_format=image_format, quality=quality, timeout_ms=timeout_ms
        )

    async def full_page_screenshot(
        self,
        *,
        image_format: ScreenshotFormat = ScreenshotFormat.PNG,
        quality: int | None = None,
        timeout_ms: int | None = None,
    ) -> ScreenshotResult:
        page = await self._require_page()
        return await page.full_page_screenshot(
            image_format=image_format, quality=quality, timeout_ms=timeout_ms
        )

    async def html(self, *, timeout_ms: int | None = None) -> str:
        page = await self._require_page()
        return await page.html(timeout_ms=timeout_ms)

    async def accessibility_tree(
        self, *, interesting_only: bool = True, timeout_ms: int | None = None
    ) -> AccessibilitySnapshot:
        page = await self._require_page()
        return await page.accessibility_tree(
            interesting_only=interesting_only, timeout_ms=timeout_ms
        )

    async def title(self, *, timeout_ms: int | None = None) -> str:
        page = await self._require_page()
        return await page.title(timeout_ms=timeout_ms)

    async def current_url(self) -> str:
        page = await self._require_page()
        return page.url

    async def cookies(self, *, timeout_ms: int | None = None) -> list[Cookie]:
        page = await self._require_page()
        return await page.cookies(timeout_ms=timeout_ms)

    async def local_storage(self, *, timeout_ms: int | None = None) -> StorageSnapshot:
        page = await self._require_page()
        return await page.local_storage(timeout_ms=timeout_ms)

    async def session_storage(self, *, timeout_ms: int | None = None) -> StorageSnapshot:
        page = await self._require_page()
        return await page.session_storage(timeout_ms=timeout_ms)

    async def console_messages(self) -> list[ConsoleMessageRecord]:
        page = await self._require_page()
        return page.console_messages()

    async def network_activity(self) -> list[NetworkExchange]:
        page = await self._require_page()
        return await page.network_activity()


__all__ = ["BrowserController"]
