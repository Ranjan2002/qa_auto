"""The execution pipeline and its pluggable stages.

Stages are decoupled from concrete engines: each declares the ServiceKey it
needs; at run time it resolves an injected StageRunner and invokes it. A stage
whose runner is not registered is skipped (or fails, per fail-fast mode). Adding
a new stage requires no Runtime changes — just a BaseStage subclass.
"""

from __future__ import annotations

import time
from abc import ABC
from collections.abc import Mapping
from typing import Any, ClassVar

from .context import RuntimeContext
from .exceptions import PipelineError
from .hooks import HookType
from .models import StageResult, StageScope, StageStatus
from .services import ServiceKey, invoke_runner
from .state_machine import RuntimeState


def _as_output(value: Any) -> Mapping[str, Any]:
    if value is None:
        return {}
    if isinstance(value, Mapping):
        return dict(value)
    return {"value": str(value)}


class BaseStage(ABC):
    """A pluggable pipeline stage.

    The default ``execute`` resolves the stage's runner and invokes it. Subclasses
    typically only set the class attributes; they may override the lifecycle
    hooks for custom setup/teardown.
    """

    name: ClassVar[str] = "stage"
    service_key: ClassVar[ServiceKey | None] = None
    scope: ClassVar[StageScope] = StageScope.PER_APP
    state: ClassVar[RuntimeState | None] = None
    pre_hook: ClassVar[HookType | None] = None
    post_hook: ClassVar[HookType | None] = None
    required: ClassVar[bool] = False

    async def initialize(self, context: RuntimeContext) -> None:
        """Optional one-time setup before the stage runs across scope."""

    async def cleanup(self, context: RuntimeContext) -> None:
        """Optional teardown after the stage completes across scope."""

    async def execute(self, context: RuntimeContext) -> StageResult:
        start = time.perf_counter()
        runner = context.try_resolve(self.service_key) if self.service_key else None

        if runner is None:
            reason = "no runner registered"
            if self.required:
                raise PipelineError(f"required stage {self.name!r} has {reason}")
            return StageResult(
                stage_name=self.name,
                scope=self.scope,
                role=context.role,
                status=StageStatus.SKIPPED,
                duration_seconds=round(time.perf_counter() - start, 6),
                skipped_reason=reason,
            )

        output = await invoke_runner(runner, context)
        return StageResult(
            stage_name=self.name,
            scope=self.scope,
            role=context.role,
            status=StageStatus.COMPLETED,
            duration_seconds=round(time.perf_counter() - start, 6),
            attempts=1,
            output=_as_output(output),
        )


class ExplorerStage(BaseStage):
    name = "explorer"
    service_key = ServiceKey.EXPLORER
    scope = StageScope.PER_APP
    state = RuntimeState.EXPLORING


class StrategyStage(BaseStage):
    name = "strategy"
    service_key = ServiceKey.STRATEGY
    scope = StageScope.PER_APP
    state = RuntimeState.PLANNING


class ExecutionStage(BaseStage):
    name = "execution"
    service_key = ServiceKey.EXECUTION
    scope = StageScope.PER_APP
    state = RuntimeState.EXECUTING
    pre_hook = HookType.BEFORE_EXECUTION
    post_hook = HookType.AFTER_EXECUTION


class ObservationStage(BaseStage):
    name = "observation"
    service_key = ServiceKey.OBSERVATION
    scope = StageScope.PER_APP
    state = RuntimeState.OBSERVING


class ComparisonStage(BaseStage):
    name = "comparison"
    service_key = ServiceKey.COMPARATOR
    scope = StageScope.CROSS_APP
    state = RuntimeState.COMPARING
    pre_hook = HookType.BEFORE_COMPARISON
    post_hook = HookType.AFTER_COMPARISON


class DifferenceStage(BaseStage):
    name = "difference"
    service_key = ServiceKey.DIFFERENCE
    scope = StageScope.CROSS_APP
    state = RuntimeState.COMPARING


class ValidationStage(BaseStage):
    name = "validation"
    service_key = ServiceKey.VALIDATION
    scope = StageScope.CROSS_APP
    state = RuntimeState.VALIDATING


class BugStage(BaseStage):
    name = "bug"
    service_key = ServiceKey.BUG
    scope = StageScope.CROSS_APP
    state = RuntimeState.VALIDATING


class ReportingStage(BaseStage):
    name = "reporting"
    service_key = ServiceKey.REPORTER
    scope = StageScope.CROSS_APP
    state = RuntimeState.REPORTING
    pre_hook = HookType.BEFORE_REPORT
    post_hook = HookType.AFTER_REPORT


class Pipeline:
    """An ordered, pluggable collection of stages."""

    def __init__(self, stages: list[BaseStage]) -> None:
        self._stages = list(stages)

    @classmethod
    def default(cls) -> Pipeline:
        return cls(
            [
                ExplorerStage(),
                StrategyStage(),
                ExecutionStage(),
                ObservationStage(),
                ComparisonStage(),
                DifferenceStage(),
                ValidationStage(),
                BugStage(),
                ReportingStage(),
            ]
        )

    @property
    def stages(self) -> tuple[BaseStage, ...]:
        return tuple(self._stages)

    def add_stage(self, stage: BaseStage, *, index: int | None = None) -> None:
        if index is None:
            self._stages.append(stage)
        else:
            self._stages.insert(index, stage)

    def remove_stage(self, name: str) -> bool:
        for stage in list(self._stages):
            if stage.name == name:
                self._stages.remove(stage)
                return True
        return False

    def __len__(self) -> int:
        return len(self._stages)


__all__ = [
    "BaseStage",
    "BugStage",
    "ComparisonStage",
    "DifferenceStage",
    "ExecutionStage",
    "ExplorerStage",
    "ObservationStage",
    "Pipeline",
    "ReportingStage",
    "StrategyStage",
    "ValidationStage",
]
