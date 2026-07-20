"""Strategy for radio buttons."""

from __future__ import annotations

from typing import ClassVar

from ...models.explorer_models import ElementRole
from ..context import StrategyContext
from ..generator import Act, expect, scenario
from ..models import ObservationType, TestScenario
from ..registry import register_strategy
from .base import BaseStrategy


@register_strategy
class RadioStrategy(BaseStrategy):
    name: ClassVar[str] = "radio"
    priority: ClassVar[int] = 70
    description: ClassVar[str] = "Radio-button selection and mutual-exclusivity coverage"
    target_role: ClassVar[ElementRole | None] = ElementRole.RADIO

    def matches(self, context: StrategyContext) -> bool:
        return context.input_type == "radio" or context.role is ElementRole.RADIO

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        target = context.selector
        return [
            scenario(context, name="Select radio", category="check", actions=[Act.check(target)],
                     expected=[expect(ObservationType.CHECKED)], tags=["radio"]),
            scenario(context, name="Mutual exclusivity within group", category="single_selection",
                     actions=[Act.check(target), Act.click(target, description="Select sibling in same group")],
                     expected=[expect(ObservationType.SINGLE_SELECTION, "Only one radio in group is selected", critical=True)],
                     failure=["Multiple radios in the same group are selected"], tags=["radio"]),
            scenario(context, name="Keyboard arrow navigation", category="keyboard_nav",
                     actions=[Act.focus(target), Act.key_sequence(target, ["ArrowDown", "ArrowUp"])],
                     expected=[expect(ObservationType.KEYBOARD_NAVIGABLE), expect(ObservationType.SINGLE_SELECTION)],
                     tags=["radio", "keyboard"]),
            scenario(context, name="Cannot be unchecked by re-click", category="single_selection",
                     actions=[Act.check(target), Act.click(target)],
                     expected=[expect(ObservationType.CHECKED, "Radio stays selected on re-click")],
                     tags=["radio"]),
        ]


__all__ = ["RadioStrategy"]
