"""StrategyEngine — the public facade of the Strategy Engine.

Consumes Explorer output (ElementModel / PageModel) and produces immutable
TestPlans. It selects strategies, generates scenarios and scores them. It never
touches a browser and executes nothing.
"""

from __future__ import annotations

from collections.abc import Iterable

from ..models.explorer_models import ElementModel, PageModel
from ..utils.logging import Logger, get_logger
from . import strategies as _strategies  # noqa: F401 - import registers built-ins
from .context import PageContext, StrategyContext, Viewport
from .exceptions import NoStrategyFoundError
from .models import TestPlan
from .planner import TestPlanner
from .registry import StrategyRegistry, default_registry
from .rules import StrategyConfig
from .scoring import RiskScorer
from .validators import PlanValidator


class StrategyEngine:
    """Generates test plans for discovered elements and pages."""

    def __init__(
        self,
        config: StrategyConfig | None = None,
        *,
        registry: StrategyRegistry | None = None,
        logger: Logger | None = None,
    ) -> None:
        self._config = config or StrategyConfig()
        self._registry = registry or default_registry
        self._log = logger or get_logger("mirrormind.strategy")
        self._scorer = RiskScorer(self._config.weights)
        self._planner = TestPlanner(
            self._registry, validator=PlanValidator(strict=self._config.strict_validation)
        )

    @property
    def config(self) -> StrategyConfig:
        return self._config

    @property
    def registry(self) -> StrategyRegistry:
        return self._registry

    def _context(
        self,
        element: ElementModel,
        *,
        config: StrategyConfig | None,
        page: PageContext | None,
    ) -> StrategyContext:
        active = config or self._config
        scorer = self._scorer if active is self._config else RiskScorer(active.weights)
        return StrategyContext(element=element, config=active, scorer=scorer, page=page)

    def select_strategy(self, element: ElementModel) -> str | None:
        """Return the name of the strategy that would test ``element``, if any."""
        strategy = self._registry.select(self._context(element, config=None, page=None))
        return strategy.name if strategy is not None else None

    def plan_element(
        self,
        element: ElementModel,
        *,
        page: PageContext | None = None,
        config: StrategyConfig | None = None,
    ) -> TestPlan:
        context = self._context(element, config=config, page=page)
        plan = self._planner.plan(context)
        self._log.info(
            "strategy.plan_created",
            element_id=element.element_id,
            strategy=plan.strategy_name,
            scenarios=len(plan.scenarios),
            priority=int(plan.priority),
            risk=round(plan.risk_score.overall(), 3),
        )
        return plan

    def plan_elements(
        self,
        elements: Iterable[ElementModel],
        *,
        page: PageContext | None = None,
        config: StrategyConfig | None = None,
        skip_unmatched: bool = True,
    ) -> list[TestPlan]:
        plans: list[TestPlan] = []
        for element in elements:
            try:
                plans.append(self.plan_element(element, page=page, config=config))
            except NoStrategyFoundError:
                if not skip_unmatched:
                    raise
                self._log.debug("strategy.no_match", element_id=element.element_id)
        return plans

    def plan_page(
        self, page: PageModel, *, config: StrategyConfig | None = None, skip_unmatched: bool = True
    ) -> list[TestPlan]:
        page_context = PageContext(
            url=page.url,
            viewport=None,
            element_count=len(page.elements),
        )
        return self.plan_elements(
            page.elements, page=page_context, config=config, skip_unmatched=skip_unmatched
        )


__all__ = ["PageContext", "StrategyEngine", "Viewport"]
