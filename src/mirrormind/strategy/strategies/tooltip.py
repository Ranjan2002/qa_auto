"""Strategy for tooltips."""

from __future__ import annotations

from typing import ClassVar

from ..context import StrategyContext
from ..generator import Act, expect, scenario
from ..models import ObservationType, TestScenario
from ..registry import register_strategy
from .base import BaseStrategy


@register_strategy
class TooltipStrategy(BaseStrategy):
    name: ClassVar[str] = "tooltip"
    priority: ClassVar[int] = 75
    description: ClassVar[str] = "Tooltip reveal/hide and accessibility coverage"

    def matches(self, context: StrategyContext) -> bool:
        return (
            context.role_attr() == "tooltip"
            or context.has_class("tooltip", "has-tooltip", "tooltipped")
            or context.attr("aria-describedby") is not None
            or (context.attr("title") is not None and context.tag in {"span", "abbr", "i", "button"})
        )

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        target = context.selector
        return [
            scenario(context, name="Hover reveals tooltip", category="tooltip_show",
                     actions=[Act.hover(target)],
                     expected=[expect(ObservationType.TOOLTIP_VISIBLE)], tags=["tooltip"]),
            scenario(context, name="Focus reveals tooltip", category="tooltip_show",
                     actions=[Act.focus(target)],
                     expected=[expect(ObservationType.TOOLTIP_VISIBLE), expect(ObservationType.KEYBOARD_NAVIGABLE)],
                     tags=["tooltip", "a11y"]),
            scenario(context, name="Escape/blur hides tooltip", category="tooltip_hide",
                     actions=[Act.hover(target), Act.press(target, "Escape")],
                     expected=[expect(ObservationType.TOOLTIP_HIDDEN)], tags=["tooltip"]),
            scenario(context, name="aria-describedby wiring", category="aria_describe",
                     actions=[Act.focus(target)],
                     expected=[expect(ObservationType.ARIA_DESCRIBED, "Tooltip content is programmatically associated")],
                     failure=["Tooltip text is not exposed to assistive tech"], tags=["tooltip", "a11y"]),
        ]


__all__ = ["TooltipStrategy"]
