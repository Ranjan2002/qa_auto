"""TestPlanner — turns a strategy's scenarios into an immutable TestPlan."""

from __future__ import annotations

from .context import StrategyContext
from .exceptions import NoStrategyFoundError
from .models import ElementRef, Priority, TestPlan
from .registry import StrategyRegistry
from .validators import PlanValidator


class TestPlanner:
    """Selects a strategy, generates scenarios, and assembles a scored plan."""

    def __init__(self, registry: StrategyRegistry, *, validator: PlanValidator | None = None) -> None:
        self._registry = registry
        self._validator = validator or PlanValidator()

    def plan(self, context: StrategyContext) -> TestPlan:
        strategy = self._registry.select(context)
        if strategy is None:
            raise NoStrategyFoundError(
                f"No strategy matched element {context.element.element_id!r} "
                f"(tag={context.tag!r}, type={context.input_type!r}, role={context.role.value!r})"
            )

        test_strategy = strategy.build(context)
        scenarios = test_strategy.scenarios

        risk = context.scorer.aggregate(scenarios)
        aggregate_priority = context.scorer.priority(risk)
        scenario_priority = max((s.priority for s in scenarios), default=Priority.TRIVIAL)
        priority = Priority(max(int(aggregate_priority), int(scenario_priority)))
        estimated = sum(s.estimated_seconds for s in scenarios)

        plan = TestPlan.build(
            target=ElementRef.from_element(context.element),
            strategy_name=strategy.name,
            scenarios=scenarios,
            risk_score=risk,
            priority=priority,
            estimated_execution_time=estimated,
            metadata={
                "strategy_description": strategy.description,
                "strategy_priority": strategy.priority,
                "scenario_count": len(scenarios),
            },
        )
        self._validator.validate(plan)
        return plan


__all__ = ["TestPlanner"]
