"""Structured logging setup built on :mod:`structlog`.

This module is a leaf of the architecture: it must not import any other
MirrorMind package. It provides a single, idempotent configuration entry point
and a typed logger factory used throughout the browser engine.
"""

from __future__ import annotations

import logging
import sys
import threading

import structlog
from structlog.typing import FilteringBoundLogger, Processor

# Public, strongly-typed logger alias used across the codebase.
Logger = FilteringBoundLogger

_CONFIG_LOCK = threading.Lock()
_CONFIGURED = False


def _resolve_level(level: str | int) -> int:
    if isinstance(level, int):
        return level
    resolved = logging.getLevelName(level.upper())
    return resolved if isinstance(resolved, int) else logging.INFO


def configure_logging(*, level: str | int = "INFO", json_logs: bool = False) -> None:
    """Configure ``structlog`` process-wide.

    Idempotent and thread-safe: repeated calls are ignored so that library
    consumers who configure logging themselves are never overridden mid-run.
    """
    global _CONFIGURED
    with _CONFIG_LOCK:
        if _CONFIGURED:
            return

        shared_processors: list[Processor] = [
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
        ]

        renderer: Processor = (
            structlog.processors.JSONRenderer()
            if json_logs
            else structlog.dev.ConsoleRenderer(colors=sys.stderr.isatty())
        )

        structlog.configure(
            processors=[*shared_processors, renderer],
            wrapper_class=structlog.make_filtering_bound_logger(_resolve_level(level)),
            logger_factory=structlog.PrintLoggerFactory(file=sys.stderr),
            cache_logger_on_first_use=True,
        )
        _CONFIGURED = True


def reset_logging() -> None:
    """Reset configuration state. Intended for test isolation only."""
    global _CONFIGURED
    with _CONFIG_LOCK:
        structlog.reset_defaults()
        _CONFIGURED = False


def get_logger(name: str, **initial_values: object) -> Logger:
    """Return a bound logger, optionally pre-bound with ``initial_values``."""
    logger: Logger = structlog.get_logger(name)
    if initial_values:
        logger = logger.bind(**initial_values)
    return logger


__all__ = ["Logger", "configure_logging", "get_logger", "reset_logging"]
