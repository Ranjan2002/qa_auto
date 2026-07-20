"""Strategy for slide-in drawers / off-canvas panels."""

from __future__ import annotations

from typing import ClassVar

from ..context import StrategyContext
from ..generator import Act, expect, scenario
from ..models import ObservationType, TestScenario
from ..registry import register_strategy
from .base import BaseStrategy

_DRAWER_CLASSES = ("drawer", "offcanvas", "off-canvas", "sidebar", "side-panel", "sidenav")


@register_strategy
class DrawerStrategy(BaseStrategy):
    name: ClassVar[str] = "drawer"
    priority: ClassVar[int] = 80
    description: ClassVar[str] = "Slide-in drawer open/close and focus behaviour"

    def matches(self, context: StrategyContext) -> bool:
        if context.has_class(*_DRAWER_CLASSES):
            return True
        return context.attr("data-drawer") is not None or context.role_attr() == "complementary"

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        target = context.selector
        return [
            scenario(context, name="Open drawer", category="drawer_open",
                     actions=[Act.click(target, description="Activate drawer trigger")],
                     expected=[expect(ObservationType.DRAWER_OPENED), expect(ObservationType.FOCUS_MOVED)],
                     tags=["drawer"]),
            scenario(context, name="Escape closes drawer", category="drawer_close",
                     actions=[Act.press(target, "Escape")],
                     expected=[expect(ObservationType.DRAWER_CLOSED)], tags=["drawer"]),
            scenario(context, name="Backdrop click closes drawer", category="drawer_close",
                     actions=[Act.click(target, description="Click backdrop")],
                     expected=[expect(ObservationType.DRAWER_CLOSED)], tags=["drawer"]),
            scenario(context, name="Focus trapped while open", category="focus_trap",
                     actions=[Act.key_sequence(target, ["Tab", "Tab"])],
                     expected=[expect(ObservationType.FOCUS_TRAPPED)], tags=["drawer", "a11y"]),
            scenario(context, name="Responsive width", category="nav_responsive",
                     actions=[Act.resize(375, 812)],
                     expected=[expect(ObservationType.RESPONSIVE_LAYOUT), expect(ObservationType.NO_HORIZONTAL_SCROLL)],
                     tags=["drawer", "layout"]),
        ]


__all__ = ["DrawerStrategy"]
