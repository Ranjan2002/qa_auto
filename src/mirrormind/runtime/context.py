"""RuntimeContext — the immutable coordination object passed to stages/hooks."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any
from uuid import UUID

from .config import RuntimeConfig
from .hooks import HookManager
from .metrics import MetricsCollector
from .models import SessionRole
from .registry import ServiceRegistry
from .services import EventPublisher, ServiceKey
from .session import DualSession, RuntimeSession
from ..utils.logging import Logger


@dataclass(frozen=True)
class RuntimeContext:
    """Everything a stage or hook needs, without reaching back into the Runtime.

    Per-application invocations receive a derived context via :meth:`for_app`
    carrying the specific session and role, while sharing all other services.
    """

    runtime_id: UUID
    registry: ServiceRegistry
    config: RuntimeConfig
    metrics: MetricsCollector
    hooks: HookManager
    logger: Logger
    dual: DualSession
    event_bus: EventPublisher | None = None
    app: RuntimeSession | None = None
    role: SessionRole | None = None

    def for_app(self, app: RuntimeSession | None, role: SessionRole | None) -> RuntimeContext:
        return replace(self, app=app, role=role)

    # ------------------------------------------------------------------ services

    def resolve(self, key: str | ServiceKey) -> Any:
        return self.registry.resolve(key)

    def try_resolve(self, key: str | ServiceKey) -> Any | None:
        return self.registry.try_resolve(key)

    # ------------------------------------------------------------------ events

    def event_session_id(self) -> UUID:
        if self.app is not None:
            return self.app.session_id
        return self.dual.dual_id

    async def publish(self, event: Any) -> None:
        self.dual.event_history.append(event)
        if self.event_bus is not None:
            await self.event_bus.publish(event)


__all__ = ["RuntimeContext"]
