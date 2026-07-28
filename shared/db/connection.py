from __future__ import annotations

import os
import sqlite3


DATA_DIR = os.getenv("DATA_DIR", "/data")


def get_conn() -> sqlite3.Connection:
    """Create a new SQLite connection with WAL mode and Row factory."""
    conn = sqlite3.connect(os.path.join(DATA_DIR, "see-screen.db"))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn
