"""Stable content hashing helpers.

Leaf module. Used to fingerprint captured artifacts (e.g. DOM snapshots,
network payloads) deterministically so that higher layers can dedup them.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any


def stable_hash(data: str | bytes) -> str:
    """Return the hex SHA-256 of ``data`` (UTF-8 encoded when a string)."""
    payload = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(payload).hexdigest()


def stable_json_hash(value: Any) -> str:
    """Return a hash that is stable across dict key ordering."""
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return stable_hash(canonical)


__all__ = ["stable_hash", "stable_json_hash"]
