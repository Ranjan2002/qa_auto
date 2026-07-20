"""Hook-system tests."""

from __future__ import annotations

from mirrormind.runtime import HookManager, HookType


class _Ctx:
    pass


async def test_async_and_sync_callbacks_run() -> None:
    hooks = HookManager()
    seen: list[str] = []

    async def async_cb(ctx, info):
        seen.append("async")

    def sync_cb(ctx, info):
        seen.append("sync")

    hooks.register(HookType.BEFORE_SESSION, async_cb)
    hooks.register(HookType.BEFORE_SESSION, sync_cb)
    await hooks.trigger(HookType.BEFORE_SESSION, _Ctx())
    assert set(seen) == {"async", "sync"}


async def test_priority_order() -> None:
    hooks = HookManager()
    order: list[str] = []
    hooks.register(HookType.AFTER_STAGE, lambda c, i: order.append("low"), priority=0)
    hooks.register(HookType.AFTER_STAGE, lambda c, i: order.append("high"), priority=100)
    await hooks.trigger(HookType.AFTER_STAGE, _Ctx())
    assert order == ["high", "low"]


async def test_info_is_passed() -> None:
    hooks = HookManager()
    captured: dict = {}
    hooks.register(HookType.BEFORE_STAGE, lambda c, info: captured.update(info))
    await hooks.trigger(HookType.BEFORE_STAGE, _Ctx(), stage="explorer")
    assert captured == {"stage": "explorer"}


async def test_exception_isolation() -> None:
    hooks = HookManager()
    ran: list[str] = []

    def boom(c, i):
        raise RuntimeError("hook failed")

    hooks.register(HookType.AFTER_SESSION, boom, priority=10)
    hooks.register(HookType.AFTER_SESSION, lambda c, i: ran.append("ok"), priority=0)
    await hooks.trigger(HookType.AFTER_SESSION, _Ctx())  # must not raise
    assert ran == ["ok"]


def test_register_unregister_count() -> None:
    hooks = HookManager()

    def cb(c, i):
        return None

    hooks.register(HookType.BEFORE_REPORT, cb)
    assert hooks.count(HookType.BEFORE_REPORT) == 1
    assert hooks.unregister(HookType.BEFORE_REPORT, cb) is True
    assert hooks.count(HookType.BEFORE_REPORT) == 0
