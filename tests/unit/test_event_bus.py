"""Unit tests for the AsyncEventBus."""

from __future__ import annotations

from uuid import uuid4

import pytest

from mirrormind.events import AsyncEventBus, BaseEvent, EventBusError, SubscriptionError
from mirrormind.events.types import NextMiddleware
from tests._events_common import OtherEvent, SampleEvent, make_event


async def test_publish_to_async_and_sync_handlers() -> None:
    bus = AsyncEventBus()
    seen: list[str] = []

    async def async_handler(event: BaseEvent) -> None:
        seen.append(f"async:{event.event_type}")

    def sync_handler(event: BaseEvent) -> None:
        seen.append(f"sync:{event.event_type}")

    bus.subscribe(SampleEvent, async_handler)
    bus.subscribe("sample.event", sync_handler)
    await bus.publish(make_event())
    assert set(seen) == {"async:sample.event", "sync:sample.event"}


async def test_publish_many_preserves_order() -> None:
    bus = AsyncEventBus()
    order: list[int] = []
    bus.subscribe_all(lambda e: order.append(e.sequence_number))
    events = [make_event() for _ in range(5)]
    await bus.publish_many(events)
    assert order == [1, 2, 3, 4, 5]


async def test_once_fires_a_single_time() -> None:
    bus = AsyncEventBus()
    count = 0

    def handler(_e: BaseEvent) -> None:
        nonlocal count
        count += 1

    bus.once(SampleEvent, handler)
    await bus.publish(make_event())
    await bus.publish(make_event())
    assert count == 1
    assert bus.subscription_count(SampleEvent) == 0


async def test_priority_ordering() -> None:
    bus = AsyncEventBus()
    order: list[str] = []
    bus.subscribe(SampleEvent, lambda e: order.append("low"), priority=0)
    bus.subscribe(SampleEvent, lambda e: order.append("high"), priority=100)
    bus.subscribe(SampleEvent, lambda e: order.append("mid"), priority=10)
    await bus.publish(make_event())
    assert order == ["high", "mid", "low"]


async def test_wildcard_subscription() -> None:
    bus = AsyncEventBus()
    seen: list[str] = []
    bus.subscribe_all(lambda e: seen.append(e.event_type))
    await bus.publish(make_event())
    await bus.publish(OtherEvent(session_id=uuid4()))
    assert seen == ["sample.event", "other.event"]


async def test_middleware_onion_and_drop() -> None:
    bus = AsyncEventBus()
    trace: list[str] = []

    async def outer(event: BaseEvent, nxt: NextMiddleware) -> None:
        trace.append("outer:before")
        await nxt(event)
        trace.append("outer:after")

    async def gate(event: BaseEvent, nxt: NextMiddleware) -> None:
        trace.append("gate")
        if event.source == "blocked":
            return  # short-circuit: do not call next -> handler skipped
        await nxt(event)

    bus.add_middleware(outer)
    bus.add_middleware(gate)
    bus.subscribe_all(lambda e: trace.append("handler"))

    await bus.publish(make_event(source="ok"))
    assert trace == ["outer:before", "gate", "handler", "outer:after"]

    trace.clear()
    await bus.publish(make_event(source="blocked"))
    assert trace == ["outer:before", "gate", "outer:after"]


async def test_exception_isolation() -> None:
    bus = AsyncEventBus()
    survived: list[str] = []

    def boom(_e: BaseEvent) -> None:
        raise RuntimeError("handler failed")

    bus.subscribe(SampleEvent, boom, priority=10)
    bus.subscribe(SampleEvent, lambda e: survived.append("ok"), priority=0)

    await bus.publish(make_event())  # must not raise
    assert survived == ["ok"]
    assert bus.metrics.handler_errors == 1


async def test_metrics_snapshot() -> None:
    bus = AsyncEventBus()
    bus.subscribe_all(lambda e: None)
    await bus.publish_many([make_event() for _ in range(3)])
    snap = bus.metrics.snapshot()
    assert snap["published"] == 3
    assert snap["dispatched"] == 3
    assert snap["by_type"]["sample.event"] == 3


async def test_unsubscribe() -> None:
    bus = AsyncEventBus()
    calls: list[int] = []
    sub = bus.subscribe(SampleEvent, lambda e: calls.append(1))
    await bus.publish(make_event())
    bus.unsubscribe(sub)
    await bus.publish(make_event())
    assert calls == [1]
    with pytest.raises(SubscriptionError):
        bus.unsubscribe(sub)


async def test_wait_for() -> None:
    bus = AsyncEventBus()
    target = make_event(source="target")

    async def publisher() -> None:
        await bus.publish(target)

    import asyncio

    task = asyncio.create_task(publisher())
    received = await bus.wait_for(SampleEvent, timeout=1.0)
    await task
    assert received.event_id == target.event_id


async def test_closed_bus_rejects() -> None:
    bus = AsyncEventBus()
    await bus.close()
    with pytest.raises(EventBusError):
        await bus.publish(make_event())
