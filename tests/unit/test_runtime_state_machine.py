"""State-machine tests."""

from __future__ import annotations

import pytest

from mirrormind.runtime import RuntimeState, RuntimeStateError, StateMachine


def test_initial_state_is_idle() -> None:
    assert StateMachine().state is RuntimeState.IDLE


def test_legal_forward_flow() -> None:
    sm = StateMachine()
    for state in (
        RuntimeState.INITIALIZING, RuntimeState.EXPLORING, RuntimeState.PLANNING,
        RuntimeState.EXECUTING, RuntimeState.OBSERVING, RuntimeState.COMPARING,
        RuntimeState.VALIDATING, RuntimeState.REPORTING, RuntimeState.COMPLETED,
    ):
        sm.transition(state)
    assert sm.state is RuntimeState.COMPLETED
    assert sm.is_terminal


def test_illegal_transition_raises() -> None:
    sm = StateMachine()
    with pytest.raises(RuntimeStateError):
        sm.transition(RuntimeState.EXECUTING)  # IDLE -> EXECUTING is illegal


def test_terminal_has_no_outgoing() -> None:
    sm = StateMachine()
    sm.transition(RuntimeState.INITIALIZING)
    sm.transition(RuntimeState.FAILED)
    with pytest.raises(RuntimeStateError):
        sm.transition(RuntimeState.EXPLORING)


def test_self_transition_is_noop() -> None:
    sm = StateMachine()
    sm.transition(RuntimeState.INITIALIZING)
    before = len(sm.history)
    sm.transition(RuntimeState.INITIALIZING)
    assert len(sm.history) == before


def test_pause_and_resume() -> None:
    sm = StateMachine()
    sm.transition(RuntimeState.INITIALIZING)
    sm.transition(RuntimeState.EXPLORING)
    sm.pause()
    assert sm.state is RuntimeState.PAUSED
    sm.resume()
    assert sm.state is RuntimeState.EXPLORING


def test_resume_without_pause_raises() -> None:
    sm = StateMachine()
    with pytest.raises(RuntimeStateError):
        sm.resume()
