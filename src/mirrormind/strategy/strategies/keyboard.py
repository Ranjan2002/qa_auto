"""Fallback keyboard-interaction strategy for any focusable element.

Lowest priority: applies only when no more specific strategy claims the
element, ensuring every interactive element still receives baseline keyboard
and focus coverage.
"""

from __future__ import annotations

from typing import ClassVar

from ..context import StrategyContext
from ..generator import Act, expect, scenario
from ..models import ObservationType, TestScenario
from ..registry import register_strategy
from .base import BaseStrategy


@register_strategy
class KeyboardStrategy(BaseStrategy):
    name: ClassVar[str] = "keyboard"
    priority: ClassVar[int] = 5
    description: ClassVar[str] = "Baseline keyboard focus and activation coverage (fallback)"

    def matches(self, context: StrategyContext) -> bool:
        if context.element.interactable:
            return True
        return context.attr("tabindex") is not None or context.role_attr() != ""

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        target = context.selector
        return [
            scenario(context, name="Reachable via Tab", category="focus_tab",
                     actions=[Act.press(target, "Tab")],
                     expected=[expect(ObservationType.KEYBOARD_NAVIGABLE)],
                     failure=["Element is not reachable by keyboard"], tags=["keyboard", "a11y"]),
            scenario(context, name="Focus is visible", category="focus_visible",
                     actions=[Act.focus(target)],
                     expected=[expect(ObservationType.FOCUS_VISIBLE, "Visible focus indicator", critical=True)],
                     failure=["No visible focus indicator"], tags=["keyboard", "a11y"]),
            scenario(context, name="Activation via Enter/Space", category="keyboard_activate",
                     actions=[Act.focus(target), Act.press(target, "Enter"), Act.press(target, "Space")],
                     expected=[expect(ObservationType.KEYBOARD_NAVIGABLE)], tags=["keyboard", "a11y"]),
            scenario(context, name="Escape dismisses transient UI", category="escape_key",
                     actions=[Act.press(target, "Escape")],
                     expected=[expect(ObservationType.NO_CONSOLE_ERROR)], tags=["keyboard"]),
        ]


__all__ = ["KeyboardStrategy"]
