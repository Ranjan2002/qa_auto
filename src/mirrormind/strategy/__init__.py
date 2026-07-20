"""MirrorMind Strategy Engine.

Decides *how* every discovered element should be tested and produces immutable
TestPlans. It never executes browser actions — execution is a separate concern.
"""

from __future__ import annotations

from .context import PageContext, StrategyContext, Viewport
from .engine import StrategyEngine
from .exceptions import (
    ConfigurationError,
    DuplicateStrategyError,
    NoStrategyFoundError,
    ScoringError,
    StrategyError,
    StrategyValidationError,
)
from .models import (
    ActionType,
    BoundaryCase,
    ElementRef,
    ExpectedBehavior,
    ObservationType,
    Priority,
    RiskScore,
    TestAction,
    TestPlan,
    TestScenario,
    TestStrategy,
    ValidationRule,
)
from .planner import TestPlanner
from .registry import StrategyRegistry, default_registry, register_strategy
from .rules import LengthLadder, PayloadToggles, ScoringWeights, StrategyConfig
from .scoring import RiskScorer
from .strategies.base import BaseStrategy
from .validators import PlanValidator, layout_rules

__all__ = [
    "ActionType",
    "BaseStrategy",
    "BoundaryCase",
    "ConfigurationError",
    "DuplicateStrategyError",
    "ElementRef",
    "ExpectedBehavior",
    "LengthLadder",
    "NoStrategyFoundError",
    "ObservationType",
    "PageContext",
    "PayloadToggles",
    "PlanValidator",
    "Priority",
    "RiskScore",
    "RiskScorer",
    "ScoringError",
    "ScoringWeights",
    "StrategyConfig",
    "StrategyContext",
    "StrategyEngine",
    "StrategyError",
    "StrategyRegistry",
    "StrategyValidationError",
    "TestAction",
    "TestPlan",
    "TestPlanner",
    "TestScenario",
    "TestStrategy",
    "ValidationRule",
    "Viewport",
    "default_registry",
    "layout_rules",
    "register_strategy",
]
