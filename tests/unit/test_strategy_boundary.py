"""Boundary-generation tests for text strategies."""

from __future__ import annotations

from mirrormind.strategy import StrategyConfig, StrategyEngine
from tests._strategy_common import text_input


def _boundary_lengths(plan, categories: set[str]) -> set[int]:
    return {
        s.boundary.length
        for s in plan.scenarios
        if s.boundary is not None and s.boundary.length is not None and s.category in categories
    }


def test_maxlength_generates_max_minus_one_max_plus_one() -> None:
    engine = StrategyEngine()
    plan = engine.plan_element(text_input(attributes={"maxlength": "10"}))
    lengths = _boundary_lengths(plan, {"boundary_max", "boundary_max_plus_1"})
    assert {9, 10, 11} <= lengths


def test_no_maxlength_uses_length_ladder() -> None:
    engine = StrategyEngine()
    plan = engine.plan_element(text_input())
    lengths = {s.boundary.length for s in plan.scenarios if s.boundary and s.boundary.length}
    assert {1, 10, 50, 100, 500, 1000, 5000, 10000} <= lengths


def test_safety_limit_caps_ladder() -> None:
    config = StrategyConfig()
    config.length_ladder.safety_limit = 100
    engine = StrategyEngine()
    plan = engine.plan_element(text_input(), config=config)
    ladder_lengths = _boundary_lengths(plan, {"boundary_max", "long_string"})
    assert max(ladder_lengths) <= 100
    assert 500 not in ladder_lengths


def test_required_empty_expects_validation() -> None:
    engine = StrategyEngine()
    plan = engine.plan_element(text_input(attributes={"required": "true"}))
    empty = next(s for s in plan.scenarios if s.category == "empty")
    observations = {e.observation.value for e in empty.expected}
    assert "validation_message" in observations


def test_min_plus_one_over_max_when_maxlength_present() -> None:
    engine = StrategyEngine()
    plan = engine.plan_element(text_input(attributes={"maxlength": "5"}))
    over = next(s for s in plan.scenarios if s.category == "boundary_max_plus_1")
    assert over.boundary is not None
    assert over.boundary.length == 6
    assert over.priority >= 3  # HIGH or CRITICAL


def test_text_scenarios_carry_layout_validations() -> None:
    engine = StrategyEngine()
    plan = engine.plan_element(text_input(attributes={"maxlength": "10"}))
    assert any(s.validations for s in plan.scenarios)


def test_text_covers_all_payload_families() -> None:
    engine = StrategyEngine()
    plan = engine.plan_element(text_input())
    categories = {s.category for s in plan.scenarios}
    assert {
        "empty", "unicode", "emoji", "rtl", "mixed_language", "whitespace",
        "special_chars", "sql_injection", "html_injection", "js_injection",
        "copy_paste", "rapid_typing", "delete_all", "undo_redo",
    } <= categories
