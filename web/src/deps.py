from __future__ import annotations

import sqlite3

from .db import get_conn


def get_db_conn() -> sqlite3.Connection:
    """FastAPI dependency that yields a properly-configured SQLite connection.

    Used as: @router.get(...) def handler(conn = Depends(get_db_conn)): ...

    For now, returns the same connection as get_conn() (singleton, for
    thread-safety with check_same_thread=False). Future migration to
    per-request connections can swap the implementation here without
    changing call sites.
    """
    return get_conn()
