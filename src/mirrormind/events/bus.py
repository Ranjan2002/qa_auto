"""Async, in-process event bus — the backbone of MirrorMind.

Supports publish / publish_many, priority + wildcard subscriptions, one-shot
subscriptions, onion middleware, per-handler exception isolation, metrics and
structured logging. Sequence numbers are stamped monotonically so downstream
recorders and stores get a total order for free.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass, field
from itertools import count
from typing import Any

from .base import BaseEvent
from .dispatcher import EventDispatcher, Subscription
from .exceptions import EventBusError, SubscriptionError
from .types import WILDCARD, EventHandler, Middleware, Predicate
from ..utils.logging import Logger, get_logger


@dataclass
class EventBusMetrics:
    """Counters describing bus activity."""

    published: int = 0
    dispatched: int = 0
    handler_errors: int = 0
    middleware_errors: int = 0
    active_subscriptions: int = 0
    by_type: dict[str, int] = field(default_factory=lambda: defaultdict(int))

    def snapshot(self) -> dict[str, Any]:
        return {
            "published": self.published,
            "dispatched": self.dispatched,
            "handler_errors": self.handler_errors,
            "middleware_errors": self.middleware_errors,
            "active_subscriptions": self.active_subscriptions,
            "by_type": dict(self.by_type),
        }


def _resolve_event_type(event_type: str | type[BaseEvent]) -> str:
    if isinstance(event_type, type) and issubclass(event_type, BaseEvent):
        return event_type.default_event_type()
    return str(event_type)


class AsyncEventBus:
    """An asyncio-native publish/subscribe event bus."""

    def __init__(
        self,
        *,
        logger: Logger | None = None,
        error_handler: EventHandler | None = None,
        stamp_sequence: bool = True,
    ) -> None:
        self._log = logger or get_logger("mirrormind.events.bus")
        self._dispatcher = EventDispatcher(self._log, error_handler=error_handler)
        self._subscriptions: dict[str, list[Subscription]] = defaultdict(list)
        self._by_id: dict[str, Subscription] = {}
        self._middlewares: list[Middleware] = []
        self._metrics = EventBusMetrics()
        self._counter = count(1)
        self._stamp_sequence = stamp_sequence
        self._closed = False

    # ------------------------------------------------------------------ subscriptions

    def subscribe(
        self,
        event_type: str | type[BaseEvent],
        handler: EventHandler,
        *,
        priority: int = 0,
        once: bool = False,
        predicate: Predicate | None = None,
    ) -> Subscription:
        self._ensure_open()
        resolved = _resolve_event_type(event_type)
        subscription = Subscription(
            event_type=resolved,
            handler=handler,
            priority=int(priority),
            once=once,
            predicate=predicate,
        )
        self._subscriptions[resolved].append(subscription)
        # Keep per-type lists sorted by priority (descending), stable otherwise.
        self._subscriptions[resolved].sort(key=lambda s: s.priority, reverse=True)
        self._by_id[str(subscription.id)] = subscription
        self._metrics.active_subscriptions += 1
        self._log.debug(
            "event.subscribe", event_type=resolved, priority=priority, once=once
        )
        return subscription

    def once(
        self,
        event_type: str | type[BaseEvent],
        handler: EventHandler,
        *,
        priority: int = 0,
        predicate: Predicate | None = None,
    ) -> Subscription:
        return self.subscribe(
            event_type, handler, priority=priority, once=True, predicate=predicate
        )

    def subscribe_all(
        self, handler: EventHandler, *, priority: int = 0, predicate: Predicate | None = None
    ) -> Subscription:
        """Subscribe to every event (wildcard)."""
        return self.subscribe(WILDCARD, handler, priority=priority, predicate=predicate)

    def unsubscribe(self, subscription: Subscription) -> bool:
        removed = self._remove(subscription)
        if not removed:
            raise SubscriptionError(f"Subscription {subscription.id} is not registered")
        self._log.debug("event.unsubscribe", subscription=str(subscription.id))
        return True

    def _remove(self, subscription: Subscription) -> bool:
        bucket = self._subscriptions.get(subscription.event_type)
        if not bucket or subscription not in bucket:
            return False
        subscription.active = False
        bucket.remove(subscription)
        self._by_id.pop(str(subscription.id), None)
        if not bucket:
            self._subscriptions.pop(subscription.event_type, None)
        self._metrics.active_subscriptions -= 1
        return True

    async def wait_for(
        self,
        event_type: str | type[BaseEvent],
        *,
        timeout: float | None = None,
        predicate: Predicate | None = None,
    ) -> BaseEvent:
        """Await the next matching event (implemented via a one-shot subscription)."""
        loop = asyncio.get_running_loop()
        future: asyncio.Future[BaseEvent] = loop.create_future()

        def _capture(event: BaseEvent) -> None:
            if not future.done():
                future.set_result(event)

        subscription = self.once(event_type, _capture, priority=1000, predicate=predicate)
        try:
            return await asyncio.wait_for(future, timeout)
        finally:
            self._remove(subscription)

    # ------------------------------------------------------------------ middleware

    def add_middleware(self, middleware: Middleware) -> None:
        self._ensure_open()
        self._middlewares.append(middleware)

    def remove_middleware(self, middleware: Middleware) -> None:
        if middleware in self._middlewares:
            self._middlewares.remove(middleware)

    # ------------------------------------------------------------------ publishing

    async def publish(self, event: BaseEvent) -> BaseEvent:
        self._ensure_open()
        event = self._stamp(event)
        self._metrics.published += 1
        self._metrics.by_type[event.event_type] += 1

        subscriptions = self._match(event.event_type)
        report = await self._dispatcher.dispatch(event, subscriptions, list(self._middlewares))

        self._metrics.dispatched += report.invoked
        self._metrics.handler_errors += report.errors
        for fired in report.fired_once:
            self._remove(fired)

        self._log.debug(
            "event.published",
            event_type=event.event_type,
            event_id=str(event.event_id),
            sequence_number=event.sequence_number,
            matched=report.matched,
            invoked=report.invoked,
            errors=report.errors,
        )
        return event

    async def publish_many(self, events: list[BaseEvent]) -> list[BaseEvent]:
        published: list[BaseEvent] = []
        for event in events:
            published.append(await self.publish(event))
        return published

    def _stamp(self, event: BaseEvent) -> BaseEvent:
        if self._stamp_sequence and event.sequence_number == 0:
            return event.with_sequence(next(self._counter))
        return event

    def _match(self, event_type: str) -> list[Subscription]:
        specific = self._subscriptions.get(event_type, [])
        wildcard = self._subscriptions.get(WILDCARD, [])
        if not wildcard:
            return list(specific)
        if not specific:
            return list(wildcard)
        merged = [*specific, *wildcard]
        merged.sort(key=lambda s: s.priority, reverse=True)
        return merged

    # ------------------------------------------------------------------ lifecycle / introspection

    @property
    def metrics(self) -> EventBusMetrics:
        return self._metrics

    @property
    def is_closed(self) -> bool:
        return self._closed

    def subscription_count(self, event_type: str | type[BaseEvent] | None = None) -> int:
        if event_type is None:
            return sum(len(bucket) for bucket in self._subscriptions.values())
        return len(self._subscriptions.get(_resolve_event_type(event_type), []))

    def _ensure_open(self) -> None:
        if self._closed:
            raise EventBusError("Event bus is closed")

    async def close(self) -> None:
        self._closed = True
        self._subscriptions.clear()
        self._by_id.clear()
        self._middlewares.clear()
        self._metrics.active_subscriptions = 0
        self._log.info("event.bus_closed", **self._metrics.snapshot())


__all__ = ["AsyncEventBus", "EventBusMetrics"]
