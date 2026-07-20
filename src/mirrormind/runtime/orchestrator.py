"""Orchestrator — drives a pipeline across (dual) sessions with resilience."""

from __future__ import annotations

import asyncio
import time

from .config import ExecutionMode, RuntimeConfig
from .context import RuntimeContext
from .hooks import HookManager, HookType
from .metrics import MetricsCollector
from .models import (
    MetricsUpdated,
    PipelineCompleted,
    PipelineResult,
    PipelineStarted,
    PipelineStatus,
    StageCompleted,
    StageFailed,
    StageResult,
    StageScope,
    StageStarted,
    StageStatus,
)
from .pipeline import BaseStage, Pipeline
from .state_machine import RuntimeState, StateMachine
from ..utils.logging import Logger, get_logger


class Orchestrator:
    """Executes a pipeline: hooks, state transitions, events, retries, scope."""

    def __init__(
        self,
        *,
        hooks: HookManager,
        metrics: MetricsCollector,
        state_machine: StateMachine,
        config: RuntimeConfig,
        logger: Logger | None = None,
    ) -> None:
        self._hooks = hooks
        self._metrics = metrics
        self._sm = state_machine
        self._config = config
        self._log = logger or get_logger("mirrormind.runtime.orchestrator")

    async def run(self, context: RuntimeContext, pipeline: Pipeline) -> PipelineResult:
        started = time.perf_counter()
        results: list[StageResult] = []
        fail_fast = self._config.execution.mode is ExecutionMode.FAIL_FAST
        aborted = False

        await context.publish(self._event(context, PipelineStarted, stages=len(pipeline)))
        await self._hooks.trigger(HookType.BEFORE_SESSION, context)

        for stage in pipeline.stages:
            self._advance_state(stage)
            await context.publish(self._event(context, StageStarted, stage=stage.name))
            await self._hooks.trigger(HookType.BEFORE_STAGE, context, stage=stage.name)
            if stage.pre_hook is not None:
                await self._hooks.trigger(stage.pre_hook, context, stage=stage.name)

            stage_results = await self._run_stage(stage, context)
            results.extend(stage_results)

            if stage.post_hook is not None:
                await self._hooks.trigger(stage.post_hook, context, stage=stage.name)
            await self._hooks.trigger(HookType.AFTER_STAGE, context, stage=stage.name)

            failed = [r for r in stage_results if r.status is StageStatus.FAILED]
            if failed:
                self._metrics.increment("stages_failed")
                await context.publish(
                    self._event(context, StageFailed, stage=stage.name,
                                error=failed[0].error or "stage failed")
                )
                if fail_fast:
                    aborted = True
                    break
            else:
                self._metrics.increment("stages_completed")
                await context.publish(self._event(context, StageCompleted, stage=stage.name))

            await context.publish(
                self._event(context, MetricsUpdated, **self._metrics.snapshot().model_dump())
            )

        status = self._finalize(results, aborted=aborted)
        await self._hooks.trigger(HookType.AFTER_SESSION, context, status=status.value)
        duration = round(time.perf_counter() - started, 6)
        result = PipelineResult(status=status, stage_results=tuple(results), duration_seconds=duration)
        await context.publish(self._event(context, PipelineCompleted, status=status.value))
        self._metrics.increment("execution_time_seconds", duration)
        return result

    # ------------------------------------------------------------------ internals

    def _advance_state(self, stage: BaseStage) -> None:
        if stage.state is not None and stage.state is not self._sm.state:
            self._sm.transition(stage.state)

    def _finalize(self, results: list[StageResult], *, aborted: bool) -> PipelineStatus:
        has_failures = any(r.status is StageStatus.FAILED for r in results)
        if aborted or (has_failures and self._config.execution.mode is ExecutionMode.FAIL_FAST):
            self._sm.transition(RuntimeState.FAILED)
            return PipelineStatus.FAILED
        self._sm.transition(RuntimeState.COMPLETED)
        return PipelineStatus.PARTIAL if has_failures else PipelineStatus.COMPLETED

    async def _run_stage(self, stage: BaseStage, context: RuntimeContext) -> list[StageResult]:
        await stage.initialize(context)
        try:
            if stage.scope is StageScope.PER_APP:
                apps = context.dual.active_apps()
                contexts = [context.for_app(session, role) for session, role in apps]
                if self._config.parallelism.parallel_sessions and len(contexts) > 1:
                    return await self._run_parallel(stage, contexts)
                return [await self._resilient(stage, ctx) for ctx in contexts]
            # CROSS_APP / GLOBAL: run once with access to both sessions.
            return [await self._resilient(stage, context.for_app(None, None))]
        finally:
            await stage.cleanup(context)

    async def _run_parallel(
        self, stage: BaseStage, contexts: list[RuntimeContext]
    ) -> list[StageResult]:
        # Synchronize both sessions: run concurrently, gather all results.
        return list(await asyncio.gather(*(self._resilient(stage, ctx) for ctx in contexts)))

    async def _resilient(self, stage: BaseStage, context: RuntimeContext) -> StageResult:
        retries = self._config.retries
        last_error: Exception | None = None
        delay = retries.initial_delay_s

        for attempt in range(1, retries.max_attempts + 1):
            try:
                result = await stage.execute(context)
                if attempt > 1:
                    self._metrics.increment("recovery_count")
                    return result.model_copy(update={"attempts": attempt})
                return result
            except Exception as exc:  # noqa: BLE001 - one engine must not crash the runtime
                last_error = exc
                self._log.warning(
                    "runtime.stage_error", stage=stage.name, attempt=attempt,
                    role=context.role.value if context.role else None, error=str(exc),
                )
                if attempt < retries.max_attempts:
                    self._metrics.increment("retry_count")
                    await asyncio.sleep(min(delay, retries.max_delay_s))
                    delay *= retries.backoff_factor

        message = str(last_error) if last_error else "unknown error"
        return StageResult(
            stage_name=stage.name,
            scope=stage.scope,
            role=context.role,
            status=StageStatus.FAILED,
            attempts=retries.max_attempts,
            error=message,
        )

    def _event(self, context: RuntimeContext, event_cls: type, **payload: object):  # type: ignore[type-arg]
        return event_cls(session_id=context.event_session_id(), payload=payload)


__all__ = ["Orchestrator"]
