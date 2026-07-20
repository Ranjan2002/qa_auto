"""MirrorMind Event System — the async backbone for inter-module communication.

Generic event infrastructure only: no browser, explorer, or Playwright coupling.
Modules communicate by publishing and subscribing to immutable events.
"""

from __future__ import annotations

from .base import BaseEvent
from .bus import AsyncEventBus, EventBusMetrics
from .dispatcher import DispatchReport, EventDispatcher, Subscription
from .exceptions import (
    ChecksumMismatchError,
    EventBusError,
    EventError,
    EventStoreError,
    EventValidationError,
    MiddlewareError,
    PublishError,
    RecorderError,
    ReplayError,
    SerializationError,
    SubscriptionError,
)
from .recorder import SessionRecorder
from .replay import ReplayController, ReplayState
from .store import EventStore, InMemoryEventStore, SQLiteEventStore
from .types import (
    WILDCARD,
    EventHandler,
    EventRegistry,
    GenericEvent,
    Middleware,
    NextMiddleware,
    Predicate,
    Priority,
    default_registry,
    register_event,
)

__all__ = [
    "WILDCARD",
    "AsyncEventBus",
    "BaseEvent",
    "ChecksumMismatchError",
    "DispatchReport",
    "EventBusError",
    "EventBusMetrics",
    "EventDispatcher",
    "EventError",
    "EventHandler",
    "EventRegistry",
    "EventStore",
    "EventStoreError",
    "EventValidationError",
    "GenericEvent",
    "InMemoryEventStore",
    "Middleware",
    "MiddlewareError",
    "NextMiddleware",
    "Predicate",
    "Priority",
    "PublishError",
    "RecorderError",
    "ReplayController",
    "ReplayError",
    "ReplayState",
    "SQLiteEventStore",
    "SerializationError",
    "SessionRecorder",
    "Subscription",
    "SubscriptionError",
    "default_registry",
    "register_event",
]
