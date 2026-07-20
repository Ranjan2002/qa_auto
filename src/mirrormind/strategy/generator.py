"""Reusable generation primitives: payloads, actions, and scenario builders.

Strategies compose these helpers instead of hand-rolling actions and scoring,
so each strategy file stays small and declarative. Nothing here executes.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from .context import StrategyContext
from .models import (
    ActionType,
    BoundaryCase,
    ExpectedBehavior,
    ObservationType,
    Priority,
    TestAction,
    TestScenario,
    ValidationRule,
)
from .validators import layout_expectations, layout_rules


@dataclass(frozen=True)
class Payload:
    name: str
    category: str
    value: str
    tags: tuple[str, ...] = ()


class PayloadLibrary:
    """Curated, labelled input payloads used by text-based strategies."""

    @staticmethod
    def unicode() -> list[Payload]:
        samples = ["café", "naïve", "Zürich", "Ωμέγα ελληνικά", "日本語のテキスト", "é combining"]
        return [Payload(f"unicode:{i}", "unicode", v, ("i18n",)) for i, v in enumerate(samples)]

    @staticmethod
    def emoji() -> list[Payload]:
        samples = ["😀😃😄😁", "👨‍👩‍👧‍👦 family", "🔥" * 16, "🇺🇳 flag"]
        return [Payload(f"emoji:{i}", "emoji", v, ("i18n",)) for i, v in enumerate(samples)]

    @staticmethod
    def rtl() -> list[Payload]:
        samples = ["مرحبا بالعالم", "שלום עולם", "أهلا وسهلا"]
        return [Payload(f"rtl:{i}", "rtl", v, ("i18n", "rtl")) for i, v in enumerate(samples)]

    @staticmethod
    def mixed_language() -> list[Payload]:
        return [Payload("mixed:0", "mixed_language", "Hello مرحبا 你好 привет שלום 123", ("i18n",))]

    @staticmethod
    def whitespace() -> list[Payload]:
        return [
            Payload("ws:leading", "whitespace", "   leading spaces"),
            Payload("ws:trailing", "whitespace", "trailing spaces   "),
            Payload("ws:only", "whitespace", "     "),
            Payload("ws:tabs", "whitespace", "a\tb\tc"),
            Payload("ws:newlines", "whitespace", "line1\nline2\nline3"),
        ]

    @staticmethod
    def special_chars() -> list[Payload]:
        return [Payload("special:0", "special_chars", "!@#$%^&*()_+-=[]{}|;':\",./<>?`~")]

    @staticmethod
    def sql() -> list[Payload]:
        samples = ["' OR '1'='1", "'; DROP TABLE users;--", "admin'--", "1' OR '1'='1' -- "]
        return [Payload(f"sql:{i}", "sql_injection", v, ("security",)) for i, v in enumerate(samples)]

    @staticmethod
    def html() -> list[Payload]:
        samples = ["<b>bold</b>", "<img src=x onerror=alert(1)>", "<h1>Heading</h1>"]
        return [Payload(f"html:{i}", "html_injection", v, ("security",)) for i, v in enumerate(samples)]

    @staticmethod
    def javascript() -> list[Payload]:
        samples = ["<script>alert(1)</script>", "javascript:alert(1)", '";alert(1);//']
        return [Payload(f"js:{i}", "js_injection", v, ("security",)) for i, v in enumerate(samples)]

    @staticmethod
    def repeated() -> list[Payload]:
        return [Payload("repeated:0", "search_repeated", "spam " * 25, ())]

    @staticmethod
    def copy_paste() -> list[Payload]:
        return [Payload("paste:0", "copy_paste", "Pasted line 1\tTabbed\nPasted line 2   ", ())]


def enabled_text_payloads(context: StrategyContext) -> list[Payload]:
    toggles = context.config.payloads
    security = context.config.include_security_payloads
    out: list[Payload] = []
    if toggles.unicode:
        out += PayloadLibrary.unicode()
    if toggles.emoji:
        out += PayloadLibrary.emoji()
    if toggles.rtl:
        out += PayloadLibrary.rtl()
    if toggles.mixed_language:
        out += PayloadLibrary.mixed_language()
    if toggles.whitespace:
        out += PayloadLibrary.whitespace()
    if toggles.special_chars:
        out += PayloadLibrary.special_chars()
    if toggles.repeated:
        out += PayloadLibrary.repeated()
    if toggles.copy_paste:
        out += PayloadLibrary.copy_paste()
    if security and toggles.sql:
        out += PayloadLibrary.sql()
    if security and toggles.html:
        out += PayloadLibrary.html()
    if security and toggles.javascript:
        out += PayloadLibrary.javascript()
    return out


class Act:
    """Factory of planned (never executed) actions."""

    @staticmethod
    def action(action_type: ActionType, target: str, *, value: str | None = None,
               options: Mapping[str, Any] | None = None, description: str = "") -> TestAction:
        return TestAction(type=action_type, target=target, value=value,
                          options=dict(options or {}), description=description)

    @staticmethod
    def fill(target: str, *, value: str | None = None, length: int | None = None,
             fill_char: str = "a", description: str = "") -> TestAction:
        if value is None and length is not None:
            return Act.action(ActionType.FILL, target, options={"length": length, "fill_char": fill_char},
                              description=description or f"Fill {length} '{fill_char}' characters")
        return Act.action(ActionType.FILL, target, value=value, description=description or "Fill value")

    @staticmethod
    def clear(target: str) -> TestAction:
        return Act.action(ActionType.CLEAR, target, description="Clear the field")

    @staticmethod
    def type_text(target: str, value: str, *, delay_ms: int = 0) -> TestAction:
        return Act.action(ActionType.TYPE, target, value=value, options={"delay_ms": delay_ms},
                          description="Type character by character")

    @staticmethod
    def paste(target: str, value: str) -> TestAction:
        return Act.action(ActionType.PASTE, target, value=value, description="Paste clipboard content")

    @staticmethod
    def press(target: str, key: str) -> TestAction:
        return Act.action(ActionType.PRESS, target, value=key, options={"key": key},
                          description=f"Press {key}")

    @staticmethod
    def key_sequence(target: str, keys: Sequence[str]) -> TestAction:
        return Act.action(ActionType.KEY_SEQUENCE, target, options={"keys": list(keys)},
                          description=f"Key sequence: {' '.join(keys)}")

    @staticmethod
    def click(target: str, *, button: str = "left", count: int = 1, description: str = "") -> TestAction:
        return Act.action(ActionType.CLICK, target, options={"button": button, "count": count},
                          description=description or f"{button} click")

    @staticmethod
    def double_click(target: str) -> TestAction:
        return Act.action(ActionType.DOUBLE_CLICK, target, description="Double click")

    @staticmethod
    def hover(target: str) -> TestAction:
        return Act.action(ActionType.HOVER, target, description="Hover over element")

    @staticmethod
    def focus(target: str) -> TestAction:
        return Act.action(ActionType.FOCUS, target, description="Focus element")

    @staticmethod
    def select_option(target: str, *, label: str | None = None, index: int | None = None) -> TestAction:
        return Act.action(ActionType.SELECT_OPTION, target, value=label,
                          options={"index": index}, description="Select option")

    @staticmethod
    def check(target: str) -> TestAction:
        return Act.action(ActionType.CHECK, target, description="Check the control")

    @staticmethod
    def uncheck(target: str) -> TestAction:
        return Act.action(ActionType.UNCHECK, target, description="Uncheck the control")

    @staticmethod
    def upload(target: str, *, spec: Mapping[str, Any], description: str = "") -> TestAction:
        return Act.action(ActionType.UPLOAD, target, options=dict(spec),
                          description=description or "Provide file to upload input")

    @staticmethod
    def submit(target: str) -> TestAction:
        return Act.action(ActionType.SUBMIT, target, description="Submit")

    @staticmethod
    def scroll(target: str, *, dx: float = 0.0, dy: float = 0.0) -> TestAction:
        return Act.action(ActionType.SCROLL, target, options={"dx": dx, "dy": dy}, description="Scroll")

    @staticmethod
    def wait(ms: int) -> TestAction:
        return Act.action(ActionType.WAIT, "", options={"ms": ms}, description=f"Wait {ms}ms")

    @staticmethod
    def resize(width: int, height: int) -> TestAction:
        return Act.action(ActionType.RESIZE_VIEWPORT, "", options={"width": width, "height": height},
                          description=f"Resize viewport to {width}x{height}")

    @staticmethod
    def intent(action_type: ActionType, target: str, *, options: Mapping[str, Any] | None = None,
               description: str = "") -> TestAction:
        return Act.action(action_type, target, options=options, description=description)


def expect(observation: ObservationType, description: str = "", *, critical: bool = False) -> ExpectedBehavior:
    return ExpectedBehavior(observation=observation, description=description, critical=critical)


def scenario(
    context: StrategyContext,
    *,
    name: str,
    category: str,
    actions: Iterable[TestAction],
    description: str = "",
    expected: Iterable[ExpectedBehavior] = (),
    validations: Iterable[ValidationRule] = (),
    boundary: BoundaryCase | None = None,
    success: Iterable[str] = (),
    failure: Iterable[str] = (),
    tags: Iterable[str] = (),
    risk: float | None = None,
    complexity: float | None = None,
    execution_cost: float | None = None,
    confidence: float | None = None,
    business_impact: float | None = None,
) -> TestScenario:
    action_tuple = tuple(actions)
    score = context.scorer.score(
        category,
        risk=risk,
        complexity=complexity,
        execution_cost=execution_cost,
        confidence=confidence,
        business_impact=business_impact,
    )
    est = context.config.scenario_base_seconds + len(action_tuple) * context.config.default_action_seconds
    return TestScenario(
        name=name,
        category=category,
        description=description or name,
        actions=action_tuple,
        expected=tuple(expected),
        validations=tuple(validations),
        boundary=boundary,
        success_conditions=tuple(success),
        failure_conditions=tuple(failure),
        priority=context.scorer.priority(score),
        risk=score,
        estimated_seconds=est,
        tags=tuple(tags),
    )


# ---------------------------------------------------------------------------- text helpers

_PAYLOAD_EXPECTATION: dict[str, tuple[ObservationType, ...]] = {
    "unicode": (ObservationType.VALUE_ACCEPTED, ObservationType.PROPER_WRAPPING),
    "emoji": (ObservationType.VALUE_ACCEPTED, ObservationType.NO_OVERFLOW),
    "rtl": (ObservationType.VALUE_ACCEPTED, ObservationType.PROPER_WRAPPING),
    "mixed_language": (ObservationType.VALUE_ACCEPTED, ObservationType.PROPER_WRAPPING),
    "whitespace": (ObservationType.VALUE_ACCEPTED,),
    "special_chars": (ObservationType.VALUE_ACCEPTED, ObservationType.NO_UNHANDLED_EXCEPTION),
    "copy_paste": (ObservationType.VALUE_ACCEPTED,),
    "search_repeated": (ObservationType.VALUE_ACCEPTED,),
}
_SECURITY_CATEGORIES = frozenset({"sql_injection", "html_injection", "js_injection"})


def _fill_value_action(context: StrategyContext, value: str) -> TestAction:
    limit = context.config.inline_value_limit
    if len(value) > limit:
        return Act.fill(context.selector, length=len(value))
    return Act.fill(context.selector, value=value)


def text_boundary_scenarios(context: StrategyContext) -> list[TestScenario]:
    validations = layout_rules(include_counter=True) if context.config.include_layout_validation else ()
    layout_exp = layout_expectations() if context.config.include_layout_validation else ()
    out: list[TestScenario] = []

    if context.required():
        out.append(scenario(
            context, name="Empty input (required)", category="empty",
            actions=[Act.clear(context.selector)],
            expected=[expect(ObservationType.VALIDATION_MESSAGE, "Required-field validation shown", critical=True)],
            boundary=BoundaryCase(name="empty", category="empty", value="", length=0),
            success=["A validation message is shown for the empty required field"],
            failure=["The empty value is silently accepted"],
            tags=["boundary", "required"],
        ))
    else:
        out.append(scenario(
            context, name="Empty input", category="empty",
            actions=[Act.clear(context.selector)],
            expected=[expect(ObservationType.VALUE_ACCEPTED, "Empty value accepted")],
            boundary=BoundaryCase(name="empty", category="empty", value="", length=0),
            success=["Empty value is handled gracefully"],
            tags=["boundary"],
        ))

    out.append(scenario(
        context, name="Single character", category="boundary_min",
        actions=[Act.fill(context.selector, value="a")],
        expected=[expect(ObservationType.VALUE_ACCEPTED)],
        boundary=BoundaryCase(name="single", category="boundary_min", value="a", length=1),
        tags=["boundary"],
    ))

    minl = context.minlength()
    if minl and minl > 1:
        out.append(scenario(
            context, name=f"Below minimum length ({minl - 1})", category="boundary_min",
            actions=[Act.fill(context.selector, length=minl - 1)],
            expected=[expect(ObservationType.VALIDATION_MESSAGE, "Minlength validation shown")],
            boundary=BoundaryCase(name="min-1", category="boundary_min", length=minl - 1),
            failure=["Value shorter than minlength is accepted without warning"],
            tags=["boundary"],
        ))
        out.append(scenario(
            context, name=f"At minimum length ({minl})", category="boundary_min",
            actions=[Act.fill(context.selector, length=minl)],
            expected=[expect(ObservationType.VALUE_ACCEPTED)],
            boundary=BoundaryCase(name="min", category="boundary_min", length=minl),
            tags=["boundary"],
        ))

    maxl = context.maxlength()
    if maxl:
        out.append(scenario(
            context, name=f"Just below maximum ({maxl - 1})", category="boundary_max",
            actions=[Act.fill(context.selector, length=max(1, maxl - 1))],
            expected=[expect(ObservationType.VALUE_ACCEPTED), *layout_exp],
            validations=validations,
            boundary=BoundaryCase(name="max-1", category="boundary_max", length=max(1, maxl - 1)),
            tags=["boundary"],
        ))
        out.append(scenario(
            context, name=f"At maximum ({maxl})", category="boundary_max",
            actions=[Act.fill(context.selector, length=maxl)],
            expected=[expect(ObservationType.VALUE_ACCEPTED), expect(ObservationType.NO_OVERFLOW), *layout_exp],
            validations=validations,
            boundary=BoundaryCase(name="max", category="boundary_max", length=maxl),
            success=["Exactly maxlength characters are accepted and rendered without overflow"],
            tags=["boundary"],
        ))
        out.append(scenario(
            context, name=f"Over maximum ({maxl + 1})", category="boundary_max_plus_1",
            actions=[Act.fill(context.selector, length=maxl + 1)],
            expected=[expect(ObservationType.VALUE_TRUNCATED, "Input truncated to maxlength", critical=True)],
            validations=validations,
            boundary=BoundaryCase(name="max+1", category="boundary_max_plus_1", length=maxl + 1),
            success=["Input is truncated at maxlength"],
            failure=["More than maxlength characters are accepted"],
            tags=["boundary", "critical"],
        ))
    else:
        for length in context.config.length_ladder.bounded():
            category = "long_string" if length >= 500 else "boundary_max"
            out.append(scenario(
                context, name=f"Length {length}", category=category,
                actions=[Act.fill(context.selector, length=length)],
                expected=[expect(ObservationType.VALUE_ACCEPTED), expect(ObservationType.NO_OVERFLOW), *layout_exp],
                validations=validations,
                boundary=BoundaryCase(name=f"len-{length}", category=category, length=length),
                tags=["boundary", "length"],
            ))
    return out


def text_payload_scenarios(context: StrategyContext) -> list[TestScenario]:
    validations = layout_rules() if context.config.include_layout_validation else ()
    out: list[TestScenario] = []
    for payload in enabled_text_payloads(context):
        if payload.category in _SECURITY_CATEGORIES:
            expected = [
                expect(ObservationType.VALUE_SANITIZED, "Input is escaped/sanitized, not executed", critical=True),
                expect(ObservationType.NO_UNHANDLED_EXCEPTION),
            ]
            success = ["Payload is neutralized (escaped or rejected)"]
            failure = ["Payload is reflected or executed", "Server error / stack trace exposed"]
        else:
            obs = _PAYLOAD_EXPECTATION.get(payload.category, (ObservationType.VALUE_ACCEPTED,))
            expected = [expect(o) for o in obs]
            success = ["Content renders correctly without breaking layout"]
            failure = ["Layout breaks or characters are corrupted"]
        out.append(scenario(
            context, name=f"Payload {payload.name}", category=payload.category,
            actions=[_fill_value_action(context, payload.value)],
            expected=expected, validations=validations,
            boundary=BoundaryCase(name=payload.name, category=payload.category,
                                  value=payload.value if len(payload.value) <= context.config.inline_value_limit else None,
                                  length=len(payload.value)),
            success=success, failure=failure, tags=list(payload.tags) + [payload.category],
        ))
    return out


def text_editing_scenarios(context: StrategyContext) -> list[TestScenario]:
    target = context.selector
    out = [
        scenario(context, name="Rapid typing", category="rapid_typing",
                 actions=[Act.type_text(target, "rapid input burst", delay_ms=0)],
                 expected=[expect(ObservationType.VALUE_ACCEPTED), expect(ObservationType.NO_CONSOLE_ERROR)],
                 tags=["interaction"]),
        scenario(context, name="Copy-paste simulation", category="copy_paste",
                 actions=[Act.paste(target, "Pasted content with\tembedded whitespace")],
                 expected=[expect(ObservationType.VALUE_ACCEPTED)], tags=["interaction"]),
        scenario(context, name="Delete all", category="delete_all",
                 actions=[Act.fill(target, value="temporary value"),
                          Act.key_sequence(target, ["Control+A", "Delete"])],
                 expected=[expect(ObservationType.VALUE_ACCEPTED, "Field becomes empty")],
                 tags=["interaction"]),
        scenario(context, name="Undo / Redo (if supported)", category="undo_redo",
                 actions=[Act.fill(target, value="value"),
                          Act.key_sequence(target, ["Control+Z"]),
                          Act.key_sequence(target, ["Control+Y"])],
                 expected=[expect(ObservationType.STATE_PRESERVED, "Undo/redo restores value if supported")],
                 tags=["interaction", "optional"]),
    ]
    return out


__all__ = [
    "Act",
    "Payload",
    "PayloadLibrary",
    "enabled_text_payloads",
    "expect",
    "scenario",
    "text_boundary_scenarios",
    "text_editing_scenarios",
    "text_payload_scenarios",
]
