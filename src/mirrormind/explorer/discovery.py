"""Page understanding: parse HTML into structured, categorized elements.

``PageAnalyzer`` turns a raw HTML string plus the page URL into a
:class:`PageModel`. It is a pure function of its inputs (no I/O, no browser)
and captures *structure only* — never input values or other business data.
"""

from __future__ import annotations

import re
from collections import Counter
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from bs4.element import Tag

from ..models.explorer_models import (
    ROLE_PRIORITY,
    ElementModel,
    ElementRole,
    FormModel,
    PageModel,
)
from ..utils.hashing import stable_hash
from ..utils.logging import Logger
from .config import ExplorerConfig
from .fingerprint import PageFingerprinter
from .ranker import ElementRanker
from .selectors import build_css_selector

_WS = re.compile(r"\s+")

# Attributes worth recording — all structural, none carrying business data.
_ATTR_ALLOWLIST: tuple[str, ...] = (
    "id", "name", "type", "role", "href", "placeholder",
    "aria-label", "aria-labelledby", "title", "alt", "for", "value",
)
# 'value' is allowlisted only for non-text controls (buttons); see _attributes.
_VALUE_SAFE_TYPES = frozenset({"button", "submit", "reset"})

_INPUT_NONFIELD_TYPES = frozenset({"button", "submit", "reset", "image", "hidden"})
_TEXTUAL_INPUT_ROLES = frozenset({"textbox", "searchbox"})
_CARD_TOKEN = re.compile(r"(^|[-_])card([-_]|$)")
_TAB_TOKENS = frozenset({"tab", "tabs", "nav-tabs", "tab-pane", "tablist"})
_FIELD_TAGS = frozenset({"input", "select", "textarea", "button"})
_NON_NAV_SCHEMES = ("javascript:", "mailto:", "tel:", "sms:", "data:")


def _class_tokens(tag: Tag) -> frozenset[str]:
    raw = tag.get("class")
    if isinstance(raw, list):
        return frozenset(str(c).lower() for c in raw)
    if isinstance(raw, str):
        return frozenset(raw.lower().split())
    return frozenset()


def _attr(tag: Tag, key: str) -> str | None:
    value = tag.get(key)
    if isinstance(value, list):
        value = " ".join(str(v) for v in value)
    if value is None:
        return None
    return str(value)


