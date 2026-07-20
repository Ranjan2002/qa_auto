"""Unit tests for EventStore implementations."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest

from mirrormind.events import EventStoreError, InMemoryEventStore, SQLiteEventStore
from tests._events_common import SampleEvent, make_event


def _sequenced(session_id, n: int) -> list[SampleEvent]:
    return [make_event(session_id=session_id, payload={"i": i}).with_sequence(i) for i in range(n)]


async def test_sqlite_append_and_load_ordered() -> None:
    sid = uuid4()
    async with SQLiteEventStore() as store:
        # Insert out of order; load must return sequence order.
        events = _sequenced(sid, 5)
        await store.append_many([events[2], events[0], events[4], events[1], events[3]])
        loaded = await store.load(sid)
        assert [e.sequence_number for e in loaded] == [0, 1, 2, 3, 4]
        assert all(isinstance(e, SampleEvent) for e in loaded)
        assert loaded[0].payload == {"i": 0}


async def test_sqlite_after_sequence_and_limit() -> None:
    sid = uuid4()
    async with SQLiteEventStore() as store:
        await store.append_many(_sequenced(sid, 5))
        after = await store.load(sid, after_sequence=1)
        assert [e.sequence_number for e in after] == [2, 3, 4]
        limited = await store.load(sid, limit=2)
        assert [e.sequence_number for e in limited] == [0, 1]


async def test_sqlite_count_sessions_delete() -> None:
    a, b = uuid4(), uuid4()
    async with SQLiteEventStore() as store:
        await store.append_many(_sequenced(a, 3))
        await store.append_many(_sequenced(b, 2))
        assert await store.count() == 5
        assert await store.count(a) == 3
        assert set(await store.sessions()) == {a, b}
        removed = await store.delete_session(a)
        assert removed == 3
        assert await store.count() == 2


async def test_sqlite_duplicate_append_raises() -> None:
    sid = uuid4()
    async with SQLiteEventStore() as store:
        event = make_event(session_id=sid).with_sequence(0)
        await store.append(event)
        with pytest.raises(EventStoreError):
            await store.append(event)


async def test_sqlite_file_persistence(tmp_path: Path) -> None:
    sid = uuid4()
    db = tmp_path / "events.db"
    store = SQLiteEventStore(db)
    await store.append_many(_sequenced(sid, 3))
    await store.close()

    reopened = SQLiteEventStore(db)
    loaded = await reopened.load(sid)
    await reopened.close()
    assert [e.sequence_number for e in loaded] == [0, 1, 2]


async def test_in_memory_store() -> None:
    sid = uuid4()
    store = InMemoryEventStore()
    await store.append_many(_sequenced(sid, 4))
    assert await store.count(sid) == 4
    loaded = await store.load(sid, after_sequence=1)
    assert [e.sequence_number for e in loaded] == [2, 3]
    await store.close()
