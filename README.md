# MirrorMind — Browser Engine

Production-grade async Browser Engine for MirrorMind (see `docs/ARCHITECTURE.md`).
This is the first implemented module; other layers are not yet built.

## Install

```bash
pip install -e ".[dev]"
playwright install chromium
```

## Usage

```python
import asyncio
from mirrormind.browser import BrowserController

async def main() -> None:
    async with BrowserController() as browser:
        await browser.open("https://example.com")
        title = await browser.title()
        shot = await browser.full_page_screenshot()
        shot.save("example.png")
        print(title)

asyncio.run(main())
```

## Test

```bash
pytest -m "not integration"   # fast unit tests, no browser needed
pytest                        # full suite (requires: playwright install chromium)
```

Configuration is environment-driven via the `MIRRORMIND_BROWSER_` prefix, e.g.
`MIRRORMIND_BROWSER_LAUNCH__HEADLESS=false`.
