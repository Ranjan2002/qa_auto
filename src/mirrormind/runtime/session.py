"""RuntimeSession and DualSession — runtime-owned session state.

Sessions are live, mutable objects (they hold browser handles and growing
result collections). Immutable snapshots are produced for reporting/metrics.
No global state: the Runtime owns every session instance.
"""

from __future__ import annotations

import time
from typing import Any
from uuid import UUID, uuid4

from .models import (
    DualSessionSnapshot,
    SessionRole,
    SessionSnapshot,
    TargetApplication,
)


class RuntimeSession:
    """State for a single application under test."""

    def __init__(
        self,
        target: TargetApplication,
        *,
        role: SessionRole | None = None,
        session_id: UUID | None = None,
    ) -> None:
        self.session_id: UUID = session_id or uuid4()
        self.target = target
        self.role: SessionRole = role or target.role
        self.started_at: float | None = None
        self.ended_at: float | None = None
        self.browser: Any = None
        self.test_plans: list[Any] = []
        self.execution_results: list[Any] = []
        self.observations: list[Any] = []
        self.coverage: float = 0.0
        self.metadata: dict[str, Any] = {}

    def mark_started(self) -> None:
        self.started_at = time.time()

    def mark_ended(self) -> None:
        self.ended_at = time.time()

    def add_test_plan(self, plan: Any) -> None:
        self.test_plans.append(plan)

    def add_test_plans(self, plans: list[Any]) -> None:
        self.test_plans.extend(plans)

    def add_execution_result(self, result: Any) -> None:
        self.execution_results.append(result)

    def add_observation(self, observation: Any) -> None:
        self.observations.append(observation)

    def snapshot(self) -> SessionSnapshot:
        return SessionSnapshot(
            session_id=self.session_id,
            target=self.target,
            role=self.role,
            started_at=self.started_at,
            ended_at=self.ended_at,
            test_plans=len(self.test_plans),
            execution_results=len(self.execution_results),
            observations=len(self.observations),
            coverage=self.coverage,
        )


class DualSession:
    """Pairs an Original session with an optional Clone session.

    Cross-application results (comparisons, bugs) live here. Comparison logic is
    intentionally NOT implemented — only the state is prepared.
    """

    def __init__(
        self,
        original: RuntimeSession,
        clone: RuntimeSession | None = None,
        *,
        dual_id: UUID | None = None,
    ) -> None:
        self.dual_id: UUID = dual_id or uuid4()
        self.original = original
        self.clone = clone
        self.created_at: float = time.time()
        self.comparison_reports: list[Any] = []
        self.bug_reports: list[Any] = []
        self.event_history: list[Any] = []
        self.metadata: dict[str, Any] = {}

    @property
    def is_dual(self) -> bool:
        return self.clone is not None

    def active_apps(self) -> list[tuple[RuntimeSession, SessionRole]]:
        apps: list[tuple[RuntimeSession, SessionRole]] = [(self.original, self.original.role)]
        if self.clone is not None:
            apps.append((self.clone, self.clone.role))
        return apps

    def mark_started(self) -> None:
        for session, _ in self.active_apps():
            session.mark_started()

    def mark_ended(self) -> None:
        for session, _ in self.active_apps():
            session.mark_ended()

    def add_comparison_report(self, report: Any) -> None:
        self.comparison_reports.append(report)

    def add_bug_report(self, report: Any) -> None:
        self.bug_reports.append(report)

    def snapshot(self) -> DualSessionSnapshot:
        return DualSessionSnapshot(
            dual_id=self.dual_id,
            original=self.original.snapshot(),
            clone=self.clone.snapshot() if self.clone is not None else None,
            comparison_reports=len(self.comparison_reports),
            bug_reports=len(self.bug_reports),
            is_dual=self.is_dual,
        )


__all__ = ["DualSession", "RuntimeSession"]
