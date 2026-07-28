from __future__ import annotations

import sqlite3
from unittest.mock import patch

import pytest

# Lazy import inside each test to avoid module-level race with patch
# import web.src.db  # noqa: F401


def test_connection_yields_row_factory_row(tmp_path):
    from web.src.db import connection
    with patch("web.src.db.settings.data_dir", str(tmp_path)):
        with connection() as conn:
            assert conn.row_factory is sqlite3.Row


def test_connection_applies_schema(tmp_path):
    from web.src.db import connection
    with patch("web.src.db.settings.data_dir", str(tmp_path)):
        with connection() as conn:
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            assert {"events", "activities", "summaries", "settings",
                    "cost_log", "semantic_cache", "summary_jobs"} <= tables


def test_connection_closes_on_exit(tmp_path):
    from web.src.db import connection
    with patch("web.src.db.settings.data_dir", str(tmp_path)):
        with connection() as conn:
            ref = conn
        with pytest.raises(sqlite3.ProgrammingError):
            ref.execute("SELECT 1")


def test_connection_closes_on_exception(tmp_path):
    from web.src.db import connection
    with patch("web.src.db.settings.data_dir", str(tmp_path)):
        try:
            with connection() as conn:
                ref = conn
                raise RuntimeError("test")
        except RuntimeError:
            pass
        with pytest.raises(sqlite3.ProgrammingError):
            ref.execute("SELECT 1")
