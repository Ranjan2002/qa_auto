"""Strategy for authentication / password fields."""

from __future__ import annotations

from typing import ClassVar

from ...models.explorer_models import ElementRole
from ..context import StrategyContext
from ..generator import Act, PayloadLibrary, expect, scenario
from ..models import ObservationType, TestScenario
from ..registry import register_strategy
from .base import BaseStrategy


@register_strategy
class LoginStrategy(BaseStrategy):
    name: ClassVar[str] = "login"
    priority: ClassVar[int] = 88
    description: ClassVar[str] = "Authentication-field coverage (credentials, injection, lockout)"
    target_role: ClassVar[ElementRole | None] = ElementRole.INPUT

    def matches(self, context: StrategyContext) -> bool:
        return context.input_type == "password"

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        target = context.selector
        out = [
            scenario(context, name="Empty credential", category="empty",
                     actions=[Act.clear(target)],
                     expected=[expect(ObservationType.VALIDATION_MESSAGE, "Empty credential rejected", critical=True)],
                     success=["Empty submission is blocked with a message"],
                     failure=["Empty credential is accepted"], tags=["auth"]),
            scenario(context, name="Typical valid-length credential", category="boundary_max",
                     actions=[Act.fill(target, value="Str0ngP@ssw0rd!")],
                     expected=[expect(ObservationType.VALUE_ACCEPTED)], tags=["auth"]),
            scenario(context, name="Whitespace-only credential", category="whitespace",
                     actions=[Act.fill(target, value="        ")],
                     expected=[expect(ObservationType.VALIDATION_MESSAGE)],
                     failure=["Whitespace-only password treated as valid"], tags=["auth"]),
            scenario(context, name="Very long credential", category="long_string",
                     actions=[Act.fill(target, length=5000)],
                     expected=[expect(ObservationType.NO_UNHANDLED_EXCEPTION)], tags=["auth"]),
            scenario(context, name="SQL injection in credential", category="sql_injection",
                     actions=[Act.fill(target, value=PayloadLibrary.sql()[0].value)],
                     expected=[expect(ObservationType.VALUE_SANITIZED, critical=True),
                               expect(ObservationType.NO_UNHANDLED_EXCEPTION)],
                     success=["Credential is parameterized/sanitized"],
                     failure=["Authentication bypass or SQL error"], tags=["auth", "security"]),
            scenario(context, name="Repeated invalid attempts (lockout)", category="disabled_state",
                     actions=[Act.fill(target, value="wrong1"), Act.press(target, "Enter"),
                              Act.fill(target, value="wrong2"), Act.press(target, "Enter"),
                              Act.fill(target, value="wrong3"), Act.press(target, "Enter")],
                     expected=[expect(ObservationType.VALIDATION_MESSAGE, "Rate-limit / lockout enforced", critical=True)],
                     success=["Repeated failures trigger throttling/lockout"],
                     failure=["Unlimited attempts allowed"], tags=["auth", "security"]),
            scenario(context, name="Masking is preserved", category="layout",
                     actions=[Act.fill(target, value="secretvalue")],
                     expected=[expect(ObservationType.VALUE_ACCEPTED, "Characters remain masked")],
                     failure=["Password is rendered in plain text"], tags=["auth"]),
        ]
        return out


__all__ = ["LoginStrategy"]
