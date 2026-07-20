"""Public port (interface) definitions for the Browser Engine.

Per the Clean Architecture in ``docs/ARCHITECTURE.md``, downstream modules
depend on abstractions, not on the Playwright-backed concretions. The canonical
``BrowserPort`` will live in the (not-yet-implemented) ``domain`` layer; until
then these structural :class:`typing.Protocol` types document the contract that
:class:`~mirrormind.browser.controller.BrowserController` and
:class:`~mirrormind.browser.session.PageSession` satisfy.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..models.browser_models import (
    AccessibilitySnapshot,
    ConsoleMessageRecord,
    Cookie,
    NetworkExchange,
    ScreenshotResult,
    StorageSnapshot,
)


@runtime_checkable
class PagePort(Protocol):
    """The observable + actionable surface of a single page (tab)."""

    @property
    def id(self) -> str: ...

    @property
    def url(self) -> str: ...

    @property
    def is_closed(self) -> bool: ...

    async def open(self, url: str) -> object: ...

    async def click(self, selector: str) -> None: ...

    async def type(self, selector: str, text: str) -> None: ...

    async def screenshot(self) -> ScreenshotResult: ...

    async def html(self) -> str: ...

    async def accessibility_tree(self) -> AccessibilitySnapshot: ...

    async def title(self) -> str: ...

    async def cookies(self) -> list[Cookie]: ...

    async def local_storage(self) -> StorageSnapshot: ...

    async def session_storage(self) -> StorageSnapshot: ...

    def console_messages(self) -> list[ConsoleMessageRecord]: ...

    async def network_activity(self) -> list[NetworkExchange]: ...

    async def close(self) -> None: ...


@runtime_checkable
class BrowserPort(Protocol):
    """High-level browser lifecycle and session-management contract."""

    @property
    def is_started(self) -> bool: ...

    async def start(self) -> None: ...

    async def shutdown(self) -> None: ...


__all__ = ["BrowserPort", "PagePort"]
