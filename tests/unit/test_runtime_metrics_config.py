"""Metrics and configuration tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from mirrormind.events import AsyncEventBus
from mirrormind.runtime import (
    ExecutionMode,
    MetricsCollector,
    MirrorMindRuntime,
    RuntimeConfig,
    ServiceKey,
    load_runtime_config,
)
from tests._runtime_common import RecordingRunner, single


def test_metrics_increment_set_get() -> None:
    m = MetricsCollector()
    m.increment("pages_explored", 3)
    m.increment("pages_explored")
    m.set("coverage", 0.5)
    assert m.get("pages_explored") == 4
    assert m.get("coverage") == 0.5


def test_metrics_unknown_field() -> None:
    with pytest.raises(KeyError):
        MetricsCollector().increment("not_a_metric")


def test_metrics_snapshot_has_system_stats() -> None:
    snap = MetricsCollector().snapshot()
    assert snap.memory_mb >= 0.0
    assert snap.cpu_seconds >= 0.0


async def test_metrics_updated_events_published() -> None:
    bus = AsyncEventBus()
    updates: list = []
    bus.subscribe("runtime.metrics_updated", lambda e: updates.append(e))
    rt = MirrorMindRuntime(setup_logging=False, event_bus=bus)
    rt.register_service(ServiceKey.EXPLORER, RecordingRunner())
    async with rt:
        dual = await rt.open_session(single())
        await rt.run(dual)
    assert updates
    assert "pages_explored" in updates[0].payload


def test_config_defaults() -> None:
    config = RuntimeConfig()
    assert config.execution.mode is ExecutionMode.CONTINUE_ON_ERROR
    assert config.parallelism.parallel_sessions is True
    assert config.retries.max_attempts == 2


def test_config_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MIRRORMIND_RUNTIME_EXECUTION__MODE", "fail_fast")
    monkeypatch.setenv("MIRRORMIND_RUNTIME_LIMITS__MAX_PAGES", "5")
    config = RuntimeConfig()
    assert config.execution.mode is ExecutionMode.FAIL_FAST
    assert config.limits.max_pages == 5


def test_config_loader_json_and_overrides(tmp_path: Path) -> None:
    path = tmp_path / "runtime.json"
    path.write_text(json.dumps({"logging": {"level": "DEBUG"}}))
    config = load_runtime_config(path, overrides={"parallelism": {"max_concurrency": 8}})
    assert config.logging.level == "DEBUG"
    assert config.parallelism.max_concurrency == 8
