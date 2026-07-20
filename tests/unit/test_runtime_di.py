"""Dependency-injection container and service-registry tests."""

from __future__ import annotations

import pytest

from mirrormind.runtime import (
    DIContainer,
    DependencyResolutionError,
    DuplicateServiceError,
    ServiceKey,
    ServiceNotFoundError,
    ServiceRegistry,
)


def test_bind_value_and_resolve() -> None:
    c = DIContainer()
    c.bind_value("x", 42)
    assert c.resolve("x") == 42
    assert c.has("x")


def test_factory_singleton_called_once() -> None:
    c = DIContainer()
    calls = {"n": 0}

    def factory(_c: DIContainer) -> object:
        calls["n"] += 1
        return object()

    c.bind_factory("svc", factory, singleton=True)
    first = c.resolve("svc")
    second = c.resolve("svc")
    assert first is second
    assert calls["n"] == 1


def test_factory_non_singleton_called_each_time() -> None:
    c = DIContainer()
    calls = {"n": 0}
    c.bind_factory("svc", lambda _c: calls.__setitem__("n", calls["n"] + 1), singleton=False)
    c.resolve("svc")
    c.resolve("svc")
    assert calls["n"] == 2


def test_missing_binding_raises() -> None:
    with pytest.raises(DependencyResolutionError):
        DIContainer().resolve("missing")


async def test_dispose_calls_close() -> None:
    c = DIContainer()
    closed = {"v": False}

    class Svc:
        async def close(self) -> None:
            closed["v"] = True

    c.bind_value("svc", Svc())
    await c.dispose()
    assert closed["v"] is True


def test_registry_register_resolve_and_duplicate() -> None:
    reg = ServiceRegistry()
    reg.register(ServiceKey.EXPLORER, "explorer-service")
    assert reg.resolve(ServiceKey.EXPLORER) == "explorer-service"
    assert reg.resolve("explorer") == "explorer-service"  # key normalization
    with pytest.raises(DuplicateServiceError):
        reg.register(ServiceKey.EXPLORER, "again")


def test_registry_resolve_missing_raises() -> None:
    with pytest.raises(ServiceNotFoundError):
        ServiceRegistry().resolve(ServiceKey.STRATEGY)
    assert ServiceRegistry().try_resolve(ServiceKey.STRATEGY) is None


def test_registry_replace_and_unregister_and_list() -> None:
    reg = ServiceRegistry()
    reg.register(ServiceKey.BUG, "v1")
    reg.replace(ServiceKey.BUG, "v2")
    assert reg.resolve(ServiceKey.BUG) == "v2"
    assert reg.unregister(ServiceKey.BUG) is True
    assert reg.unregister(ServiceKey.BUG) is False
    reg.register("plugin.custom", 123)
    assert "plugin.custom" in reg.list_services()
