"""Shared event types, handler aliases, priorities and the event registry."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from enum import IntEnum
from typing import Any, Final
from uuid import UUID, uuid4

from pydantic import ConfigDict

from .base import BaseEvent
from .exceptions import SerializationError

# Subscribe to this to receive every event, regardless of type.
WILDCARD: Final[str] = "*"

# A handler may be synchronous or asynchronous.
EventHandler = Callable[[BaseEvent], Awaitable[None] | None]
Predicate = Callable[[BaseEvent], bool]

# Onion-style middleware: receives the event and a callable to continue the chain.
NextMiddleware = Callable[[BaseEvent], Awaitable[None]]
Middleware = Callable[[BaseEvent, NextMiddleware], Awaitable[None]]


class Priority(IntEnum):
    """Convenience priority levels; higher values are dispatched first."""

    LOWEST = -100
    LOW = -10
    NORMAL = 0
    HIGH = 10
    HIGHEST = 100
    CRITICAL = 1000


class GenericEvent(BaseEvent):
    """A concrete, ad-hoc event for callers that don't define a subclass.

    Tolerant of unknown keys on deserialization so unregistered event types
    never crash a load; unknown top-level fields are ignored.
    """

    model_config = ConfigDict(frozen=True, extra="ignore")

    @classmethod
    def create(
        cls,
        event_type: str,
        *,
        session_id: UUID,
        source: str = "",
        payload: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
        correlation_id: UUID | None = None,
        causation_id: UUID | None = None,
    ) -> GenericEvent:
        return cls(
            session_id=session_id,
            event_type=event_type,
            source=source,
            payload=payload or {},
            metadata=metadata or {},
            correlation_id=correlation_id or uuid4(),
            causation_id=causation_id,
        )


class EventRegistry:
    """Maps event-type names to concrete classes for polymorphic decoding."""

    def __init__(self, *, fallback: type[BaseEvent] = GenericEvent) -> None:
        self._by_type: dict[str, type[BaseEvent]] = {}
        self._fallback = fallback

    def register(self, event_cls: type[BaseEvent]) -> type[BaseEvent]:
        self._by_type[event_cls.default_event_type()] = event_cls
        return event_cls

    def get(self, event_type: str) -> type[BaseEvent]:
        return self._by_type.get(event_type, self._fallback)

    def deserialize(self, data: dict[str, Any]) -> BaseEvent:
        event_type = data.get("event_type", "")
        target = self.get(event_type)
        try:
            return target.model_validate(data)
        except Exception as exc:  # noqa: BLE001 - normalized into our hierarchy
            raise SerializationError(f"Failed to deserialize event {event_type!r}: {exc}") from exc


# Process-wide default registry. Register custom events with @register_event.
default_registry = EventRegistry()
default_registry.register(BaseEvent)
default_registry.register(GenericEvent)


def register_event(event_cls: type[BaseEvent]) -> type[BaseEvent]:
    """Class decorator: register ``event_cls`` in the default registry."""
    return default_registry.register(event_cls)


__all__ = [
    "WILDCARD",
    "EventHandler",
    "EventRegistry",
    "GenericEvent",
    "Middleware",
    "NextMiddleware",
    "Predicate",
    "Priority",
    "default_registry",
    "register_event",
]
