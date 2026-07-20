"""Data models produced by the Explorer.

Pure, serializable value objects (Pydantic v2). The Explorer *observes and
discovers* — these models describe structure only and contain no business data
(e.g. input ``value`` attributes are deliberately not captured).
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class ElementRole(StrEnum):
    """The kinds of element the Explorer discovers.

    An element may belong to several categories (an ``<a href>`` is both a
    ``LINK`` and ``CLICKABLE``); :attr:`ElementModel.role` is the primary one.
    """

    CLICKABLE = "clickable"
    LINK = "link"
    FORM = "form"
    INPUT = "input"
    DROPDOWN = "dropdown"
    CHECKBOX = "checkbox"
    RADIO = "radio"
    DIALOG = "dialog"
    NAVIGATION = "navigation"
    TABLE = "table"
    CARD = "card"
    TAB = "tab"


# Primary-role resolution order (most specific / structural first).
ROLE_PRIORITY: tuple[ElementRole, ...] = (
    ElementRole.FORM,
    ElementRole.TABLE,
    ElementRole.NAVIGATION,
    ElementRole.DIALOG,
    ElementRole.TAB,
    ElementRole.CARD,
    ElementRole.DROPDOWN,
    ElementRole.CHECKBOX,
    ElementRole.RADIO,
    ElementRole.INPUT,
    ElementRole.LINK,
    ElementRole.CLICKABLE,
)


class ActionKind(StrEnum):
    """The kind of user action represented by a navigation-graph edge."""

    NAVIGATE = "navigate"
    CLICK = "click"
    DOUBLE_CLICK = "double_click"
    HOVER = "hover"
    SUBMIT = "submit"
    TYPE = "type"
    SELECT = "select"
    CHECK = "check"
    PRESS = "press"


class ElementModel(BaseModel):
    """A single discovered element."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    element_id: str
    role: ElementRole
    categories: frozenset[ElementRole]
    tag: str
    selector: str
    text: str = ""
    name: str | None = None
    input_type: str | None = None
    href: str | None = None
    attributes: dict[str, str] = Field(default_factory=dict)
    interactable: bool = True
    interaction_score: float = 0.0
    form_id: str | None = None


class FormModel(BaseModel):
    """A discovered form and references to its field elements."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    element_id: str
    selector: str
    method: str = "get"
    action: str | None = None
    name: str | None = None
    field_ids: tuple[str, ...] = ()

    @property
    def field_count(self) -> int:
        return len(self.field_ids)


class PageModel(BaseModel):
    """A structural snapshot of a single page state."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    url: str
    normalized_url: str
    title: str
    fingerprint: str
    elements: tuple[ElementModel, ...] = ()
    forms: tuple[FormModel, ...] = ()
    link_urls: tuple[str, ...] = ()
    category_counts: dict[str, int] = Field(default_factory=dict)

    def by_category(self, role: ElementRole) -> list[ElementModel]:
        return [e for e in self.elements if role in e.categories]

    @property
    def clickable_elements(self) -> list[ElementModel]:
        return self.by_category(ElementRole.CLICKABLE)

    @property
    def links(self) -> list[ElementModel]:
        return self.by_category(ElementRole.LINK)

    @property
    def inputs(self) -> list[ElementModel]:
        return self.by_category(ElementRole.INPUT)

    @property
    def dropdowns(self) -> list[ElementModel]:
        return self.by_category(ElementRole.DROPDOWN)

    @property
    def checkboxes(self) -> list[ElementModel]:
        return self.by_category(ElementRole.CHECKBOX)

    @property
    def radios(self) -> list[ElementModel]:
        return self.by_category(ElementRole.RADIO)

    @property
    def dialogs(self) -> list[ElementModel]:
        return self.by_category(ElementRole.DIALOG)

    @property
    def navigations(self) -> list[ElementModel]:
        return self.by_category(ElementRole.NAVIGATION)

    @property
    def tables(self) -> list[ElementModel]:
        return self.by_category(ElementRole.TABLE)

    @property
    def cards(self) -> list[ElementModel]:
        return self.by_category(ElementRole.CARD)

    @property
    def tabs(self) -> list[ElementModel]:
        return self.by_category(ElementRole.TAB)


class UserAction(BaseModel):
    """A user action; the label on a navigation-graph edge."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: ActionKind
    description: str = ""
    element_id: str | None = None
    target_selector: str | None = None
    target_url: str | None = None

    def key(self) -> tuple[str, str, str]:
        """A stable identity used to deduplicate parallel edges."""
        discriminator = self.element_id or self.target_selector or self.target_url or ""
        return (self.kind.value, discriminator, self.description)


class GraphEdge(BaseModel):
    """A directed edge between two page fingerprints, labelled by an action."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_fingerprint: str
    target_fingerprint: str
    action: UserAction


__all__ = [
    "ActionKind",
    "ElementModel",
    "ElementRole",
    "FormModel",
    "GraphEdge",
    "PageModel",
    "ROLE_PRIORITY",
    "UserAction",
]
