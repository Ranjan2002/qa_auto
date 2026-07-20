"""Strategy for modal dialogs."""

from __future__ import annotations

from typing import ClassVar

from ...models.explorer_models import ElementRole
from ..context import StrategyContext
from ..generator import Act, expect, scenario
from ..models import ObservationType, TestScenario
from ..registry import register_strategy
from .base import BaseStrategy


@register_strategy
class ModalStrategy(BaseStrategy):
    name: ClassVar[str] = "modal"
    priority: ClassVar[int] = 80
    description: ClassVar[str] = "Modal dialog behaviour: focus trap, dismissal, scroll lock"
    target_role: ClassVar[ElementRole | None] = ElementRole.DIALOG

    def matches(self, context: StrategyContext) -> bool:
        return (
            context.role is ElementRole.DIALOG
            or context.tag == "dialog"
            or context.role_attr() in {"dialog", "alertdialog"}
        )

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        target = context.selector
        return [
            scenario(context, name="Focus is trapped inside modal", category="focus_trap",
                     actions=[Act.key_sequence(target, ["Tab", "Tab", "Tab"])],
                     expected=[expect(ObservationType.FOCUS_TRAPPED, "Tab cycles within modal", critical=True)],
                     failure=["Focus escapes to background content"], tags=["modal", "a11y"]),
            scenario(context, name="Escape closes modal", category="modal_close",
                     actions=[Act.press(target, "Escape")],
                     expected=[expect(ObservationType.MODAL_CLOSED)], tags=["modal"]),
            scenario(context, name="Backdrop click closes modal", category="modal_close",
                     actions=[Act.click(target, description="Click backdrop/overlay")],
                     expected=[expect(ObservationType.MODAL_CLOSED)], tags=["modal"]),
            scenario(context, name="Background scroll is locked", category="scroll_lock",
                     actions=[Act.scroll(target, dy=500)],
                     expected=[expect(ObservationType.SCROLL_LOCKED, "Background does not scroll")],
                     failure=["Background scrolls behind the modal"], tags=["modal"]),
            scenario(context, name="Close button dismisses modal", category="modal_close",
                     actions=[Act.click(target, description="Click close/'X' control")],
                     expected=[expect(ObservationType.MODAL_CLOSED), expect(ObservationType.FOCUS_MOVED,
                               "Focus returns to trigger")], tags=["modal", "a11y"]),
        ]


__all__ = ["ModalStrategy"]
