"""Deterministic, controllable event replay.

``ReplayController`` drives an ordered event sequence through a handler with
full transport controls: pause, resume, seek, stop, single-step, and a speed
multiplier. Lifecycle and per-event callbacks are supported (sync or async).
"""

from __future__ import annotations

import asyncio
import inspect
from collections.abc import Awaitable, Callable, Sequence
from enum import StrEnum
from typing import Any

from .base import BaseEvent
from .exceptions import ReplayError
from .types import EventHandler
from ..utils.logging import Logger, get_logger

StateCallback = Callable[["ReplayState", "ReplayState"], Awaitable[None] | None]
EventCallback = Callable[[BaseEvent, int], Awaitable[None] | None]
CompleteCallback = Callable[[], Awaitable[None] | None]


class ReplayState(StrEnum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"
    COMPLETED = "completed"


class ReplayController:
    """Replays events with pause / resume / seek / stop / step / speed control."""

    def __init__(
        self,
        events: Sequence[BaseEvent],
        handler: EventHandler,
        *,
        speed: float = 1.0,
        use_timestamps: bool = False,
        fixed_delay: float = 0.0,
        max_delay: float | None = None,
        on_event: EventCallback | None = None,
        on_complete: CompleteCallback | None = None,
        on_state_change: StateCallback | None = None,
        logger: Logger | None = None,
    ) -> None:
        if speed <= 0:
            raise ValueError("speed must be > 0")
        if fixed_delay < 0:
            raise ValueError("fixed_delay must be >= 0")

        self._events = tuple(events)
        self._handler = handler
        self._speed = speed
        self._use_timestamps = use_timestamps
        self._fixed_delay = fixed_delay
        self._max_delay = max_delay
        self._on_event = on_event
        self._on_complete = on_complete
        self._on_state_change = on_state_change
        self._log = logger or get_logger("mirrormind.events.replay")

        self._position = 0
        self._state = ReplayState.IDLE
        self._stopped = False
        self._loop_active = False
        self._signal = asyncio.Event()
        self._prev_ts: Any = None

    # ------------------------------------------------------------------ introspection

    @property
    def state(self) -> ReplayState:
        return self._state

    @property
    def position(self) -> int:
        return self._position

    @property
    def total(self) -> int:
        return len(self._events)

    @property
    def remaining(self) -> int:
        return max(0, self.total - self._position)

    @property
    def is_finished(self) -> bool:
        return self._state in (ReplayState.COMPLETED, ReplayState.STOPPED)

    @property
    def speed(self) -> float:
        return self._speed

    def set_speed(self, speed: float) -> None:
        if speed <= 0:
            raise ValueError("speed must be > 0")
        self._speed = speed

    # ------------------------------------------------------------------ transport controls

    async def start(self) -> None:
        """Run the replay to completion, honouring pause/stop/seek/speed."""
        if self._loop_active:
            raise ReplayError("Replay is already running")
        self._loop_active = True
        self._stopped = False
        self._prev_ts = None
        self._set_state(ReplayState.RUNNING)
        self._signal.set()
        try:
            while self._position < self.total:
                await self._gate()
                if self._stopped:
                    self._set_state(ReplayState.STOPPED)
                    return
                index = self._position
                event = self._events[index]
                await self._apply_delay(event, index)
                await self._emit(event, index)
                self._prev_ts = event.timestamp
                self._position += 1
            self._set_state(ReplayState.COMPLETED)
            await self._fire(self._on_complete)
        finally:
            self._loop_active = False

    def pause(self) -> None:
        if self._state is ReplayState.RUNNING:
            self._set_state(ReplayState.PAUSED)

    def resume(self) -> None:
        if self._state is ReplayState.PAUSED:
            self._set_state(ReplayState.RUNNING)
            self._signal.set()

    async def stop(self) -> None:
        self._stopped = True
        self._signal.set()
        if not self._loop_active:
            self._set_state(ReplayState.STOPPED)

    def seek(self, index: int) -> None:
        """Jump to ``index`` (clamped). Not permitted while actively running."""
        if self._state is ReplayState.RUNNING and self._loop_active:
            raise ReplayError("Cannot seek while running; pause first")
        self._position = max(0, min(index, self.total))
        self._prev_ts = None

    async def step(self) -> BaseEvent | None:
        """Process exactly one event. For manual stepping when not auto-running."""
        if self._loop_active and self._state is ReplayState.RUNNING:
            raise ReplayError("Cannot step while running; pause the replay instead")
        if self._position >= self.total:
            return None
        index = self._position
        event = self._events[index]
        await self._emit(event, index)
        self._prev_ts = event.timestamp
        self._position += 1
        if self._position >= self.total and not self._loop_active:
            self._set_state(ReplayState.COMPLETED)
            await self._fire(self._on_complete)
        return event

    # ------------------------------------------------------------------ internals

    async def _gate(self) -> None:
        """Block while paused; return when running or stopped."""
        while not self._stopped and self._state is not ReplayState.RUNNING:
            self._signal.clear()
            await self._signal.wait()

    async def _apply_delay(self, event: BaseEvent, index: int) -> None:
        if index == 0:
            return
        if self._use_timestamps and self._prev_ts is not None:
            delta = (event.timestamp - self._prev_ts).total_seconds()
            delay = max(0.0, delta) / self._speed
        else:
            delay = self._fixed_delay / self._speed
        if self._max_delay is not None:
            delay = min(delay, self._max_delay)
        if delay > 0:
            await asyncio.sleep(delay)

    async def _emit(self, event: BaseEvent, index: int) -> None:
        result = self._handler(event)
        if inspect.isawaitable(result):
            await result
        await self._fire_event(event, index)

    def _set_state(self, new_state: ReplayState) -> None:
        old = self._state
        if old is new_state:
            return
        self._state = new_state
        if self._on_state_change is not None:
            self._schedule_callback(self._on_state_change, old, new_state)

    async def _fire(self, callback: CompleteCallback | None) -> None:
        if callback is None:
            return
        try:
            result = callback()
            if inspect.isawaitable(result):
                await result
        except Exception as exc:  # noqa: BLE001 - callbacks must not break replay
            self._log.error("replay.callback_error", error=str(exc))

    async def _fire_event(self, event: BaseEvent, index: int) -> None:
        if self._on_event is None:
            return
        try:
            result = self._on_event(event, index)
            if inspect.isawaitable(result):
                await result
        except Exception as exc:  # noqa: BLE001
            self._log.error("replay.event_callback_error", error=str(exc))

    def _schedule_callback(self, callback: StateCallback, old: ReplayState, new: ReplayState) -> None:
        try:
            result = callback(old, new)
            if inspect.isawaitable(result):
                # State transitions are synchronous; run the coroutine detached.
                asyncio.ensure_future(self._await_safely(result))
        except Exception as exc:  # noqa: BLE001
            self._log.error("replay.state_callback_error", error=str(exc))

    async def _await_safely(self, awaitable: Awaitable[None]) -> None:
        try:
            await awaitable
        except Exception as exc:  # noqa: BLE001
            self._log.error("replay.state_callback_error", error=str(exc))


__all__ = ["ReplayController", "ReplayState"]
