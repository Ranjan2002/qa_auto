"""Strategy for images."""

from __future__ import annotations

from typing import ClassVar

from ..context import StrategyContext
from ..generator import Act, expect, scenario
from ..models import ActionType, ObservationType, TestScenario
from ..registry import register_strategy
from .base import BaseStrategy


@register_strategy
class ImageStrategy(BaseStrategy):
    name: ClassVar[str] = "image"
    priority: ClassVar[int] = 65
    description: ClassVar[str] = "Image accessibility, loading and responsiveness coverage"

    def matches(self, context: StrategyContext) -> bool:
        return context.tag == "img" or context.role_attr() == "img"

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        target = context.selector
        has_alt = context.attr("alt") is not None
        return [
            scenario(context, name="Alt text present", category="image_alt",
                     actions=[Act.intent(ActionType.WAIT, target, options={"note": "inspect alt attribute"})],
                     expected=[expect(ObservationType.ALT_TEXT_PRESENT, "Meaningful alt text (or empty for decorative)",
                                      critical=not has_alt)],
                     failure=["Informative image lacks alt text"], tags=["image", "a11y"]),
            scenario(context, name="Broken source handled", category="image_broken",
                     actions=[Act.intent(ActionType.WAIT, target, options={"note": "simulate broken src"})],
                     expected=[expect(ObservationType.IMAGE_BROKEN_HANDLED, "Fallback/placeholder shown")],
                     failure=["Broken image shows raw broken-image glyph and breaks layout"], tags=["image"]),
            scenario(context, name="Responsive scaling", category="image_responsive",
                     actions=[Act.resize(375, 812)],
                     expected=[expect(ObservationType.RESPONSIVE_LAYOUT), expect(ObservationType.NO_HORIZONTAL_SCROLL)],
                     tags=["image", "layout"]),
            scenario(context, name="Lazy-loading behaviour", category="image_lazy",
                     actions=[Act.scroll(target, dy=1200)],
                     expected=[expect(ObservationType.IMAGE_LOADED), expect(ObservationType.LAZY_LOADED)],
                     tags=["image"]),
        ]


__all__ = ["ImageStrategy"]
