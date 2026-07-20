"""Runtime data models, enums, and runtime event types."""

from __future__ import annotations

from collections.abc import Mapping
from enum import IntEnum, StrEnum
from typing import Any, ClassVar
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from ..events import BaseEvent, register_event


class SessionRole(StrEnum):
    ORIGINAL = "original"
    CLONE = "clone"
    SINGLE = "single"


class StageScope(StrEnum):
    PER_APP = "per_app"
    CROSS_APP = "cross_app"
    GLOBAL = "global"


class StageStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    FAILED = "failed"


class PipelineStatus(StrEnum):
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


class TaskPriority(IntEnum):
    LOW = 0
    NORMAL = 10
    HIGH = 20
    CRITICAL = 30


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class TargetApplication(_Frozen):
    name: str
    url: str
    role: SessionRole = SessionRole.SINGLE


class StageResult(_Frozen):
    stage_name: str
    scope: StageScope
    role: SessionRole | None = None
    status: StageStatus
    duration_seconds: float = 0.0
    attempts: int = 0
    output: Mapping[str, Any] = Field(default_factory=dict)
    error: str | None = None
    skipped_reason: str | None = None


class PipelineResult(_Frozen):
    pipeline_id: UUID = Field(default_factory=uuid4)
    status: PipelineStatus
    stage_results: tuple[StageResult, ...] = ()
    duration_seconds: float = 0.0

    @property
    def failed_stages(self) -> tuple[str, ...]:
        return tuple(r.stage_name for r in self.stage_results if r.status is StageStatus.FAILED)

    @property
    def completed_stages(self) -> tuple[str, ...]:
        return tuple(r.stage_name for r in self.stage_results if r.status is StageStatus.COMPLETED)


class MetricsSnapshot(_Frozen):
    pages_explored: int = 0
    components_found: int = 0
    strategies_generated: int = 0
    plans_executed: int = 0
    actions_executed: int = 0
    execution_time_seconds: float = 0.0
    retry_count: int = 0
    recovery_count: int = 0
    observations_captured: int = 0
    comparisons_performed: int = 0
    differences_found: int = 0
    confirmed_bugs: int = 0
    coverage: float = 0.0
    stages_completed: int = 0
    stages_failed: int = 0
    memory_mb: float = 0.0
    cpu_seconds: float = 0.0


class SessionSnapshot(_Frozen):
    session_id: UUID
    target: TargetApplication
    role: SessionRole
    started_at: float | None = None
    ended_at: float | None = None
    test_plans: int = 0
    execution_results: int = 0
    observations: int = 0
    coverage: float = 0.0


class DualSessionSnapshot(_Frozen):
    dual_id: UUID
    original: SessionSnapshot
    clone: SessionSnapshot | None = None
    comparison_reports: int = 0
    bug_reports: int = 0
    is_dual: bool = False


class Task(_Frozen):
    task_id: UUID = Field(default_factory=uuid4)
    name: str = ""
    priority: int = TaskPriority.NORMAL
    risk: float = Field(default=0.0, ge=0.0, le=1.0)
    coverage_gain: float = Field(default=0.0, ge=0.0, le=1.0)
    sequence: int = 0
    payload: Mapping[str, Any] = Field(default_factory=dict)


# --------------------------------------------------------------------------- events


class RuntimeEvent(BaseEvent):
    """Base class for runtime lifecycle/coordination events."""

    source: str = "mirrormind.runtime"


@register_event
class RuntimeStarted(RuntimeEvent):
    EVENT_TYPE: ClassVar[str] = "runtime.started"


@register_event
class RuntimeStopped(RuntimeEvent):
    EVENT_TYPE: ClassVar[str] = "runtime.stopped"


@register_event
class RuntimePaused(RuntimeEvent):
    EVENT_TYPE: ClassVar[str] = "runtime.paused"


@register_event
class RuntimeResumed(RuntimeEvent):
    EVENT_TYPE: ClassVar[str] = "runtime.resumed"


@register_event
class SessionCreated(RuntimeEvent):
    EVENT_TYPE: ClassVar[str] = "runtime.session_created"


@register_event
class SessionClosed(RuntimeEvent):
    EVENT_TYPE: ClassVar[str] = "runtime.session_closed"


@register_event
class PipelineStarted(RuntimeEvent):
    EVENT_TYPE: ClassVar[str] = "runtime.pipeline_started"


@register_event
class PipelineCompleted(RuntimeEvent):
    EVENT_TYPE: ClassVar[str] = "runtime.pipeline_completed"


@register_event
class StageStarted(RuntimeEvent):
    EVENT_TYPE: ClassVar[str] = "runtime.stage_started"


@register_event
class StageCompleted(RuntimeEvent):
    EVENT_TYPE: ClassVar[str] = "runtime.stage_completed"


@register_event
class StageFailed(RuntimeEvent):
    EVENT_TYPE: ClassVar[str] = "runtime.stage_failed"


@register_event
class MetricsUpdated(RuntimeEvent):
    EVENT_TYPE: ClassVar[str] = "runtime.metrics_updated"


__all__ = [
    "DualSessionSnapshot",
    "MetricsSnapshot",
    "MetricsUpdated",
    "PipelineCompleted",
    "PipelineResult",
    "PipelineStarted",
    "PipelineStatus",
    "RuntimeEvent",
    "RuntimePaused",
    "RuntimeResumed",
    "RuntimeStarted",
    "RuntimeStopped",
    "SessionClosed",
    "SessionCreated",
    "SessionRole",
    "SessionSnapshot",
    "StageCompleted",
    "StageFailed",
    "StageResult",
    "StageScope",
    "StageStarted",
    "StageStatus",
    "Task",
    "TaskPriority",
    "TargetApplication",
]
