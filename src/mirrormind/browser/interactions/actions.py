"""Page interaction primitives.

``ActionExecutor`` wraps a single Playwright :class:`Page` and exposes the full
set of user-interaction actions required by MirrorMind. Every method routes
through :class:`ResilientExecutor` so retry, timeout, logging and error mapping
are uniform and never duplicated.

Actions backed by a native Playwright timeout let Playwright enforce it (outer
``timeout_ms`` left ``None``); actions with no native timeout (keyboard/mouse
wheel, ``evaluate``) get an explicit outer timeout.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from playwright.async_api import Page, Response

from ...utils.logging import Logger
from ..exceptions import NavigationError
from ..resilience import ResilientExecutor

WaitUntil = Literal["load", "domcontentloaded", "networkidle", "commit"]
ElementState = Literal["attached", "detached", "visible", "hidden"]
LoadState = Literal["load", "domcontentloaded", "networkidle"]
MouseButton = Literal["left", "right", "middle"]


class ActionExecutor:
    """Executes interaction actions against one page."""

    def __init__(self, page: Page, executor: ResilientExecutor, logger: Logger) -> None:
        self._page = page
        self._x = executor
        self._log = logger

    def _nav_timeout(self, timeout_ms: int | None) -> int:
        return timeout_ms if timeout_ms is not None else self._x.timeout.navigation_timeout_ms

    def _action_timeout(self, timeout_ms: int | None) -> int:
        return timeout_ms if timeout_ms is not None else self._x.timeout.action_timeout_ms

    # ------------------------------------------------------------------ navigation

    async def goto(
        self, url: str, *, wait_until: WaitUntil = "load", timeout_ms: int | None = None
    ) -> Response | None:
        timeout = self._nav_timeout(timeout_ms)
        self._log.info("action.open", url=url, wait_until=wait_until)

        async def _run() -> Response | None:
            return await self._page.goto(url, wait_until=wait_until, timeout=timeout)

        result = await self._x.execute(
            _run, operation="open", error_type=NavigationError, url=url
        )
        return result  # type: ignore[return-value]

    async def go_back(
        self, *, wait_until: WaitUntil = "load", timeout_ms: int | None = None
    ) -> Response | None:
        timeout = self._nav_timeout(timeout_ms)
        self._log.info("action.back")

        async def _run() -> Response | None:
            return await self._page.go_back(wait_until=wait_until, timeout=timeout)

        return await self._x.execute(  # type: ignore[return-value]
            _run, operation="back", error_type=NavigationError
        )

    async def go_forward(
        self, *, wait_until: WaitUntil = "load", timeout_ms: int | None = None
    ) -> Response | None:
        timeout = self._nav_timeout(timeout_ms)
        self._log.info("action.forward")

        async def _run() -> Response | None:
            return await self._page.go_forward(wait_until=wait_until, timeout=timeout)

        return await self._x.execute(  # type: ignore[return-value]
            _run, operation="forward", error_type=NavigationError
        )

    async def reload(
        self, *, wait_until: WaitUntil = "load", timeout_ms: int | None = None
    ) -> Response | None:
        timeout = self._nav_timeout(timeout_ms)
        self._log.info("action.reload")

        async def _run() -> Response | None:
            return await self._page.reload(wait_until=wait_until, timeout=timeout)

        return await self._x.execute(  # type: ignore[return-value]
            _run, operation="reload", error_type=NavigationError
        )

    # ------------------------------------------------------------------ pointer

    async def click(
        self,
        selector: str,
        *,
        button: MouseButton = "left",
        click_count: int = 1,
        timeout_ms: int | None = None,
    ) -> None:
        timeout = self._action_timeout(timeout_ms)
        self._log.info("action.click", selector=selector, button=button)

        async def _run() -> None:
            await self._page.locator(selector).click(
                button=button, click_count=click_count, timeout=timeout
            )

        await self._x.execute(_run, operation="click", selector=selector)

    async def double_click(self, selector: str, *, timeout_ms: int | None = None) -> None:
        timeout = self._action_timeout(timeout_ms)
        self._log.info("action.double_click", selector=selector)

        async def _run() -> None:
            await self._page.locator(selector).dblclick(timeout=timeout)

        await self._x.execute(_run, operation="double_click", selector=selector)

    async def right_click(self, selector: str, *, timeout_ms: int | None = None) -> None:
        await self.click(selector, button="right", timeout_ms=timeout_ms)

    async def hover(self, selector: str, *, timeout_ms: int | None = None) -> None:
        timeout = self._action_timeout(timeout_ms)
        self._log.info("action.hover", selector=selector)

        async def _run() -> None:
            await self._page.locator(selector).hover(timeout=timeout)

        await self._x.execute(_run, operation="hover", selector=selector)

    async def drag_and_drop(
        self, source: str, target: str, *, timeout_ms: int | None = None
    ) -> None:
        timeout = self._action_timeout(timeout_ms)
        self._log.info("action.drag_and_drop", source=source, target=target)

        async def _run() -> None:
            await self._page.drag_and_drop(source, target, timeout=timeout)

        await self._x.execute(_run, operation="drag_and_drop", selector=source)

    # ------------------------------------------------------------------ keyboard / input

    async def type(
        self,
        selector: str,
        text: str,
        *,
        delay_ms: float = 0.0,
        clear_first: bool = False,
        timeout_ms: int | None = None,
    ) -> None:
        timeout = self._action_timeout(timeout_ms)
        self._log.info("action.type", selector=selector, length=len(text))

        async def _run() -> None:
            locator = self._page.locator(selector)
            if clear_first:
                await locator.fill("", timeout=timeout)
            await locator.press_sequentially(text, delay=delay_ms, timeout=timeout)

        await self._x.execute(_run, operation="type", selector=selector)

    async def clear(self, selector: str, *, timeout_ms: int | None = None) -> None:
        timeout = self._action_timeout(timeout_ms)
        self._log.info("action.clear", selector=selector)

        async def _run() -> None:
            await self._page.locator(selector).fill("", timeout=timeout)

        await self._x.execute(_run, operation="clear", selector=selector)

    async def press(
        self, key: str, *, selector: str | None = None, timeout_ms: int | None = None
    ) -> None:
        timeout = self._action_timeout(timeout_ms)
        self._log.info("action.press", key=key, selector=selector)

        async def _run() -> None:
            if selector is not None:
                await self._page.locator(selector).press(key, timeout=timeout)
            else:
                await self._page.keyboard.press(key)

        # keyboard.press has no native timeout — enforce our own outer bound.
        await self._x.execute(
            _run,
            operation="press",
            selector=selector,
            timeout_ms=None if selector is not None else timeout,
        )

    async def upload_file(
        self,
        selector: str,
        files: str | Path | list[str | Path],
        *,
        timeout_ms: int | None = None,
    ) -> None:
        timeout = self._action_timeout(timeout_ms)
        payload = [str(f) for f in files] if isinstance(files, list) else str(files)
        self._log.info("action.upload_file", selector=selector, files=payload)

        async def _run() -> None:
            await self._page.locator(selector).set_input_files(payload, timeout=timeout)

        await self._x.execute(_run, operation="upload_file", selector=selector)

    # ------------------------------------------------------------------ scroll / wait

    async def scroll(
        self,
        *,
        delta_x: float = 0.0,
        delta_y: float = 0.0,
        selector: str | None = None,
        timeout_ms: int | None = None,
    ) -> None:
        timeout = self._action_timeout(timeout_ms)
        self._log.info("action.scroll", delta_x=delta_x, delta_y=delta_y, selector=selector)

        async def _run() -> None:
            if selector is not None:
                await self._page.locator(selector).scroll_into_view_if_needed(timeout=timeout)
            else:
                await self._page.mouse.wheel(delta_x, delta_y)

        await self._x.execute(
            _run,
            operation="scroll",
            selector=selector,
            timeout_ms=None if selector is not None else timeout,
        )

    async def wait_for(
        self,
        *,
        selector: str | None = None,
        state: ElementState = "visible",
        load_state: LoadState | None = None,
        url: str | None = None,
        milliseconds: float | None = None,
        timeout_ms: int | None = None,
    ) -> None:
        timeout = self._action_timeout(timeout_ms)
        self._log.info(
            "action.wait_for",
            selector=selector,
            state=state,
            load_state=load_state,
            url=url,
            milliseconds=milliseconds,
        )

        async def _run() -> None:
            if selector is not None:
                await self._page.locator(selector).wait_for(state=state, timeout=timeout)
            elif load_state is not None:
                await self._page.wait_for_load_state(load_state, timeout=timeout)
            elif url is not None:
                await self._page.wait_for_url(url, timeout=timeout)
            elif milliseconds is not None:
                await self._page.wait_for_timeout(milliseconds)
            else:
                raise ValueError(
                    "wait_for requires one of: selector, load_state, url, milliseconds"
                )

        await self._x.execute(_run, operation="wait_for", selector=selector, url=url)


__all__ = [
    "ActionExecutor",
    "ElementState",
    "LoadState",
    "MouseButton",
    "WaitUntil",
]
