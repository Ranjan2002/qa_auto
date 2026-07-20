"""Strategy for checkboxes."""

from __future__ import annotations

from typing import ClassVar

from ...models.explorer_models import ElementRole
from ..context import StrategyContext
from ..generator import Act, expect, scenario
from ..models import ObservationType, TestScenario
from ..registry import register_strategy
from .base import BaseStrategy


@register_strategy
class CheckboxStrategy(BaseStrategy):
    name: ClassVar[str] = "checkbox"
    priority: ClassVar[int] = 70
    description: ClassVar[str] = "Checkbox toggle coverage"
    target_role: ClassVar[ElementRole | None] = ElementRole.CHECKBOX

    def matches(self, context: StrategyContext) -> bool:
        return context.input_type == "checkbox" or context.role is ElementRole.CHECKBOX

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        target = context.selector
        return [
            scenario(context, name="Check", category="check", actions=[Act.check(target)],
                     expected=[expect(ObservationType.CHECKED)], tags=["checkbox"]),
            scenario(context, name="Uncheck", category="uncheck",
                     actions=[Act.check(target), Act.uncheck(target)],
                     expected=[expect(ObservationType.UNCHECKED)], tags=["checkbox"]),
            scenario(context, name="Rapid toggle", category="toggle",
                     actions=[Act.click(target), Act.click(target), Act.click(target)],
                     expected=[expect(ObservationType.CHECKED), expect(ObservationType.NO_CONSOLE_ERROR)],
                     tags=["checkbox"]),
            scenario(context, name="Keyboard toggle (Space)", category="keyboard_activation",
                     actions=[Act.focus(target), Act.press(target, "Space")],
                     expected=[expect(ObservationType.CHECKED), expect(ObservationType.KEYBOARD_NAVIGABLE)],
                     tags=["checkbox", "keyboard"]),
            scenario(context, name="Label click toggles", category="toggle",
                     actions=[Act.click(target, description="Activate associated label")],
                     expected=[expect(ObservationType.CHECKED)], tags=["checkbox"]),
        ]


__all__ = ["CheckboxStrategy"]
