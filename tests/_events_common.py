"""Shared event definitions for the Event System test suite."""

from __future__ import annotations

from typing import Any, ClassVar
from uuid import UUID, uuid4

from mirrormind.events import BaseEvent, register_event


@register_event
class SampleEvent(BaseEvent):
    EVENT_TYPE: ClassVar[str] = "sample.event"


@register_event
class OtherEvent(BaseEvent):
    EVENT_TYPE: ClassVar[str] = "other.event"


def make_event(
    session_id: UUID | None = None,
    *,
    source: str = "test",
    payload: dict[str, Any] | None = None,
) -> SampleEvent:
    return SampleEvent(
        session_id=session_id or uuid4(),
        source=source,
        payload=payload or {},
    )
