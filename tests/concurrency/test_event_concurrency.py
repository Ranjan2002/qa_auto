"""Concurrency tests for the event bus."""

from __future__ import annotations

import asyncio
from uuid import uuid4

from mirrormind.events import AsyncEventBus, BaseEvent, GenericEvent


def _event(index: int) -> GenericEvent:
    return GenericEvent.create("load.event", session_id=uuid4(), payload={"i": index})


async def test_concurrent_publishers_lose_no_events() -> None:
    bus = AsyncEventBus()
    received: list[BaseEvent] = []
    bus.subscribe_all(lambda e: received.append(e))

    publishers = 20
    per_publisher = 50

    async def publisher(base: int) -> None:
        for i in range(per_publisher):
            await bus.publish(_event(base + i))

    await asyncio.gather(*(publisher(p * per_publisher) for p in range(publishers)))

    total = publishers * per_publisher
    assert len(received) == total
    assert bus.metrics.published == total
    assert bus.metrics.dispatched == total


async def test_sequence_numbers_are_unique_under_concurrency() -> None:
    bus = AsyncEventBus()
    seqs: list[int] = []
    bus.subscribe_all(lambda e: seqs.append(e.sequence_number))

    async def publisher() -> None:
        for _ in range(100):
            await bus.publish(_event(0))

    await asyncio.gather(*(publisher() for _ in range(10)))

    assert len(seqs) == 1000
    assert len(set(seqs)) == 1000  # every sequence number is unique
    assert min(seqs) == 1
    assert max(seqs) == 1000


async def test_concurrent_subscribe_and_publish() -> None:
    bus = AsyncEventBus()
    counters = [0] * 10

    def make_handler(idx: int):
        def handler(_e: BaseEvent) -> None:
            counters[idx] += 1

        return handler

    async def subscriber(idx: int) -> None:
        bus.subscribe_all(make_handler(idx))

    async def publisher() -> None:
        for _ in range(20):
            await bus.publish(_event(0))
            await asyncio.sleep(0)

    await asyncio.gather(
        *(subscriber(i) for i in range(10)),
        publisher(),
    )
    # No crash / deadlock; at least the last events reached all subscribers.
    assert bus.subscription_count() == 10
    assert sum(counters) > 0
