from __future__ import annotations

import os
import sqlite3
import tempfile
import threading
import time
from datetime import datetime, timezone
from unittest.mock import patch, MagicMock

import pytest

from memory.src.models import DailySummary, VlmResult
from memory.src.main import ensure_tables


class TestEnsureTables:
    def test_creates_all_tables(self):
        conn = sqlite3.connect(":memory:")
        ensure_tables(conn)

        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert "events" in tables
        assert "activities" in tables
        assert "summaries" in tables
        conn.close()

    def test_events_schema(self):
        conn = sqlite3.connect(":memory:")
        ensure_tables(conn)

        cols = {row[1] for row in conn.execute("PRAGMA table_info(events)").fetchall()}
        expected = {
            "id", "ts", "screenshot", "phash", "phash_dist",
            "hist", "hist_sim", "embed", "embed_sim",
            "status", "activity", "description", "window_title",
            "content", "created_at",
        }
        assert cols == expected
        conn.close()

    def test_idempotent(self):
        import re
        from shared.db.schema import ALL_DDL, SCHEMA_VERSION, MIGRATIONS

        conn = sqlite3.connect(":memory:")
        ensure_tables(conn)
        ensure_tables(conn)

        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }

        expected = set()
        for ddl in ALL_DDL:
            m = re.search(r"CREATE TABLE IF NOT EXISTS (\w+)", ddl)
            if m:
                expected.add(m.group(1))
        expected.add("_schema_version")
        if MIGRATIONS:
            expected.update(re.search(r"CREATE TABLE IF NOT EXISTS (\w+)", v) for v in MIGRATIONS.values())

        assert tables == expected
        conn.close()


class TestSummarizer:
    @pytest.fixture
    def conn(self):
        conn = sqlite3.connect(":memory:")
        ensure_tables(conn)
        yield conn
        conn.close()

    def test_generate_daily_summary(self, conn):
        from memory.src.summarizer import generate_daily_summary

        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        conn.execute(
            "INSERT INTO events (ts, screenshot, status, activity, description) "
            "VALUES (?, ?, 'done', ?, ?)",
            (f"{today}T10:00:00", "shot1.png", "coding", "writing code"),
        )
        conn.execute(
            "INSERT INTO events (ts, screenshot, status, activity, description) "
            "VALUES (?, ?, 'done', ?, ?)",
            (f"{today}T11:00:00", "shot2.png", "browsing", "reading docs"),
        )
        conn.commit()

        expected = DailySummary(
            date=today,
            total_events=2,
            activities=[{"type": "coding", "count": 1}, {"type": "browsing", "count": 1}],
            summary="Productive day",
            todo_inferred=["fix bug", "write tests"],
            focus_score=8,
        )

        with patch("memory.src.summarizer.get_llm_harness") as mock_get:
            mock_h = MagicMock()
            mock_h.analyze.return_value = expected
            mock_get.return_value = mock_h
            result = generate_daily_summary(conn)

        assert result is not None
        assert result.summary == "Productive day"
        assert result.focus_score == 8
        assert len(result.todo_inferred) == 2

        row = conn.execute(
            "SELECT summary, total_events, focus_score FROM summaries WHERE date = ?",
            (today,),
        ).fetchone()
        assert row is not None
        assert row[0] == "Productive day"
        assert row[1] == 2
        assert row[2] == 8

    def test_no_events_returns_none(self, conn):
        from memory.src.summarizer import generate_daily_summary

        result = generate_daily_summary(conn)
        assert result is None

    def test_llm_error_propagates_to_caller(self, conn):
        from memory.src.summarizer import generate_daily_summary

        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        conn.execute(
            "INSERT INTO events (ts, screenshot, status, activity, description) "
            "VALUES (?, ?, 'done', ?, ?)",
            (f"{today}T10:00:00", "shot1.png", "coding", "writing code"),
        )
        conn.commit()

        with patch("memory.src.summarizer.get_llm_harness") as mock_get:
            mock_h = MagicMock()
            mock_h.analyze.side_effect = RuntimeError("LLM failed")
            mock_get.return_value = mock_h
            with pytest.raises(RuntimeError, match="LLM failed"):
                generate_daily_summary(conn)

    def test_only_non_done_events_returns_none(self, conn):
        from memory.src.summarizer import generate_daily_summary

        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        conn.execute(
            "INSERT INTO events (ts, screenshot, status) VALUES (?, ?, 'pending')",
            (f"{today}T10:00:00", "shot1.png"),
        )
        conn.commit()

        result = generate_daily_summary(conn)
        assert result is None

    def test_daily_summary_custom_date(self, conn):
        from memory.src.summarizer import generate_daily_summary

        conn.execute(
            "INSERT INTO events (ts, screenshot, status, activity, description) "
            "VALUES (?, ?, 'done', ?, ?)",
            ("2024-06-15T10:00:00", "shot1.png", "coding", "writing code"),
        )
        conn.commit()

        expected = DailySummary(
            date="2024-06-15",
            total_events=1,
            activities=[{"type": "coding", "count": 1}],
            summary="Short day",
            todo_inferred=[],
            focus_score=5,
        )

        with patch("memory.src.summarizer.get_llm_harness") as mock_get:
            mock_h = MagicMock()
            mock_h.analyze.return_value = expected
            mock_get.return_value = mock_h
            result = generate_daily_summary(conn, "2024-06-15")

        assert result is not None
        assert result.date == "2024-06-15"
        row = conn.execute(
            "SELECT date, summary FROM summaries WHERE date = ?", ("2024-06-15",)
        ).fetchone()
        assert row[0] == "2024-06-15"
        assert row[1] == "Short day"


