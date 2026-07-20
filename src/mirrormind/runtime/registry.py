"""Service registry — the plugin-facing façade over the DI container."""

from __future__ import annotations

from typing import Any

from .container import DIContainer, Provider
from .exceptions import DuplicateServiceError, ServiceNotFoundError
from .services import ServiceKey


def _key(key: str | ServiceKey) -> str:
    return key.value if isinstance(key, ServiceKey) else str(key)


class ServiceRegistry:
    """Register, resolve, replace and list services.

    Plugins register their own services here without touching runtime source.
    """

    def __init__(self, container: DIContainer | None = None) -> None:
        self._container = container or DIContainer()

    @property
    def container(self) -> DIContainer:
        return self._container

    def register(
        self,
        key: str | ServiceKey,
        provider: Any,
        *,
        factory: bool = False,
        singleton: bool = True,
    ) -> None:
        name = _key(key)
        if self._container.has(name):
            raise DuplicateServiceError(f"Service {name!r} is already registered")
        if factory:
            self._container.bind_factory(name, provider, singleton=singleton)
        else:
            self._container.bind_value(name, provider)

    def register_factory(
        self, key: str | ServiceKey, factory: Provider, *, singleton: bool = True
    ) -> None:
        self.register(key, factory, factory=True, singleton=singleton)

    def unregister(self, key: str | ServiceKey) -> bool:
        return self._container.unbind(_key(key))

    def resolve(self, key: str | ServiceKey) -> Any:
        name = _key(key)
        if not self._container.has(name):
            raise ServiceNotFoundError(f"Service {name!r} is not registered")
        return self._container.resolve(name)

    def try_resolve(self, key: str | ServiceKey) -> Any | None:
        return self._container.try_resolve(_key(key))

    def replace(
        self,
        key: str | ServiceKey,
        provider: Any,
        *,
        factory: bool = False,
        singleton: bool = True,
    ) -> None:
        name = _key(key)
        if factory:
            self._container.bind_factory(name, provider, singleton=singleton)
        else:
            self._container.replace(name, provider)

    def has(self, key: str | ServiceKey) -> bool:
        return self._container.has(_key(key))

    def list_services(self) -> list[str]:
        return sorted(self._container.keys())

    async def dispose(self) -> None:
        await self._container.dispose()


__all__ = ["ServiceRegistry"]
