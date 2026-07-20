"""The Explorer: autonomously discovers a web application's structure.

The Explorer drives the browser *only* through the public
:class:`~mirrormind.browser.controller.BrowserController` interface. It performs
a breadth-first traversal following in-app links (safe GET navigations),
analyzing each page into a :class:`PageModel`, detecting duplicate states by
fingerprint, and assembling a :class:`NavigationGraph`.

It never executes business logic: forms are discovered but not submitted, and
non-link interactive elements are catalogued but not activated. Navigation is
restricted to links and guarded by a configurable safety denylist.
"""

from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass, field
from urllib.parse import urldefrag, urlparse

from ..browser.controller import BrowserController
from ..browser.exceptions import BrowserError
from ..models.explorer_models import ActionKind, PageModel, UserAction
from ..utils.logging import Logger, get_logger
from .config import ExplorerConfig
from .discovery import PageAnalyzer
from .fingerprint import PageFingerprinter
from .graph import NavigationGraph
from .ranker import ElementRanker


@dataclass(frozen=True)
class _Frontier:
    """A queued navigation target and the edge that leads to it."""

    url: str
    depth: int
    parent_fingerprint: str | None
    action: UserAction | None


@dataclass
class ExplorationResult:
    """The outcome of an exploration run."""

    graph: NavigationGraph
    start_url: str
    pages_visited: int = 0
    unique_pages: int = 0
    duplicates_detected: int = 0
    navigation_failures: int = 0
    visited_urls: list[str] = field(default_factory=list)
    failed_urls: list[str] = field(default_factory=list)

    def stats(self) -> dict[str, int]:
        return {
            "pages_visited": self.pages_visited,
            "unique_pages": self.unique_pages,
            "duplicates_detected": self.duplicates_detected,
            "navigation_failures": self.navigation_failures,
            "graph_nodes": len(self.graph),
            "graph_edges": len(self.graph.edges),
        }


class Explorer:
    """Breadth-first structural explorer over a single web application."""

    def __init__(self, config: ExplorerConfig | None = None, *, logger: Logger | None = None) -> None:
        self._config = config or ExplorerConfig()
        self._log = logger or get_logger("mirrormind.explorer")
        self._fingerprinter = PageFingerprinter(self._config.fingerprint)
        self._analyzer = PageAnalyzer(
            self._config, self._fingerprinter, ElementRanker(), self._log
        )
        self._include = [re.compile(p) for p in self._config.include_url_patterns]
        self._exclude = [re.compile(p) for p in self._config.exclude_url_patterns]

    @property
    def config(self) -> ExplorerConfig:
        return self._config

    def analyze_html(self, html: str, url: str, *, title: str = "") -> PageModel:
        """Analyze a single page in isolation (no navigation)."""
        return self._analyzer.analyze(html, url, title=title)

    async def explore(self, controller: BrowserController, start_url: str) -> ExplorationResult:
        """Explore the application reachable from ``start_url``.

        ``controller`` must already be started; its lifecycle is owned by the
        caller (dependency injection).
        """
        origin = urlparse(start_url).netloc
        result = ExplorationResult(graph=NavigationGraph(), start_url=start_url)
        visited: set[str] = set()
        url_to_fingerprint: dict[str, str] = {}
        queue: deque[_Frontier] = deque([_Frontier(start_url, 0, None, None)])

        self._log.info("explorer.start", start_url=start_url, max_pages=self._config.max_pages)

        while queue and result.unique_pages < self._config.max_pages:
            item = queue.popleft()
            nav_url = self._canonical(item.url)

            if nav_url in visited:
                self._link_existing(result, url_to_fingerprint, nav_url, item)
                continue
            visited.add(nav_url)

            page = await self._visit(controller, item, result)
            if page is None:
                continue

            fingerprint = page.fingerprint
            is_new = result.graph.add_node(page)
            url_to_fingerprint[nav_url] = fingerprint
            url_to_fingerprint[self._canonical(page.url)] = fingerprint
            result.pages_visited += 1
            result.visited_urls.append(nav_url)

            if item.parent_fingerprint is not None and item.action is not None:
                result.graph.add_edge(item.parent_fingerprint, item.action, fingerprint)

            if not is_new:
                result.duplicates_detected += 1
                self._log.info("explorer.duplicate_page", url=nav_url, fingerprint=fingerprint)
                continue

            result.unique_pages += 1
            if self._config.follow_links and item.depth < self._config.max_depth:
                self._enqueue_links(queue, page, fingerprint, item.depth, origin, visited)

        self._log.info("explorer.complete", **result.stats())
        return result

    # ------------------------------------------------------------------ internals

    async def _visit(
        self, controller: BrowserController, item: _Frontier, result: ExplorationResult
    ) -> PageModel | None:
        try:
            await controller.open(
                item.url,
                wait_until=self._config.wait_until,
                timeout_ms=self._config.navigation_timeout_ms,
            )
            current_url = await controller.current_url()
            html = await controller.html()
            title = await controller.title()
        except BrowserError as exc:
            self._log.warning("explorer.navigation_failed", url=item.url, error=str(exc))
            result.navigation_failures += 1
            result.failed_urls.append(item.url)
            return None
        return self._analyzer.analyze(html, current_url, title=title)

    def _link_existing(
        self,
        result: ExplorationResult,
        url_to_fingerprint: dict[str, str],
        nav_url: str,
        item: _Frontier,
    ) -> None:
        """Record a cross-edge to an already-visited page without re-navigating."""
        if item.parent_fingerprint is None or item.action is None:
            return
        target = url_to_fingerprint.get(nav_url)
        if target is not None and result.graph.has_node(item.parent_fingerprint):
            result.graph.add_edge(item.parent_fingerprint, item.action, target)

    def _enqueue_links(
        self,
        queue: deque[_Frontier],
        page: PageModel,
        fingerprint: str,
        depth: int,
        origin: str,
        visited: set[str],
    ) -> None:
        href_to_element = {
            element.href: element.element_id
            for element in page.links
            if element.href is not None
        }
        for href in page.link_urls:
            if not self._should_visit(href, origin):
                continue
            # Enqueue even if already visited: on dequeue, _link_existing turns
            # it into a cross-edge without re-navigating. Edge dedup bounds it.
            action = self._navigate_action(href, href_to_element.get(href))
            queue.append(_Frontier(href, depth + 1, fingerprint, action))

    @staticmethod
    def _navigate_action(url: str, element_id: str | None) -> UserAction:
        return UserAction(
            kind=ActionKind.NAVIGATE,
            description=f"Navigate to {url}",
            element_id=element_id,
            target_url=url,
        )

    def _should_visit(self, url: str, origin: str) -> bool:
        parsed = urlparse(url)
        if parsed.scheme.lower() not in {"http", "https"}:
            return False
        if self._config.same_origin_only and parsed.netloc != origin:
            return False
        if self._include and not any(rx.search(url) for rx in self._include):
            return False
        if any(rx.search(url) for rx in self._exclude):
            self._log.debug("explorer.url_excluded", url=url)
            return False
        return True

    @staticmethod
    def _canonical(url: str) -> str:
        return urldefrag(url)[0]


__all__ = ["ExplorationResult", "Explorer"]
