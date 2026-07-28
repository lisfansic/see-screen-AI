from __future__ import annotations

import sqlite3

import pytest

from memory.src.event_status import EventRepo, EventStatus, IllegalTransitionError
from shared.db.schema import apply_schema


@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:")
    apply_schema(c)
    yield c
    c.close()


def _insert_event(conn, status="pending"):
    cur = conn.execute(
        "INSERT INTO events (ts, screenshot, status) VALUES (?, ?, ?)",
        ("2026-01-01T00:00:00", "shot.png", status),
    )
    conn.commit()
    return cur.lastrowid


class TestLegalTransitions:
    def test_pending_to_processing(self, conn):
        repo = EventRepo(conn)
        eid = _insert_event(conn)
        assert repo.transition(eid, EventStatus.PENDING, EventStatus.PROCESSING)
        assert conn.execute("SELECT status FROM events WHERE id=?", (eid,)).fetchone()[0] == "processing"

    def test_processing_to_analyzed(self, conn):
        repo = EventRepo(conn)
        eid = _insert_event(conn, "processing")
        assert repo.transition(eid, EventStatus.PROCESSING, EventStatus.ANALYZED)
        assert conn.execute("SELECT status FROM events WHERE id=?", (eid,)).fetchone()[0] == "analyzed"

    def test_processing_to_failed(self, conn):
        repo = EventRepo(conn)
        eid = _insert_event(conn, "processing")
        assert repo.transition(eid, EventStatus.PROCESSING, EventStatus.FAILED)

    def test_analyzed_to_done(self, conn):
        repo = EventRepo(conn)
        eid = _insert_event(conn, "analyzed")
        assert repo.transition(eid, EventStatus.ANALYZED, EventStatus.DONE)

    def test_analyzed_to_pending_for_boot_reset(self, conn):
        repo = EventRepo(conn)
        eid = _insert_event(conn, "analyzed")
        assert repo.transition(eid, EventStatus.ANALYZED, EventStatus.PENDING)


class TestIllegalTransitions:
    def test_pending_to_analyzed_raises(self, conn):
        repo = EventRepo(conn)
        eid = _insert_event(conn)
        with pytest.raises(IllegalTransitionError):
            repo.transition(eid, EventStatus.PENDING, EventStatus.ANALYZED)

    def test_done_is_terminal(self, conn):
        repo = EventRepo(conn)
        eid = _insert_event(conn, "done")
        with pytest.raises(IllegalTransitionError):
            repo.transition(eid, EventStatus.DONE, EventStatus.PENDING)

    def test_failed_is_terminal(self, conn):
        repo = EventRepo(conn)
        eid = _insert_event(conn, "failed")
        with pytest.raises(IllegalTransitionError):
            repo.transition(eid, EventStatus.FAILED, EventStatus.PENDING)


class TestStaleTransitions:
    def test_transition_with_wrong_from_state_returns_false(self, conn):
        repo = EventRepo(conn)
        eid = _insert_event(conn, "done")
        assert not repo.transition(eid, EventStatus.PENDING, EventStatus.PROCESSING)
        assert conn.execute("SELECT status FROM events WHERE id=?", (eid,)).fetchone()[0] == "done"


class TestResetToPending:
    def test_resets_processing_and_analyzed(self, conn):
        repo = EventRepo(conn)
        _insert_event(conn, "processing")
        _insert_event(conn, "analyzed")
        _insert_event(conn, "done")
        count = repo.reset_to_pending({EventStatus.PROCESSING, EventStatus.ANALYZED})
        assert count == 2
        statuses = {r[0] for r in conn.execute("SELECT status FROM events").fetchall()}
        assert statuses == {"pending", "done"}

    def test_empty_set_returns_zero(self, conn):
        repo = EventRepo(conn)
        assert repo.reset_to_pending(set()) == 0
