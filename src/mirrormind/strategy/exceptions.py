"""Exception hierarchy for the Strategy Engine."""

from __future__ import annotations


class StrategyError(Exception):
    """Base class for all Strategy Engine errors."""


class NoStrategyFoundError(StrategyError):
    """No registered strategy matched the target element."""


class DuplicateStrategyError(StrategyError):
    """A strategy with the same name is already registered."""


class StrategyValidationError(StrategyError):
    """A generated TestPlan failed integrity validation."""


class ConfigurationError(StrategyError):
    """Invalid strategy configuration."""


class ScoringError(StrategyError):
    """A risk/score computation failed."""


__all__ = [
    "ConfigurationError",
    "DuplicateStrategyError",
    "NoStrategyFoundError",
    "ScoringError",
    "StrategyError",
    "StrategyValidationError",
]
