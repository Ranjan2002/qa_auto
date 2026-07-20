"""Deterministic CSS selector generation for parsed DOM nodes."""

from __future__ import annotations

import re

from bs4.element import Tag

_SIMPLE_IDENT = re.compile(r"^[A-Za-z_][-A-Za-z0-9_]*$")


def is_simple_identifier(value: str) -> bool:
    """True if ``value`` is safe to use directly as a CSS ``#id`` selector."""
    return bool(_SIMPLE_IDENT.match(value))


def _own_index(tag: Tag) -> int | None:
    """1-based index of ``tag`` among same-tag direct siblings, if ambiguous."""
    parent = tag.parent
    if not isinstance(parent, Tag):
        return None
    siblings = [c for c in parent.find_all(tag.name, recursive=False)]
    if len(siblings) <= 1:
        return None
    return siblings.index(tag) + 1


def build_css_selector(tag: Tag) -> str:
    """Build a stable, reasonably unique CSS selector for ``tag``.

    Prefers an ``#id`` anchor (at the node or an ancestor); otherwise composes a
    ``tag:nth-of-type(n)`` path up to the document root.
    """
    own_id = tag.get("id")
    if isinstance(own_id, str) and is_simple_identifier(own_id):
        return f"#{own_id}"

    parts: list[str] = []
    current: Tag | None = tag
    while isinstance(current, Tag) and current.name and current.name != "[document]":
        node_id = current.get("id")
        if isinstance(node_id, str) and is_simple_identifier(node_id):
            parts.append(f"#{node_id}")
            break
        index = _own_index(current)
        parts.append(f"{current.name}:nth-of-type({index})" if index else current.name)
        parent = current.parent
        current = parent if isinstance(parent, Tag) else None

    return " > ".join(reversed(parts)) if parts else tag.name


__all__ = ["build_css_selector", "is_simple_identifier"]
