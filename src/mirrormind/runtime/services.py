"""Service keys, protocols and the stage-runner contract.

The Runtime depends on *abstractions* (these protocols / string keys), never on
concrete engine classes. Engines participate by being registered as services;
stages invoke them through the StageRunner contract. This is what keeps every
engine independent and prevents engines from instantiating one another.
"""

from __future__ import annotations

import inspect
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:  # pragma: no cover
    from .context import RuntimeContext


class ServiceKey(StrEnum):
    """Canonical keys for the engines the Runtime coordinates."""

    EVENT_BUS = "event_bus"
    BROWSER = "browser"
    EXPLORER = "explorer"
    STRATEGY = "strategy"
    EXECUTION = "execution"
    OBSERVATION = "observation"
    COMPARATOR = "comparator"
    DIFFERENCE = "difference"
    VALIDATION = "validation"
    BUG = "bug"
    REPORTER = "reporter"


@runtime_checkable
class EventPublisher(Protocol):
    async def publish(self, event: Any) -> Any: ...


@runtime_checkable
class StageRunner(Protocol):
    """A unit of engine work invoked by a pipeline stage.

    Runners read/write the session on the provided context and optionally return
    a small summary mapping. They are the adapter boundary between the Runtime
    and a concrete engine — the engine itself never learns about the Runtime.
    """

    async def run(self, context: RuntimeContext) -> Any: ...


async def invoke_runner(runner: Any, context: RuntimeContext) -> Any:
    """Invoke a StageRunner instance or a plain (async) callable."""
    if runner is None:
        raise ValueError("runner is None")
    if hasattr(runner, "run"):
        result = runner.run(context)
    elif callable(runner):
        result = runner(context)
    else:
        raise TypeError(f"{runner!r} is not a runnable stage runner")
    if inspect.isawaitable(result):
        return await result
    return result


__all__ = ["EventPublisher", "ServiceKey", "StageRunner", "invoke_runner"]
