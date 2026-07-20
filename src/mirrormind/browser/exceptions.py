"""Browser Engine exception hierarchy.

Every failure surfaced by the engine is one of these types. Playwright's native
errors are always wrapped (never leaked) so downstream modules depend only on
this stable hierarchy. The original error is preserved via ``__cause__``.
"""

from __future__ import annotations


class BrowserError(Exception):
    """Base class for all Browser Engine errors."""

    def __init__(
        self,
        message: str,
        *,
        action: str | None = None,
        selector: str | None = None,
        url: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.action = action
        self.selector = selector
        self.url = url

    def __str__(self) -> str:
        parts = [self.message]
        context = {"action": self.action, "selector": self.selector, "url": self.url}
        extra = ", ".join(f"{k}={v!r}" for k, v in context.items() if v is not None)
        if extra:
            parts.append(f"({extra})")
        return " ".join(parts)


class BrowserEngineError(BrowserError):
    """Errors relating to the browser process / Playwright lifecycle."""


class BrowserLaunchError(BrowserEngineError):
    """The browser process failed to launch."""


class BrowserNotStartedError(BrowserEngineError):
    """An operation was attempted before the engine was started."""


class ContextError(BrowserError):
    """Errors relating to a browser context (isolated session)."""


class ContextClosedError(ContextError):
    """Operation attempted on a closed context."""


class PageError(BrowserError):
    """Errors relating to a page (tab)."""


class PageClosedError(PageError):
    """Operation attempted on a closed page."""


class NavigationError(PageError):
    """A navigation (open/back/forward/reload) failed."""


class ActionError(BrowserError):
    """A user-interaction action (click/type/...) failed."""


class ActionTimeoutError(ActionError):
    """An action or navigation exceeded its timeout budget."""

    def __init__(
        self,
        message: str,
        *,
        action: str | None = None,
        selector: str | None = None,
        url: str | None = None,
        timeout_ms: int | None = None,
    ) -> None:
        super().__init__(message, action=action, selector=selector, url=url)
        self.timeout_ms = timeout_ms


class ElementNotFoundError(ActionError):
    """A target element could not be located."""


class CaptureError(BrowserError):
    """A capture API (screenshot/dom/storage/...) failed."""


__all__ = [
    "ActionError",
    "ActionTimeoutError",
    "BrowserEngineError",
    "BrowserError",
    "BrowserLaunchError",
    "BrowserNotStartedError",
    "CaptureError",
    "ContextClosedError",
    "ContextError",
    "ElementNotFoundError",
    "NavigationError",
    "PageClosedError",
    "PageError",
]
