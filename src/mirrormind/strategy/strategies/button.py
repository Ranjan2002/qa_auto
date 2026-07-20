"""Strategy for buttons and button-like controls."""

from __future__ import annotations

from typing import ClassVar

from ...models.explorer_models import ElementRole
from ..context import StrategyContext
from ..generator import Act, expect, scenario
from ..models import ObservationType, TestScenario
from ..registry import register_strategy
from .base import BaseStrategy

BUTTON_INPUT_TYPES = frozenset({"submit", "button", "reset", "image"})


@register_strategy
class ButtonStrategy(BaseStrategy):
    name: ClassVar[str] = "button"
    priority: ClassVar[int] = 50
    description: ClassVar[str] = "Button activation, idempotency and state coverage"
    target_role: ClassVar[ElementRole | None] = ElementRole.CLICKABLE

    def matches(self, context: StrategyContext) -> bool:
        if context.tag == "button":
            return True
        if context.tag == "input" and context.input_type in BUTTON_INPUT_TYPES:
            return True
        return context.role_attr() == "button"

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        target = context.selector
        return [
            scenario(context, name="Single click", category="single_click",
                     actions=[Act.click(target)],
                     expected=[expect(ObservationType.NO_CONSOLE_ERROR)], tags=["button"]),
            scenario(context, name="Double click", category="double_click",
                     actions=[Act.double_click(target)],
                     expected=[expect(ObservationType.NO_DOUBLE_SUBMIT, "No duplicate action from double click", critical=True)],
                     failure=["Double click submits/acts twice"], tags=["button"]),
            scenario(context, name="Rapid repeated clicks", category="rapid_click",
                     actions=[Act.click(target), Act.click(target), Act.click(target), Act.click(target)],
                     expected=[expect(ObservationType.NO_DOUBLE_SUBMIT), expect(ObservationType.NO_CONSOLE_ERROR)],
                     failure=["Rapid clicks trigger multiple submissions"], tags=["button"]),
            scenario(context, name="Keyboard activation (Enter/Space)", category="keyboard_activation",
                     actions=[Act.focus(target), Act.press(target, "Enter"), Act.press(target, "Space")],
                     expected=[expect(ObservationType.KEYBOARD_NAVIGABLE), expect(ObservationType.FOCUS_VISIBLE)],
                     tags=["button", "keyboard"]),
            scenario(context, name="Disabled state is inert", category="disabled_state",
                     actions=[Act.click(target, description="Click while disabled")],
                     expected=[expect(ObservationType.ELEMENT_DISABLED, "No action fires while disabled")],
                     failure=["Disabled button still triggers its action"], tags=["button"]),
            scenario(context, name="Loading state feedback", category="loading_state",
                     actions=[Act.click(target)],
                     expected=[expect(ObservationType.LOADING_INDICATOR, "Loading indicator / disabled during async work")],
                     tags=["button"]),
        ]


__all__ = ["ButtonStrategy"]
