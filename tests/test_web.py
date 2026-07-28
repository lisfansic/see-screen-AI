from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import types
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient


class TestConfig:
    def test_defaults(self, monkeypatch):
        monkeypatch.delenv("DATA_DIR", raising=False)
        monkeypatch.delenv("LOG_LEVEL", raising=False)
        from web.src.config import Settings
        s = Settings()
        assert s.data_dir == "/data"
        assert s.log_level == "INFO"

    def test_from_env(self):
        with patch.dict(os.environ, {"DATA_DIR": "/custom/data", "LOG_LEVEL": "DEBUG"}, clear=True):
            from web.src.config import Settings
            s = Settings()
            assert s.data_dir == "/custom/data"
            assert s.log_level == "DEBUG"

    def test_ignores_extra_env(self):
        with patch.dict(os.environ, {"DATA_DIR": "/tmp", "UNKNOWN_VAR": "x"}, clear=True):
            from web.src.config import Settings
            s = Settings()
            assert s.data_dir == "/tmp"


class TestDb:
    def test_get_conn_creates_db(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "see-screen.db")
            with patch("web.src.config.settings.data_dir", tmpdir):
                from web.src.db import get_conn
                get_conn()
                assert os.path.exists(db_path)

    def test_get_conn_returns_same_instance(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch("web.src.config.settings.data_dir", tmpdir):
                from web.src.db import get_conn, _conn
                c1 = get_conn()
                c2 = get_conn()
                assert c1 is c2


class TestEventRouter:
    @pytest.fixture
    def client(self):
        import web.src.main as main
        return TestClient(main.app)

    @pytest.fixture
    def mock_db(self):
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute(
            "CREATE TABLE events (id INTEGER PRIMARY KEY, ts TEXT, screenshot TEXT, "
            "status TEXT, activity TEXT, description TEXT, window_title TEXT, content TEXT)"
        )
        conn.execute(
            "INSERT INTO events VALUES (1, '2024-01-01T10:00:00', 'ss1.png', 'done', "
            "'coding', 'writing code', 'VS Code', 'test content')"
        )
        conn.execute(
            "INSERT INTO events VALUES (2, '2024-01-01T11:00:00', 'ss2.png', 'done', "
            "'browsing', 'reading docs', 'Firefox', 'doc content')"
        )
        conn.commit()
        return conn

    def test_list_events(self, client, mock_db):
        with patch("web.src.routers.events.get_conn", return_value=mock_db):
            resp = client.get("/api/events")
            assert resp.status_code == 200
            data = resp.json()
            assert data["total"] == 2
            assert len(data["items"]) == 2

    def test_list_events_with_filter(self, client, mock_db):
        with patch("web.src.routers.events.get_conn", return_value=mock_db):
            resp = client.get("/api/events?from=2024-01-01T11:00:00")
            assert resp.status_code == 200
            data = resp.json()
            assert data["total"] == 1

    def test_get_event_found(self, client, mock_db):
        with patch("web.src.routers.events.get_conn", return_value=mock_db):
            resp = client.get("/api/events/1")
            assert resp.status_code == 200
            data = resp.json()
            assert data["id"] == 1
            assert data["activity"] == "coding"

    def test_get_event_not_found(self, client, mock_db):
        with patch("web.src.routers.events.get_conn", return_value=mock_db):
            resp = client.get("/api/events/999")
            assert resp.status_code == 200
            data = resp.json()
            assert data["error"] == "not found"


class TestChatRouter:
    @pytest.fixture(autouse=True)
    def _reset_rate_limiter(self):
        from web.src.routers.chat import _reset_chat_bucket
        _reset_chat_bucket()

    @pytest.fixture
    def client(self):
        import web.src.main as main
        return TestClient(main.app, raise_server_exceptions=False)

    def test_chat_success(self, client):
        with patch("web.src.routers.chat.chat_with_context") as mock_chat:
            mock_chat.return_value = "你在编写 Python 代码"
            resp = client.post("/api/chat", json={"message": "我在做什么？"})
            assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text[:200]}"
            data = resp.json()
            assert data["reply"] == "你在编写 Python 代码"
            mock_chat.assert_called_once_with("我在做什么？")

    def test_chat_error_returns_fallback(self, client):
        with patch("web.src.routers.chat.chat_with_context") as mock_chat:
            mock_chat.side_effect = RuntimeError("LLM failed")
            resp = client.post("/api/chat", json={"message": "hello"})
            assert resp.status_code == 500


class TestStatus:
    @pytest.fixture
    def client(self):
        import web.src.main as main
        return TestClient(main.app)

    def test_status_returns_ok(self, client):
        resp = client.get("/api/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["service"] == "see-screen-AI"


class TestSummaryTrigger:
    @pytest.fixture(autouse=True)
    def _isolate_db(self, tmp_path, monkeypatch):
        import sys

        from web.src import db
        from web.src.config import settings

        stub = types.ModuleType("web.src.routers.settings")
        stub.router = MagicMock()
        sys.modules.setdefault("web.src.routers.settings", stub)

        monkeypatch.setattr(settings, "data_dir", str(tmp_path))
        db._conn = None
        yield
        db._conn = None

    def test_post_generate_creates_pending_job(self):
        from web.src.db import get_conn
        from web.src.main import app

        client = TestClient(app)
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        resp = client.post(f"/api/summaries/generate?date={today}")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "pending"
        assert body["date"] == today

        conn = get_conn()
        row = conn.execute(
            "SELECT status FROM summary_jobs WHERE date=?", (today,)
        ).fetchone()
        assert row is not None
        assert row["status"] == "pending"

    def test_get_summary_returns_job_status_when_no_summary(self):
        from web.src.db import get_conn
        from web.src.main import app

        client = TestClient(app)
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        conn = get_conn()
        conn.execute(
            "INSERT INTO summary_jobs (date, status) VALUES (?, 'running')",
            (today,),
        )
        conn.commit()

        resp = client.get(f"/api/summaries/{today}")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "running"
        assert body["date"] == today
