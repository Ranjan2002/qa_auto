"""Pipeline-orchestration tests."""

from __future__ import annotations

from mirrormind.events import AsyncEventBus
from mirrormind.runtime import (
    ExecutionMode,
    MirrorMindRuntime,
    Pipeline,
    PipelineStatus,
    RuntimeConfig,
    ServiceKey,
    StageStatus,
)
from tests._runtime_common import RecordingRunner, TrackingStage, single


def _runtime(config: RuntimeConfig | None = None) -> MirrorMindRuntime:
    return MirrorMindRuntime(config, setup_logging=False, event_bus=AsyncEventBus())


async def test_default_pipeline_has_all_stages() -> None:
    assert len(Pipeline.default()) == 9


async def test_registered_runners_complete_others_skip() -> None:
    rt = _runtime()
    rt.register_service(ServiceKey.EXPLORER, RecordingRunner())
    rt.register_service(ServiceKey.REPORTER, RecordingRunner())
    async with rt:
        dual = await rt.open_session(single())
        result = await rt.run(dual)
    by_name = {r.stage_name: r for r in result.stage_results}
    assert by_name["explorer"].status is StageStatus.COMPLETED
    assert by_name["reporting"].status is StageStatus.COMPLETED
    assert by_name["strategy"].status is StageStatus.SKIPPED
    assert result.status is PipelineStatus.COMPLETED


async def test_custom_stage_requires_no_runtime_change() -> None:
    rt = _runtime()
    stage = TrackingStage()
    pipeline = Pipeline([stage])
    async with rt:
        dual = await rt.open_session(single())
        result = await rt.run(dual, pipeline=pipeline)
    assert stage.events == ["initialize", "execute", "cleanup"]
    assert result.stage_results[0].status is StageStatus.COMPLETED


async def test_continue_on_error_keeps_going() -> None:
    rt = _runtime(RuntimeConfig(execution={"mode": ExecutionMode.CONTINUE_ON_ERROR}))
    rt.register_service(ServiceKey.EXPLORER, RecordingRunner(fail_times=99))
    reporter = RecordingRunner()
    rt.register_service(ServiceKey.REPORTER, reporter)
    async with rt:
        dual = await rt.open_session(single())
        result = await rt.run(dual)
    by_name = {r.stage_name: r for r in result.stage_results}
    assert by_name["explorer"].status is StageStatus.FAILED
    assert reporter.calls  # reporting still ran despite earlier failure
    assert result.status is PipelineStatus.PARTIAL


async def test_fail_fast_stops_pipeline() -> None:
    rt = _runtime(RuntimeConfig(execution={"mode": ExecutionMode.FAIL_FAST}))
    rt.register_service(ServiceKey.EXPLORER, RecordingRunner(fail_times=99))
    reporter = RecordingRunner()
    rt.register_service(ServiceKey.REPORTER, reporter)
    async with rt:
        dual = await rt.open_session(single())
        result = await rt.run(dual)
    assert result.status is PipelineStatus.FAILED
    assert reporter.calls == []  # never reached


async def test_retry_then_recovery() -> None:
    rt = _runtime(RuntimeConfig(retries={"max_attempts": 3, "initial_delay_s": 0.0}))
    runner = RecordingRunner(fail_times=1)  # fails once, then succeeds
    rt.register_service(ServiceKey.EXPLORER, runner)
    async with rt:
        dual = await rt.open_session(single())
        result = await rt.run(dual)
    explorer = next(r for r in result.stage_results if r.stage_name == "explorer")
    assert explorer.status is StageStatus.COMPLETED
    assert explorer.attempts == 2
    assert rt.metrics.get("recovery_count") == 1
    assert rt.metrics.get("retry_count") == 1


async def test_add_and_remove_stage() -> None:
    pipeline = Pipeline.default()
    original_len = len(pipeline)
    assert pipeline.remove_stage("bug") is True
    assert len(pipeline) == original_len - 1
    pipeline.add_stage(TrackingStage())
    assert len(pipeline) == original_len
