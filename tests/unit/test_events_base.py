"""Unit tests for BaseEvent, GenericEvent and the registry."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from mirrormind.events import GenericEvent, default_registry
from tests._events_common import SampleEvent, make_event


def test_defaults_and_types() -> None:
    event = make_event()
    assert isinstance(event.event_id, UUID)
    assert isinstance(event.session_id, UUID)
    assert isinstance(event.correlation_id, UUID)
    assert event.causation_id is None
    assert event.sequence_number == 0
    assert isinstance(event.timestamp, datetime)
    assert event.timestamp.tzinfo is not None
    assert event.event_type == "sample.event"


def test_event_is_immutable() -> None:
    event = make_event()
    with pytest.raises(ValidationError):
        event.sequence_number = 5  # type: ignore[misc]


def test_with_sequence_returns_new_instance() -> None:
    event = make_event()
    stamped = event.with_sequence(7)
    assert stamped.sequence_number == 7
    assert event.sequence_number == 0
    assert stamped.event_id == event.event_id


def test_caused_by_links_causality() -> None:
    parent = make_event()
    child = make_event().caused_by(parent)
    assert child.correlation_id == parent.correlation_id
    assert child.causation_id == parent.event_id


def test_roundtrip_via_registry() -> None:
    event = make_event(payload={"a": 1})
    restored = default_registry.deserialize(event.to_dict())
    assert isinstance(restored, SampleEvent)
    assert restored.event_id == event.event_id
    assert restored.payload == {"a": 1}


def test_generic_event_create() -> None:
    sid = uuid4()
    event = GenericEvent.create("custom.thing", session_id=sid, payload={"x": True})
    assert event.event_type == "custom.thing"
    assert event.session_id == sid
    assert event.payload == {"x": True}


def test_unknown_type_falls_back_to_generic() -> None:
    data = {
        "event_id": str(uuid4()),
        "session_id": str(uuid4()),
        "correlation_id": str(uuid4()),
        "sequence_number": 0,
        "timestamp": "2026-01-01T00:00:00+00:00",
        "event_type": "never.registered",
        "source": "x",
        "payload": {},
        "metadata": {},
    }
    restored = default_registry.deserialize(data)
    assert isinstance(restored, GenericEvent)
    assert restored.event_type == "never.registered"
