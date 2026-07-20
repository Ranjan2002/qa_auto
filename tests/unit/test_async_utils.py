"""Unit tests for the generic async resilience primitives."""

from __future__ import annotations

import asyncio

import pytest

from mirrormind.utils.async_utils import gather_bounded, retry_async, run_with_timeout


class _Boom(RuntimeError):
    pass


async def test_retry_succeeds_after_transient_failures() -> None:
    attempts = 0

    async def factory() -> str:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise _Boom("transient")
        return "ok"

    result = await retry_async(
        factory,
        max_attempts=5,
        initial_delay=0.0,
        backoff_factor=1.0,
        max_delay=0.0,
        jitter=False,
        retry_on=(_Boom,),
    )
    assert result == "ok"
    assert attempts == 3


async def test_retry_exhausts_and_raises_last() -> None:
    attempts = 0

    async def factory() -> str:
        nonlocal attempts
        attempts += 1
        raise _Boom(f"fail-{attempts}")

    with pytest.raises(_Boom, match="fail-3"):
        await retry_async(
            factory,
            max_attempts=3,
            initial_delay=0.0,
            backoff_factor=1.0,
            max_delay=0.0,
            jitter=False,
            retry_on=(_Boom,),
        )
    assert attempts == 3


async def test_non_retryable_is_not_retried() -> None:
    attempts = 0

    async def factory() -> str:
        nonlocal attempts
        attempts += 1
        raise ValueError("nope")

    with pytest.raises(ValueError, match="nope"):
        await retry_async(
            factory,
            max_attempts=5,
            initial_delay=0.0,
            backoff_factor=1.0,
            max_delay=0.0,
            jitter=False,
            retry_on=(_Boom,),
        )
    assert attempts == 1


async def test_run_with_timeout_raises() -> None:
    async def slow() -> None:
        await asyncio.sleep(1.0)

    with pytest.raises(asyncio.TimeoutError):
        await run_with_timeout(slow, 0.01)


async def test_invalid_max_attempts() -> None:
    async def factory() -> int:
        return 1

    with pytest.raises(ValueError):
        await retry_async(
            factory,
            max_attempts=0,
            initial_delay=0.0,
            backoff_factor=1.0,
            max_delay=0.0,
            jitter=False,
            retry_on=(_Boom,),
        )


async def test_gather_bounded_returns_all_results() -> None:
    async def make(value: int) -> int:
        await asyncio.sleep(0)
        return value * 2

    results = await gather_bounded([lambda v=v: make(v) for v in range(5)], limit=2)
    assert results == [0, 2, 4, 6, 8]
