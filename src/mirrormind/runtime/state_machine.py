"""RuntimeState and a validated state machine."""

from __future__ import annotations

from enum import StrEnum

from .exceptions import RuntimeStateError


class RuntimeState(StrEnum):
    IDLE = "idle"
    INITIALIZING = "initializing"
    EXPLORING = "exploring"
    PLANNING = "planning"
    EXECUTING = "executing"
    OBSERVING = "observing"
    COMPARING = "comparing"
    VALIDATING = "validating"
    REPORTING = "reporting"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


_TERMINAL = frozenset({RuntimeState.COMPLETED, RuntimeState.FAILED, RuntimeState.CANCELLED})
_ACTIVE = (
    RuntimeState.INITIALIZING,
    RuntimeState.EXPLORING,
    RuntimeState.PLANNING,
    RuntimeState.EXECUTING,
    RuntimeState.OBSERVING,
    RuntimeState.COMPARING,
    RuntimeState.VALIDATING,
    RuntimeState.REPORTING,
)

# Forward pipeline flow; every active state may pause, fail or be cancelled.
_FLOW: dict[RuntimeState, set[RuntimeState]] = {
    RuntimeState.IDLE: {RuntimeState.INITIALIZING, RuntimeState.CANCELLED},
    RuntimeState.INITIALIZING: {RuntimeState.EXPLORING},
    RuntimeState.EXPLORING: {RuntimeState.PLANNING},
    RuntimeState.PLANNING: {RuntimeState.EXECUTING},
    RuntimeState.EXECUTING: {RuntimeState.OBSERVING},
    RuntimeState.OBSERVING: {RuntimeState.COMPARING},
    RuntimeState.COMPARING: {RuntimeState.VALIDATING},
    RuntimeState.VALIDATING: {RuntimeState.REPORTING},
    RuntimeState.REPORTING: {RuntimeState.COMPLETED},
    RuntimeState.PAUSED: set(_ACTIVE),
    RuntimeState.COMPLETED: set(),
    RuntimeState.FAILED: set(),
    RuntimeState.CANCELLED: set(),
}


def _allowed(state: RuntimeState) -> set[RuntimeState]:
    allowed = set(_FLOW.get(state, set()))
    if state not in _TERMINAL:
        allowed.update({RuntimeState.FAILED, RuntimeState.CANCELLED})
        if state is not RuntimeState.PAUSED:
            allowed.add(RuntimeState.PAUSED)
    # An active run may complete from any active/paused state (e.g. a short
    # custom pipeline that never reaches the reporting stage).
    if state in _ACTIVE or state is RuntimeState.PAUSED:
        allowed.add(RuntimeState.COMPLETED)
    return allowed


class StateMachine:
    """Validates transitions between runtime states."""

    def __init__(self, initial: RuntimeState = RuntimeState.IDLE) -> None:
        self._state = initial
        self._history: list[RuntimeState] = [initial]
        self._prior_before_pause: RuntimeState | None = None

    @property
    def state(self) -> RuntimeState:
        return self._state

    @property
    def history(self) -> tuple[RuntimeState, ...]:
        return tuple(self._history)

    @property
    def is_terminal(self) -> bool:
        return self._state in _TERMINAL

    def can(self, to_state: RuntimeState) -> bool:
        return to_state in _allowed(self._state)

    def transition(self, to_state: RuntimeState) -> RuntimeState:
        if to_state == self._state:
            return self._state
        if to_state not in _allowed(self._state):
            raise RuntimeStateError(
                f"Illegal transition {self._state.value!r} -> {to_state.value!r}"
            )
        self._state = to_state
        self._history.append(to_state)
        return to_state

    def reset(self, to_state: RuntimeState = RuntimeState.IDLE) -> RuntimeState:
        """Explicitly reset the machine (bypasses validation). Used to begin a
        fresh run on a reused runtime."""
        self._state = to_state
        self._history.append(to_state)
        self._prior_before_pause = None
        return self._state

    def pause(self) -> RuntimeState:
        if self._state is RuntimeState.PAUSED:
            return self._state
        self._prior_before_pause = self._state
        return self.transition(RuntimeState.PAUSED)

    def resume(self) -> RuntimeState:
        if self._state is not RuntimeState.PAUSED:
            raise RuntimeStateError("resume() is only valid from PAUSED")
        target = self._prior_before_pause or RuntimeState.INITIALIZING
        self._prior_before_pause = None
        return self.transition(target)


__all__ = ["RuntimeState", "StateMachine"]
