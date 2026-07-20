"""MirrorMindRuntime — the operating system that coordinates all engines."""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from ..events import AsyncEventBus
from ..utils.logging import Logger, configure_logging, get_logger
from .config import RuntimeConfig
from .context import RuntimeContext
from .exceptions import LifecycleError, SessionError
from .hooks import HookManager
from .metrics import MetricsCollector
from .models import (
    PipelineResult,
    RuntimePaused,
    RuntimeResumed,
    RuntimeStarted,
    RuntimeStopped,
    SessionClosed,
    SessionCreated,
    SessionRole,
    TargetApplication,
)
from .orchestrator import Orchestrator
from .pipeline import Pipeline
from .registry import ServiceRegistry
from .scheduler import Scheduler
from .services import ServiceKey
from .session import DualSession, RuntimeSession
from .state_machine import RuntimeState, StateMachine


class MirrorMindRuntime:
    """Owns services, sessions and lifecycle; coordinates engines. Performs no QA."""

    def __init__(
        self,
        config: RuntimeConfig | None = None,
        *,
        registry: ServiceRegistry | None = None,
        event_bus: Any | None = None,
        logger: Logger | None = None,
        setup_logging: bool = True,
    ) -> None:
        self.runtime_id: UUID = uuid4()
        self._config = config or RuntimeConfig()
        if setup_logging:
            configure_logging(
                level=self._config.logging.level, json_logs=self._config.logging.json_logs
            )
        self._log = logger or get_logger("mirrormind.runtime", runtime_id=str(self.runtime_id))

        self._registry = registry or ServiceRegistry()
        self._event_bus = event_bus if event_bus is not None else AsyncEventBus()
        if not self._registry.has(ServiceKey.EVENT_BUS):
            self._registry.register(ServiceKey.EVENT_BUS, self._event_bus)

        self._metrics = MetricsCollector(logger=self._log)
        self._hooks = HookManager(logger=self._log)
        self._scheduler = Scheduler()
        self._state = StateMachine()
        self._orchestrator = Orchestrator(
            hooks=self._hooks, metrics=self._metrics, state_machine=self._state,
            config=self._config, logger=self._log,
        )
        self._sessions: dict[UUID, DualSession] = {}
        self._initialized = False
        self._started = False

    # ------------------------------------------------------------------ accessors

    @property
    def config(self) -> RuntimeConfig:
        return self._config

    @property
    def registry(self) -> ServiceRegistry:
        return self._registry

    @property
    def metrics(self) -> MetricsCollector:
        return self._metrics

    @property
    def hooks(self) -> HookManager:
        return self._hooks

    @property
    def scheduler(self) -> Scheduler:
        return self._scheduler

    @property
    def event_bus(self) -> Any:
        return self._event_bus

    @property
    def state(self) -> RuntimeState:
        return self._state.state

    @property
    def sessions(self) -> tuple[DualSession, ...]:
        return tuple(self._sessions.values())

    def register_service(
        self, key: str | ServiceKey, provider: Any, *, factory: bool = False, singleton: bool = True
    ) -> None:
        self._registry.register(key, provider, factory=factory, singleton=singleton)

    # ------------------------------------------------------------------ lifecycle

    async def initialize(self) -> None:
        if self._initialized:
            return
        self._state.transition(RuntimeState.INITIALIZING)
        self._initialized = True
        self._log.info("runtime.initialized")

    async def start(self) -> None:
        if not self._initialized:
            await self.initialize()
        self._started = True
        await self._publish(RuntimeStarted(session_id=self.runtime_id, payload={}))
        self._log.info("runtime.started")

    async def pause(self) -> None:
        self._state.pause()
        await self._publish(RuntimePaused(session_id=self.runtime_id, payload={}))
        self._log.info("runtime.paused")

    async def resume(self) -> None:
        self._state.resume()
        await self._publish(RuntimeResumed(session_id=self.runtime_id, payload={}))
        self._log.info("runtime.resumed")

    async def stop(self) -> None:
        if not self._state.is_terminal:
            self._state.transition(RuntimeState.CANCELLED)
        self._started = False
        await self._publish(RuntimeStopped(session_id=self.runtime_id, payload={}))
        self._log.info("runtime.stopped")

    async def flush(self) -> None:
        snapshot = self._metrics.snapshot()
        self._log.info("runtime.flushed", **snapshot.model_dump())

    async def cleanup(self) -> None:
        for dual in list(self._sessions.values()):
            await self.close_session(dual.dual_id)
        self._sessions.clear()

    async def shutdown(self) -> None:
        if self._started:
            await self.stop()
        await self.cleanup()
        # dispose() tears down every registered singleton, including the event bus.
        await self._registry.dispose()
        self._log.info("runtime.shutdown")

    # ------------------------------------------------------------------ sessions

    def create_session(
        self,
        original: TargetApplication,
        clone: TargetApplication | None = None,
    ) -> DualSession:
        original_role = original.role if original.role is not SessionRole.SINGLE else (
            SessionRole.ORIGINAL if clone is not None else SessionRole.SINGLE
        )
        original_session = RuntimeSession(original, role=original_role)
        clone_session = (
            RuntimeSession(clone, role=SessionRole.CLONE) if clone is not None else None
        )
        dual = DualSession(original_session, clone_session)
        self._sessions[dual.dual_id] = dual
        return dual

    async def open_session(
        self, original: TargetApplication, clone: TargetApplication | None = None
    ) -> DualSession:
        dual = self.create_session(original, clone)
        dual.mark_started()
        await self._publish(
            SessionCreated(session_id=dual.dual_id, payload={"is_dual": dual.is_dual})
        )
        return dual

    def get_session(self, dual_id: UUID) -> DualSession:
        dual = self._sessions.get(dual_id)
        if dual is None:
            raise SessionError(f"No session {dual_id}")
        return dual

    async def close_session(self, dual_id: UUID) -> None:
        dual = self._sessions.pop(dual_id, None)
        if dual is None:
            return
        dual.mark_ended()
        await self._publish(SessionClosed(session_id=dual.dual_id, payload={}))

    # ------------------------------------------------------------------ run

    def build_context(self, dual: DualSession) -> RuntimeContext:
        return RuntimeContext(
            runtime_id=self.runtime_id,
            registry=self._registry,
            config=self._config,
            metrics=self._metrics,
            hooks=self._hooks,
            logger=self._log,
            dual=dual,
            event_bus=self._event_bus,
        )

    async def run(self, dual: DualSession, *, pipeline: Pipeline | None = None) -> PipelineResult:
        if not self._started:
            raise LifecycleError("Runtime.start() must be called before run()")
        # Begin each run from a clean INITIALIZING state so a single runtime can
        # drive many sessions sequentially.
        self._state.reset(RuntimeState.INITIALIZING)
        pipeline = pipeline or Pipeline.default()
        context = self.build_context(dual)
        return await self._orchestrator.run(context, pipeline)

    # ------------------------------------------------------------------ helpers

    async def _publish(self, event: Any) -> None:
        if self._event_bus is not None:
            await self._event_bus.publish(event)

    async def __aenter__(self) -> MirrorMindRuntime:
        await self.start()
        return self

    async def __aexit__(self, *_exc: object) -> None:
        await self.shutdown()


__all__ = ["MirrorMindRuntime"]
