"""The immutable base event.

Every event in MirrorMind inherits :class:`BaseEvent`. Events are frozen
Pydantic v2 models: once constructed they cannot be mutated; derivations
(sequence stamping, causal linking) return new instances via ``model_copy``.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, ClassVar, Self
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator


def _utc_now() -> datetime:
    return datetime.now(UTC)


class BaseEvent(BaseModel):
    """Immutable, self-describing event with full causal metadata."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # Canonical wire name; subclasses may override. Not a model field.
    EVENT_TYPE: ClassVar[str | None] = None

    event_id: UUID = Field(default_factory=uuid4)
    session_id: UUID
    correlation_id: UUID = Field(default_factory=uuid4)
    causation_id: UUID | None = None
    sequence_number: int = Field(default=0, ge=0)
    timestamp: datetime = Field(default_factory=_utc_now)
    event_type: str = ""
    source: str = ""
    payload: Mapping[str, Any] = Field(default_factory=dict)
    metadata: Mapping[str, Any] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def _default_event_type(cls, data: Any) -> Any:
        if isinstance(data, dict) and not data.get("event_type"):
            return {**data, "event_type": cls.default_event_type()}
        return data

    @classmethod
    def default_event_type(cls) -> str:
        """The canonical wire name for this event class."""
        return cls.EVENT_TYPE or cls.__name__

    # ------------------------------------------------------------------ derivations

    def with_sequence(self, sequence_number: int) -> Self:
        """Return a copy stamped with ``sequence_number``."""
        return self.model_copy(update={"sequence_number": sequence_number})

    def with_metadata(self, **metadata: Any) -> Self:
        """Return a copy with ``metadata`` merged in."""
        merged = {**self.metadata, **metadata}
        return self.model_copy(update={"metadata": merged})

    def caused_by(self, parent: BaseEvent) -> Self:
        """Return a copy causally linked to ``parent`` (shared correlation)."""
        return self.model_copy(
            update={
                "correlation_id": parent.correlation_id,
                "causation_id": parent.event_id,
            }
        )

    # ------------------------------------------------------------------ serialization

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")

    def to_json(self) -> str:
        return self.model_dump_json()


__all__ = ["BaseEvent"]
