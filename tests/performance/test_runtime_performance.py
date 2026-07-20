"""Runtime performance tests."""

from __future__ import annotations

import time

from mirrormind.events import AsyncEventBus
from mirrormind.runtime import (
    MirrorMindRuntime,
    PriorityStrategy,
    Scheduler,
    ServiceKey,
    Task,
)
from tests._runtime_common import RecordingRunner, clone, original


async def test_many_pipeline_runs_are_fast() -> None:
    rt = MirrorMindRuntime(setup_logging=False, event_bus=AsyncEventBus())
    rt.register_service(ServiceKey.EXPLORER, RecordingRunner())
    rt.register_service(ServiceKey.STRATEGY, RecordingRunner())
    async with rt:
        start = time.perf_counter()
        for _ in range(50):
            dual = await rt.open_session(original(), clone())
            await rt.run(dual)
            await rt.close_session(dual.dual_id)
        elapsed = time.perf_counter() - start
    assert elapsed < 5.0


def test_scheduler_throughput() -> None:
    s = Scheduler(PriorityStrategy())
    start = time.perf_counter()
    for i in range(10_000):
        s.schedule(Task(name=f"t{i}", priority=i % 30))
    drained = 0
    while not s.is_empty:
        s.next()
        drained += 1
    elapsed = time.perf_counter() - start
    assert drained == 10_000
    assert elapsed < 2.0
