"""End-to-end StrategyEngine and TestPlan tests."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from mirrormind.models import ElementRole
from mirrormind.strategy import NoStrategyFoundError, StrategyEngine, TestPlan
from tests._strategy_common import element, page, text_input


def test_plan_element_shape() -> None:
    engine = StrategyEngine()
    plan = engine.plan_element(text_input(attributes={"maxlength": "20"}))
    assert isinstance(plan, TestPlan)
    assert plan.strategy_name == "text_input"
    assert plan.target_element.element_id == "el-input-text"
    assert plan.scenarios
    assert plan.actions
    assert plan.expected_observations
    assert plan.estimated_execution_time > 0


def test_plan_actions_are_sequenced() -> None:
    engine = StrategyEngine()
    plan = engine.plan_element(text_input())
    sequences = [a.sequence for a in plan.actions]
    assert sequences == list(range(len(sequences)))


def test_expected_observations_are_deduped() -> None:
    engine = StrategyEngine()
    plan = engine.plan_element(text_input())
    keys = [(e.observation.value, e.description) for e in plan.expected_observations]
    assert len(keys) == len(set(keys))


def test_plan_is_immutable() -> None:
    engine = StrategyEngine()
    plan = engine.plan_element(text_input())
    with pytest.raises(ValidationError):
        plan.strategy_name = "other"  # type: ignore[misc]


def test_plan_page_generates_plan_per_matched_element() -> None:
    engine = StrategyEngine()
    elements = [
        text_input(selector="#a", element_id="a"),
        element(tag="button", role=ElementRole.CLICKABLE, selector="#b", element_id="b"),
        element(tag="a", role=ElementRole.LINK, href="https://x", selector="#c", element_id="c"),
    ]
    plans = engine.plan_page(page(elements))
    assert len(plans) == 3
    assert {p.strategy_name for p in plans} == {"text_input", "button", "link"}


def test_unmatched_element_skipped_or_raises() -> None:
    engine = StrategyEngine()
    inert = element(tag="div", role=ElementRole.CARD, categories={ElementRole.CARD}, interactable=False)
    assert engine.plan_elements([inert]) == []
    with pytest.raises(NoStrategyFoundError):
        engine.plan_element(inert)


def test_custom_config_disables_security_payloads() -> None:
    from mirrormind.strategy import StrategyConfig

    config = StrategyConfig(include_security_payloads=False)
    engine = StrategyEngine()
    plan = engine.plan_element(text_input(), config=config)
    categories = {s.category for s in plan.scenarios}
    assert "sql_injection" not in categories
    assert "unicode" in categories
