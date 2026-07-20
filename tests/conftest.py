"""Shared pytest fixtures.

Provides a self-contained local HTTP server serving deterministic HTML so the
integration tests exercise real navigation, network capture and storage without
depending on any external site.
"""

from __future__ import annotations

import base64
import functools
import http.server
import socketserver
import threading
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
import pytest_asyncio

from mirrormind.browser import BrowserController, BrowserLaunchError
from mirrormind.models import BrowserSettings, BrowserType, LaunchConfig
from mirrormind.utils.logging import reset_logging

# 1x1 transparent PNG.
_PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)

_INDEX_HTML = """<!doctype html>
<html>
<head><title>MirrorMind Fixture</title></head>
<body>
  <h1 id="heading">Hello MirrorMind</h1>
  <input id="name" type="text" />
  <button id="go" onclick="handleGo()">Go</button>
  <a id="next" href="page2.html">Next</a>
  <img src="pixel.png" alt="pixel" />
  <input id="file" type="file" />
  <div id="source" draggable="true">source</div>
  <div id="target">target</div>
  <div id="tall" style="height: 3000px;">tall</div>
  <script>
    function handleGo() {
      document.title = 'clicked:' + document.getElementById('name').value;
      console.log('hello-console');
      localStorage.setItem('mm_key', 'mm_value');
      sessionStorage.setItem('mm_skey', 'mm_svalue');
    }
  </script>
</body>
</html>
"""

_PAGE2_HTML = """<!doctype html>
<html><head><title>Page Two</title></head>
<body><h1 id="p2">Second Page</h1></body></html>
"""


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args: object) -> None:  # noqa: D401 - silence server logs
        return


@pytest.fixture(autouse=True)
def _isolate_logging() -> Iterator[None]:
    reset_logging()
    yield
    reset_logging()


@pytest.fixture
def site_root(tmp_path: Path) -> Path:
    (tmp_path / "index.html").write_text(_INDEX_HTML, encoding="utf-8")
    (tmp_path / "page2.html").write_text(_PAGE2_HTML, encoding="utf-8")
    (tmp_path / "pixel.png").write_bytes(_PIXEL_PNG)
    return tmp_path


@pytest.fixture
def base_url(site_root: Path) -> Iterator[str]:
    handler = functools.partial(_QuietHandler, directory=str(site_root))
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    server.daemon_threads = True
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _chromium_settings() -> BrowserSettings:
    return BrowserSettings(launch=LaunchConfig(browser=BrowserType.CHROMIUM, headless=True))


@pytest_asyncio.fixture
async def controller() -> AsyncIterator[BrowserController]:
    ctrl = BrowserController(_chromium_settings(), setup_logging=False)
    try:
        await ctrl.start()
    except BrowserLaunchError as exc:
        pytest.skip(f"Playwright Chromium unavailable ({exc}); run 'playwright install chromium'")
    try:
        yield ctrl
    finally:
        await ctrl.shutdown()
