"""Unit tests for the NavigationGraph and CSS selector builder."""

from __future__ import annotations

import pytest
from bs4 import BeautifulSoup

from mirrormind.explorer import NavigationGraph
from mirrormind.explorer.selectors import build_css_selector
from mirrormind.models import ActionKind, PageModel, UserAction


def _page(fingerprint: str, url: str = "https://app.test/") -> PageModel:
    return PageModel(
        url=url,
        normalized_url="/",
        title="t",
        fingerprint=fingerprint,
    )


def test_add_node_dedups_by_fingerprint() -> None:
    graph = NavigationGraph()
    assert graph.add_node(_page("fp1")) is True
    assert graph.add_node(_page("fp1", url="https://app.test/other")) is False
    assert len(graph) == 1


def test_add_edge_and_neighbors() -> None:
    graph = NavigationGraph()
    graph.add_node(_page("a"))
    graph.add_node(_page("b"))
    action = UserAction(kind=ActionKind.NAVIGATE, target_url="https://app.test/b")
    assert graph.add_edge("a", action, "b") is True
    # identical edge is deduplicated
    assert graph.add_edge("a", action, "b") is False
    neighbors = graph.neighbors("a")
    assert len(neighbors) == 1
    assert neighbors[0].target_fingerprint == "b"


def test_add_edge_unknown_node_raises() -> None:
    graph = NavigationGraph()
    graph.add_node(_page("a"))
    action = UserAction(kind=ActionKind.NAVIGATE, target_url="x")
    with pytest.raises(KeyError):
        graph.add_edge("a", action, "missing")


def test_distinct_actions_are_distinct_edges() -> None:
    graph = NavigationGraph()
    graph.add_node(_page("a"))
    graph.add_node(_page("b"))
    graph.add_edge("a", UserAction(kind=ActionKind.NAVIGATE, target_url="u1"), "b")
    graph.add_edge("a", UserAction(kind=ActionKind.NAVIGATE, target_url="u2"), "b")
    assert len(graph.edges) == 2


def test_to_dict_is_serializable() -> None:
    graph = NavigationGraph()
    graph.add_node(_page("a"))
    graph.add_node(_page("b"))
    graph.add_edge("a", UserAction(kind=ActionKind.NAVIGATE, target_url="u"), "b")
    dumped = graph.to_dict()
    assert set(dumped["nodes"].keys()) == {"a", "b"}
    assert len(dumped["edges"]) == 1
    assert graph.stats() == {"nodes": 2, "edges": 1}


def test_selector_prefers_id() -> None:
    soup = BeautifulSoup('<div><button id="go">x</button></div>', "html.parser")
    button = soup.find("button")
    assert build_css_selector(button) == "#go"


def test_selector_nth_of_type_path() -> None:
    soup = BeautifulSoup(
        "<ul><li>a</li><li>b</li><li>c</li></ul>", "html.parser"
    )
    third = soup.find_all("li")[2]
    selector = build_css_selector(third)
    assert selector.endswith("li:nth-of-type(3)")
