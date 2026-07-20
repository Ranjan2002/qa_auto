"""Strategy for date/time pickers."""

from __future__ import annotations

from typing import ClassVar

from ...models.explorer_models import ElementRole
from ..context import StrategyContext
from ..generator import Act, expect, scenario
from ..models import ObservationType, TestScenario
from ..registry import register_strategy
from .base import BaseStrategy

DATE_TYPES = frozenset({"date", "datetime-local", "month", "week", "time"})


@register_strategy
class CalendarStrategy(BaseStrategy):
    name: ClassVar[str] = "calendar"
    priority: ClassVar[int] = 90
    description: ClassVar[str] = "Date/time coverage: boundaries, leap years, timezones, DST"
    target_role: ClassVar[ElementRole | None] = ElementRole.INPUT

    def matches(self, context: StrategyContext) -> bool:
        if context.input_type in DATE_TYPES:
            return True
        return context.has_class("datepicker", "calendar", "date-picker")

    def _date(self, context: StrategyContext, name: str, category: str, value: str,
              *, obs: ObservationType, failure: str | None = None) -> TestScenario:
        return scenario(
            context, name=name, category=category,
            actions=[Act.fill(context.selector, value=value)],
            expected=[expect(obs, critical=category in {"invalid_date", "leap_year"})],
            failure=[failure] if failure else (),
            tags=["calendar"],
        )

    def _scenarios(self, context: StrategyContext) -> list[TestScenario]:
        return [
            self._date(context, "Leap-year date (Feb 29, 2024)", "leap_year", "2024-02-29",
                       obs=ObservationType.DATE_ACCEPTED,
                       failure="Valid leap day is rejected"),
            self._date(context, "Non-leap Feb 29 (2023) is invalid", "invalid_date", "2023-02-29",
                       obs=ObservationType.DATE_REJECTED,
                       failure="Feb 29 accepted in a non-leap year"),
            self._date(context, "Far past date", "past_date", "1900-01-01",
                       obs=ObservationType.DATE_ACCEPTED),
            self._date(context, "Far future date", "future_date", "2999-12-31",
                       obs=ObservationType.DATE_ACCEPTED),
            self._date(context, "Invalid date (month 13)", "invalid_date", "2024-13-01",
                       obs=ObservationType.DATE_REJECTED, failure="Impossible date accepted"),
            self._date(context, "Manual typing of ambiguous format", "manual_date", "01/02/2024",
                       obs=ObservationType.DATE_ACCEPTED),
            scenario(context, name="DST boundary handling", category="dst",
                     actions=[Act.fill(context.selector, value="2024-03-10")],
                     expected=[expect(ObservationType.TIMEZONE_CONSISTENT, "No off-by-one around DST change", critical=True)],
                     failure=["Date shifts by a day across DST/timezone conversion"], tags=["calendar"]),
            scenario(context, name="Timezone consistency", category="timezone",
                     actions=[Act.fill(context.selector, value="2024-06-15")],
                     expected=[expect(ObservationType.TIMEZONE_CONSISTENT)],
                     failure=["Displayed date differs from stored date due to TZ offset"], tags=["calendar"]),
        ]


__all__ = ["CalendarStrategy"]
