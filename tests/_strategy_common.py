"""Shared helpers for Strategy Engine tests."""

from __future__ import annotations

from collections.abc import Mapping

from mirrormind.models import ElementModel, ElementRole, PageModel


def element(
    *,
    tag: str,
    role: ElementRole,
    input_type: str | None = None,
    attributes: Mapping[str, str] | None = None,
    categories: set[ElementRole] | None = None,
    selector: str = "#el",
    name: str | None = None,
    text: str = "",
    interactable: bool = True,
    href: str | None = None,
    element_id: str | None = None,
) -> ElementModel:
    cats = frozenset(categories or {role})
    return ElementModel(
        element_id=element_id or f"el-{tag}-{input_type or role.value}",
        role=role,
        categories=cats,
        tag=tag,
        selector=selector,
        text=text,
        name=name,
        input_type=input_type,
        href=href,
        attributes=dict(attributes or {}),
        interactable=interactable,
        interaction_score=0.5,
    )


def text_input(**kw) -> ElementModel:
    return element(tag="input", role=ElementRole.INPUT, input_type="text", **kw)


def page(elements: list[ElementModel]) -> PageModel:
    return PageModel(
        url="https://app.test/page",
        normalized_url="/page",
        title="Test Page",
        fingerprint="fp-test",
        elements=tuple(elements),
    )
