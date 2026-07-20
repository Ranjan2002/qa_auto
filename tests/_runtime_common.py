"""Shared helpers for Runtime tests."""

from __future__ import annotations

import time
from typing import Any

from mirrormind.runtime import (
    BaseStage,
    RuntimeContext,
    SessionRole,
    StageResult,
    StageScope,
    StageStatus,
    TargetApplication,
)


def original(url: str = "https://original.test") -> TargetApplication:
    return TargetApplication(name="original", url=url, role=SessionRole.ORIGINAL)


def clone(url: str = "https://clone.test") -> TargetApplication:
    return TargetApplication(name="clone", url=url, role=SessionRole.CLONE)


def single(url: str = "https://app.test") -> TargetApplication:
    return TargetApplication(name="app", url=url, role=SessionRole.SINGLE)


class RecordingRunner:
    """A StageRunner that records invocations and can fail N times first."""

    def __init__(self, *, fail_times: int = 0, sleep: float = 0.0) -> None:
        self.calls: list[SessionRole | None] = []
        self._fail = fail_times
        self._sleep = sleep

    async def run(self, context: RuntimeContext) -> dict[str, Any]:
        self.calls.append(context.role)
        if self._sleep:
            time.sleep(self._sleep)
        if self._fail > 0:
            self._fail -= 1
            raise RuntimeError("transient failure")
        return {"role": context.role.value if context.role else "cross"}


class TrackingStage(BaseStage):
    """A stage with no service dependency that records its own lifecycle."""

    name = "custom"
    scope = StageScope.GLOBAL

    def __init__(self) -> None:
        self.events: list[str] = []

    async def initialize(self, context: RuntimeContext) -> None:
        self.events.append("initialize")

    async def execute(self, context: RuntimeContext) -> StageResult:
        self.events.append("execute")
        return StageResult(
            stage_name=self.name, scope=self.scope, role=context.role,
            status=StageStatus.COMPLETED, attempts=1, output={"custom": True},
        )

    async def cleanup(self, context: RuntimeContext) -> None:
        self.events.append("cleanup")
