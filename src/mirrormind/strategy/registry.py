"""Pluggable strategy registry with automatic, priority-based selection."""

from __future__ import annotations

from .context import StrategyContext
from .exceptions import DuplicateStrategyError
from .strategies.base import BaseStrategy


class StrategyRegistry:
    """Holds strategies and selects the highest-priority match for an element."""

    def __init__(self) -> None:
        self._strategies: list[BaseStrategy] = []
        self._by_name: dict[str, BaseStrategy] = {}

    def register(self, strategy: BaseStrategy) -> BaseStrategy:
        if strategy.name in self._by_name:
            raise DuplicateStrategyError(f"Strategy {strategy.name!r} is already registered")
        self._strategies.append(strategy)
        self._by_name[strategy.name] = strategy
        self._strategies.sort(key=lambda s: s.priority, reverse=True)
        return strategy

    def register_class(self, strategy_cls: type[BaseStrategy]) -> BaseStrategy:
        return self.register(strategy_cls())

    def unregister(self, name: str) -> bool:
        strategy = self._by_name.pop(name, None)
        if strategy is None:
            return False
        self._strategies.remove(strategy)
        return True

    def get(self, name: str) -> BaseStrategy | None:
        return self._by_name.get(name)

    def all(self) -> tuple[BaseStrategy, ...]:
        return tuple(self._strategies)

    def select(self, context: StrategyContext) -> BaseStrategy | None:
        for strategy in self._strategies:
            if strategy.matches(context):
                return strategy
        return None


# Process-wide registry populated by @register_strategy at import time.
default_registry = StrategyRegistry()


def register_strategy(strategy_cls: type[BaseStrategy]) -> type[BaseStrategy]:
    """Class decorator registering a strategy instance in the default registry."""
    default_registry.register(strategy_cls())
    return strategy_cls


__all__ = ["StrategyRegistry", "default_registry", "register_strategy"]
