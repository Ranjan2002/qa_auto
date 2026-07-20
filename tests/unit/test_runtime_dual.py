"""Dual-session orchestration tests."""

from __future__ import annotations

from mirrormind.events import AsyncEventBus
from mirrormind.runtime import (
    MirrorMindRuntime,
    RuntimeConfig,
    SessionRole,
    ServiceKey,
)
from tests._runtime_common import RecordingRunner, clone, original, single


def _runtime(parallel: bool = True) -> MirrorMindRuntime:
    config = RuntimeConfig(parallelism={"parallel_sessions": parallel})
    return MirrorMindRuntime(config, setup_logging=False, event_bus=AsyncEventBus())


async def test_per_app_stage_runs_on_both_sessions() -> None:
    rt = _runtime()
    explorer = RecordingRunner()
    rt.register_service(ServiceKey.EXPLORER, explorer)
    async with rt:
        dual = await rt.open_session(original(), clone())
        await rt.run(dual)
    assert sorted(r.value for r in explorer.calls) == ["clone", "original"]


async def test_cross_app_stage_runs_once() -> None:
    rt = _runtime()
    comparator = RecordingRunner()
    rt.register_service(ServiceKey.COMPARATOR, comparator)
    async with rt:
        dual = await rt.open_session(original(), clone())
        await rt.run(dual)
    assert comparator.calls == [None]  # single cross-app invocation, no role


async def test_single_session_runs_per_app_once() -> None:
    rt = _runtime()
    explorer = RecordingRunner()
    comparator = RecordingRunner()
    rt.register_service(ServiceKey.EXPLORER, explorer)
    rt.register_service(ServiceKey.COMPARATOR, comparator)
    async with rt:
        dual = await rt.open_session(single())
        await rt.run(dual)
    assert explorer.calls == [SessionRole.SINGLE]
    assert comparator.calls == [None]


async def test_sequential_mode_also_runs_both() -> None:
    rt = _runtime(parallel=False)
    explorer = RecordingRunner()
    rt.register_service(ServiceKey.EXPLORER, explorer)
    async with rt:
        dual = await rt.open_session(original(), clone())
        await rt.run(dual)
    assert sorted(r.value for r in explorer.calls) == ["clone", "original"]


async def test_cross_app_stage_sees_both_sessions() -> None:
    rt = _runtime()
    seen: dict = {}

    async def comparator(context):
        seen["is_dual"] = context.dual.is_dual
        seen["has_clone"] = context.dual.clone is not None

    rt.register_service(ServiceKey.COMPARATOR, comparator)
    async with rt:
        dual = await rt.open_session(original(), clone())
        await rt.run(dual)
    assert seen == {"is_dual": True, "has_clone": True}
