"""Strategy for select / dropdown controls."""

from __future__ import annotations

from typing import ClassVar

from ...models.explorer_models import ElementRole
from ..context import StrategyContext
from ..generator import Act, expect, scenario
from ..models import ObservationType, TestScenario
from ..registry import register_strategy
from .base import BaseStrategy


@register_strategy
class DropdownStrategy(BaseStrategy):
    name: ClassVar[str] = "dropdown"
    priority: ClassVar[int] = 70
    description: ClassVar[str] = "Dropdown / select coverage"
    target_role: ClassVar[ElementRole | None] = ElementRole.DROPDOWN

    def matches(self, context: StrategyContext) -> bool:
        return (
            context.tag == "select"
            or context.role is ElementRole.DROPDOWN
            or context.role_attr() in {"listbox", "combobox"}
        )

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        target = context.selector
        return [
            scenario(context, name="Select first option", category="select_option",
                     actions=[Act.select_option(target, index=0)],
                     expected=[expect(ObservationType.OPTION_SELECTED)], tags=["dropdown"]),
            scenario(context, name="Select last option", category="select_option",
                     actions=[Act.select_option(target, index=-1)],
                     expected=[expect(ObservationType.OPTION_SELECTED)], tags=["dropdown"]),
            scenario(context, name="Select invalid / non-existent option", category="invalid_option",
                     actions=[Act.select_option(target, label="__does_not_exist__")],
                     expected=[expect(ObservationType.VALUE_REJECTED, "Invalid option not selectable")],
                     failure=["Invalid option is silently accepted"], tags=["dropdown"]),
            scenario(context, name="Keyboard navigation", category="keyboard_nav",
                     actions=[Act.focus(target), Act.key_sequence(target, ["ArrowDown", "ArrowDown", "Enter"])],
                     expected=[expect(ObservationType.OPTION_SELECTED), expect(ObservationType.KEYBOARD_NAVIGABLE)],
                     tags=["dropdown", "keyboard"]),
            scenario(context, name="Type-ahead selection", category="type_ahead",
                     actions=[Act.focus(target), Act.type_text(target, "a")],
                     expected=[expect(ObservationType.OPTION_SELECTED)], tags=["dropdown"]),
            scenario(context, name="Reopen and reselect", category="select_option",
                     actions=[Act.select_option(target, index=0), Act.select_option(target, index=1)],
                     expected=[expect(ObservationType.OPTION_SELECTED), expect(ObservationType.SINGLE_SELECTION)],
                     tags=["dropdown"]),
        ]


__all__ = ["DropdownStrategy"]
