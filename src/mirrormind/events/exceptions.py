"""Exception hierarchy for the Event System.

Generic event infrastructure only — no browser/explorer/domain coupling.
"""

from __future__ import annotations


class EventError(Exception):
    """Base class for all Event System errors."""


class EventValidationError(EventError):
    """An event failed validation or (de)serialization into a model."""


class SerializationError(EventError):
    """An event could not be serialized to / deserialized from its wire form."""


class EventBusError(EventError):
    """Generic bus-level failure (e.g. operations on a closed bus)."""


class SubscriptionError(EventBusError):
    """An invalid subscription or unsubscription was attempted."""


class PublishError(EventBusError):
    """Publishing an event failed irrecoverably."""


class MiddlewareError(EventBusError):
    """A middleware raised while processing an event."""


class EventStoreError(EventError):
    """A persistence backend operation failed."""


class RecorderError(EventError):
    """A session-recorder operation failed."""


class ChecksumMismatchError(RecorderError):
    """A recorded stream's checksum did not match on load (integrity failure)."""


class ReplayError(EventError):
    """An invalid replay operation was attempted for the current state."""


__all__ = [
    "ChecksumMismatchError",
    "EventBusError",
    "EventError",
    "EventStoreError",
    "EventValidationError",
    "MiddlewareError",
    "PublishError",
    "RecorderError",
    "ReplayError",
    "SerializationError",
    "SubscriptionError",
]
