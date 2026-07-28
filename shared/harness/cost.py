from __future__ import annotations

import os
import sqlite3
import tempfile
import time

from shared.db.schema import apply_schema


class CostTracker:
    def __init__(self, db_path: str = ""):
        db_path = db_path or os.getenv("DATA_DIR", tempfile.gettempdir())
        self.conn = sqlite3.connect(os.path.join(db_path, "see-screen.db"), check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL;")
        apply_schema(self.conn)

    def log(self, task: str, model: str, prompt_tokens: int, completion_tokens: int,
            cost_usd: float, cached: bool, success: bool, error_msg: str = "", event_ref: str = "") -> None:
        self.conn.execute(
            "INSERT INTO cost_log (task, model, prompt_toks, completion_toks, cost_usd, cached, success, error_msg, event_ref)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (task, model, prompt_tokens, completion_tokens, cost_usd, int(cached), int(success), error_msg, event_ref),
        )
        self.conn.commit()
