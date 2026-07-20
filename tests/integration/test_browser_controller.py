"""Integration tests for BrowserController against a local HTTP server.

These require Playwright browsers to be installed. When Chromium is unavailable
the ``controller`` fixture skips the whole module.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from mirrormind.browser import BrowserController, PageClosedError
from mirrormind.models import ScreenshotFormat

pytestmark = pytest.mark.integration


async def test_open_and_metadata(controller: BrowserController, base_url: str) -> None:
    await controller.open(f"{base_url}/index.html")
    assert await controller.title() == "MirrorMind Fixture"
    assert (await controller.current_url()).endswith("/index.html")
    html = await controller.html()
    assert "Hello MirrorMind" in html


async def test_type_click_and_title_change(controller: BrowserController, base_url: str) -> None:
    await controller.open(f"{base_url}/index.html")
    await controller.type("#name", "world")
    await controller.click("#go")
    assert await controller.title() == "clicked:world"


async def test_clear_input(controller: BrowserController, base_url: str) -> None:
    await controller.open(f"{base_url}/index.html")
    await controller.type("#name", "temp")
    await controller.clear("#name")
    page = controller.active_page
    assert page is not None
    value = await page.raw_page.input_value("#name")
    assert value == ""


async def test_navigation_history(controller: BrowserController, base_url: str) -> None:
    await controller.open(f"{base_url}/index.html")
    await controller.click("#next")
    await controller.wait_for(url="**/page2.html")
    assert await controller.title() == "Page Two"
    await controller.back()
    await controller.wait_for(selector="#heading")
    assert await controller.title() == "MirrorMind Fixture"
    await controller.forward()
    await controller.wait_for(selector="#p2")
    assert await controller.title() == "Page Two"
    await controller.reload()
    assert await controller.title() == "Page Two"


async def test_console_capture(controller: BrowserController, base_url: str) -> None:
    await controller.open(f"{base_url}/index.html")
    await controller.click("#go")
    await controller.wait_for(milliseconds=50)
    messages = await controller.console_messages()
    assert any("hello-console" in m.text for m in messages)


async def test_storage_capture(controller: BrowserController, base_url: str) -> None:
    await controller.open(f"{base_url}/index.html")
    await controller.click("#go")
    await controller.wait_for(milliseconds=50)
    local = await controller.local_storage()
    session = await controller.session_storage()
    assert local.items.get("mm_key") == "mm_value"
    assert session.items.get("mm_skey") == "mm_svalue"


async def test_network_capture_with_bodies(controller: BrowserController, base_url: str) -> None:
    await controller.open(f"{base_url}/index.html")
    exchanges = await controller.network_activity()
    urls = {e.request.url for e in exchanges}
    assert any(u.endswith("/index.html") for u in urls)
    assert any(u.endswith("/pixel.png") for u in urls)

    document = next(e for e in exchanges if e.request.url.endswith("/index.html"))
    assert document.response is not None
    assert document.response.status == 200
    assert document.response.body is not None
    assert "Hello MirrorMind" in document.response.body


async def test_screenshot_and_full_page(controller: BrowserController, base_url: str) -> None:
    await controller.open(f"{base_url}/index.html")
    shot = await controller.screenshot(image_format=ScreenshotFormat.PNG)
    assert shot.size_bytes > 0
    assert shot.full_page is False
    full = await controller.full_page_screenshot()
    assert full.full_page is True
    assert full.size_bytes > 0


async def test_accessibility_tree(controller: BrowserController, base_url: str) -> None:
    await controller.open(f"{base_url}/index.html")
    tree = await controller.accessibility_tree()
    assert tree.root is not None or tree.aria is not None


async def test_cookies(controller: BrowserController, base_url: str) -> None:
    context = await controller.new_context()
    from mirrormind.models import Cookie

    await context.add_cookies(
        [Cookie(name="mm", value="1", domain="127.0.0.1", path="/")]
    )
    cookies = await context.cookies()
    assert any(c.name == "mm" and c.value == "1" for c in cookies)
    await controller.close_context(context)


async def test_scroll_and_hover(controller: BrowserController, base_url: str) -> None:
    await controller.open(f"{base_url}/index.html")
    await controller.hover("#go")
    await controller.scroll(delta_y=500)
    await controller.scroll(selector="#tall")


async def test_upload_file(controller: BrowserController, base_url: str, tmp_path: Path) -> None:
    upload = tmp_path / "payload.txt"
    upload.write_text("data", encoding="utf-8")
    await controller.open(f"{base_url}/index.html")
    await controller.upload_file("#file", upload)
    page = controller.active_page
    assert page is not None
    count = await page.raw_page.evaluate("document.getElementById('file').files.length")
    assert count == 1


async def test_multiple_contexts_are_isolated(
    controller: BrowserController, base_url: str
) -> None:
    ctx_a = await controller.new_context(make_active=False)
    ctx_b = await controller.new_incognito_context(make_active=False)
    page_a = await controller.new_page(ctx_a, make_active=False)
    page_b = await controller.new_page(ctx_b, make_active=False)

    await page_a.open(f"{base_url}/index.html")
    await page_a.click("#go")
    await page_a.wait_for(milliseconds=50)
    await page_b.open(f"{base_url}/index.html")

    storage_a = await page_a.local_storage()
    storage_b = await page_b.local_storage()
    assert storage_a.items.get("mm_key") == "mm_value"
    assert "mm_key" not in storage_b.items
    assert ctx_a.id != ctx_b.id


async def test_multiple_tabs_in_one_context(
    controller: BrowserController, base_url: str
) -> None:
    context = await controller.new_context()
    tab1 = await controller.new_page(context)
    tab2 = await controller.new_page(context)
    await tab1.open(f"{base_url}/index.html")
    await tab2.open(f"{base_url}/page2.html")
    assert await tab1.title() == "MirrorMind Fixture"
    assert await tab2.title() == "Page Two"
    assert len(context.pages) == 2


async def test_action_on_closed_page_raises(
    controller: BrowserController, base_url: str
) -> None:
    page = await controller.new_page()
    await page.open(f"{base_url}/index.html")
    await page.close()
    assert page.is_closed
    with pytest.raises(PageClosedError):
        await page.click("#go")


async def test_context_manager_shuts_down(base_url: str) -> None:
    from mirrormind.browser import BrowserLaunchError
    from mirrormind.models import BrowserSettings, BrowserType, LaunchConfig

    settings = BrowserSettings(launch=LaunchConfig(browser=BrowserType.CHROMIUM, headless=True))
    try:
        async with BrowserController(settings, setup_logging=False) as ctrl:
            await ctrl.open(f"{base_url}/index.html")
            assert await ctrl.title() == "MirrorMind Fixture"
            assert ctrl.is_started is True
    except BrowserLaunchError as exc:
        pytest.skip(f"Chromium unavailable: {exc}")
