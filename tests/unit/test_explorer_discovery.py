"""Unit tests for page understanding / element discovery."""

from __future__ import annotations

import pytest

from mirrormind.explorer import ElementRanker, ExplorerConfig, PageAnalyzer, PageFingerprinter
from mirrormind.models import ElementRole
from mirrormind.utils.logging import get_logger

_HTML = """
<html><body>
  <nav id="main-nav">
    <a href="/home">Home</a>
    <a href="/about">About</a>
  </nav>
  <form id="login" method="post" action="/login">
    <input id="user" name="user" type="text" placeholder="User" />
    <input id="pass" name="pass" type="password" />
    <input id="remember" name="remember" type="checkbox" />
    <input name="plan" type="radio" value="a" />
    <input name="plan" type="radio" value="b" />
    <select id="country" name="country"><option>US</option></select>
    <textarea id="bio" name="bio"></textarea>
    <button id="submit" type="submit">Login</button>
  </form>
  <a id="ext" href="https://other.test/x">External</a>
  <a id="mail" href="mailto:x@y.z">Mail</a>
  <button onclick="doThing()">Do</button>
  <div role="dialog" id="dlg">Dialog</div>
  <div class="modal" id="m2">Modal</div>
  <table id="grid"><tr><td>1</td></tr></table>
  <div class="card" id="c1">Card</div>
  <div class="product-card" id="c2">Card2</div>
  <ul role="tablist"><li role="tab">Tab1</li><li class="tab">Tab2</li></ul>
</body></html>
"""


@pytest.fixture
def analyzer() -> PageAnalyzer:
    config = ExplorerConfig()
    return PageAnalyzer(
        config, PageFingerprinter(config.fingerprint), ElementRanker(), get_logger("test")
    )


def test_all_categories_discovered(analyzer: PageAnalyzer) -> None:
    page = analyzer.analyze(_HTML, "https://app.test/home", title="Home")
    counts = page.category_counts
    assert counts["form"] == 1
    assert counts["input"] == 3  # text, password, textarea
    assert counts["checkbox"] == 1
    assert counts["radio"] == 2
    assert counts["dropdown"] == 1
    assert counts["dialog"] == 2  # role=dialog + .modal
    assert counts["navigation"] == 1
    assert counts["table"] == 1
    assert counts["card"] == 2
    assert counts["tab"] == 3  # tablist + role=tab + .tab
    assert counts["link"] == 4  # home, about, external, mail
    assert counts["clickable"] == 10


def test_link_urls_are_absolute_and_filtered(analyzer: PageAnalyzer) -> None:
    page = analyzer.analyze(_HTML, "https://app.test/home")
    assert set(page.link_urls) == {
        "https://app.test/home",
        "https://app.test/about",
        "https://other.test/x",
    }
    # mailto: is discovered as a link element but excluded from navigable URLs
    assert all(not u.startswith("mailto:") for u in page.link_urls)


def test_form_and_field_membership(analyzer: PageAnalyzer) -> None:
    page = analyzer.analyze(_HTML, "https://app.test/home")
    assert len(page.forms) == 1
    form = page.forms[0]
    assert form.method == "post"
    assert form.action == "/login"
    assert form.field_count == 8

    user = next(e for e in page.inputs if e.name == "user")
    assert user.form_id == form.element_id
    assert user.role is ElementRole.INPUT


def test_no_business_values_captured(analyzer: PageAnalyzer) -> None:
    page = analyzer.analyze(_HTML, "https://app.test/home")
    text_input = next(e for e in page.inputs if e.name == "user")
    assert "value" not in text_input.attributes
    # button value IS allowed (it's a label, not user data)
    submit = next(e for e in page.clickable_elements if e.tag == "button" and e.text == "Login")
    assert submit.input_type == "submit"


def test_interaction_scores_bounded(analyzer: PageAnalyzer) -> None:
    page = analyzer.analyze(_HTML, "https://app.test/home")
    assert page.elements
    assert all(0.0 <= e.interaction_score <= 1.0 for e in page.elements)


def test_disabled_element_not_interactable(analyzer: PageAnalyzer) -> None:
    html = '<html><body><button id="b" disabled>X</button></body></html>'
    page = analyzer.analyze(html, "https://app.test/")
    button = page.clickable_elements[0]
    assert button.interactable is False


def test_element_ids_are_deterministic(analyzer: PageAnalyzer) -> None:
    page1 = analyzer.analyze(_HTML, "https://app.test/home")
    page2 = analyzer.analyze(_HTML, "https://app.test/home")
    assert [e.element_id for e in page1.elements] == [e.element_id for e in page2.elements]
