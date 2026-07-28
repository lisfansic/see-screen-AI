from __future__ import annotations

import sqlite3
from datetime import datetime, timezone


_SESSION_DATE: str | None = None


def get_session_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def save_message(conn: sqlite3.Connection, role: str, content: str) -> None:
    from shared.db.schema import apply_schema
    try:
        conn.execute(
            "INSERT INTO chat_messages (session_id, role, content) VALUES (?, ?, ?)",
            (get_session_id(), role, content),
        )
        conn.commit()
    except sqlite3.OperationalError:
        apply_schema(conn)
        conn.execute(
            "INSERT INTO chat_messages (session_id, role, content) VALUES (?, ?, ?)",
            (get_session_id(), role, content),
        )
        conn.commit()


def list_messages(conn: sqlite3.Connection, limit: int = 50) -> list[dict]:
    """Return recent messages as a list of {role, content} dicts (chronological)."""
    try:
        rows = conn.execute(
            "SELECT role, content FROM chat_messages WHERE session_id = ? "
            "ORDER BY created_at ASC LIMIT ?",
            (get_session_id(), limit),
        ).fetchall()
    except sqlite3.OperationalError:
        return []
    return [{"role": r["role"], "content": r["content"]} for r in rows]


def load_recent_messages(conn: sqlite3.Connection, limit: int = 10) -> str | None:
    from shared.db.schema import apply_schema
    try:
        rows = conn.execute(
            "SELECT role, content FROM chat_messages WHERE session_id = ? "
            "ORDER BY created_at DESC LIMIT ?",
            (get_session_id(), limit),
        ).fetchall()
    except sqlite3.OperationalError:
        apply_schema(conn)
        return None
    if not rows:
        return None
    parts = []
    for r in reversed(rows):
        prefix = "用户" if r["role"] == "user" else "助手"
        parts.append(f"{prefix}: {r['content']}")
    return "\n".join(parts)
