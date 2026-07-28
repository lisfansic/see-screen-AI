from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from unittest.mock import patch, MagicMock

import pytest
from pydantic import ValidationError

from memory.src.models import VlmResult, DailySummary, SQL_CREATE_ACTIVITIES
from memory.src.vlm import analyze_event
from memory.src.activity import ActivityAggregator


class TestVlmResult:
    def test_valid_creation(self):
        result = VlmResult(
            activity="coding",
            window_title="VS Code",
            description="Writing Python code",
            content_summary="Editing test file",
            is_active=True,
        )
        assert result.activity == "coding"
        assert result.window_title == "VS Code"
        assert result.is_active is True

    def test_invalid_activity_raises(self):
        with pytest.raises(ValidationError):
            VlmResult(
                activity="invalid",
                window_title="Test",
                description="Test",
                content_summary="Test",
                is_active=True,
            )

    def test_all_valid_activities(self):
        for activity in ["coding", "browsing", "reading", "meeting", "idle", "other"]:
            result = VlmResult(
                activity=activity,
                window_title="Test",
                description="Test",
                content_summary="Test",
                is_active=True,
            )
            assert result.activity == activity


class TestDailySummary:
    def test_valid_creation(self):
        ds = DailySummary(
            date="2024-01-01",
            total_events=10,
            activities=[{"activity": "coding", "duration": 3600}],
            summary="Productive day",
            todo_inferred=["fix bug", "write tests"],
            focus_score=8,
        )
        assert ds.date == "2024-01-01"
        assert ds.total_events == 10
        assert ds.focus_score == 8
        assert len(ds.todo_inferred) == 2


class TestAnalyzeEvent:
    def test_success(self):
        vlm_result = VlmResult(
            activity="coding",
            window_title="PyCharm",
            description="Working on Python project",
            content_summary="Test file content",
            is_active=True,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            img_dir = os.path.join(tmpdir, "screenshots")
            os.makedirs(img_dir)
            img_path = os.path.join(img_dir, "test.png")
            open(img_path, "w").close()

            with patch("memory.src.vlm.DATA_DIR", tmpdir):
                with patch("memory.src.vlm.get_llm_harness") as mock_get:
                    mock_h = MagicMock()
                    mock_h.analyze.return_value = vlm_result
                    mock_get.return_value = mock_h
                    result = analyze_event(1, "screenshots/test.png")
                    assert result is not None
                    assert result.activity == "coding"
                    assert result.window_title == "PyCharm"
                    mock_h.analyze.assert_called_once()
                    call_args = mock_h.analyze.call_args[1]
                    assert call_args["task"].value == "vlm_analyze"
                    assert call_args["images"] == [img_path]
                    assert call_args["event_ref"] == "1"

    def test_missing_file_returns_none(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch("memory.src.vlm.DATA_DIR", tmpdir):
                result = analyze_event(1, "nonexistent.png")
                assert result is None

    def test_llm_error_returns_none(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            img_dir = os.path.join(tmpdir, "screenshots")
            os.makedirs(img_dir)
            img_path = os.path.join(img_dir, "test.png")
            open(img_path, "w").close()

            with patch("memory.src.vlm.DATA_DIR", tmpdir):
                with patch("memory.src.vlm.get_llm_harness") as mock_get:
                    mock_h = MagicMock()
                    mock_h.analyze.side_effect = RuntimeError("LLM failed")
                    mock_get.return_value = mock_h
                    result = analyze_event(1, "screenshots/test.png")
                    assert result is None


class TestActivityAggregator:
    @pytest.fixture
    def conn(self):
        conn = sqlite3.connect(":memory:")
        conn.execute(SQL_CREATE_ACTIVITIES)
        conn.commit()
        yield conn
        conn.close()

    def test_merge_new_activity(self, conn):
        agg = ActivityAggregator(conn)
        agg.merge(1, "coding", "writing code", "2026-01-01T10:00:00")
        rows = conn.execute("SELECT * FROM activities").fetchall()
        assert len(rows) == 1
        assert rows[0][4] == "coding"
        assert rows[0][5] == "writing code"
        assert json.loads(rows[0][6]) == [1]

    def test_merge_same_activity_within_window(self, conn):
        agg = ActivityAggregator(conn)
        agg.merge(1, "coding", "writing code", "2026-01-01T10:00:00")
        agg.merge(2, "coding", "still coding", "2026-01-01T10:02:00")
        rows = conn.execute("SELECT * FROM activities").fetchall()
        assert len(rows) == 1
        ids = json.loads(rows[0][6])
        assert ids == [1, 2]

    def test_merge_different_activity_creates_new_row(self, conn):
        agg = ActivityAggregator(conn)
        agg.merge(1, "coding", "writing code", "2026-01-01T10:00:00")
        agg.merge(2, "browsing", "reading docs", "2026-01-01T10:01:00")
        rows = conn.execute("SELECT activity FROM activities").fetchall()
        assert len(rows) == 2
        activities = {r[0] for r in rows}
        assert activities == {"coding", "browsing"}


class TestActivityTypeSync:
    def test_matches_frontend(self):
        import re
        from memory.src.models import ACTIVITY_TYPE_IDS

        js_path = os.path.join(
            os.path.dirname(__file__), "..", "web", "ui", "src", "lib", "activityTypes.js"
        )
        with open(js_path) as f:
            content = f.read()

        js_ids = set(re.findall(r"id:\s*'([^']+)'", content))
        python_ids = set(ACTIVITY_TYPE_IDS)
        assert js_ids == python_ids, (
            f"Frontend ids {js_ids} don't match backend ids {python_ids}. "
            "Update both activityTypes.js and memory/src/models.py ACTIVITY_TYPE_IDS."
        )
