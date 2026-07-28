from __future__ import annotations

import sqlite3
from enum import Enum


class EventStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    ANALYZED = "analyzed"
    DONE = "done"
    FAILED = "failed"


_LEGAL_TRANSITIONS: dict[EventStatus, set[EventStatus]] = {
    EventStatus.PENDING: {EventStatus.PROCESSING},
    EventStatus.PROCESSING: {EventStatus.ANALYZED, EventStatus.FAILED},
    EventStatus.ANALYZED: {EventStatus.DONE, EventStatus.PENDING},
    EventStatus.DONE: set(),
    EventStatus.FAILED: set(),
}


class IllegalTransitionError(ValueError):
    """Raised when a transition is not in the legal-transitions table."""


class EventRepo:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def transition(
        self,
        event_id: int,
        from_state: EventStatus,
        to_state: EventStatus,
    ) -> bool:
        """Atomically transition an event from one state to another.

        Returns True if the row's status was from_state and is now to_state.
        Returns False if the row's current status was not from_state (stale
        transition, typically from a race with another worker).

        Raises IllegalTransitionError if the transition is not in the
        legal-transitions table — a programming error, not a runtime race.
        """
        if to_state not in _LEGAL_TRANSITIONS[from_state]:
            raise IllegalTransitionError(
                f"Illegal transition: {from_state.value} -> {to_state.value}"
            )
        cur = self.conn.execute(
            "UPDATE events SET status=? WHERE id=? AND status=?",
            (to_state.value, event_id, from_state.value),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def reset_to_pending(self, from_states: set[EventStatus]) -> int:
        """Reset all events in from_states to PENDING. Returns the row count.

        Used at boot to re-queue any events left in PROCESSING or ANALYZED
        state by a previous crash. Only PENDING is the legal boot state.
        """
        if not from_states:
            return 0
        placeholders = ",".join("?" for _ in from_states)
        cur = self.conn.execute(
            f"UPDATE events SET status=? WHERE status IN ({placeholders})",
            (EventStatus.PENDING.value, *tuple(s.value for s in from_states)),
        )
        self.conn.commit()
        return cur.rowcount
