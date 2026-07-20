"""The NavigationGraph: nodes are PageModels, edges are UserActions.

Nodes are keyed by page fingerprint so that duplicate page states collapse to a
single node automatically. Edges are deduplicated by (source, target, action
identity) so repeated traversals never inflate the graph.
"""

from __future__ import annotations

from typing import Any

from ..models.explorer_models import GraphEdge, PageModel, UserAction


class NavigationGraph:
    """A directed multigraph of page states connected by user actions."""

    def __init__(self) -> None:
        self._nodes: dict[str, PageModel] = {}
        self._edges: dict[tuple[str, str, tuple[str, str, str]], GraphEdge] = {}
        self._adjacency: dict[str, list[GraphEdge]] = {}

    # ------------------------------------------------------------------ nodes

    def add_node(self, page: PageModel) -> bool:
        """Add a page node. Returns ``True`` if newly added, ``False`` if a
        node with the same fingerprint (a duplicate page) already existed."""
        if page.fingerprint in self._nodes:
            return False
        self._nodes[page.fingerprint] = page
        self._adjacency.setdefault(page.fingerprint, [])
        return True

    def has_node(self, fingerprint: str) -> bool:
        return fingerprint in self._nodes

    def get_node(self, fingerprint: str) -> PageModel | None:
        return self._nodes.get(fingerprint)

    @property
    def nodes(self) -> tuple[PageModel, ...]:
        return tuple(self._nodes.values())

    # ------------------------------------------------------------------ edges

    def add_edge(self, source: str, action: UserAction, target: str) -> bool:
        """Add a labelled edge between two fingerprints. Returns ``True`` if
        the edge is new. Missing endpoints raise ``KeyError``."""
        if source not in self._nodes:
            raise KeyError(f"Unknown source node: {source}")
        if target not in self._nodes:
            raise KeyError(f"Unknown target node: {target}")
        key = (source, target, action.key())
        if key in self._edges:
            return False
        edge = GraphEdge(source_fingerprint=source, target_fingerprint=target, action=action)
        self._edges[key] = edge
        self._adjacency[source].append(edge)
        return True

    @property
    def edges(self) -> tuple[GraphEdge, ...]:
        return tuple(self._edges.values())

    def neighbors(self, fingerprint: str) -> list[GraphEdge]:
        return list(self._adjacency.get(fingerprint, []))

    # ------------------------------------------------------------------ dunder / export

    def __contains__(self, fingerprint: object) -> bool:
        return isinstance(fingerprint, str) and fingerprint in self._nodes

    def __len__(self) -> int:
        return len(self._nodes)

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": {fp: page.model_dump(mode="json") for fp, page in self._nodes.items()},
            "edges": [edge.model_dump(mode="json") for edge in self._edges.values()],
        }

    def stats(self) -> dict[str, int]:
        return {"nodes": len(self._nodes), "edges": len(self._edges)}


__all__ = ["NavigationGraph"]
