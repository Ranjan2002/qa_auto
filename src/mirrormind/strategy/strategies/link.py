"""Strategy for hyperlinks."""

from __future__ import annotations

from typing import ClassVar

from ...models.explorer_models import ElementRole
from ..context import StrategyContext
from ..generator import Act, expect, scenario
from ..models import ObservationType, TestScenario
from ..registry import register_strategy
from .base import BaseStrategy


@register_strategy
class LinkStrategy(BaseStrategy):
    name: ClassVar[str] = "link"
    priority: ClassVar[int] = 55
    description: ClassVar[str] = "Hyperlink navigation coverage"
    target_role: ClassVar[ElementRole | None] = ElementRole.LINK

    def matches(self, context: StrategyContext) -> bool:
        if context.role is ElementRole.LINK:
            return True
        return context.tag == "a" and (context.element.href is not None or context.attr("href") is not None)

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        target = context.selector
        href = context.element.href or context.attr("href") or ""
        new_tab = (context.attr("target") or "") == "_blank"
        out = [
            scenario(context, name="Activate link", category="link_click",
                     actions=[Act.click(target)],
                     expected=[expect(ObservationType.NAVIGATION_OCCURRED), expect(ObservationType.NO_CONSOLE_ERROR)],
                     success=[f"Navigation to {href or 'target'} occurs"], tags=["link"]),
            scenario(context, name="Keyboard activation", category="keyboard_activation",
                     actions=[Act.focus(target), Act.press(target, "Enter")],
                     expected=[expect(ObservationType.NAVIGATION_OCCURRED), expect(ObservationType.FOCUS_VISIBLE)],
                     tags=["link", "keyboard"]),
            scenario(context, name="Hover affordance", category="hover",
                     actions=[Act.hover(target)],
                     expected=[expect(ObservationType.FOCUS_VISIBLE, "Hover/focus affordance present")],
                     tags=["link"]),
            scenario(context, name="Href integrity", category="broken_link",
                     actions=[Act.click(target)],
                     expected=[expect(ObservationType.NO_NAVIGATION if not href else ObservationType.URL_CHANGED,
                                      "Href resolves (not empty/#/broken)")],
                     failure=["Link points to empty, '#', or a broken target"], tags=["link"]),
        ]
        if new_tab:
            out.append(scenario(context, name="Opens new tab safely", category="new_tab",
                                actions=[Act.click(target)],
                                expected=[expect(ObservationType.OPENS_NEW_TAB, "rel=noopener present")],
                                failure=["target=_blank without rel=noopener"], tags=["link", "security"]))
        return out


__all__ = ["LinkStrategy"]
