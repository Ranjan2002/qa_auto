"""Risk-scoring tests."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from mirrormind.strategy import Priority, RiskScore, RiskScorer, StrategyEngine
from tests._strategy_common import element, text_input
from mirrormind.models import ElementRole


def test_risk_overall_bounded() -> None:
    scorer = RiskScorer()
    for category in ("sql_injection", "single_click", "empty", "huge_file"):
        score = scorer.score(category)
        assert 0.0 <= score.overall() <= 1.0
        assert 0.0 <= scorer.overall(score) <= 1.0


def test_security_scores_higher_than_trivial_click() -> None:
    scorer = RiskScorer()
    sql = scorer.score("sql_injection")
    click = scorer.score("single_click")
    assert scorer.overall(sql) > scorer.overall(click)


def test_priority_mapping() -> None:
    assert Priority.from_score(0.9) is Priority.CRITICAL
    assert Priority.from_score(0.65) is Priority.HIGH
    assert Priority.from_score(0.45) is Priority.MEDIUM
    assert Priority.from_score(0.25) is Priority.LOW
    assert Priority.from_score(0.05) is Priority.TRIVIAL


def test_aggregate_takes_max_risk_and_min_confidence() -> None:
    engine = StrategyEngine()
    plan = engine.plan_element(text_input())
    agg = plan.risk_score
    per_scenario = [s.risk for s in plan.scenarios]
    assert agg.risk == pytest.approx(max(r.risk for r in per_scenario))
    assert agg.confidence == pytest.approx(min(r.confidence for r in per_scenario))


def test_plan_has_five_score_dimensions() -> None:
    engine = StrategyEngine()
    plan = engine.plan_element(text_input())
    rs = plan.risk_score
    for value in (rs.risk, rs.complexity, rs.execution_cost, rs.confidence, rs.business_impact):
        assert 0.0 <= value <= 1.0


def test_riskscore_rejects_out_of_range() -> None:
    with pytest.raises(ValidationError):
        RiskScore(risk=1.5, complexity=0.1, execution_cost=0.1, confidence=0.5, business_impact=0.1)


def test_button_plan_flags_double_submit_high_priority() -> None:
    engine = StrategyEngine()
    plan = engine.plan_element(element(tag="button", role=ElementRole.CLICKABLE))
    double = next(s for s in plan.scenarios if s.category == "double_click")
    assert double.priority >= Priority.MEDIUM
