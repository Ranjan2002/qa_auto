"""Strategy for pagination controls."""

from __future__ import annotations

from typing import ClassVar

from ...models.explorer_models import ElementRole
from ..context import StrategyContext
from ..generator import Act, expect, scenario
from ..models import ActionType, ObservationType, TestScenario
from ..registry import register_strategy
from .base import BaseStrategy

_PAGER_CLASSES = ("pagination", "pager", "page-nav", "paginator")


@register_strategy
class PaginationStrategy(BaseStrategy):
    name: ClassVar[str] = "pagination"
    priority: ClassVar[int] = 82
    description: ClassVar[str] = "Pagination navigation and boundary coverage"

    def matches(self, context: StrategyContext) -> bool:
        if context.has_class(*_PAGER_CLASSES):
            return True
        label = (context.attr("aria-label") or "").lower()
        return "pagination" in label or "pager" in label

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        target = context.selector

        def paginate(page: str, desc: str) -> TestScenario:
            return scenario(
                context, name=desc, category="page_next" if page in {"next", "last"} else "page_prev",
                actions=[Act.intent(ActionType.PAGINATE, target, options={"page": page}, description=desc)],
                expected=[expect(ObservationType.PAGE_CHANGED)], tags=["pagination"],
            )

        return [
            paginate("next", "Next page"),
            paginate("prev", "Previous page"),
            paginate("first", "First page"),
            paginate("last", "Last page"),
            scenario(context, name="Jump to specific page", category="page_jump",
                     actions=[Act.intent(ActionType.PAGINATE, target, options={"page": 3},
                                         description="Jump to page 3")],
                     expected=[expect(ObservationType.PAGE_CHANGED)], tags=["pagination"]),
            scenario(context, name="Previous disabled on first page", category="page_boundary",
                     actions=[Act.intent(ActionType.PAGINATE, target, options={"page": "prev", "at": "first"},
                                         description="Attempt previous while on first page")],
                     expected=[expect(ObservationType.ELEMENT_DISABLED, "Prev disabled at lower bound", critical=True)],
                     failure=["Previous navigates below page 1"], tags=["pagination", "boundary"]),
            scenario(context, name="Next disabled on last page", category="page_boundary",
                     actions=[Act.intent(ActionType.PAGINATE, target, options={"page": "next", "at": "last"},
                                         description="Attempt next while on last page")],
                     expected=[expect(ObservationType.ELEMENT_DISABLED, "Next disabled at upper bound", critical=True)],
                     failure=["Next navigates beyond the last page"], tags=["pagination", "boundary"]),
        ]


__all__ = ["PaginationStrategy"]
