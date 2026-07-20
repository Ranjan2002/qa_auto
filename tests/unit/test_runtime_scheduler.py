"""Scheduler / queueing-strategy tests."""

from __future__ import annotations

from mirrormind.runtime import (
    CoverageBasedStrategy,
    FIFOStrategy,
    PriorityStrategy,
    RiskBasedStrategy,
    Scheduler,
    Task,
)


def _drain_names(scheduler: Scheduler) -> list[str]:
    names: list[str] = []
    while not scheduler.is_empty:
        task = scheduler.next()
        assert task is not None
        names.append(task.name)
    return names


def test_fifo_order() -> None:
    s = Scheduler(FIFOStrategy())
    for name in ("a", "b", "c"):
        s.schedule(Task(name=name))
    assert _drain_names(s) == ["a", "b", "c"]


def test_priority_order() -> None:
    s = Scheduler(PriorityStrategy())
    s.schedule(Task(name="low", priority=0))
    s.schedule(Task(name="high", priority=30))
    s.schedule(Task(name="mid", priority=10))
    assert _drain_names(s) == ["high", "mid", "low"]


def test_priority_tie_break_is_fifo() -> None:
    s = Scheduler(PriorityStrategy())
    s.schedule(Task(name="first", priority=10))
    s.schedule(Task(name="second", priority=10))
    assert _drain_names(s) == ["first", "second"]


def test_risk_based_order() -> None:
    s = Scheduler(RiskBasedStrategy())
    s.schedule(Task(name="low", risk=0.1))
    s.schedule(Task(name="high", risk=0.9))
    s.schedule(Task(name="mid", risk=0.5))
    assert _drain_names(s) == ["high", "mid", "low"]


def test_coverage_based_order() -> None:
    s = Scheduler(CoverageBasedStrategy())
    s.schedule(Task(name="a", coverage_gain=0.2))
    s.schedule(Task(name="b", coverage_gain=0.8))
    assert _drain_names(s) == ["b", "a"]


def test_set_strategy_preserves_pending() -> None:
    s = Scheduler(FIFOStrategy())
    s.schedule(Task(name="a", priority=0))
    s.schedule(Task(name="b", priority=30))
    s.set_strategy(PriorityStrategy())
    assert _drain_names(s) == ["b", "a"]


def test_empty_scheduler() -> None:
    s = Scheduler()
    assert s.is_empty
    assert s.next() is None
    assert len(s) == 0
