"""Immutable models produced by the Strategy Engine.

The engine's only output is data: frozen Pydantic v2 test-plan models. Nothing
here executes; every model describes *what should be tested and expected*, to be
carried out later by a separate execution module.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import IntEnum, StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from ..models.explorer_models import ElementModel, ElementRole

# Weights used by RiskScore.overall() when no scorer is supplied.
_DEFAULT_WEIGHTS = (0.35, 0.30, 0.20, 0.15)  # risk, business_impact, complexity, low_confidence


class Priority(IntEnum):
    TRIVIAL = 0
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4

    @classmethod
    def from_score(cls, score: float) -> Priority:
        if score >= 0.8:
            return cls.CRITICAL
        if score >= 0.6:
            return cls.HIGH
        if score >= 0.4:
            return cls.MEDIUM
        if score >= 0.2:
            return cls.LOW
        return cls.TRIVIAL


class ActionType(StrEnum):
    FILL = "fill"
    CLEAR = "clear"
    TYPE = "type"
    PASTE = "paste"
    PRESS = "press"
    KEY_SEQUENCE = "key_sequence"
    CLICK = "click"
    DOUBLE_CLICK = "double_click"
    RIGHT_CLICK = "right_click"
    HOVER = "hover"
    FOCUS = "focus"
    BLUR = "blur"
    SELECT_OPTION = "select_option"
    CHECK = "check"
    UNCHECK = "uncheck"
    UPLOAD = "upload"
    SCROLL = "scroll"
    WAIT = "wait"
    NAVIGATE = "navigate"
    SUBMIT = "submit"
    OPEN = "open"
    CLOSE = "close"
    SORT = "sort"
    FILTER = "filter"
    PAGINATE = "paginate"
    SELECT = "select"
    DRAG_AND_DROP = "drag_and_drop"
    UNDO = "undo"
    REDO = "redo"
    SELECT_ALL = "select_all"
    RESIZE_VIEWPORT = "resize_viewport"


class ObservationType(StrEnum):
    VALUE_ACCEPTED = "value_accepted"
    VALUE_REJECTED = "value_rejected"
    VALUE_TRUNCATED = "value_truncated"
    VALUE_SANITIZED = "value_sanitized"
    VALIDATION_MESSAGE = "validation_message"
    NO_VALIDATION_MESSAGE = "no_validation_message"
    COUNTER_UPDATED = "counter_updated"
    NO_OVERFLOW = "no_overflow"
    NO_CLIPPING = "no_clipping"
    NO_OVERLAP = "no_overlap"
    PROPER_WRAPPING = "proper_wrapping"
    ELLIPSIS_APPLIED = "ellipsis_applied"
    RESPONSIVE_LAYOUT = "responsive_layout"
    NO_HORIZONTAL_SCROLL = "no_horizontal_scroll"
    VERTICAL_SCROLL_OK = "vertical_scroll_ok"
    ELEMENT_ENABLED = "element_enabled"
    ELEMENT_DISABLED = "element_disabled"
    LOADING_INDICATOR = "loading_indicator"
    NO_DOUBLE_SUBMIT = "no_double_submit"
    NAVIGATION_OCCURRED = "navigation_occurred"
    NO_NAVIGATION = "no_navigation"
    URL_CHANGED = "url_changed"
    OPENS_NEW_TAB = "opens_new_tab"
    MODAL_OPENED = "modal_opened"
    MODAL_CLOSED = "modal_closed"
    DRAWER_OPENED = "drawer_opened"
    DRAWER_CLOSED = "drawer_closed"
    FOCUS_TRAPPED = "focus_trapped"
    SCROLL_LOCKED = "scroll_locked"
    TOOLTIP_VISIBLE = "tooltip_visible"
    TOOLTIP_HIDDEN = "tooltip_hidden"
    ARIA_DESCRIBED = "aria_described"
    FOCUS_VISIBLE = "focus_visible"
    FOCUS_MOVED = "focus_moved"
    OPTION_SELECTED = "option_selected"
    SINGLE_SELECTION = "single_selection"
    CHECKED = "checked"
    UNCHECKED = "unchecked"
    FILE_ACCEPTED = "file_accepted"
    FILE_REJECTED = "file_rejected"
    UPLOAD_PROGRESS = "upload_progress"
    UPLOAD_CANCELLED = "upload_cancelled"
    SORT_APPLIED = "sort_applied"
    FILTER_APPLIED = "filter_applied"
    PAGE_CHANGED = "page_changed"
    ROW_SELECTED = "row_selected"
    EMPTY_STATE = "empty_state"
    KEYBOARD_NAVIGABLE = "keyboard_navigable"
    IMAGE_LOADED = "image_loaded"
    IMAGE_BROKEN_HANDLED = "image_broken_handled"
    ALT_TEXT_PRESENT = "alt_text_present"
    LAZY_LOADED = "lazy_loaded"
    DATE_ACCEPTED = "date_accepted"
    DATE_REJECTED = "date_rejected"
    TIMEZONE_CONSISTENT = "timezone_consistent"
    STATE_PRESERVED = "state_preserved"
    NO_CONSOLE_ERROR = "no_console_error"
    NO_UNHANDLED_EXCEPTION = "no_unhandled_exception"
    SUBMIT_TRIGGERED = "submit_triggered"
    RESULTS_UPDATED = "results_updated"
    ACTIVE_STATE = "active_state"


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RiskScore(_Frozen):
    """Five normalized (0..1) dimensions describing a test's risk profile."""

    risk: float = Field(ge=0.0, le=1.0)
    complexity: float = Field(ge=0.0, le=1.0)
    execution_cost: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    business_impact: float = Field(ge=0.0, le=1.0)

    def overall(self) -> float:
        wr, wb, wc, wl = _DEFAULT_WEIGHTS
        value = wr * self.risk + wb * self.business_impact + wc * self.complexity + wl * (
            1.0 - self.confidence
        )
        return max(0.0, min(1.0, value))

    def level(self) -> Priority:
        return Priority.from_score(self.overall())


