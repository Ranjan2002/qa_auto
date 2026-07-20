"""Task scheduler with pluggable queueing strategies."""

from __future__ import annotations

import heapq
from abc import ABC, abstractmethod
from collections import deque
from typing import ClassVar

from .models import Task


class SchedulingStrategy(ABC):
    """Interface for task ordering. Future AI schedulers implement this."""

    name: ClassVar[str] = "strategy"

    @abstractmethod
    def push(self, task: Task) -> None: ...

    @abstractmethod
    def pop(self) -> Task | None: ...

    @abstractmethod
    def peek(self) -> Task | None: ...

    @abstractmethod
    def __len__(self) -> int: ...

    def drain(self) -> list[Task]:
        items: list[Task] = []
        while True:
            task = self.pop()
            if task is None:
                break
            items.append(task)
        return items


class FIFOStrategy(SchedulingStrategy):
    name = "fifo"

    def __init__(self) -> None:
        self._queue: deque[Task] = deque()

    def push(self, task: Task) -> None:
        self._queue.append(task)

    def pop(self) -> Task | None:
        return self._queue.popleft() if self._queue else None

    def peek(self) -> Task | None:
        return self._queue[0] if self._queue else None

    def __len__(self) -> int:
        return len(self._queue)


class _HeapStrategy(SchedulingStrategy):
    """Base for max-first heaps keyed by a task attribute."""

    def __init__(self) -> None:
        self._heap: list[tuple[float, int, Task]] = []

    def _key(self, task: Task) -> float:
        raise NotImplementedError

    def push(self, task: Task) -> None:
        # Negate for a max-heap; sequence breaks ties FIFO.
        heapq.heappush(self._heap, (-self._key(task), task.sequence, task))

    def pop(self) -> Task | None:
        return heapq.heappop(self._heap)[2] if self._heap else None

    def peek(self) -> Task | None:
        return self._heap[0][2] if self._heap else None

    def __len__(self) -> int:
        return len(self._heap)


class PriorityStrategy(_HeapStrategy):
    name = "priority"

    def _key(self, task: Task) -> float:
        return float(task.priority)


class RiskBasedStrategy(_HeapStrategy):
    name = "risk"

    def _key(self, task: Task) -> float:
        return task.risk


class CoverageBasedStrategy(_HeapStrategy):
    name = "coverage"

    def _key(self, task: Task) -> float:
        return task.coverage_gain


class Scheduler:
    """Maintains a task queue under a swappable strategy."""

    def __init__(self, strategy: SchedulingStrategy | None = None) -> None:
        # Explicit None check: an empty strategy is falsy (len == 0), so `or`
        # would silently discard a provided strategy.
        self._strategy = strategy if strategy is not None else FIFOStrategy()
        self._seq = 0

    @property
    def strategy(self) -> SchedulingStrategy:
        return self._strategy

    def set_strategy(self, strategy: SchedulingStrategy) -> None:
        """Swap the queueing strategy, preserving pending tasks."""
        pending = self._strategy.drain()
        self._strategy = strategy
        for task in pending:
            self._strategy.push(task)

    def schedule(self, task: Task) -> Task:
        stamped = task.model_copy(update={"sequence": self._seq})
        self._seq += 1
        self._strategy.push(stamped)
        return stamped

    def next(self) -> Task | None:
        return self._strategy.pop()

    def peek(self) -> Task | None:
        return self._strategy.peek()

    @property
    def is_empty(self) -> bool:
        return len(self._strategy) == 0

    def __len__(self) -> int:
        return len(self._strategy)


__all__ = [
    "CoverageBasedStrategy",
    "FIFOStrategy",
    "PriorityStrategy",
    "RiskBasedStrategy",
    "Scheduler",
    "SchedulingStrategy",
]
