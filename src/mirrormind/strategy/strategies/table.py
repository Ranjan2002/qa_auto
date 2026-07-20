"""Strategy for tables / data grids."""

from __future__ import annotations

from typing import ClassVar

from ...models.explorer_models import ElementRole
from ..context import StrategyContext
from ..generator import Act, expect, scenario
from ..models import ActionType, ObservationType, TestScenario
from ..registry import register_strategy
from ..validators import layout_rules
from .base import BaseStrategy


@register_strategy
class TableStrategy(BaseStrategy):
    name: ClassVar[str] = "table"
    priority: ClassVar[int] = 70
    description: ClassVar[str] = "Data-table coverage: sort, filter, paginate, select, keyboard"
    target_role: ClassVar[ElementRole | None] = ElementRole.TABLE

    def matches(self, context: StrategyContext) -> bool:
        return (
            context.tag == "table"
            or context.role is ElementRole.TABLE
            or context.role_attr() in {"table", "grid", "treegrid"}
        )

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        target = context.selector
        return [
            scenario(context, name="Sort by column", category="sorting",
                     actions=[Act.intent(ActionType.SORT, target, options={"column": "first"},
                                         description="Click a sortable column header")],
                     expected=[expect(ObservationType.SORT_APPLIED)],
                     success=["Rows reorder consistently and toggle asc/desc"], tags=["table"]),
            scenario(context, name="Filter rows", category="filtering",
                     actions=[Act.intent(ActionType.FILTER, target, options={"query": "sample"},
                                         description="Apply a column/global filter")],
                     expected=[expect(ObservationType.FILTER_APPLIED), expect(ObservationType.EMPTY_STATE,
                               "Empty state shown when no matches")], tags=["table"]),
            scenario(context, name="Paginate", category="pagination",
                     actions=[Act.intent(ActionType.PAGINATE, target, options={"page": "next"},
                                         description="Advance to next page")],
                     expected=[expect(ObservationType.PAGE_CHANGED)], tags=["table"]),
            scenario(context, name="Long cell text", category="table_long_text",
                     actions=[Act.intent(ActionType.WAIT, target, options={"note": "render long-text row"})],
                     expected=[expect(ObservationType.NO_OVERFLOW), expect(ObservationType.ELLIPSIS_APPLIED)],
                     validations=layout_rules(), tags=["table", "layout"]),
            scenario(context, name="Empty table state", category="empty_table",
                     actions=[Act.intent(ActionType.FILTER, target, options={"query": "__no_match__"})],
                     expected=[expect(ObservationType.EMPTY_STATE)], tags=["table"]),
            scenario(context, name="Large dataset performance", category="large_dataset",
                     actions=[Act.intent(ActionType.WAIT, target, options={"rows": 10000, "note": "render/scroll"})],
                     expected=[expect(ObservationType.VERTICAL_SCROLL_OK), expect(ObservationType.NO_CONSOLE_ERROR)],
                     tags=["table", "performance"]),
            scenario(context, name="Row selection", category="selection",
                     actions=[Act.click(target, description="Toggle a row/select-all checkbox")],
                     expected=[expect(ObservationType.ROW_SELECTED)], tags=["table"]),
            scenario(context, name="Keyboard navigation", category="table_keyboard",
                     actions=[Act.key_sequence(target, ["ArrowDown", "ArrowRight", "Space"])],
                     expected=[expect(ObservationType.KEYBOARD_NAVIGABLE)], tags=["table", "keyboard"]),
        ]


__all__ = ["TableStrategy"]
