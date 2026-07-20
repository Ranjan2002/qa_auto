"""Session-management tests."""

from __future__ import annotations

from mirrormind.runtime import MirrorMindRuntime, SessionRole
from tests._runtime_common import clone, original, single


def _runtime() -> MirrorMindRuntime:
    return MirrorMindRuntime(setup_logging=False)


def test_single_session() -> None:
    rt = _runtime()
    dual = rt.create_session(single())
    assert dual.is_dual is False
    assert dual.clone is None
    assert len(dual.active_apps()) == 1
    assert dual.original.role is SessionRole.SINGLE


def test_dual_session_roles() -> None:
    rt = _runtime()
    dual = rt.create_session(original(), clone())
    assert dual.is_dual is True
    roles = [role for _, role in dual.active_apps()]
    assert roles == [SessionRole.ORIGINAL, SessionRole.CLONE]


def test_session_records_and_snapshot() -> None:
    rt = _runtime()
    dual = rt.create_session(original(), clone())
    dual.original.add_test_plans(["p1", "p2"])
    dual.original.add_execution_result("r1")
    dual.clone.add_observation("o1")
    dual.original.coverage = 0.75
    dual.add_comparison_report("cmp")
    dual.add_bug_report("bug")

    snap = dual.snapshot()
    assert snap.is_dual
    assert snap.original.test_plans == 2
    assert snap.original.execution_results == 1
    assert snap.clone is not None and snap.clone.observations == 1
    assert snap.original.coverage == 0.75
    assert snap.comparison_reports == 1
    assert snap.bug_reports == 1


def test_mark_started_and_ended() -> None:
    rt = _runtime()
    dual = rt.create_session(original(), clone())
    dual.mark_started()
    dual.mark_ended()
    assert dual.original.started_at is not None
    assert dual.original.ended_at is not None
    assert dual.clone.started_at is not None


def test_runtime_tracks_sessions() -> None:
    rt = _runtime()
    dual = rt.create_session(single())
    assert rt.get_session(dual.dual_id) is dual
    assert dual in rt.sessions