class TestMainLoop:
    def _claim_event(self, db_path, event_id):
        """Transition event from PENDING to PROCESSING (as the main loop does)."""
        from memory.src.event_status import EventRepo, EventStatus
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        EventRepo(conn).transition(event_id, EventStatus.PENDING, EventStatus.PROCESSING)
        conn.commit()
        conn.close()

    def _wait_for_event(self, timeout=10):
        from memory.src.main import _analysis_event_processed
        assert _analysis_event_processed.wait(timeout=timeout), \
            f"worker did not complete within {timeout}s"

    def test_polls_and_processes_pending_events(self):
        result = VlmResult(
            activity="coding",
            window_title="VS Code",
            description="Writing Python code",
            content_summary="Editing main.py",
            is_active=True,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "see-screen.db")
            conn = sqlite3.connect(db_path)
            ensure_tables(conn)
            conn.execute(
                "INSERT INTO events (ts, screenshot, status) VALUES (?, ?, 'pending')",
                (datetime.now(timezone.utc).isoformat(), "shots/test.png"),
            )
            conn.commit()
            conn.close()

            self._claim_event(db_path, 1)

            from memory.src.main import _analysis_worker, _analysis_queue, _analysis_event_processed
            _analysis_event_processed.clear()

            with patch("memory.src.main.DATA_DIR", str(tmpdir)), \
                 patch("memory.src.main.analyze_event", return_value=result) as mock_analyze:
                t = threading.Thread(target=_analysis_worker, args=(0,), daemon=True)
                t.start()
                _analysis_queue.put((1, "shots/test.png", datetime.now(timezone.utc).isoformat()))
                self._wait_for_event()

            conn = sqlite3.connect(db_path)
            rows = conn.execute(
                "SELECT status, activity, description FROM events"
            ).fetchall()
            assert len(rows) == 1
            assert rows[0][0] == "analyzed"
            assert rows[0][1] == "coding"
            assert rows[0][2] == "Writing Python code"
            mock_analyze.assert_called_once_with(1, "shots/test.png")
            conn.close()

    def test_failed_event_marked_as_failed(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "see-screen.db")
            conn = sqlite3.connect(db_path)
            ensure_tables(conn)
            conn.execute(
                "INSERT INTO events (ts, screenshot, status) VALUES (?, ?, 'pending')",
                (datetime.now(timezone.utc).isoformat(), "shots/missing.png"),
            )
            conn.commit()
            conn.close()

            self._claim_event(db_path, 1)

            from memory.src.main import _analysis_worker, _analysis_queue, _analysis_event_processed
            _analysis_event_processed.clear()

            with patch("memory.src.main.DATA_DIR", str(tmpdir)), \
                 patch("memory.src.main.analyze_event", return_value=None):
                t = threading.Thread(target=_analysis_worker, args=(0,), daemon=True)
                t.start()
                _analysis_queue.put((1, "shots/missing.png", datetime.now(timezone.utc).isoformat()))
                self._wait_for_event()

            conn = sqlite3.connect(db_path)
            rows = conn.execute("SELECT status FROM events").fetchall()
            assert rows[0][0] == "failed"
            conn.close()

    def test_skips_already_processed_events(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "see-screen.db")
            conn = sqlite3.connect(db_path)
            ensure_tables(conn)
            conn.execute(
                "INSERT INTO events (ts, screenshot, status) VALUES (?, ?, 'done')",
                (datetime.now(timezone.utc).isoformat(), "shots/done.png"),
            )
            conn.execute(
                "INSERT INTO events (ts, screenshot, status) VALUES (?, ?, 'failed')",
                (datetime.now(timezone.utc).isoformat(), "shots/failed.png"),
            )
            conn.commit()
            conn.close()

            from memory.src.main import _analysis_worker, _analysis_queue
            with patch("memory.src.main.DATA_DIR", str(tmpdir)):
                t = threading.Thread(target=_analysis_worker, args=(0,), daemon=True)
                t.start()
                _analysis_queue.put(None)
                t.join(timeout=2)

            conn = sqlite3.connect(db_path)
            rows = conn.execute(
                "SELECT status FROM events ORDER BY id"
            ).fetchall()
            assert rows[0][0] == "done"
            assert rows[1][0] == "failed"
            conn.close()


