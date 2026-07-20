"""Layout/validation rule catalogs and TestPlan integrity checking."""

from __future__ import annotations

from .exceptions import StrategyValidationError
from .models import ExpectedBehavior, ObservationType, Priority, TestPlan, ValidationRule

# The layout invariants every text-based strategy must assert.
LAYOUT_RULES: tuple[ValidationRule, ...] = (
    ValidationRule(rule_id="layout.no_overflow", description="Content does not overflow its container", observation=ObservationType.NO_OVERFLOW, severity=Priority.HIGH),
    ValidationRule(rule_id="layout.no_clipping", description="Text is not clipped", observation=ObservationType.NO_CLIPPING, severity=Priority.HIGH),
    ValidationRule(rule_id="layout.no_overlap", description="No overlapping controls", observation=ObservationType.NO_OVERLAP, severity=Priority.HIGH),
    ValidationRule(rule_id="layout.wrapping", description="Text wraps properly", observation=ObservationType.PROPER_WRAPPING, severity=Priority.MEDIUM),
    ValidationRule(rule_id="layout.ellipsis", description="Ellipsis applied where appropriate", observation=ObservationType.ELLIPSIS_APPLIED, severity=Priority.LOW),
    ValidationRule(rule_id="layout.responsive", description="Layout is responsive", observation=ObservationType.RESPONSIVE_LAYOUT, severity=Priority.MEDIUM),
    ValidationRule(rule_id="layout.no_hscroll", description="No unexpected horizontal scrolling", observation=ObservationType.NO_HORIZONTAL_SCROLL, severity=Priority.MEDIUM),
    ValidationRule(rule_id="layout.vscroll", description="Vertical scrolling behaves correctly", observation=ObservationType.VERTICAL_SCROLL_OK, severity=Priority.LOW),
)

_COUNTER_RULE = ValidationRule(
    rule_id="feedback.counter",
    description="Character counter updates",
    observation=ObservationType.COUNTER_UPDATED,
    severity=Priority.MEDIUM,
)
_VALIDATION_RULE = ValidationRule(
    rule_id="feedback.validation_message",
    description="Validation messages appear when appropriate",
    observation=ObservationType.VALIDATION_MESSAGE,
    severity=Priority.MEDIUM,
)


def layout_rules(*, include_counter: bool = False, include_validation: bool = True) -> tuple[ValidationRule, ...]:
    rules = list(LAYOUT_RULES)
    if include_counter:
        rules.append(_COUNTER_RULE)
    if include_validation:
        rules.append(_VALIDATION_RULE)
    return tuple(rules)


def layout_expectations() -> tuple[ExpectedBehavior, ...]:
    return tuple(
        ExpectedBehavior(observation=rule.observation, description=rule.description)
        for rule in LAYOUT_RULES
    )


class PlanValidator:
    """Validates the structural integrity of a generated TestPlan."""

    def __init__(self, *, strict: bool = True) -> None:
        self._strict = strict

    def validate(self, plan: TestPlan) -> list[str]:
        issues: list[str] = []

        if not plan.scenarios:
            issues.append("plan has no scenarios")
        if not plan.strategy_name:
            issues.append("plan has no strategy name")
        if plan.estimated_execution_time < 0:
            issues.append("negative estimated execution time")

        seen_ids: set[str] = set()
        for scenario in plan.scenarios:
            sid = str(scenario.scenario_id)
            if sid in seen_ids:
                issues.append(f"duplicate scenario id {sid}")
            seen_ids.add(sid)
            if not scenario.actions and not scenario.expected:
                issues.append(f"scenario {scenario.name!r} has neither actions nor expectations")
            if not 0.0 <= scenario.risk.overall() <= 1.0:
                issues.append(f"scenario {scenario.name!r} has out-of-range risk")

        if self._strict and issues:
            raise StrategyValidationError("; ".join(issues))
        return issues


__all__ = ["LAYOUT_RULES", "PlanValidator", "layout_expectations", "layout_rules"]
