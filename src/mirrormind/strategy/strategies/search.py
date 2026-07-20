"""Strategy for search inputs."""

from __future__ import annotations

from typing import ClassVar

from ...models.explorer_models import ElementRole
from ..context import StrategyContext
from ..generator import Act, PayloadLibrary, expect, scenario
from ..models import ObservationType, TestScenario
from ..registry import register_strategy
from .base import BaseStrategy


@register_strategy
class SearchStrategy(BaseStrategy):
    name: ClassVar[str] = "search"
    priority: ClassVar[int] = 85
    description: ClassVar[str] = "Search-box coverage focused on query robustness"
    target_role: ClassVar[ElementRole | None] = ElementRole.INPUT

    def matches(self, context: StrategyContext) -> bool:
        if context.input_type == "search" or context.role_attr() in {"searchbox", "search"}:
            return True
        if context.tag == "input" and "search" in context.identity_text():
            return True
        return False

    def _run(self, context: StrategyContext, name: str, category: str, value: str,
             *, obs: ObservationType = ObservationType.RESULTS_UPDATED) -> TestScenario:
        target = context.selector
        return scenario(
            context, name=name, category=category,
            actions=[Act.fill(target, value=value), Act.press(target, "Enter")],
            expected=[expect(obs), expect(ObservationType.NO_UNHANDLED_EXCEPTION)],
            success=["Search executes and results (or an empty state) are shown"],
            failure=["Search crashes or produces an unhandled error"],
            tags=["search"],
        )

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        target = context.selector
        out = [
            scenario(context, name="Empty search", category="search_empty",
                     actions=[Act.clear(target), Act.press(target, "Enter")],
                     expected=[expect(ObservationType.EMPTY_STATE, "Graceful empty/no-op result")],
                     tags=["search"]),
            self._run(context, "Whitespace-only search", "search_special", "     "),
            self._run(context, "Emoji search", "search_special", "🔍😀 query"),
            self._run(context, "Numeric search", "search_basic", "1234567890"),
            self._run(context, "Mixed-language search", "search_special", "hello 你好 مرحبا"),
            self._run(context, "Special characters", "search_special",
                      PayloadLibrary.special_chars()[0].value),
            self._run(context, "Repeated words", "search_repeated", "spam " * 25),
            self._run(context, "Very long query", "search_long", "a" * 2000),
            scenario(context, name="Copy-paste query", category="search_copy_paste",
                     actions=[Act.paste(target, "pasted\tquery\nwith breaks"), Act.press(target, "Enter")],
                     expected=[expect(ObservationType.RESULTS_UPDATED)], tags=["search"]),
        ]
        return out


__all__ = ["SearchStrategy"]
