from __future__ import annotations

import sqlite3
import os
import threading
from contextlib import contextmanager
from typing import Any, Iterator

from .config import settings
from shared.db.schema import apply_schema

_conn: sqlite3.Connection | None = None
_conn_lock = threading.Lock()


def _ensure_tables(conn: sqlite3.Connection) -> None:
    conn.execute("PRAGMA journal_mode=WAL;")
    apply_schema(conn)


def get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        with _conn_lock:
            if _conn is None:
                db_path = os.path.join(settings.data_dir, "see-screen.db")
                _conn = sqlite3.connect(db_path, check_same_thread=False)
                _conn.row_factory = sqlite3.Row
                _ensure_tables(_conn)
    return _conn


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    """Yield a properly-configured SQLite connection. Auto-closes on exit.

    The connection has row_factory=sqlite3.Row, PRAGMA journal_mode=WAL,
    and the schema applied (idempotent via apply_schema's CREATE IF NOT
    EXISTS). One-shot consumers (CLI, llm.py) use this; the FastAPI
    request handlers use the get_conn() singleton.
    """
    db_path = os.path.join(settings.data_dir, "see-screen.db")
    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        apply_schema(conn)
        yield conn
    finally:
        conn.close()


@contextmanager
def query(sql: str, params: tuple[Any, ...] = ()):
    conn = get_conn()
    cur = conn.execute(sql, params)
    yield cur
