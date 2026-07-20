"""Event dispatch engine.

The dispatcher owns the mechanics of delivering one event to a set of
subscriptions: middleware onion, priority grouping, sync/async handler support
and per-handler exception isolation. It is intentionally free of subscription
bookkeeping (that is the bus's job), which keeps both testable in isolation.
"""

from __future__ import annotations

import asyncio
import inspect
from dataclasses import dataclass, field
from itertools import groupby
from uuid import UUID, uuid4

from .base import BaseEvent
from .exceptions import MiddlewareError
from .types import EventHandler, Middleware, NextMiddleware, Predicate
from ..utils.logging import Logger


@dataclass(eq=False)
class Subscription:
    """A single registration on the bus."""

    event_type: str
    handler: EventHandler
    priority: int = 0
    once: bool = False
    predicate: Predicate | None = None
    id: UUID = field(default_factory=uuid4)
    active: bool = True


@dataclass
class DispatchReport:
    """Outcome of dispatching one event."""

    matched: int = 0
    invoked: int = 0
    errors: int = 0
    fired_once: list[Subscription] = field(default_factory=list)


class EventDispatcher:
    """Delivers events to subscriptions with isolation and priority ordering."""

    def __init__(
        self,
        logger: Logger,
        *,
        error_handler: EventHandler | None = None,
    ) -> None:
        self._log = logger
        self._error_handler = error_handler

    async def dispatch(
        self,
        event: BaseEvent,
        subscriptions: list[Subscription],
        middlewares: list[Middleware],
    ) -> DispatchReport:
        report = DispatchReport(matched=len(subscriptions))

        async def terminal(current: BaseEvent) -> None:
            await self._deliver(current, subscriptions, report)

        chain: NextMiddleware = terminal
        for middleware in reversed(middlewares):
            chain = self._wrap(middleware, chain)

        try:
            await chain(event)
        except MiddlewareError:
            raise
        except Exception as exc:  # noqa: BLE001 - isolate middleware failures
            self._log.error(
                "event.middleware_error", event_type=event.event_type, error=str(exc)
            )
            raise MiddlewareError(str(exc)) from exc
        return report

    @staticmethod
    def _wrap(middleware: Middleware, nxt: NextMiddleware) -> NextMiddleware:
        async def call(event: BaseEvent) -> None:
            await middleware(event, nxt)

        return call

    async def _deliver(
        self, event: BaseEvent, subscriptions: list[Subscription], report: DispatchReport
    ) -> None:
        # Subscriptions arrive sorted by priority descending. Same-priority
        # handlers run concurrently; priority groups run sequentially so that
        # higher-priority side effects are guaranteed to complete first.
        for _priority, group in groupby(subscriptions, key=lambda s: s.priority):
            await asyncio.gather(
                *(self._invoke(sub, event, report) for sub in group)
            )

    async def _invoke(
        self, sub: Subscription, event: BaseEvent, report: DispatchReport
    ) -> None:
        if not sub.active:
            return
        if sub.predicate is not None:
            try:
                if not sub.predicate(event):
                    return
            except Exception as exc:  # noqa: BLE001 - a bad predicate must not crash
                self._log.error("event.predicate_error", subscription=str(sub.id), error=str(exc))
                report.errors += 1
                return
        try:
            result = sub.handler(event)
            if inspect.isawaitable(result):
                await result
            report.invoked += 1
            if sub.once:
                report.fired_once.append(sub)
        except Exception as exc:  # noqa: BLE001 - exception isolation is the point
            report.errors += 1
            self._log.error(
                "event.handler_error",
                subscription=str(sub.id),
                event_type=event.event_type,
                event_id=str(event.event_id),
                error=str(exc),
                error_type=type(exc).__name__,
            )
            await self._notify_error_handler(event)

    async def _notify_error_handler(self, event: BaseEvent) -> None:
        if self._error_handler is None:
            return
        try:
            result = self._error_handler(event)
            if inspect.isawaitable(result):
                await result
        except Exception as exc:  # noqa: BLE001 - error handler must never re-raise
            self._log.error("event.error_handler_failed", error=str(exc))


__all__ = ["DispatchReport", "EventDispatcher", "Subscription"]
