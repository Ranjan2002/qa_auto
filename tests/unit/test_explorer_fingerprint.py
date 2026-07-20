"""Unit tests for page fingerprinting and duplicate detection."""

from __future__ import annotations

import pytest

from mirrormind.explorer import ElementRanker, ExplorerConfig, PageAnalyzer, PageFingerprinter
from mirrormind.explorer.config import FingerprintConfig
from mirrormind.utils.logging import get_logger

_TEMPLATE = """
<html><body>
  <h1>Product</h1>
  <form id="buy"><input name="qty" type="number" /><button type="submit">Buy</button></form>
  <a href="/home">Home</a>
</body></html>
"""

_DIFFERENT = """
<html><body>
  <h1>Search</h1>
  <input name="q" type="search" />
  <table><tr><td>result</td></tr></table>
</body></html>
"""


@pytest.fixture
def analyzer() -> PageAnalyzer:
    config = ExplorerConfig()
    return PageAnalyzer(
        config, PageFingerprinter(config.fingerprint), ElementRanker(), get_logger("test")
    )


def test_same_template_different_id_collides(analyzer: PageAnalyzer) -> None:
    a = analyzer.analyze(_TEMPLATE, "https://app.test/product/123")
    b = analyzer.analyze(_TEMPLATE, "https://app.test/product/456")
    assert a.fingerprint == b.fingerprint  # duplicate template detected


def test_different_structure_differs(analyzer: PageAnalyzer) -> None:
    a = analyzer.analyze(_TEMPLATE, "https://app.test/product/1")
    b = analyzer.analyze(_DIFFERENT, "https://app.test/search")
    assert a.fingerprint != b.fingerprint


def test_different_path_differs(analyzer: PageAnalyzer) -> None:
    a = analyzer.analyze(_TEMPLATE, "https://app.test/product/1")
    b = analyzer.analyze(_TEMPLATE, "https://app.test/checkout/1")
    assert a.fingerprint != b.fingerprint


def test_normalize_url_collapses_ids_and_drops_fragment() -> None:
    fp = PageFingerprinter(FingerprintConfig())
    assert fp.normalize_url("https://app.test/order/42/item/7#top") == "/order/{id}/item/{id}"


def test_normalize_url_keeps_query_keys_not_values() -> None:
    fp = PageFingerprinter(FingerprintConfig())
    result = fp.normalize_url("https://app.test/list?b=2&a=secret")
    assert result == "/list?a&b"


def test_include_host_option() -> None:
    fp = PageFingerprinter(FingerprintConfig(include_host=True))
    assert fp.normalize_url("https://app.test/x").startswith("app.test/")


def test_uuid_segment_collapses() -> None:
    fp = PageFingerprinter(FingerprintConfig())
    url = "https://app.test/u/550e8400-e29b-41d4-a716-446655440000/profile"
    assert fp.normalize_url(url) == "/u/{id}/profile"
