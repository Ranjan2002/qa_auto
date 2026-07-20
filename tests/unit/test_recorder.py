"""Unit tests for SessionRecorder."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import pytest

from mirrormind.events import (
    ChecksumMismatchError,
    RecorderError,
    SessionRecorder,
    SQLiteEventStore,
)
from tests._events_common import make_event


def test_append_resequences_contiguously() -> None:
    sid = uuid4()
    recorder = SessionRecorder(sid)
    for _ in range(5):
        recorder.append(make_event(session_id=sid).with_sequence(999))
    assert [e.sequence_number for e in recorder.ordered()] == [0, 1, 2, 3, 4]
    assert len(recorder) == 5


def test_checksum_changes_with_content() -> None:
    sid = uuid4()
    recorder = SessionRecorder(sid)
    recorder.append(make_event(session_id=sid))
    first = recorder.checksum()
    assert first == recorder.checksum()  # deterministic
    recorder.append(make_event(session_id=sid))
    assert recorder.checksum() != first


def test_save_and_load_roundtrip(tmp_path: Path) -> None:
    sid = uuid4()
    recorder = SessionRecorder(sid)
    for _ in range(3):
        recorder.append(make_event(session_id=sid))
    path = recorder.save(tmp_path / "session.json")

    loaded = SessionRecorder.load(path)
    assert loaded.session_id == sid
    assert len(loaded) == 3
    assert [e.event_id for e in loaded.ordered()] == [e.event_id for e in recorder.ordered()]


def test_load_detects_tampering(tmp_path: Path) -> None:
    sid = uuid4()
    recorder = SessionRecorder(sid)
    recorder.append(make_event(session_id=sid, payload={"amount": 1}))
    path = recorder.save(tmp_path / "session.json")

    data = json.loads(path.read_text())
    data["events"][0]["payload"] = {"amount": 9999}  # tamper
    path.write_text(json.dumps(data))

    with pytest.raises(ChecksumMismatchError):
        SessionRecorder.load(path)


async def test_flush_to_store_and_reload() -> None:
    sid = uuid4()
    async with SQLiteEventStore() as store:
        recorder = SessionRecorder(sid, store=store)
        for _ in range(4):
            recorder.append(make_event(session_id=sid))
        flushed = await recorder.flush()
        assert flushed == 4
        assert await recorder.flush() == 0  # nothing new

        reloaded = await SessionRecorder.from_store(store, sid)
        assert [e.sequence_number for e in reloaded.ordered()] == [0, 1, 2, 3]


async def test_flush_without_store_raises() -> None:
    recorder = SessionRecorder(uuid4())
    recorder.append(make_event())
    with pytest.raises(RecorderError):
        await recorder.flush()