class PageAnalyzer:
    """Discovers all element categories on a page and builds a PageModel."""

    def __init__(
        self,
        config: ExplorerConfig,
        fingerprinter: PageFingerprinter,
        ranker: ElementRanker,
        logger: Logger,
    ) -> None:
        self._config = config
        self._fingerprinter = fingerprinter
        self._ranker = ranker
        self._log = logger

    # ------------------------------------------------------------------ public

    def analyze(self, html: str, url: str, *, title: str = "") -> PageModel:
        soup = BeautifulSoup(html, "html.parser")

        elements: list[ElementModel] = []
        by_tag_identity: dict[int, ElementModel] = {}
        form_tags: list[Tag] = []

        for tag in soup.find_all(True):
            if not isinstance(tag, Tag):
                continue
            categories = self._categorize(tag)
            if not categories:
                continue
            model = self._build_element(tag, categories, url)
            elements.append(model)
            by_tag_identity[id(tag)] = model
            if ElementRole.FORM in categories:
                form_tags.append(tag)

        forms = tuple(self._build_form(tag, by_tag_identity) for tag in form_tags)
        elements = self._assign_form_membership(elements, by_tag_identity, forms)

        link_urls = self._collect_link_urls(elements)
        histogram = Counter(t.name for t in soup.find_all(True) if isinstance(t, Tag))
        fingerprint = self._fingerprinter.compute(url, elements, tag_histogram=histogram)
        counts = self._category_counts(elements)

        self._log.info(
            "explorer.page_analyzed",
            url=url,
            elements=len(elements),
            forms=len(forms),
            links=len(link_urls),
            fingerprint=fingerprint,
        )
        return PageModel(
            url=url,
            normalized_url=self._fingerprinter.normalize_url(url),
            title=title,
            fingerprint=fingerprint,
            elements=tuple(elements),
            forms=forms,
            link_urls=tuple(link_urls),
            category_counts=counts,
        )

    # ------------------------------------------------------------------ categorization

    def _categorize(self, tag: Tag) -> frozenset[ElementRole]:
        cats: set[ElementRole] = set()
        name = tag.name.lower()
        role_attr = (_attr(tag, "role") or "").lower()
        input_type = (_attr(tag, "type") or "").lower()
        classes = _class_tokens(tag)

        # Links
        if name in {"a", "area"} and tag.get("href") is not None:
            cats.add(ElementRole.LINK)
            cats.add(ElementRole.CLICKABLE)

        # Clickable / buttons
        if name == "button" or role_attr == "button" or name == "summary":
            cats.add(ElementRole.CLICKABLE)
        if name == "input" and input_type in {"button", "submit", "reset", "image"}:
            cats.add(ElementRole.CLICKABLE)
        if tag.get("onclick") is not None:
            cats.add(ElementRole.CLICKABLE)

        # Forms
        if name == "form":
            cats.add(ElementRole.FORM)

        # Text inputs / textareas
        if name == "textarea":
            cats.add(ElementRole.INPUT)
        if name == "input":
            if input_type == "checkbox":
                cats.add(ElementRole.CHECKBOX)
                cats.add(ElementRole.CLICKABLE)
            elif input_type == "radio":
                cats.add(ElementRole.RADIO)
                cats.add(ElementRole.CLICKABLE)
            elif input_type not in _INPUT_NONFIELD_TYPES:
                cats.add(ElementRole.INPUT)
        if role_attr in _TEXTUAL_INPUT_ROLES and name != "select":
            cats.add(ElementRole.INPUT)

        # Dropdowns
        if name == "select" or role_attr in {"listbox", "combobox"}:
            cats.add(ElementRole.DROPDOWN)
            cats.add(ElementRole.CLICKABLE)

        # Dialogs
        if name == "dialog" or role_attr in {"dialog", "alertdialog"} or "modal" in classes:
            cats.add(ElementRole.DIALOG)

        # Navigation
        if name == "nav" or role_attr == "navigation":
            cats.add(ElementRole.NAVIGATION)

        # Tables
        if name == "table" or role_attr in {"table", "grid", "treegrid"}:
            cats.add(ElementRole.TABLE)

        # Tabs
        if role_attr in {"tab", "tablist", "tabpanel"} or (classes & _TAB_TOKENS):
            cats.add(ElementRole.TAB)

        # Cards (class-based heuristic)
        if any(_CARD_TOKEN.search(token) for token in classes):
            cats.add(ElementRole.CARD)

        return frozenset(cats)

    @staticmethod
    def _primary_role(categories: frozenset[ElementRole]) -> ElementRole:
        for role in ROLE_PRIORITY:
            if role in categories:
                return role
        # frozenset is guaranteed non-empty by the caller
        return next(iter(categories))

    # ------------------------------------------------------------------ element build

    def _build_element(
        self, tag: Tag, categories: frozenset[ElementRole], base_url: str
    ) -> ElementModel:
        role = self._primary_role(categories)
        selector = build_css_selector(tag)
        name = _attr(tag, "name")
        input_type = _attr(tag, "type")
        text = self._text(tag)
        href = self._resolve_href(tag, base_url) if ElementRole.LINK in categories else None
        interactable = self._interactable(tag)
        identifier = _attr(tag, "id")

        score = self._ranker.score(
            role=role,
            has_text=bool(text),
            has_identifier=bool(name or identifier),
            interactable=interactable,
        )
        element_id = "el-" + stable_hash(f"{role.value}|{tag.name}|{selector}|{name or ''}")[:16]

        return ElementModel(
            element_id=element_id,
            role=role,
            categories=categories,
            tag=tag.name.lower(),
            selector=selector,
            text=text,
            name=name,
            input_type=input_type,
            href=href,
            attributes=self._attributes(tag),
            interactable=interactable,
            interaction_score=score,
        )

    def _text(self, tag: Tag) -> str:
        limit = self._config.max_text_length
        if tag.name in {"input"}:
            raw = (
                _attr(tag, "aria-label")
                or _attr(tag, "placeholder")
                or _attr(tag, "title")
                or _attr(tag, "name")
                or ""
            )
        else:
            raw = tag.get_text(" ", strip=True) or _attr(tag, "aria-label") or _attr(tag, "title") or ""
        collapsed = _WS.sub(" ", raw).strip()
        return collapsed[:limit] if limit else collapsed

    @staticmethod
    def _interactable(tag: Tag) -> bool:
        if tag.has_attr("disabled") or tag.has_attr("hidden"):
            return False
        if (_attr(tag, "aria-hidden") or "").lower() == "true":
            return False
        if tag.name == "input" and (_attr(tag, "type") or "").lower() == "hidden":
            return False
        style = (_attr(tag, "style") or "").replace(" ", "").lower()
        if "display:none" in style or "visibility:hidden" in style:
            return False
        return True

    @staticmethod
    def _attributes(tag: Tag) -> dict[str, str]:
        result: dict[str, str] = {}
        input_type = (_attr(tag, "type") or "").lower()
        for key in _ATTR_ALLOWLIST:
            if key == "value" and not (tag.name == "input" and input_type in _VALUE_SAFE_TYPES):
                # Never record free-form input values — potential business data.
                continue
            value = _attr(tag, key)
            if value is not None:
                result[key] = value
        return result

    @staticmethod
    def _resolve_href(tag: Tag, base_url: str) -> str | None:
        href = _attr(tag, "href")
        if href is None:
            return None
        stripped = href.strip()
        lowered = stripped.lower()
        if not stripped or stripped.startswith("#"):
            return None
        if lowered.startswith(_NON_NAV_SCHEMES):
            return None
        return urljoin(base_url, stripped)

    # ------------------------------------------------------------------ forms

    def _build_form(self, form_tag: Tag, by_identity: dict[int, ElementModel]) -> FormModel:
        field_ids: list[str] = []
        for descendant in form_tag.find_all(_FIELD_TAGS):
            if not isinstance(descendant, Tag):
                continue
            model = by_identity.get(id(descendant))
            if model is not None:
                field_ids.append(model.element_id)

        form_model = by_identity[id(form_tag)]
        method = (_attr(form_tag, "method") or "get").lower()
        return FormModel(
            element_id=form_model.element_id,
            selector=form_model.selector,
            method=method if method in {"get", "post"} else "get",
            action=_attr(form_tag, "action"),
            name=_attr(form_tag, "name"),
            field_ids=tuple(field_ids),
        )

    @staticmethod
    def _assign_form_membership(
        elements: list[ElementModel],
        by_identity: dict[int, ElementModel],
        forms: tuple[FormModel, ...],
    ) -> list[ElementModel]:
        if not forms:
            return elements
        field_to_form: dict[str, str] = {}
        for form in forms:
            for field_id in form.field_ids:
                field_to_form[field_id] = form.element_id

        if not field_to_form:
            return elements
        return [
            e.model_copy(update={"form_id": field_to_form[e.element_id]})
            if e.element_id in field_to_form
            else e
            for e in elements
        ]

    # ------------------------------------------------------------------ aggregates

    @staticmethod
    def _collect_link_urls(elements: list[ElementModel]) -> list[str]:
        seen: set[str] = set()
        ordered: list[str] = []
        for element in elements:
            href = element.href
            if href is None:
                continue
            scheme = urlparse(href).scheme.lower()
            if scheme not in {"http", "https"}:
                continue
            if href not in seen:
                seen.add(href)
                ordered.append(href)
        return ordered

    @staticmethod
    def _category_counts(elements: list[ElementModel]) -> dict[str, int]:
        counter: Counter[str] = Counter()
        for element in elements:
            for category in element.categories:
                counter[category.value] += 1
        return dict(sorted(counter.items()))


__all__ = ["PageAnalyzer"]
