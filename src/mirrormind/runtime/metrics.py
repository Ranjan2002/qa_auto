"""Runtime metrics collection."""

from __future__ import annotations

import resource
import sys
import time
from dataclasses import dataclass, fields

from .models import MetricsSnapshot
from ..utils.logging import Logger, get_logger


@dataclass
class _MetricsState:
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


_INT_FLOAT_FIELDS = frozenset(f.name for f in fields(_MetricsState))


class MetricsCollector:
    """Thread-of-control-safe (single event loop) metrics accumulator."""

    def __init__(self, *, logger: Logger | None = None) -> None:
        self._state = _MetricsState()
        self._log = logger or get_logger("mirrormind.runtime.metrics")

    def increment(self, field: str, by: int | float = 1) -> None:
        self._require(field)
        setattr(self._state, field, getattr(self._state, field) + by)

    def set(self, field: str, value: int | float) -> None:
        self._require(field)
        setattr(self._state, field, value)

    def get(self, field: str) -> int | float:
        self._require(field)
        return getattr(self._state, field)

    def _require(self, field: str) -> None:
        if field not in _INT_FLOAT_FIELDS:
            raise KeyError(f"unknown metric field: {field!r}")

    def observe_system(self) -> None:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        max_rss = usage.ru_maxrss
        # ru_maxrss is bytes on macOS, kilobytes on Linux.
        divisor = 1024 * 1024 if sys.platform == "darwin" else 1024
        self._state.memory_mb = round(max_rss / divisor, 3)
        self._state.cpu_seconds = round(time.process_time(), 3)

    def snapshot(self) -> MetricsSnapshot:
        self.observe_system()
        return MetricsSnapshot(**{name: getattr(self._state, name) for name in _INT_FLOAT_FIELDS})

    def reset(self) -> None:
        self._state = _MetricsState()


__all__ = ["MetricsCollector"]
