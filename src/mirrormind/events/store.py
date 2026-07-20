"""Event persistence: the EventStore interface + a SQLite implementation.

The bus, recorder and replay depend only on the abstract :class:`EventStore`.
Adding Postgres / Kafka / Redis backends later is a matter of implementing this
interface — no architecture change, no caller change.
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence
from pathlib import Path
from uuid import UUID

from .base import BaseEvent
from .exceptions import EventStoreError, SerializationError
from .types import EventRegistry, default_registry
from ..utils.logging import Logger, get_logger


class EventStore(ABC):
    """Append-only, ordered persistence for events, keyed by session."""

    @abstractmethod
    async def append(self, event: BaseEvent) -> None: ...

    @abstractmethod
    async def append_many(self, events: Sequence[BaseEvent]) -> None: ...

    @abstractmethod
    async def load(
        self,
        session_id: UUID,
        *,
        after_sequence: int | None = None,
        limit: int | None = None,
    ) -> list[BaseEvent]: ...

    @abstractmethod
    async def count(self, session_id: UUID | None = None) -> int: ...

    @abstractmethod
    async def sessions(self) -> list[UUID]: ...

    @abstractmethod
    async def delete_session(self, session_id: UUID) -> int: ...

    @abstractmethod
    async def close(self) -> None: ...

    async def __aenter__(self) -> EventStore:
        return self

    async def __aexit__(self, *_exc: object) -> None:
        await self.close()


_SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    event_id          TEXT PRIMARY KEY,
    session_id        TEXT NOT NULL,
    correlation_id    TEXT,
    causation_id      TEXT,
    sequence_number   INTEGER NOT NULL,
    timestamp         TEXT NOT NULL,
    event_type        TEXT NOT NULL,
    source            TEXT,
    data              TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_session_seq
    ON events (session_id, sequence_number);
"""


