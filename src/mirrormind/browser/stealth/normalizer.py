"""Environment normalization / anti-automation-fingerprint injection.

The comparator relies on both applications being driven under *identical,
deterministic* conditions. This normalizer injects a small init script that
smooths over the most obvious automation tells (``navigator.webdriver`` etc.).
It is intentionally conservative — no evasion beyond what keeps a normal site
behaving normally.
"""

from __future__ import annotations

from playwright.async_api import BrowserContext

from ...utils.logging import Logger

_STEALTH_SCRIPT = """
(() => {
  try {
    Object.defineProperty(navigator, 'webdriver', { get: () => false });
  } catch (e) {}
  try {
    if (!window.chrome) {
      window.chrome = { runtime: {} };
    }
  } catch (e) {}
  try {
    const originalQuery = window.navigator.permissions
      ? window.navigator.permissions.query
      : undefined;
    if (originalQuery) {
      window.navigator.permissions.query = (parameters) =>
        parameters && parameters.name === 'notifications'
          ? Promise.resolve({ state: Notification.permission })
          : originalQuery(parameters);
    }
  } catch (e) {}
  try {
    Object.defineProperty(navigator, 'languages', {
      get: () => ['en-US', 'en'],
    });
  } catch (e) {}
})();
"""


class StealthNormalizer:
    """Applies deterministic normalization to a browser context."""

    def __init__(self, logger: Logger) -> None:
        self._log = logger

    async def apply(self, context: BrowserContext) -> None:
        await context.add_init_script(script=_STEALTH_SCRIPT)
        self._log.debug("stealth.applied")


__all__ = ["StealthNormalizer"]
