"""Exception hierarchy for the Runtime."""

from __future__ import annotations


class RuntimeError_(Exception):
    """Base class for all Runtime errors (suffixed to avoid the builtin name)."""


MirrorMindRuntimeError = RuntimeError_


class RuntimeStateError(RuntimeError_):
    """An illegal runtime state transition was attempted."""


class LifecycleError(RuntimeError_):
    """A lifecycle operation was invoked in an invalid order."""


class DependencyResolutionError(RuntimeError_):
    """A requested dependency is not bound in the container."""


class ServiceNotFoundError(RuntimeError_):
    """A requested service is not registered."""


class DuplicateServiceError(RuntimeError_):
    """A service with the same key is already registered."""


class PipelineError(RuntimeError_):
    """A pipeline configuration or execution error."""


class StageExecutionError(RuntimeError_):
    """A stage failed and the runtime is in fail-fast mode."""

    def __init__(self, stage: str, message: str) -> None:
        super().__init__(f"stage {stage!r} failed: {message}")
        self.stage = stage
        self.message = message


class SchedulerError(RuntimeError_):
    """A scheduler operation failed."""


class SessionError(RuntimeError_):
    """An invalid session operation was attempted."""


class ConfigurationError(RuntimeError_):
    """Invalid runtime configuration."""


__all__ = [
    "ConfigurationError",
    "DependencyResolutionError",
    "DuplicateServiceError",
    "LifecycleError",
    "MirrorMindRuntimeError",
    "PipelineError",
    "RuntimeStateError",
    "SchedulerError",
    "ServiceNotFoundError",
    "SessionError",
    "StageExecutionError",
]
