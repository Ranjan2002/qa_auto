"""Base class for all pluggable test strategies."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar

from ...models.explorer_models import ElementRole
from ..context import StrategyContext
from ..models import TestScenario, TestStrategy


class BaseStrategy(ABC):
    """A strategy decides *how* one class of element is tested.

    Implementations declare when they apply (``matches``) and enumerate the
    granular test scenarios (``_scenarios``). ``build`` wraps them into an
    immutable :class:`TestStrategy`. Strategies never touch a browser.
    """

    name: ClassVar[str] = ""
    priority: ClassVar[int] = 0
    description: ClassVar[str] = ""
    target_role: ClassVar[ElementRole | None] = None

    @abstractmethod
    def matches(self, context: StrategyContext) -> bool:
        """Return True if this strategy should test the context's element."""

    @abstractmethod
    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        """Produce the ordered test scenarios for the element."""

    def build(self, context: StrategyContext) -> TestStrategy:
        scenarios = self._scenarios(context)
        limit = context.config.max_scenarios_per_strategy
        if limit is not None:
            scenarios = scenarios[:limit]
        return TestStrategy(
            strategy_name=self.name,
            description=self.description,
            target_role=self.target_role,
            scenarios=tuple(scenarios),
            metadata={"priority": self.priority},
        )


__all__ = ["BaseStrategy"]
