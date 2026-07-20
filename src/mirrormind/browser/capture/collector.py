"""On-demand state capture: screenshots, DOM, a11y tree, storage, metadata.

``StateCollector`` wraps a single page (and its owning context, for cookies)
and exposes pull-based capture APIs. All calls route through the resilient
executor so they inherit retry/timeout/logging and are mapped to
:class:`CaptureError` on failure.
"""

from __future__ import annotations

from typing import Any, cast

from playwright.async_api import BrowserContext, Page

from ...models.browser_models import (
    AccessibilitySnapshot,
    Cookie,
    ScreenshotResult,
    StorageSnapshot,
)
from ...models.config_models import ScreenshotFormat
from ...utils.logging import Logger
from ..exceptions import CaptureError
from ..resilience import ResilientExecutor

# Serializes web storage into a plain object inside the page.
_STORAGE_SNAPSHOT_JS = """
(storeName) => {
  const store = storeName === 'local' ? window.localStorage : window.sessionStorage;
  const result = {};
  for (let i = 0; i < store.length; i += 1) {
    const key = store.key(i);
    if (key !== null) {
      result[key] = store.getItem(key);
    }
  }
  return result;
}
"""


class StateCollector:
    """Pull-based capture of a page's observable state."""

    def __init__(
        self,
        page: Page,
        context: BrowserContext,
        executor: ResilientExecutor,
        logger: Logger,
    ) -> None:
        self._page = page
        self._context = context
        self._x = executor
        self._log = logger

    async def screenshot(
        self,
        *,
        full_page: bool = False,
        image_format: ScreenshotFormat = ScreenshotFormat.PNG,
        quality: int | None = None,
        timeout_ms: int | None = None,
    ) -> ScreenshotResult:
        timeout = timeout_ms if timeout_ms is not None else self._x.timeout.action_timeout_ms
        self._log.info("capture.screenshot", full_page=full_page, format=image_format)

        async def _run() -> bytes:
            options: dict[str, Any] = {
                "full_page": full_page,
                "type": image_format.value,
                "timeout": timeout,
            }
            if image_format is ScreenshotFormat.JPEG and quality is not None:
                options["quality"] = quality
            return await self._page.screenshot(**options)

        data = cast(bytes, await self._x.execute(_run, operation="screenshot", error_type=CaptureError))
        return ScreenshotResult(data=data, format=image_format, full_page=full_page)

    async def html(self, *, timeout_ms: int | None = None) -> str:
        self._log.info("capture.html")

        async def _run() -> str:
            return await self._page.content()

        timeout = timeout_ms if timeout_ms is not None else self._x.timeout.action_timeout_ms
        return cast(
            str,
            await self._x.execute(
                _run, operation="html", error_type=CaptureError, timeout_ms=timeout
            ),
        )

    async def accessibility_tree(
        self, *, interesting_only: bool = True, timeout_ms: int | None = None
    ) -> AccessibilitySnapshot:
        self._log.info("capture.accessibility_tree")

        async def _run() -> AccessibilitySnapshot:
            # The legacy ``page.accessibility`` namespace was removed in recent
            # Playwright releases in favour of ARIA snapshots. Support both so
            # the engine works across versions and browsers.
            legacy = getattr(self._page, "accessibility", None)
            if legacy is not None:
                root = await legacy.snapshot(interesting_only=interesting_only)
                return AccessibilitySnapshot(root=root)
            aria = await self._page.locator("body").aria_snapshot()
            return AccessibilitySnapshot(aria=aria)

        timeout = timeout_ms if timeout_ms is not None else self._x.timeout.action_timeout_ms
        return cast(
            AccessibilitySnapshot,
            await self._x.execute(
                _run, operation="accessibility_tree", error_type=CaptureError, timeout_ms=timeout
            ),
        )

    async def title(self, *, timeout_ms: int | None = None) -> str:
        async def _run() -> str:
            return await self._page.title()

        timeout = timeout_ms if timeout_ms is not None else self._x.timeout.action_timeout_ms
        return cast(
            str,
            await self._x.execute(
                _run, operation="title", error_type=CaptureError, timeout_ms=timeout
            ),
        )

    @property
    def url(self) -> str:
        return self._page.url

    async def cookies(self, *, timeout_ms: int | None = None) -> list[Cookie]:
        self._log.info("capture.cookies")

        async def _run() -> list[Cookie]:
            raw = await self._context.cookies()
            return [Cookie.from_playwright(item) for item in raw]

        timeout = timeout_ms if timeout_ms is not None else self._x.timeout.action_timeout_ms
        return cast(
            list[Cookie],
            await self._x.execute(
                _run, operation="cookies", error_type=CaptureError, timeout_ms=timeout
            ),
        )

    async def _storage(self, store: str, *, timeout_ms: int | None) -> StorageSnapshot:
        async def _run() -> StorageSnapshot:
            items = await self._page.evaluate(_STORAGE_SNAPSHOT_JS, store)
            return StorageSnapshot(origin=self._page.url, items=dict(items or {}))

        timeout = timeout_ms if timeout_ms is not None else self._x.timeout.action_timeout_ms
        return cast(
            StorageSnapshot,
            await self._x.execute(
                _run, operation=f"{store}_storage", error_type=CaptureError, timeout_ms=timeout
            ),
        )

    async def local_storage(self, *, timeout_ms: int | None = None) -> StorageSnapshot:
        self._log.info("capture.local_storage")
        return await self._storage("local", timeout_ms=timeout_ms)

    async def session_storage(self, *, timeout_ms: int | None = None) -> StorageSnapshot:
        self._log.info("capture.session_storage")
        return await self._storage("session", timeout_ms=timeout_ms)


__all__ = ["StateCollector"]