class ExpectedBehavior(_Frozen):
    observation: ObservationType
    description: str = ""
    critical: bool = False


class ValidationRule(_Frozen):
    rule_id: str
    description: str
    observation: ObservationType
    severity: Priority = Priority.MEDIUM


class BoundaryCase(_Frozen):
    name: str
    category: str
    description: str = ""
    value: str | None = None
    length: int | None = None


class TestAction(_Frozen):
    action_id: UUID = Field(default_factory=uuid4)
    type: ActionType
    target: str = ""
    value: str | None = None
    options: Mapping[str, Any] = Field(default_factory=dict)
    description: str = ""
    sequence: int = 0


class ElementRef(_Frozen):
    """A self-contained reference to the element a plan targets."""

    element_id: str
    selector: str
    role: ElementRole
    tag: str
    input_type: str | None = None
    name: str | None = None
    text: str = ""
    attributes: Mapping[str, str] = Field(default_factory=dict)

    @classmethod
    def from_element(cls, element: ElementModel) -> ElementRef:
        return cls(
            element_id=element.element_id,
            selector=element.selector,
            role=element.role,
            tag=element.tag,
            input_type=element.input_type,
            name=element.name,
            text=element.text,
            attributes=dict(element.attributes),
        )


class TestScenario(_Frozen):
    scenario_id: UUID = Field(default_factory=uuid4)
    name: str
    category: str
    description: str = ""
    actions: tuple[TestAction, ...] = ()
    expected: tuple[ExpectedBehavior, ...] = ()
    validations: tuple[ValidationRule, ...] = ()
    boundary: BoundaryCase | None = None
    success_conditions: tuple[str, ...] = ()
    failure_conditions: tuple[str, ...] = ()
    priority: Priority = Priority.MEDIUM
    risk: RiskScore
    estimated_seconds: float = 0.0
    tags: tuple[str, ...] = ()


class TestStrategy(_Frozen):
    strategy_name: str
    description: str = ""
    target_role: ElementRole | None = None
    scenarios: tuple[TestScenario, ...] = ()
    metadata: Mapping[str, Any] = Field(default_factory=dict)


class TestPlan(_Frozen):
    plan_id: UUID = Field(default_factory=uuid4)
    target_element: ElementRef
    strategy_name: str
    scenarios: tuple[TestScenario, ...] = ()
    actions: tuple[TestAction, ...] = ()
    expected_observations: tuple[ExpectedBehavior, ...] = ()
    success_conditions: tuple[str, ...] = ()
    failure_conditions: tuple[str, ...] = ()
    risk_score: RiskScore
    estimated_execution_time: float = 0.0
    priority: Priority = Priority.MEDIUM
    metadata: Mapping[str, Any] = Field(default_factory=dict)

    @classmethod
    def build(
        cls,
        *,
        target: ElementRef,
        strategy_name: str,
        scenarios: tuple[TestScenario, ...],
        risk_score: RiskScore,
        priority: Priority,
        estimated_execution_time: float,
        metadata: Mapping[str, Any] | None = None,
    ) -> TestPlan:
        actions: list[TestAction] = []
        seq = 0
        for scenario in scenarios:
            for action in scenario.actions:
                actions.append(action.model_copy(update={"sequence": seq}))
                seq += 1

        expected: dict[tuple[str, str], ExpectedBehavior] = {}
        success: list[str] = []
        failure: list[str] = []
        for scenario in scenarios:
            for behavior in scenario.expected:
                expected.setdefault((behavior.observation.value, behavior.description), behavior)
            for condition in scenario.success_conditions:
                if condition not in success:
                    success.append(condition)
            for condition in scenario.failure_conditions:
                if condition not in failure:
                    failure.append(condition)

        return cls(
            target_element=target,
            strategy_name=strategy_name,
            scenarios=scenarios,
            actions=tuple(actions),
            expected_observations=tuple(expected.values()),
            success_conditions=tuple(success),
            failure_conditions=tuple(failure),
            risk_score=risk_score,
            estimated_execution_time=estimated_execution_time,
            priority=priority,
            metadata=metadata or {},
        )


__all__ = [
    "ActionType",
    "BoundaryCase",
    "ElementRef",
    "ExpectedBehavior",
    "ObservationType",
    "Priority",
    "RiskScore",
    "TestAction",
    "TestPlan",
    "TestScenario",
    "TestStrategy",
    "ValidationRule",
]
