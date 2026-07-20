"""SessionRecorder: capture an ordered, checksummed stream of events.

The recorder is the authoritative record for replay. It re-sequences appended
events into a contiguous 0..N ordering, can flush to any :class:`EventStore`,
and serializes to JSON with an integrity checksum that is verified on load.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from uuid import UUID

from .base import BaseEvent
from .exceptions import ChecksumMismatchError, RecorderError
from .store import EventStore
from .types import EventRegistry, default_registry
from ..utils.hashing import stable_json_hash
from ..utils.logging import Logger, get_logger

_FORMAT_VERSION = 1


class SessionRecorder:
    """Records the ordered event stream for a single session."""

    def __init__(
        self,
        session_id: UUID,
        *,
        store: EventStore | None = None,
        registry: EventRegistry | None = None,
        logger: Logger | None = None,
    ) -> None:
        self._session_id = session_id
        self._store = store
        self._registry = registry or default_registry
        self._log = logger or get_logger("mirrormind.events.recorder", session_id=str(session_id))
        self._events: list[BaseEvent] = []
        self._unflushed: list[BaseEvent] = []
        self._next_sequence = 0

    # ------------------------------------------------------------------ recording

    def append(self, event: BaseEvent) -> BaseEvent:
        """Append an event, stamping the next contiguous sequence number."""
        sequenced = event.with_sequence(self._next_sequence)
        self._next_sequence += 1
        self._events.append(sequenced)
        self._unflushed.append(sequenced)
        return sequenced

    async def flush(self) -> int:
        """Persist buffered events to the backing store. Returns count flushed."""
        if self._store is None:
            raise RecorderError("No EventStore configured for this recorder")
        if not self._unflushed:
            return 0
        batch = list(self._unflushed)
        await self._store.append_many(batch)
        self._unflushed.clear()
        self._log.debug("recorder.flush", flushed=len(batch))
        return len(batch)

    # ------------------------------------------------------------------ introspection

    @property
    def session_id(self) -> UUID:
        return self._session_id

    @property
    def events(self) -> tuple[BaseEvent, ...]:
        return tuple(self._events)

    def ordered(self) -> list[BaseEvent]:
        """Events in replay order (ascending sequence number)."""
        return sorted(self._events, key=lambda e: e.sequence_number)

    def __len__(self) -> int:
        return len(self._events)

    # ------------------------------------------------------------------ integrity / serialization

    def checksum(self) -> str:
        return stable_json_hash([event.to_dict() for event in self.ordered()])

    def to_dict(self) -> dict[str, Any]:
        ordered = self.ordered()
        return {
            "format_version": _FORMAT_VERSION,
            "session_id": str(self._session_id),
            "event_count": len(ordered),
            "checksum": self.checksum(),
            "events": [event.to_dict() for event in ordered],
        }

    def to_json(self, *, indent: int | None = None) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)

    def save(self, path: str | Path) -> Path:
        target = Path(path)
        if target.parent != Path():
            target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(self.to_json(indent=2), encoding="utf-8")
        self._log.info("recorder.saved", path=str(target), events=len(self._events))
        return target

    # ------------------------------------------------------------------ loading

    @classmethod
    def load(
        cls,
        path: str | Path,
        *,
        registry: EventRegistry | None = None,
        verify: bool = True,
    ) -> SessionRecorder:
        registry = registry or default_registry
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        recorder = cls(UUID(raw["session_id"]), registry=registry)
        recorder._events = [registry.deserialize(item) for item in raw.get("events", [])]
        recorder._next_sequence = (
            max((e.sequence_number for e in recorder._events), default=-1) + 1
        )
        if verify:
            expected = raw.get("checksum")
            actual = recorder.checksum()
            if expected != actual:
                raise ChecksumMismatchError(
                    f"Checksum mismatch: expected {expected!r}, computed {actual!r}"
                )
        return recorder

    @classmethod
    async def from_store(
        cls,
        store: EventStore,
        session_id: UUID,
        *,
        registry: EventRegistry | None = None,
    ) -> SessionRecorder:
        recorder = cls(session_id, store=store, registry=registry)
        recorder._events = await store.load(session_id)
        recorder._next_sequence = (
            max((e.sequence_number for e in recorder._events), default=-1) + 1
        )
        return recorder


__all__ = ["SessionRecorder"]
