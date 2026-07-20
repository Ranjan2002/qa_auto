"""Performance tests for the Strategy Engine."""

from __future__ import annotations

import time

from mirrormind.models import ElementRole
from mirrormind.strategy import StrategyEngine
from tests._strategy_common import element, text_input


def _mixed_elements(count: int) -> list:
    kinds = [
        lambda i: text_input(selector=f"#t{i}", element_id=f"t{i}", attributes={"maxlength": "50"}),
        lambda i: element(tag="button", role=ElementRole.CLICKABLE, selector=f"#b{i}", element_id=f"b{i}"),
        lambda i: element(tag="a", role=ElementRole.LINK, href="https://x", selector=f"#l{i}", element_id=f"l{i}"),
        lambda i: element(tag="select", role=ElementRole.DROPDOWN, selector=f"#s{i}", element_id=f"s{i}"),
        lambda i: element(tag="table", role=ElementRole.TABLE, selector=f"#tbl{i}", element_id=f"tbl{i}"),
    ]
    return [kinds[i % len(kinds)](i) for i in range(count)]


def test_plan_many_elements_is_fast() -> None:
    engine = StrategyEngine()
    elements = _mixed_elements(300)
    start = time.perf_counter()
    plans = engine.plan_elements(elements)
    elapsed = time.perf_counter() - start
    assert len(plans) == 300
    assert elapsed < 5.0


def test_single_plan_latency() -> None:
    engine = StrategyEngine()
    el = text_input(attributes={"maxlength": "100"})
    start = time.perf_counter()
    for _ in range(50):
        engine.plan_element(el)
    elapsed = time.perf_counter() - start
    assert elapsed < 3.0


def test_plans_are_deterministic_in_shape() -> None:
    engine = StrategyEngine()
    el = text_input(attributes={"maxlength": "30"})
    a = engine.plan_element(el)
    b = engine.plan_element(el)
    assert [s.category for s in a.scenarios] == [s.category for s in b.scenarios]
    assert a.risk_score == b.risk_score
