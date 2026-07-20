"""Integration tests: the Explorer driving a real browser over a local site.

Requires Playwright browsers (skips via the ``controller`` fixture otherwise).
"""

from __future__ import annotations

import pytest

from mirrormind.browser import BrowserController
from mirrormind.explorer import Explorer, ExplorerConfig
from mirrormind.models import ElementRole

pytestmark = pytest.mark.integration


async def test_explore_builds_graph(controller: BrowserController, base_url: str) -> None:
    explorer = Explorer(ExplorerConfig(max_pages=10, max_depth=3))
    result = await explorer.explore(controller, f"{base_url}/index.html")

    # index.html -> page2.html
    assert result.unique_pages == 2
    assert len(result.graph) == 2
    assert len(result.graph.edges) >= 1
    assert result.navigation_failures == 0

    titles = {node.title for node in result.graph.nodes}
    assert "MirrorMind Fixture" in titles
    assert "Page Two" in titles


async def test_explore_discovers_index_elements(
    controller: BrowserController, base_url: str
) -> None:
    explorer = Explorer(ExplorerConfig(max_pages=1, max_depth=0))
    result = await explorer.explore(controller, f"{base_url}/index.html")

    assert result.unique_pages == 1
    page = result.graph.nodes[0]
    assert page.by_category(ElementRole.CLICKABLE)
    assert page.by_category(ElementRole.LINK)
    assert page.by_category(ElementRole.INPUT)
    assert any(u.endswith("/page2.html") for u in page.link_urls)


async def test_max_pages_is_respected(controller: BrowserController, base_url: str) -> None:
    explorer = Explorer(ExplorerConfig(max_pages=1, max_depth=5))
    result = await explorer.explore(controller, f"{base_url}/index.html")
    assert result.unique_pages == 1
    assert len(result.graph) == 1


async def test_edge_records_navigate_action(
    controller: BrowserController, base_url: str
) -> None:
    explorer = Explorer(ExplorerConfig(max_pages=10, max_depth=2))
    result = await explorer.explore(controller, f"{base_url}/index.html")
    edge = result.graph.edges[0]
    assert edge.action.kind.value == "navigate"
    assert edge.action.target_url is not None
