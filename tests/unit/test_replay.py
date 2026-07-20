"""Unit tests for the ReplayController."""

from __future__ import annotations

import asyncio
import time
from uuid import uuid4

import pytest

from mirrormind.events import BaseEvent, ReplayController, ReplayState
from tests._events_common import make_event


def _events(n: int) -> list[BaseEvent]:
    sid = uuid4()
    return [make_event(session_id=sid, source=f"e{i}").with_sequence(i) for i in range(n)]


async def test_full_replay_in_order() -> None:
    events = _events(6)
    seen: list[str] = []
    controller = ReplayController(events, lambda e: seen.append(e.source))
    await controller.start()
    assert seen == [f"e{i}" for i in range(6)]
    assert controller.state is ReplayState.COMPLETED
    assert controller.position == 6


async def test_manual_step() -> None:
    events = _events(3)
    seen: list[str] = []
    controller = ReplayController(events, lambda e: seen.append(e.source))

    e0 = await controller.step()
    assert e0 is events[0]
    assert controller.position == 1
    await controller.step()
    await controller.step()
    assert seen == ["e0", "e1", "e2"]
    assert controller.state is ReplayState.COMPLETED
    assert await controller.step() is None


async def test_seek_then_step() -> None:
    events = _events(5)
    seen: list[str] = []
    controller = ReplayController(events, lambda e: seen.append(e.source))
    controller.seek(3)
    await controller.step()
    assert seen == ["e3"]
    assert controller.position == 4


async def test_pause_and_resume() -> None:
    events = _events(10)
    seen: list[str] = []
    controller = ReplayController(
        events, lambda e: seen.append(e.source), fixed_delay=0.02, speed=1.0
    )
    task = asyncio.create_task(controller.start())
    await asyncio.sleep(0.03)
    controller.pause()
    await asyncio.sleep(0.05)
    checkpoint = controller.position
    await asyncio.sleep(0.05)
    assert controller.position == checkpoint  # frozen while paused
    assert controller.state is ReplayState.PAUSED

    controller.resume()
    await task
    assert controller.state is ReplayState.COMPLETED
    assert seen == [f"e{i}" for i in range(10)]


async def test_stop() -> None:
    events = _events(10)
    seen: list[str] = []
    controller = ReplayController(
        events, lambda e: seen.append(e.source), fixed_delay=0.02
    )
    task = asyncio.create_task(controller.start())
    await asyncio.sleep(0.03)
    await controller.stop()
    await task
    assert controller.state is ReplayState.STOPPED
    assert len(seen) < 10


async def test_speed_multiplier() -> None:
    events = _events(5)
    controller = ReplayController(
        events, lambda e: None, fixed_delay=0.05, speed=100.0
    )
    start = time.perf_counter()
    await controller.start()
    elapsed = time.perf_counter() - start
    # 4 gaps * 0.05 / 100 = 0.002s ideal; generous ceiling for scheduling noise.
    assert elapsed < 0.5
    assert controller.state is ReplayState.COMPLETED


async def test_callbacks() -> None:
    events = _events(3)
    indices: list[int] = []
    states: list[tuple[str, str]] = []
    completed = False

    def on_event(_e: BaseEvent, index: int) -> None:
        indices.append(index)

    def on_complete() -> None:
        nonlocal completed
        completed = True

    def on_state(old: ReplayState, new: ReplayState) -> None:
        states.append((old.value, new.value))

    controller = ReplayController(
        events,
        lambda e: None,
        on_event=on_event,
        on_complete=on_complete,
        on_state_change=on_state,
    )
    await controller.start()
    assert indices == [0, 1, 2]
    assert completed is True
    assert ("idle", "running") in states
    assert ("running", "completed") in states


def test_invalid_speed() -> None:
    with pytest.raises(ValueError):
        ReplayController(_events(1), lambda e: None, speed=0)
