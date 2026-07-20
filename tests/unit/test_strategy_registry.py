"""Registry behaviour tests."""

from __future__ import annotations

import pytest

from mirrormind.models import ElementRole
from mirrormind.strategy import BaseStrategy, DuplicateStrategyError, StrategyRegistry
from mirrormind.strategy.context import StrategyContext
from mirrormind.strategy.generator import Act, expect, scenario
from mirrormind.strategy.models import ObservationType, TestScenario
from mirrormind.strategy.rules import StrategyConfig
from mirrormind.strategy.scoring import RiskScorer
from tests._strategy_common import element, text_input


class _AlphaStrategy(BaseStrategy):
    name = "alpha"
    priority = 10

    def matches(self, context: StrategyContext) -> bool:
        return context.tag == "input"

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        return [scenario(context, name="a", category="single_click",
                         actions=[Act.click(context.selector)],
                         expected=[expect(ObservationType.NO_CONSOLE_ERROR)])]


class _BetaStrategy(_AlphaStrategy):
    name = "beta"
    priority = 99


def _ctx(el) -> StrategyContext:
    return StrategyContext(element=el, config=StrategyConfig(), scorer=RiskScorer())


def test_register_and_get() -> None:
    reg = StrategyRegistry()
    reg.register_class(_AlphaStrategy)
    assert reg.get("alpha") is not None
    assert len(reg.all()) == 1


def test_duplicate_raises() -> None:
    reg = StrategyRegistry()
    reg.register_class(_AlphaStrategy)
    with pytest.raises(DuplicateStrategyError):
        reg.register_class(_AlphaStrategy)


def test_priority_selection() -> None:
    reg = StrategyRegistry()
    reg.register_class(_AlphaStrategy)
    reg.register_class(_BetaStrategy)
    selected = reg.select(_ctx(text_input()))
    assert selected is not None
    assert selected.name == "beta"  # higher priority wins


def test_unregister() -> None:
    reg = StrategyRegistry()
    reg.register_class(_AlphaStrategy)
    assert reg.unregister("alpha") is True
    assert reg.unregister("alpha") is False
    assert reg.select(_ctx(text_input())) is None


def test_no_match_returns_none() -> None:
    reg = StrategyRegistry()
    reg.register_class(_AlphaStrategy)
    non_input = element(tag="div", role=ElementRole.CARD, categories={ElementRole.CARD})
    assert reg.select(_ctx(non_input)) is None