class SQLiteEventStore(EventStore):
    """SQLite-backed store. Blocking calls run in a worker thread; a lock
    serializes access to the single shared connection."""

    def __init__(
        self,
        path: str | Path = ":memory:",
        *,
        registry: EventRegistry | None = None,
        logger: Logger | None = None,
    ) -> None:
        self._path = str(path)
        self._registry = registry or default_registry
        self._log = logger or get_logger("mirrormind.events.store", backend="sqlite")
        self._conn: sqlite3.Connection | None = None
        self._lock = asyncio.Lock()

    async def connect(self) -> None:
        if self._conn is not None:
            return
        self._conn = await asyncio.to_thread(self._open)
        self._log.info("event.store_connected", path=self._path)

    def _open(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._path, check_same_thread=False)
        conn.executescript(_SCHEMA)
        conn.commit()
        return conn

    async def _ensure(self) -> sqlite3.Connection:
        if self._conn is None:
            await self.connect()
        assert self._conn is not None  # noqa: S101
        return self._conn

    @staticmethod
    def _to_row(event: BaseEvent) -> tuple[str, str, str | None, str | None, int, str, str, str, str]:
        return (
            str(event.event_id),
            str(event.session_id),
            str(event.correlation_id),
            str(event.causation_id) if event.causation_id is not None else None,
            event.sequence_number,
            event.timestamp.isoformat(),
            event.event_type,
            event.source,
            event.to_json(),
        )

    async def append(self, event: BaseEvent) -> None:
        await self.append_many([event])

    async def append_many(self, events: Sequence[BaseEvent]) -> None:
        if not events:
            return
        conn = await self._ensure()
        rows = [self._to_row(e) for e in events]

        def _insert() -> None:
            try:
                conn.executemany(
                    "INSERT INTO events "
                    "(event_id, session_id, correlation_id, causation_id, "
                    " sequence_number, timestamp, event_type, source, data) "
                    "VALUES (?,?,?,?,?,?,?,?,?)",
                    rows,
                )
                conn.commit()
            except sqlite3.IntegrityError as exc:
                conn.rollback()
                raise EventStoreError(f"Duplicate event on append: {exc}") from exc
            except sqlite3.Error as exc:
                conn.rollback()
                raise EventStoreError(f"append_many failed: {exc}") from exc

        async with self._lock:
            await asyncio.to_thread(_insert)
        self._log.debug("event.store_append", count=len(rows))

    async def load(
        self,
        session_id: UUID,
        *,
        after_sequence: int | None = None,
        limit: int | None = None,
    ) -> list[BaseEvent]:
        conn = await self._ensure()

        query = "SELECT data FROM events WHERE session_id = ?"
        params: list[object] = [str(session_id)]
        if after_sequence is not None:
            query += " AND sequence_number > ?"
            params.append(after_sequence)
        query += " ORDER BY sequence_number ASC, timestamp ASC, rowid ASC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)

        def _select() -> list[str]:
            try:
                cursor = conn.execute(query, params)
                return [row[0] for row in cursor.fetchall()]
            except sqlite3.Error as exc:
                raise EventStoreError(f"load failed: {exc}") from exc

        async with self._lock:
            raw = await asyncio.to_thread(_select)
        return [self._decode(item) for item in raw]

    def _decode(self, data: str) -> BaseEvent:
        try:
            payload = json.loads(data)
        except json.JSONDecodeError as exc:
            raise SerializationError(f"Corrupt stored event: {exc}") from exc
        return self._registry.deserialize(payload)

    async def count(self, session_id: UUID | None = None) -> int:
        conn = await self._ensure()

        def _count() -> int:
            if session_id is None:
                cursor = conn.execute("SELECT COUNT(*) FROM events")
            else:
                cursor = conn.execute(
                    "SELECT COUNT(*) FROM events WHERE session_id = ?", (str(session_id),)
                )
            return int(cursor.fetchone()[0])

        async with self._lock:
            return await asyncio.to_thread(_count)

    async def sessions(self) -> list[UUID]:
        conn = await self._ensure()

        def _sessions() -> list[str]:
            cursor = conn.execute("SELECT DISTINCT session_id FROM events")
            return [row[0] for row in cursor.fetchall()]

        async with self._lock:
            raw = await asyncio.to_thread(_sessions)
        return [UUID(item) for item in raw]

    async def delete_session(self, session_id: UUID) -> int:
        conn = await self._ensure()

        def _delete() -> int:
            cursor = conn.execute(
                "DELETE FROM events WHERE session_id = ?", (str(session_id),)
            )
            conn.commit()
            return cursor.rowcount

        async with self._lock:
            return await asyncio.to_thread(_delete)

    async def close(self) -> None:
        if self._conn is None:
            return
        conn = self._conn
        self._conn = None
        async with self._lock:
            await asyncio.to_thread(conn.close)
        self._log.info("event.store_closed")


class InMemoryEventStore(EventStore):
    """A simple, ordered, in-process store (useful for tests and defaults)."""

    def __init__(self) -> None:
        self._events: dict[UUID, list[BaseEvent]] = {}

    async def append(self, event: BaseEvent) -> None:
        self._events.setdefault(event.session_id, []).append(event)

    async def append_many(self, events: Sequence[BaseEvent]) -> None:
        for event in events:
            await self.append(event)

    async def load(
        self,
        session_id: UUID,
        *,
        after_sequence: int | None = None,
        limit: int | None = None,
    ) -> list[BaseEvent]:
        items: Iterable[BaseEvent] = sorted(
            self._events.get(session_id, []), key=lambda e: e.sequence_number
        )
        if after_sequence is not None:
            items = [e for e in items if e.sequence_number > after_sequence]
        result = list(items)
        return result[:limit] if limit is not None else result

    async def count(self, session_id: UUID | None = None) -> int:
        if session_id is None:
            return sum(len(v) for v in self._events.values())
        return len(self._events.get(session_id, []))

    async def sessions(self) -> list[UUID]:
        return list(self._events.keys())

    async def delete_session(self, session_id: UUID) -> int:
        removed = self._events.pop(session_id, [])
        return len(removed)

    async def close(self) -> None:
        self._events.clear()


__all__ = ["EventStore", "InMemoryEventStore", "SQLiteEventStore"]
