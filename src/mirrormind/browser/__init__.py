"""MirrorMind Browser Engine.

Public surface: the :class:`BrowserController` facade, the session objects it
hands out, the port protocols they satisfy, and the full exception hierarchy.
"""

from __future__ import annotations

from .controller import BrowserController
from .engine import BrowserEngine
from .exceptions import (
    ActionError,
    ActionTimeoutError,
    BrowserEngineError,
    BrowserError,
    BrowserLaunchError,
    BrowserNotStartedError,
    CaptureError,
    ContextClosedError,
    ContextError,
    ElementNotFoundError,
    NavigationError,
    PageClosedError,
    PageError,
)
from .ports import BrowserPort, PagePort
from .session import BrowserContextSession, PageSession

__all__ = [
    "ActionError",
    "ActionTimeoutError",
    "BrowserContextSession",
    "BrowserController",
    "BrowserEngine",
    "BrowserEngineError",
    "BrowserError",
    "BrowserLaunchError",
    "BrowserNotStartedError",
    "BrowserPort",
    "CaptureError",
    "ContextClosedError",
    "ContextError",
    "ElementNotFoundError",
    "NavigationError",
    "PageClosedError",
    "PageError",
    "PagePort",
    "PageSession",
]
