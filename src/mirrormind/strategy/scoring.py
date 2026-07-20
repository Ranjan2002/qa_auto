"""Risk / complexity / cost / confidence / business-impact scoring."""

from __future__ import annotations

from collections.abc import Sequence

from .models import Priority, RiskScore, TestScenario
from .rules import ScoringWeights

# (risk, complexity, execution_cost, confidence, business_impact) per category.
_DEFAULT: tuple[float, float, float, float, float] = (0.30, 0.30, 0.30, 0.70, 0.30)

CATEGORY_RISK: dict[str, tuple[float, float, float, float, float]] = {
    # text boundaries
    "empty": (0.35, 0.20, 0.15, 0.80, 0.35),
    "boundary_min": (0.45, 0.30, 0.20, 0.75, 0.40),
    "boundary_max": (0.55, 0.40, 0.30, 0.70, 0.50),
    "boundary_max_plus_1": (0.80, 0.55, 0.35, 0.65, 0.70),
    "long_string": (0.60, 0.55, 0.60, 0.65, 0.55),
    # payload families
    "unicode": (0.45, 0.45, 0.30, 0.70, 0.45),
    "emoji": (0.45, 0.45, 0.30, 0.70, 0.40),
    "rtl": (0.50, 0.55, 0.35, 0.65, 0.50),
    "mixed_language": (0.50, 0.55, 0.35, 0.65, 0.50),
    "whitespace": (0.40, 0.35, 0.20, 0.75, 0.35),
    "special_chars": (0.55, 0.45, 0.30, 0.70, 0.50),
    "sql_injection": (0.95, 0.70, 0.40, 0.60, 0.95),
    "html_injection": (0.90, 0.70, 0.40, 0.60, 0.90),
    "js_injection": (0.95, 0.75, 0.40, 0.60, 0.95),
    "copy_paste": (0.45, 0.40, 0.30, 0.70, 0.40),
    "rapid_typing": (0.55, 0.50, 0.35, 0.65, 0.45),
    "delete_all": (0.40, 0.35, 0.25, 0.75, 0.35),
    "undo_redo": (0.45, 0.55, 0.35, 0.55, 0.35),
    "layout": (0.50, 0.45, 0.35, 0.65, 0.55),
    # buttons / clicks
    "single_click": (0.20, 0.15, 0.15, 0.90, 0.40),
    "double_click": (0.55, 0.35, 0.20, 0.70, 0.60),
    "rapid_click": (0.70, 0.45, 0.30, 0.60, 0.75),
    "keyboard_activation": (0.35, 0.35, 0.20, 0.75, 0.50),
    "disabled_state": (0.45, 0.30, 0.15, 0.80, 0.55),
    "loading_state": (0.60, 0.45, 0.30, 0.65, 0.70),
    # links / nav
    "link_click": (0.25, 0.20, 0.20, 0.85, 0.45),
    "external_link": (0.40, 0.35, 0.25, 0.70, 0.45),
    "new_tab": (0.35, 0.35, 0.25, 0.70, 0.40),
    "broken_link": (0.65, 0.40, 0.30, 0.60, 0.65),
    "hover": (0.25, 0.30, 0.20, 0.75, 0.35),
    "nav_traverse": (0.30, 0.35, 0.30, 0.75, 0.45),
    "nav_active": (0.30, 0.35, 0.20, 0.75, 0.40),
    "nav_responsive": (0.45, 0.50, 0.40, 0.65, 0.50),
    # selection controls
    "select_option": (0.30, 0.30, 0.20, 0.80, 0.50),
    "invalid_option": (0.60, 0.45, 0.25, 0.65, 0.55),
    "keyboard_nav": (0.35, 0.45, 0.30, 0.70, 0.45),
    "type_ahead": (0.40, 0.50, 0.30, 0.65, 0.40),
    "empty_select": (0.40, 0.30, 0.20, 0.75, 0.45),
    "check": (0.25, 0.20, 0.15, 0.85, 0.45),
    "uncheck": (0.25, 0.20, 0.15, 0.85, 0.45),
    "toggle": (0.40, 0.35, 0.25, 0.70, 0.45),
    "single_selection": (0.55, 0.45, 0.25, 0.70, 0.60),
    # overlays
    "modal_open": (0.45, 0.45, 0.30, 0.70, 0.55),
    "modal_close": (0.50, 0.45, 0.30, 0.65, 0.55),
    "focus_trap": (0.65, 0.60, 0.40, 0.55, 0.65),
    "scroll_lock": (0.50, 0.50, 0.35, 0.60, 0.50),
    "drawer_open": (0.45, 0.45, 0.30, 0.70, 0.50),
    "drawer_close": (0.50, 0.45, 0.30, 0.65, 0.50),
    "tooltip_show": (0.30, 0.35, 0.25, 0.75, 0.35),
    "tooltip_hide": (0.30, 0.35, 0.25, 0.75, 0.35),
    "aria_describe": (0.35, 0.35, 0.20, 0.70, 0.45),
    # tables
    "sorting": (0.45, 0.50, 0.40, 0.70, 0.55),
    "filtering": (0.50, 0.55, 0.45, 0.65, 0.60),
    "pagination": (0.45, 0.50, 0.40, 0.70, 0.55),
    "selection": (0.45, 0.45, 0.35, 0.70, 0.55),
    "empty_table": (0.40, 0.35, 0.25, 0.75, 0.45),
    "large_dataset": (0.70, 0.65, 0.70, 0.60, 0.65),
    "table_long_text": (0.55, 0.50, 0.40, 0.65, 0.55),
    "table_keyboard": (0.40, 0.45, 0.35, 0.70, 0.45),
    # pagination controls
    "page_next": (0.35, 0.35, 0.30, 0.75, 0.50),
    "page_prev": (0.35, 0.35, 0.30, 0.75, 0.50),
    "page_boundary": (0.55, 0.45, 0.30, 0.65, 0.55),
    "page_jump": (0.50, 0.45, 0.35, 0.65, 0.50),
    # images
    "image_alt": (0.45, 0.25, 0.15, 0.80, 0.55),
    "image_broken": (0.60, 0.35, 0.25, 0.65, 0.55),
    "image_responsive": (0.50, 0.50, 0.40, 0.65, 0.50),
    "image_lazy": (0.40, 0.45, 0.35, 0.70, 0.40),
    # uploads
    "empty_upload": (0.45, 0.30, 0.20, 0.75, 0.55),
    "huge_file": (0.80, 0.60, 0.75, 0.60, 0.70),
    "wrong_extension": (0.85, 0.55, 0.35, 0.60, 0.85),
    "zero_byte": (0.65, 0.45, 0.25, 0.65, 0.60),
    "duplicate_upload": (0.50, 0.45, 0.35, 0.65, 0.50),
    "cancel_upload": (0.55, 0.50, 0.35, 0.60, 0.50),
    "long_filename": (0.60, 0.45, 0.30, 0.65, 0.50),
    "unicode_filename": (0.60, 0.50, 0.30, 0.65, 0.50),
    # calendar
    "leap_year": (0.70, 0.55, 0.30, 0.60, 0.65),
    "past_date": (0.45, 0.40, 0.25, 0.70, 0.55),
    "future_date": (0.45, 0.40, 0.25, 0.70, 0.55),
    "timezone": (0.75, 0.70, 0.40, 0.55, 0.70),
    "dst": (0.80, 0.75, 0.40, 0.50, 0.70),
    "manual_date": (0.55, 0.50, 0.30, 0.65, 0.55),
    "invalid_date": (0.70, 0.55, 0.30, 0.65, 0.65),
    # search
    "search_empty": (0.35, 0.25, 0.20, 0.80, 0.45),
    "search_basic": (0.30, 0.30, 0.25, 0.80, 0.50),
    "search_special": (0.60, 0.45, 0.30, 0.65, 0.55),
    "search_long": (0.55, 0.50, 0.45, 0.65, 0.50),
    "search_repeated": (0.40, 0.40, 0.30, 0.70, 0.40),
    "search_copy_paste": (0.45, 0.40, 0.30, 0.70, 0.40),
    # keyboard fallback
    "focus_tab": (0.30, 0.30, 0.20, 0.80, 0.45),
    "keyboard_activate": (0.35, 0.35, 0.20, 0.75, 0.50),
    "focus_visible": (0.40, 0.30, 0.20, 0.75, 0.55),
    "escape_key": (0.35, 0.35, 0.20, 0.75, 0.40),
}