class TestSummaryJobWorker:
    @pytest.fixture
    def conn(self, tmp_path):
        db_path = tmp_path / "see-screen.db"
        c = sqlite3.connect(str(db_path))
        c.row_factory = sqlite3.Row
        ensure_tables(c)
        with patch("memory.src.main.DATA_DIR", str(tmp_path)):
            yield c
        c.close()

    def test_pending_job_becomes_done_when_summary_generated(self, conn):
        from memory.src.main import _summary_job_worker

        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        conn.execute(
            "INSERT INTO events (ts, screenshot, status, activity, description) "
            "VALUES (?, ?, 'done', ?, ?)",
            (f"{today}T10:00:00", "shot1.png", "coding", "writing code"),
        )
        conn.execute(
            "INSERT INTO summary_jobs (date, status) VALUES (?, 'running')",
            (today,),
        )
        conn.commit()

        expected = DailySummary(
            date=today, total_events=1,
            activities=[{"type": "coding", "count": 1}],
            summary="Productive day", todo_inferred=[], focus_score=7,
        )
        with patch("memory.src.main.generate_daily_summary", return_value=expected):
            _summary_job_worker(today)

        row = conn.execute(
            "SELECT status, error FROM summary_jobs WHERE date=?", (today,)
        ).fetchone()
        assert row["status"] == "done"
        assert row["error"] is None

    def test_failed_summary_records_error(self, conn):
        from memory.src.main import _summary_job_worker

        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        conn.execute(
            "INSERT INTO summary_jobs (date, status) VALUES (?, 'running')",
            (today,),
        )
        conn.commit()

        with patch("memory.src.main.generate_daily_summary", return_value=None):
            _summary_job_worker(today)

        row = conn.execute(
            "SELECT status, error FROM summary_jobs WHERE date=?", (today,)
        ).fetchone()
        assert row["status"] == "failed"
        assert "no events" in row["error"]
