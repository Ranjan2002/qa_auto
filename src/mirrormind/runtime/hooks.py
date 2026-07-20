"""Runtime hook system with async-capable callbacks."""

from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from ..utils.logging import Logger, get_logger

if TYPE_CHECKING:  # pragma: no cover
    from .context import RuntimeContext

HookCallback = Callable[["RuntimeContext", Mapping[str, Any]], Awaitable[None] | None]


class HookType(StrEnum):
    BEFORE_SESSION = "before_session"
    AFTER_SESSION = "after_session"
    BEFORE_STAGE = "before_stage"
    AFTER_STAGE = "after_stage"
    BEFORE_EXECUTION = "before_execution"
    AFTER_EXECUTION = "after_execution"
    BEFORE_COMPARISON = "before_comparison"
    AFTER_COMPARISON = "after_comparison"
    BEFORE_REPORT = "before_report"
    AFTER_REPORT = "after_report"


@dataclass(order=True)
class _Registration:
    priority: int
    seq: int
    callback: HookCallback = field(compare=False)


class HookManager:
    """Registers and triggers hooks; callbacks may be sync or async.

    Callback exceptions are isolated and logged so a misbehaving hook can never
    crash the runtime.
    """

    def __init__(self, *, logger: Logger | None = None) -> None:
        self._hooks: dict[HookType, list[_Registration]] = {}
        self._log = logger or get_logger("mirrormind.runtime.hooks")
        self._counter = 0

    def register(self, hook_type: HookType, callback: HookCallback, *, priority: int = 0) -> None:
        self._counter += 1
        # Higher priority first: negate for ascending dataclass ordering.
        registrations = self._hooks.setdefault(hook_type, [])
        registrations.append(_Registration(-priority, self._counter, callback))
        registrations.sort()

    def unregister(self, hook_type: HookType, callback: HookCallback) -> bool:
        registrations = self._hooks.get(hook_type)
        if not registrations:
            return False
        for reg in list(registrations):
            if reg.callback is callback:
                registrations.remove(reg)
                return True
        return False

    def count(self, hook_type: HookType) -> int:
        return len(self._hooks.get(hook_type, []))

    async def trigger(self, hook_type: HookType, context: RuntimeContext, **info: Any) -> None:
        for reg in list(self._hooks.get(hook_type, [])):
            try:
                result = reg.callback(context, info)
                if inspect.isawaitable(result):
                    await result
            except Exception as exc:  # noqa: BLE001 - hooks must never break the run
                self._log.error(
                    "runtime.hook_error", hook=hook_type.value, error=str(exc),
                    error_type=type(exc).__name__,
                )


__all__ = ["HookCallback", "HookManager", "HookType"]
