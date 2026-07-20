"""Lightweight dependency-injection container."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, TypeVar

from .exceptions import DependencyResolutionError

T = TypeVar("T")
Provider = Callable[["DIContainer"], Any]


@dataclass
class _Binding:
    provider: Provider | None
    singleton: bool
    instance: Any = None
    has_instance: bool = False


class DIContainer:
    """Resolves dependencies lazily; supports values, factories and singletons.

    Factories receive the container so they can resolve their own dependencies,
    keeping construction wiring in one place (the runtime), never in engines.
    """

    def __init__(self) -> None:
        self._bindings: dict[str, _Binding] = {}

    def bind_value(self, key: str, value: Any) -> None:
        self._bindings[key] = _Binding(provider=None, singleton=True, instance=value, has_instance=True)

    def bind_factory(self, key: str, factory: Provider, *, singleton: bool = True) -> None:
        self._bindings[key] = _Binding(provider=factory, singleton=singleton)

    def has(self, key: str) -> bool:
        return key in self._bindings

    def resolve(self, key: str) -> Any:
        binding = self._bindings.get(key)
        if binding is None:
            raise DependencyResolutionError(f"No binding for {key!r}")
        if binding.has_instance:
            return binding.instance
        assert binding.provider is not None  # noqa: S101
        value = binding.provider(self)
        if binding.singleton:
            binding.instance = value
            binding.has_instance = True
        return value

    def try_resolve(self, key: str) -> Any | None:
        return self.resolve(key) if key in self._bindings else None

    def unbind(self, key: str) -> bool:
        return self._bindings.pop(key, None) is not None

    def replace(self, key: str, value: Any) -> None:
        self.bind_value(key, value)

    def keys(self) -> tuple[str, ...]:
        return tuple(self._bindings.keys())

    def instances(self) -> list[Any]:
        return [b.instance for b in self._bindings.values() if b.has_instance and b.instance is not None]

    async def dispose(self) -> None:
        """Best-effort teardown of instantiated singletons."""
        for instance in self.instances():
            for method in ("shutdown", "aclose", "close", "stop"):
                fn = getattr(instance, method, None)
                if fn is None:
                    continue
                try:
                    result = fn()
                    if inspect.isawaitable(result):
                        await result
                except Exception:  # noqa: BLE001 - teardown is best effort
                    pass
                break


__all__ = ["DIContainer", "Provider"]