class RiskScorer:
    """Computes per-scenario and aggregate risk scores."""

    def __init__(self, weights: ScoringWeights | None = None) -> None:
        self._weights = weights or ScoringWeights()

    def score(
        self,
        category: str,
        *,
        risk: float | None = None,
        complexity: float | None = None,
        execution_cost: float | None = None,
        confidence: float | None = None,
        business_impact: float | None = None,
    ) -> RiskScore:
        base = CATEGORY_RISK.get(category, _DEFAULT)
        values = list(base)
        for index, override in enumerate(
            (risk, complexity, execution_cost, confidence, business_impact)
        ):
            if override is not None:
                values[index] = max(0.0, min(1.0, override))
        return RiskScore(
            risk=values[0],
            complexity=values[1],
            execution_cost=values[2],
            confidence=values[3],
            business_impact=values[4],
        )

    def overall(self, score: RiskScore) -> float:
        w = self._weights
        value = (
            w.risk * score.risk
            + w.business_impact * score.business_impact
            + w.complexity * score.complexity
            + w.low_confidence * (1.0 - score.confidence)
        )
        return max(0.0, min(1.0, value))

    def priority(self, score: RiskScore) -> Priority:
        return Priority.from_score(self.overall(score))

    def aggregate(self, scenarios: Sequence[TestScenario]) -> RiskScore:
        if not scenarios:
            return RiskScore(
                risk=0.0, complexity=0.0, execution_cost=0.0, confidence=1.0, business_impact=0.0
            )
        risks = [s.risk for s in scenarios]
        count = len(risks)
        return RiskScore(
            risk=max(r.risk for r in risks),
            complexity=sum(r.complexity for r in risks) / count,
            execution_cost=min(1.0, sum(r.execution_cost for r in risks) / count),
            confidence=min(r.confidence for r in risks),
            business_impact=max(r.business_impact for r in risks),
        )


__all__ = ["CATEGORY_RISK", "RiskScorer"]
