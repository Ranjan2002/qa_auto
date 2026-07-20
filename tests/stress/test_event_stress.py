"""Stress tests for the Event System."""

from __future__ import annotations

import asyncio
from uuid import uuid4

from mirrormind.events import (
    AsyncEventBus,
    BaseEvent,
    GenericEvent,
    SessionRecorder,
    SQLiteEventStore,
)

_LOAD = 5000


def _event(i: int, sid) -> GenericEvent:
    return GenericEvent.create("stress.event", session_id=sid, payload={"i": i})


async def test_high_volume_fanout() -> None:
    bus = AsyncEventBus()
    counts = [0, 0, 0]

    def make(idx: int):
        def handler(_e: BaseEvent) -> None:
            counts[idx] += 1

        return handler

    for i in range(3):
        bus.subscribe("stress.event", make(i))
    wildcard = 0

    def wild(_e: BaseEvent) -> None:
        nonlocal wildcard
        wildcard += 1

    bus.subscribe_all(wild)

    sid = uuid4()
    await bus.publish_many([_event(i, sid) for i in range(_LOAD)])

    assert counts == [_LOAD, _LOAD, _LOAD]
    assert wildcard == _LOAD
    assert bus.metrics.published == _LOAD
    assert bus.metrics.dispatched == _LOAD * 4


async def test_concurrent_high_volume() -> None:
    bus = AsyncEventBus()
    received = 0

    def handler(_e: BaseEvent) -> None:
        nonlocal received
        received += 1

    bus.subscribe_all(handler)

    workers = 25
    per_worker = 200

    async def worker() -> None:
        sid = uuid4()
        for i in range(per_worker):
            await bus.publish(_event(i, sid))

    await asyncio.gather(*(worker() for _ in range(workers)))
    assert received == workers * per_worker
    assert bus.metrics.published == workers * per_worker


async def test_store_high_volume_roundtrip() -> None:
    sid = uuid4()
    async with SQLiteEventStore() as store:
        recorder = SessionRecorder(sid, store=store)
        for i in range(_LOAD):
            recorder.append(_event(i, sid))
        flushed = await recorder.flush()
        assert flushed == _LOAD
        assert await store.count(sid) == _LOAD

        loaded = await store.load(sid)
        assert len(loaded) == _LOAD
        assert [e.sequence_number for e in loaded] == list(range(_LOAD))
