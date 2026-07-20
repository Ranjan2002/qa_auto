"""Resilience wrapper bridging generic retries to Playwright + our errors.

``ResilientExecutor`` is the single choke point through which every browser
action and capture passes. It applies the configured retry/backoff policy,
optionally enforces an outer timeout, logs each attempt, and maps Playwright's
native exceptions onto the Browser Engine hierarchy. It guarantees that a
single failing action never escapes as an unwrapped third-party error.
"""

from __future__ import annotations

import asyncio

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from ..models.config_models import RetryConfig, TimeoutConfig
from ..utils.async_utils import CoroFactory, retry_async
from ..utils.logging import Logger
from .exceptions import ActionError, ActionTimeoutError, BrowserError

# Exception types worth retrying: any Playwright error (which includes its
# TimeoutError subclass) plus asyncio timeouts from our outer bound.
_RETRYABLE: tuple[type[BaseException], ...] = (PlaywrightError, asyncio.TimeoutError)


class ResilientExecutor:
    """Executes coroutine factories with retry, timeout, logging and mapping."""

    def __init__(self, retry: RetryConfig, timeout: TimeoutConfig, logger: Logger) -> None:
        self._retry = retry
        self._timeout = timeout
        self._log = logger

    @property
    def timeout(self) -> TimeoutConfig:
        return self._timeout

    async def execute(
        self,
        factory: CoroFactory[object],
        *,
        operation: str,
        error_type: type[BrowserError] = ActionError,
        timeout_ms: int | None = None,
        selector: str | None = None,
        url: str | None = None,
    ) -> object:
        """Run ``factory`` resiliently.

        ``timeout_ms`` applies an *outer* asyncio timeout. Pass ``None`` for
        operations whose underlying Playwright call already enforces its own
        timeout (so we don't double-bound and race them).
        """
        timeout_s = timeout_ms / 1000 if timeout_ms and timeout_ms > 0 else None
        try:
            return await retry_async(
                factory,
                max_attempts=self._retry.max_attempts,
                initial_delay=self._retry.initial_delay_s,
                backoff_factor=self._retry.backoff_factor,
                max_delay=self._retry.max_delay_s,
                jitter=self._retry.jitter,
                retry_on=_RETRYABLE,
                timeout_s=timeout_s,
                logger=self._log,
                operation=operation,
            )
        except (PlaywrightTimeoutError, asyncio.TimeoutError) as exc:
            self._log.error("action.timeout", operation=operation, selector=selector, url=url)
            raise ActionTimeoutError(
                f"Operation {operation!r} timed out",
                action=operation,
                selector=selector,
                url=url,
                timeout_ms=timeout_ms or self._timeout.action_timeout_ms,
            ) from exc
        except PlaywrightError as exc:
            self._log.error(
                "action.failed",
                operation=operation,
                selector=selector,
                url=url,
                error=str(exc),
            )
            raise error_type(
                f"Operation {operation!r} failed: {exc}",
                action=operation,
                selector=selector,
                url=url,
            ) from exc


__all__ = ["ResilientExecutor"]
