"""Generic async resilience primitives (retry, timeout).

Leaf module: depends only on the standard library, ``structlog`` and nothing
else in MirrorMind. It is deliberately agnostic of Playwright and of the
browser exception hierarchy — callers supply the set of exception types to
retry on and map the terminal failure into their own domain errors.
"""

from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable
from typing import TypeVar

from .logging import Logger

T = TypeVar("T")

# A zero-argument callable producing a *fresh* awaitable on each attempt.
# A fresh awaitable is required because a coroutine cannot be awaited twice.
CoroFactory = Callable[[], Awaitable[T]]


async def run_with_timeout(factory: CoroFactory[T], timeout_s: float | None) -> T:
    """Await ``factory()`` optionally bounded by ``timeout_s`` seconds."""
    if timeout_s is None or timeout_s <= 0:
        return await factory()
    return await asyncio.wait_for(factory(), timeout_s)


def _compute_delay(base: float, max_delay: float, jitter: bool) -> float:
    capped = min(base, max_delay)
    if not jitter:
        return capped
    # Equal jitter: half fixed, half random — avoids thundering herds while
    # still guaranteeing forward progress.
    half = capped / 2.0
    return half + random.uniform(0.0, half)


async def retry_async(
    factory: CoroFactory[T],
    *,
    max_attempts: int,
    initial_delay: float,
    backoff_factor: float,
    max_delay: float,
    jitter: bool,
    retry_on: tuple[type[BaseException], ...],
    timeout_s: float | None = None,
    logger: Logger | None = None,
    operation: str = "operation",
) -> T:
    """Execute ``factory`` with exponential backoff retries.

    Retries only on exception types listed in ``retry_on``. ``asyncio.CancelledError``
    is always re-raised immediately. The last observed exception is re-raised
    unchanged once attempts are exhausted so callers can map it precisely.
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")

    delay = initial_delay
    last_exc: BaseException | None = None

    for attempt in range(1, max_attempts + 1):
        try:
            return await run_with_timeout(factory, timeout_s)
        except asyncio.CancelledError:
            raise
        except retry_on as exc:
            last_exc = exc
            if attempt >= max_attempts:
                break
            sleep_for = _compute_delay(delay, max_delay, jitter)
            if logger is not None:
                logger.warning(
                    "async.retry",
                    operation=operation,
                    attempt=attempt,
                    max_attempts=max_attempts,
                    sleep_s=round(sleep_for, 3),
                    error=str(exc),
                    error_type=type(exc).__name__,
                )
            await asyncio.sleep(sleep_for)
            delay *= backoff_factor

    assert last_exc is not None  # noqa: S101 - loop guarantees assignment on failure
    raise last_exc


async def gather_bounded(
    factories: list[CoroFactory[T]],
    *,
    limit: int,
    return_exceptions: bool = False,
) -> list[T]:
    """Run ``factories`` concurrently with a bounded concurrency ``limit``."""
    if limit < 1:
        raise ValueError("limit must be >= 1")
    semaphore = asyncio.Semaphore(limit)

    async def _guarded(factory: CoroFactory[T]) -> T:
        async with semaphore:
            return await factory()

    return await asyncio.gather(
        *(_guarded(f) for f in factories),
        return_exceptions=return_exceptions,
    )


__all__ = ["CoroFactory", "gather_bounded", "retry_async", "run_with_timeout"]
