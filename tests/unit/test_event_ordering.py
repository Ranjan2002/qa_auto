"""Ordering guarantees for the event bus."""

from __future__ import annotations

from mirrormind.events import AsyncEventBus, BaseEvent
from tests._events_common import make_event


async def test_sequence_numbers_are_monotonic() -> None:
    bus = AsyncEventBus()
    stamped: list[int] = []
    bus.subscribe_all(lambda e: stamped.append(e.sequence_number))
    for _ in range(10):
        await bus.publish(make_event())
    assert stamped == list(range(1, 11))


async def test_delivery_order_matches_publish_order() -> None:
    bus = AsyncEventBus()
    received: list[str] = []

    async def handler(event: BaseEvent) -> None:
        received.append(event.source)

    bus.subscribe_all(handler)
    sources = [f"s{i}" for i in range(20)]
    for src in sources:
        await bus.publish(make_event(source=src))
    assert received == sources


async def test_publish_many_returns_stamped_events() -> None:
    bus = AsyncEventBus()
    bus.subscribe_all(lambda e: None)
    published = await bus.publish_many([make_event() for _ in range(4)])
    assert [e.sequence_number for e in published] == [1, 2, 3, 4]


async def test_preset_sequence_is_preserved() -> None:
    bus = AsyncEventBus()
    seen: list[int] = []
    bus.subscribe_all(lambda e: seen.append(e.sequence_number))
    await bus.publish(make_event().with_sequence(999))
    assert seen == [999]
