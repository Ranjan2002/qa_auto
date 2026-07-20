"""Runtime lifecycle and event-coordination tests."""

from __future__ import annotations

import pytest

from mirrormind.events import AsyncEventBus, BaseEvent
from mirrormind.runtime import LifecycleError, MirrorMindRuntime, RuntimeState
from tests._runtime_common import single


def _runtime(bus: AsyncEventBus | None = None) -> MirrorMindRuntime:
    return MirrorMindRuntime(setup_logging=False, event_bus=bus or AsyncEventBus())


async def test_initialize_start_stop() -> None:
    rt = _runtime()
    await rt.initialize()
    assert rt.state is RuntimeState.INITIALIZING
    await rt.start()
    await rt.stop()
    assert rt.state is RuntimeState.CANCELLED


async def test_pause_resume_lifecycle() -> None:
    rt = _runtime()
    await rt.initialize()
    await rt.pause()
    assert rt.state is RuntimeState.PAUSED
    await rt.resume()
    assert rt.state is RuntimeState.INITIALIZING


async def test_run_requires_start() -> None:
    rt = _runtime()
    dual = rt.create_session(single())
    with pytest.raises(LifecycleError):
        await rt.run(dual)


async def test_lifecycle_events_published() -> None:
    bus = AsyncEventBus()
    seen: list[str] = []
    bus.subscribe_all(lambda e: seen.append(e.event_type))
    rt = _runtime(bus)
    async with rt:
        dual = await rt.open_session(single())
        await rt.run(dual)
    assert "runtime.started" in seen
    assert "runtime.session_created" in seen
    assert "runtime.pipeline_started" in seen
    assert "runtime.pipeline_completed" in seen
    assert "runtime.stopped" in seen


async def test_context_manager_shuts_down() -> None:
    bus = AsyncEventBus()
    async with _runtime(bus) as rt:
        assert rt.state is RuntimeState.INITIALIZING
    assert bus.is_closed
