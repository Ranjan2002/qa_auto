"""StrategyContext — the read-only input passed to strategies.

Wraps the target element (from the Explorer's :class:`ElementModel`) plus the
active configuration, a risk scorer and optional page context. Provides typed
convenience accessors so strategies stay declarative.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from ..models.explorer_models import ElementModel, ElementRole
from .rules import StrategyConfig
from .scoring import RiskScorer


@dataclass(frozen=True)
class Viewport:
    width: int
    height: int


@dataclass(frozen=True)
class PageContext:
    url: str = ""
    viewport: Viewport | None = None
    element_count: int = 0


@dataclass(frozen=True)
class StrategyContext:
    element: ElementModel
    config: StrategyConfig
    scorer: RiskScorer
    page: PageContext | None = None
    overrides: Mapping[str, Any] = field(default_factory=dict)

    # ------------------------------------------------------------------ accessors

    @property
    def selector(self) -> str:
        return self.element.selector

    @property
    def tag(self) -> str:
        return self.element.tag.lower()

    @property
    def role(self) -> ElementRole:
        return self.element.role

    @property
    def input_type(self) -> str:
        return (self.element.input_type or "").lower()

    @property
    def placeholder(self) -> str | None:
        return self.attr("placeholder")

    def attr(self, name: str) -> str | None:
        return self.element.attributes.get(name)

    def int_attr(self, name: str) -> int | None:
        raw = self.attr(name)
        if raw is None:
            return None
        try:
            return int(raw)
        except ValueError:
            return None

    def maxlength(self) -> int | None:
        return self.int_attr("maxlength")

    def minlength(self) -> int | None:
        return self.int_attr("minlength")

    def required(self) -> bool:
        if "required" in self.element.attributes:
            return True
        return (self.attr("aria-required") or "").lower() == "true"

    def class_tokens(self) -> frozenset[str]:
        raw = self.attr("class") or ""
        return frozenset(token.lower() for token in raw.split())

    def has_class(self, *tokens: str) -> bool:
        present = self.class_tokens()
        return any(token.lower() in present for token in tokens)

    def role_attr(self) -> str:
        return (self.attr("role") or "").lower()

    def identity_text(self) -> str:
        parts = [self.element.name or "", self.attr("id") or "", self.placeholder or "",
                 self.attr("aria-label") or ""]
        return " ".join(parts).lower()


__all__ = ["PageContext", "StrategyContext", "Viewport"]
