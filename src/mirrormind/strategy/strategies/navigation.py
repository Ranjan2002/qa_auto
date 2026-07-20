"""Strategy for navigation regions / menus."""

from __future__ import annotations

from typing import ClassVar

from ...models.explorer_models import ElementRole
from ..context import StrategyContext
from ..generator import Act, expect, scenario
from ..models import ActionType, ObservationType, TestScenario
from ..registry import register_strategy
from .base import BaseStrategy


@register_strategy
class NavigationStrategy(BaseStrategy):
    name: ClassVar[str] = "navigation"
    priority: ClassVar[int] = 60
    description: ClassVar[str] = "Navigation-region traversal, active state and responsiveness"
    target_role: ClassVar[ElementRole | None] = ElementRole.NAVIGATION

    def matches(self, context: StrategyContext) -> bool:
        return (
            context.tag == "nav"
            or context.role is ElementRole.NAVIGATION
            or context.role_attr() == "navigation"
        )

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        target = context.selector
        return [
            scenario(context, name="Keyboard traversal of items", category="nav_traverse",
                     actions=[Act.key_sequence(target, ["Tab", "Tab", "Tab"])],
                     expected=[expect(ObservationType.KEYBOARD_NAVIGABLE), expect(ObservationType.FOCUS_VISIBLE)],
                     tags=["navigation", "a11y"]),
            scenario(context, name="Active item reflects current page", category="nav_active",
                     actions=[Act.intent(ActionType.WAIT, target, options={"note": "inspect active/aria-current"})],
                     expected=[expect(ObservationType.ACTIVE_STATE, "Current item marked active/aria-current")],
                     failure=["No active indication for the current route"], tags=["navigation"]),
            scenario(context, name="Responsive collapse (mobile)", category="nav_responsive",
                     actions=[Act.resize(375, 812)],
                     expected=[expect(ObservationType.RESPONSIVE_LAYOUT), expect(ObservationType.NO_HORIZONTAL_SCROLL)],
                     failure=["Navigation overflows or breaks on small viewports"], tags=["navigation", "layout"]),
            scenario(context, name="Menu toggle on mobile", category="nav_responsive",
                     actions=[Act.resize(375, 812), Act.click(target, description="Activate hamburger/menu toggle")],
                     expected=[expect(ObservationType.DRAWER_OPENED)], tags=["navigation"]),
        ]


__all__ = ["NavigationStrategy"]
