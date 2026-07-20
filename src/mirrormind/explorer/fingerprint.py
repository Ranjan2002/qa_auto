"""Stable page fingerprinting for duplicate detection.

The fingerprint captures *structure*, not content: normalized URL path, the
multiset of interactive-element signatures, and an optional coarse DOM tag
histogram. Volatile data (text, input values, ids, hrefs, query values) is
excluded so that dynamic pages built from the same template collide — which is
exactly what duplicate detection needs.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from urllib.parse import parse_qsl, urlparse

from ..models.explorer_models import ElementModel
from ..utils.hashing import stable_json_hash
from .config import FingerprintConfig

_NUMERIC = re.compile(r"^\d+$")
_HEXISH = re.compile(r"^[0-9a-fA-F]{8,}$")
_UUID = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


def _looks_like_id(segment: str) -> bool:
    return bool(_NUMERIC.match(segment) or _HEXISH.match(segment) or _UUID.match(segment))


class PageFingerprinter:
    """Computes stable fingerprints from structural signals."""

    def __init__(self, config: FingerprintConfig) -> None:
        self._config = config

    def normalize_url(self, url: str) -> str:
        parsed = urlparse(url)
        path = parsed.path or "/"
        if self._config.collapse_numeric_segments:
            segments = ["{id}" if _looks_like_id(seg) else seg for seg in path.split("/")]
            path = "/".join(segments)

        base = f"{parsed.netloc}{path}" if self._config.include_host else path

        if self._config.include_query_keys and parsed.query:
            keys = sorted({key for key, _ in parse_qsl(parsed.query, keep_blank_values=True)})
            if keys:
                base = f"{base}?{'&'.join(keys)}"
        return base

    @staticmethod
    def _signature(element: ElementModel) -> str:
        return "|".join(
            (
                element.role.value,
                element.tag,
                element.input_type or "",
                element.name or "",
            )
        )

    def compute(
        self,
        url: str,
        elements: Iterable[ElementModel],
        *,
        tag_histogram: Mapping[str, int] | None = None,
    ) -> str:
        payload: dict[str, object] = {
            "path": self.normalize_url(url),
            "elements": sorted(self._signature(e) for e in elements),
        }
        if self._config.use_dom_skeleton and tag_histogram is not None:
            payload["skeleton"] = sorted(tag_histogram.items())
        return stable_json_hash(payload)


__all__ = ["PageFingerprinter"]
