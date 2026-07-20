"""Strategy-selection / registry-classification tests."""

from __future__ import annotations

import pytest

from mirrormind.models import ElementRole
from mirrormind.strategy import StrategyEngine
from tests._strategy_common import element


@pytest.fixture(scope="module")
def engine() -> StrategyEngine:
    return StrategyEngine()


@pytest.mark.parametrize(
    ("el", "expected"),
    [
        (element(tag="input", role=ElementRole.INPUT, input_type="text"), "text_input"),
        (element(tag="input", role=ElementRole.INPUT, input_type="email"), "text_input"),
        (element(tag="textarea", role=ElementRole.INPUT), "textarea"),
        (element(tag="select", role=ElementRole.DROPDOWN), "dropdown"),
        (element(tag="table", role=ElementRole.TABLE), "table"),
        (element(tag="input", role=ElementRole.CHECKBOX, input_type="checkbox"), "checkbox"),
        (element(tag="input", role=ElementRole.RADIO, input_type="radio"), "radio"),
        (element(tag="button", role=ElementRole.CLICKABLE), "button"),
        (element(tag="a", role=ElementRole.LINK, href="https://x.test"), "link"),
        (element(tag="input", role=ElementRole.INPUT, input_type="file"), "upload"),
        (element(tag="input", role=ElementRole.INPUT, input_type="date"), "calendar"),
        (element(tag="input", role=ElementRole.INPUT, input_type="search"), "search"),
        (element(tag="input", role=ElementRole.INPUT, input_type="password"), "login"),
        (element(tag="img", role=ElementRole.CARD, categories={ElementRole.CARD}), "image"),
        (element(tag="div", role=ElementRole.DIALOG, attributes={"role": "dialog"}), "modal"),
        (element(tag="nav", role=ElementRole.NAVIGATION, attributes={"class": "pagination"}), "pagination"),
        (element(tag="nav", role=ElementRole.NAVIGATION), "navigation"),
        (element(tag="span", role=ElementRole.CARD, categories={ElementRole.CARD},
                 attributes={"aria-describedby": "tip1"}), "tooltip"),
        (element(tag="div", role=ElementRole.CARD, categories={ElementRole.CARD},
                 attributes={"class": "drawer"}), "drawer"),
    ],
)
def test_strategy_selection(engine: StrategyEngine, el, expected: str) -> None:
    assert engine.select_strategy(el) == expected


def test_keyboard_is_fallback_for_interactive(engine: StrategyEngine) -> None:
    el = element(tag="div", role=ElementRole.CARD, categories={ElementRole.CARD}, interactable=True)
    assert engine.select_strategy(el) == "keyboard"


def test_no_strategy_for_inert_element(engine: StrategyEngine) -> None:
    el = element(tag="div", role=ElementRole.CARD, categories={ElementRole.CARD}, interactable=False)
    assert engine.select_strategy(el) is None


def test_specialized_beats_generic(engine: StrategyEngine) -> None:
    # A password field must pick login (88) over text_input (40).
    el = element(tag="input", role=ElementRole.INPUT, input_type="password")
    assert engine.select_strategy(el) == "login"
