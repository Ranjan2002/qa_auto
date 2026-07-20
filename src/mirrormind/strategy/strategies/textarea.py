"""Strategy for multi-line textareas."""

from __future__ import annotations

from typing import ClassVar

from ...models.explorer_models import ElementRole
from ..context import StrategyContext
from ..generator import (
    Act,
    expect,
    scenario,
    text_boundary_scenarios,
    text_editing_scenarios,
    text_payload_scenarios,
)
from ..models import ObservationType, TestScenario
from ..registry import register_strategy
from ..validators import layout_rules
from .base import BaseStrategy


@register_strategy
class TextareaStrategy(BaseStrategy):
    name: ClassVar[str] = "textarea"
    priority: ClassVar[int] = 60
    description: ClassVar[str] = "Multi-line text coverage including wrapping and vertical growth"
    target_role: ClassVar[ElementRole | None] = ElementRole.INPUT

    def matches(self, context: StrategyContext) -> bool:
        return context.tag == "textarea"

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        multiline = scenario(
            context, name="Many newlines", category="layout",
            actions=[Act.fill(context.selector, value="\n".join(f"line {i}" for i in range(40)))],
            expected=[expect(ObservationType.PROPER_WRAPPING), expect(ObservationType.VERTICAL_SCROLL_OK),
                      expect(ObservationType.NO_HORIZONTAL_SCROLL)],
            validations=layout_rules(),
            success=["Textarea grows or scrolls vertically without horizontal overflow"],
            tags=["layout", "multiline"],
        )
        long_word = scenario(
            context, name="Unbreakable long word", category="layout",
            actions=[Act.fill(context.selector, length=300, fill_char="x")],
            expected=[expect(ObservationType.PROPER_WRAPPING), expect(ObservationType.NO_HORIZONTAL_SCROLL)],
            validations=layout_rules(),
            tags=["layout"],
        )
        return [
            *text_boundary_scenarios(context),
            multiline,
            long_word,
            *text_payload_scenarios(context),
            *text_editing_scenarios(context),
        ]


__all__ = ["TextareaStrategy"]
