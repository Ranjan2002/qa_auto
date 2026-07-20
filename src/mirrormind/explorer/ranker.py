"""Heuristic interaction-value ranking for discovered elements.

Deterministic and LLM-free (per the v1 "heuristics-first" decision in
``docs/ARCHITECTURE.md``). Produces a 0..1 score expressing how worthwhile an
element is to interact with, used by downstream planning — the Explorer itself
only observes.
"""

from __future__ import annotations

from ..models.explorer_models import ElementRole

_ROLE_WEIGHT: dict[ElementRole, float] = {
    ElementRole.FORM: 0.85,
    ElementRole.CLICKABLE: 0.70,
    ElementRole.TAB: 0.65,
    ElementRole.LINK: 0.60,
    ElementRole.DROPDOWN: 0.60,
    ElementRole.CHECKBOX: 0.50,
    ElementRole.RADIO: 0.50,
    ElementRole.INPUT: 0.50,
    ElementRole.DIALOG: 0.45,
    ElementRole.NAVIGATION: 0.40,
    ElementRole.CARD: 0.35,
    ElementRole.TABLE: 0.30,
}


class ElementRanker:
    """Assigns a bounded interaction score to an element."""

    def score(
        self,
        *,
        role: ElementRole,
        has_text: bool,
        has_identifier: bool,
        interactable: bool,
    ) -> float:
        value = _ROLE_WEIGHT.get(role, 0.3)
        if has_text:
            value += 0.10
        if has_identifier:
            value += 0.10
        value += 0.05 if interactable else -0.30
        return max(0.0, min(1.0, round(value, 4)))


__all__ = ["ElementRanker"]
