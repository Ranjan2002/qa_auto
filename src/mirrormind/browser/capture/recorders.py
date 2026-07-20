"""Event-driven capture: console output and network traffic.

These recorders attach to a Playwright :class:`Page` and accumulate bounded,
in-memory histories. They are resilient by construction: a failure while
reading a single response body is logged and dropped, never propagated — one
bad response must never break the run.
"""

from __future__ import annotations

import asyncio
from collections import OrderedDict, deque

from playwright.async_api import ConsoleMessage, Error as PlaywrightError, Page, Request, Response

from ...models.browser_models import (
    ConsoleMessageRecord,
    ConsoleMessageType,
    NetworkExchange,
    NetworkRequestRecord,
    NetworkResponseRecord,
)
from ...models.config_models import CaptureConfig
from ...utils.logging import Logger

_VALID_CONSOLE_TYPES: frozenset[str] = frozenset(ConsoleMessageType.__args__)  # type: ignore[attr-defined]


class ConsoleRecorder:
    """Records ``console.*`` messages and uncaught page errors."""

    def __init__(self, max_messages: int, logger: Logger) -> None:
        self._log = logger
        self._messages: deque[ConsoleMessageRecord] = deque(
            maxlen=max_messages if max_messages > 0 else None
        )
        self._enabled = max_messages > 0
        self._page: Page | None = None

    def attach(self, page: Page) -> None:
        if not self._enabled:
            return
        self._page = page
        page.on("console", self._on_console)
        page.on("pageerror", self._on_page_error)

    def detach(self) -> None:
        if self._page is None:
            return
        self._page.remove_listener("console", self._on_console)
        self._page.remove_listener("pageerror", self._on_page_error)
        self._page = None

    def _on_console(self, message: ConsoleMessage) -> None:
        msg_type = message.type if message.type in _VALID_CONSOLE_TYPES else "log"
        self._messages.append(
            ConsoleMessageRecord(
                type=msg_type,  # type: ignore[arg-type]
                text=message.text,
                location=dict(message.location or {}),
            )
        )

    def _on_page_error(self, error: object) -> None:
        self._messages.append(ConsoleMessageRecord(type="pageerror", text=str(error)))

    def messages(self) -> list[ConsoleMessageRecord]:
        return list(self._messages)

    def clear(self) -> None:
        self._messages.clear()


class NetworkRecorder:
    """Records request/response exchanges, optionally with response bodies."""

    def __init__(self, config: CaptureConfig, logger: Logger) -> None:
        self._config = config
        self._log = logger
        self._exchanges: OrderedDict[int, NetworkExchange] = OrderedDict()
        self._tasks: set[asyncio.Task[None]] = set()
        self._page: Page | None = None
        self._enabled = config.max_network_entries > 0

    def attach(self, page: Page) -> None:
        if not self._enabled:
            return
        self._page = page
        page.on("request", self._on_request)
        page.on("response", self._on_response)
        page.on("requestfailed", self._on_request_failed)

    def detach(self) -> None:
        if self._page is None:
            return
        self._page.remove_listener("request", self._on_request)
        self._page.remove_listener("response", self._on_response)
        self._page.remove_listener("requestfailed", self._on_request_failed)
        self._page = None

    def _evict_if_needed(self) -> None:
        while len(self._exchanges) > self._config.max_network_entries:
            self._exchanges.popitem(last=False)

    def _on_request(self, request: Request) -> None:
        record = NetworkRequestRecord(
            url=request.url,
            method=request.method,
            resource_type=request.resource_type,
            headers=dict(request.headers),
            post_data=request.post_data,
            is_navigation=request.is_navigation_request(),
        )
        self._exchanges[id(request)] = NetworkExchange(request=record)
        self._evict_if_needed()

    def _on_response(self, response: Response) -> None:
        task = asyncio.ensure_future(self._capture_response(response))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def _on_request_failed(self, request: Request) -> None:
        exchange = self._exchanges.get(id(request))
        if exchange is not None:
            exchange.failure = request.failure or "request failed"

    def _content_type_allowed(self, headers: dict[str, str]) -> bool:
        content_type = headers.get("content-type", "").lower()
        return any(content_type.startswith(prefix) for prefix in self._config.response_body_content_types)

    async def _capture_response(self, response: Response) -> None:
        try:
            headers = dict(await response.all_headers())
        except PlaywrightError:
            headers = dict(response.headers)

        body: str | None = None
        truncated = False
        if self._config.capture_response_bodies and self._content_type_allowed(headers):
            body, truncated = await self._read_body(response)

        record = NetworkResponseRecord(
            url=response.url,
            status=response.status,
            status_text=response.status_text,
            headers=headers,
            body=body,
            body_truncated=truncated,
            from_service_worker=response.from_service_worker,
        )
        exchange = self._exchanges.get(id(response.request))
        if exchange is not None:
            exchange.response = record

    async def _read_body(self, response: Response) -> tuple[str | None, bool]:
        try:
            raw = await response.body()
        except PlaywrightError:
            # Bodies are unavailable for redirects, some cross-origin cases, etc.
            self._log.debug("network.body_unavailable", url=response.url)
            return None, False

        limit = self._config.max_response_body_bytes
        truncated = len(raw) > limit
        if truncated:
            raw = raw[:limit]
        return raw.decode("utf-8", errors="replace"), truncated

    async def drain(self) -> None:
        """Await all in-flight body-capture tasks."""
        if not self._tasks:
            return
        await asyncio.gather(*tuple(self._tasks), return_exceptions=True)

    async def exchanges(self) -> list[NetworkExchange]:
        await self.drain()
        return list(self._exchanges.values())

    def clear(self) -> None:
        self._exchanges.clear()


__all__ = ["ConsoleRecorder", "NetworkRecorder"]
