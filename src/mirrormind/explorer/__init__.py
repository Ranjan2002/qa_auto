"""MirrorMind Explorer.

Autonomously discovers a web application's structure — every clickable element,
form, input, dropdown, checkbox, radio, link, dialog, navigation region, table,
card and tab — turning each page into a fingerprinted :class:`PageModel` and
assembling a :class:`NavigationGraph`. It observes only; it never executes
business logic. It drives the browser exclusively through the public
``BrowserController`` interface.
"""

from __future__ import annotations

from .config import ExplorerConfig, FingerprintConfig
from .discovery import PageAnalyzer
from .explorer import ExplorationResult, Explorer
from .fingerprint import PageFingerprinter
from .graph import NavigationGraph
from .ranker import ElementRanker

__all__ = [
    "ElementRanker",
    "ExplorationResult",
    "Explorer",
    "ExplorerConfig",
    "FingerprintConfig",
    "NavigationGraph",
    "PageAnalyzer",
    "PageFingerprinter",
]
