"""Configuration / rule engine for the Strategy Engine.

All generation behaviour is data-driven and overridable. Users tune coverage,
payload sets, scoring weights and safety limits via :class:`StrategyConfig`
without touching engine source — and they can supply their own config per run.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class LengthLadder(BaseModel):
    """Increasing input lengths used when no maxlength is present."""

    model_config = ConfigDict(validate_assignment=True)

    steps: tuple[int, ...] = (1, 10, 50, 100, 500, 1000, 5000, 10000)
    safety_limit: int = Field(default=10_000, ge=1)

    def bounded(self) -> tuple[int, ...]:
        return tuple(step for step in self.steps if step <= self.safety_limit)


class PayloadToggles(BaseModel):
    """Which payload families text-based strategies emit."""

    model_config = ConfigDict(validate_assignment=True)

    unicode: bool = True
    emoji: bool = True
    rtl: bool = True
    mixed_language: bool = True
    whitespace: bool = True
    special_chars: bool = True
    sql: bool = True
    html: bool = True
    javascript: bool = True
    repeated: bool = True
    copy_paste: bool = True


class ScoringWeights(BaseModel):
    """Weights for combining RiskScore dimensions into an overall score."""

    model_config = ConfigDict(validate_assignment=True)

    risk: float = Field(default=0.35, ge=0.0, le=1.0)
    business_impact: float = Field(default=0.30, ge=0.0, le=1.0)
    complexity: float = Field(default=0.20, ge=0.0, le=1.0)
    low_confidence: float = Field(default=0.15, ge=0.0, le=1.0)


class StrategyConfig(BaseModel):
    """Top-level, overridable configuration for the Strategy Engine."""

    model_config = ConfigDict(validate_assignment=True)

    length_ladder: LengthLadder = Field(default_factory=LengthLadder)
    payloads: PayloadToggles = Field(default_factory=PayloadToggles)
    weights: ScoringWeights = Field(default_factory=ScoringWeights)

    default_action_seconds: float = Field(default=0.4, ge=0.0)
    scenario_base_seconds: float = Field(default=0.6, ge=0.0)
    inline_value_limit: int = Field(default=512, ge=0)
    long_text_length: int = Field(default=5_000, ge=1)
    max_scenarios_per_strategy: int | None = Field(default=None, ge=1)
    include_security_payloads: bool = True
    include_layout_validation: bool = True
    strict_validation: bool = True


__all__ = ["LengthLadder", "PayloadToggles", "ScoringWeights", "StrategyConfig"]
