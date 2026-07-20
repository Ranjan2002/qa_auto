"""Strategy for single-line text-like inputs."""

from __future__ import annotations

from typing import ClassVar

from ...models.explorer_models import ElementRole
from ..context import StrategyContext
from ..generator import (
    text_boundary_scenarios,
    text_editing_scenarios,
    text_payload_scenarios,
)
from ..models import TestScenario
from ..registry import register_strategy
from .base import BaseStrategy

TEXT_TYPES = frozenset({"", "text", "email", "tel", "url", "number"})


@register_strategy
class TextInputStrategy(BaseStrategy):
    name: ClassVar[str] = "text_input"
    priority: ClassVar[int] = 40
    description: ClassVar[str] = "Comprehensive coverage of a single-line text input"
    target_role: ClassVar[ElementRole | None] = ElementRole.INPUT

    def matches(self, context: StrategyContext) -> bool:
        return context.tag == "input" and context.input_type in TEXT_TYPES

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        return [
            *text_boundary_scenarios(context),
            *text_payload_scenarios(context),
            *text_editing_scenarios(context),
        ]


__all__ = ["TextInputStrategy"]
