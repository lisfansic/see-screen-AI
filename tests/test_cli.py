from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from unittest.mock import patch

from click.testing import CliRunner


def _patch_data_dir(tmpdir):
    """Patch both DATA_DIR env var and cached web.src.config.settings.data_dir.

    Tests import `web.cli.main` lazily, but the underlying `connection()` reads
    `settings.data_dir` from the already-loaded `web.src.config` module, so the
    env var alone is not enough once another test has imported the CLI first.
    """
    return patch("web.src.config.settings.data_dir", tmpdir)


def _create_db(tmpdir):
    db_path = os.path.join(tmpdir, "see-screen.db")
    conn = sqlite3.connect(db_path)
    conn.execute(
        "CREATE TABLE events ("
        "  id INTEGER PRIMARY KEY AUTOINCREMENT,"
        "  ts TEXT NOT NULL,"
        "  screenshot TEXT NOT NULL,"
        "  status TEXT DEFAULT 'pending',"
        "  activity TEXT,"
        "  description TEXT,"
        "  window_title TEXT,"
        "  content TEXT"
        ")"
    )
    conn.execute(
        "INSERT INTO events (ts, screenshot, status, activity, description) "
        "VALUES ('2024-01-01T10:00:00', 'ss1.png', 'done', 'coding', '写代码')"
    )
    conn.execute(
        "INSERT INTO events (ts, screenshot, status, activity, description) "
        "VALUES ('2024-01-01T11:00:00', 'ss2.png', 'done', 'reading', '读文档')"
    )
    conn.execute(
        "INSERT INTO events (ts, screenshot, status, activity, description) "
        "VALUES ('2024-01-01T12:00:00', 'ss3.png', 'pending', 'meeting', '开会')"
    )
    conn.execute(
        "CREATE TABLE summaries ("
        "  id INTEGER PRIMARY KEY AUTOINCREMENT,"
        "  date TEXT NOT NULL UNIQUE,"
        "  total_events INTEGER,"
        "  activities TEXT,"
        "  summary TEXT NOT NULL,"
        "  todo_inferred TEXT,"
        "  focus_score INTEGER,"
        "  raw_llm TEXT,"
        "  created_at TEXT,"
        "  updated_at TEXT"
        ")"
    )
    conn.execute(
        "INSERT INTO summaries (date, total_events, activities, summary, todo_inferred, focus_score) "
        "VALUES ('2024-01-01', 3, 'coding,reading', '今天主要写代码和读文档', '[\"完成代码审查\",\"更新文档\"]', 85)"
    )
    conn.commit()
    conn.close()
    return tmpdir


class TestCli:
    def test_cli_group_help(self):
        from web.cli.main import cli
        runner = CliRunner()
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "see-screen-AI" in result.output

    def test_timeline_empty(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "see-screen.db")
            conn = sqlite3.connect(db_path)
            conn.execute(
                "CREATE TABLE events (id INTEGER PRIMARY KEY, ts TEXT, screenshot TEXT, "
                "status TEXT, activity TEXT, description TEXT)"
            )
            conn.commit()
            conn.close()
            with patch.dict(os.environ, {"DATA_DIR": tmpdir}), _patch_data_dir(tmpdir):
                from web.cli.main import cli
                runner = CliRunner()
                result = runner.invoke(cli, ["timeline"])
                assert result.exit_code == 0
                assert "暂无事件记录" in result.output

    def test_timeline_with_data(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _create_db(tmpdir)
            with patch.dict(os.environ, {"DATA_DIR": tmpdir}), _patch_data_dir(tmpdir):
                from web.cli.main import cli
                runner = CliRunner()
                result = runner.invoke(cli, ["timeline", "--limit", "10"])
                assert result.exit_code == 0
                assert "事件时间线" in result.output
                assert "coding" in result.output
                assert "写代码" in result.output

    def test_timeline_with_from_filter(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _create_db(tmpdir)
            with patch.dict(os.environ, {"DATA_DIR": tmpdir}), _patch_data_dir(tmpdir):
                from web.cli.main import cli
                runner = CliRunner()
                result = runner.invoke(cli, ["timeline", "--from", "2024-01-01T11:00:00"])
                assert result.exit_code == 0
                assert "读文档" in result.output

    def test_stats_empty(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "see-screen.db")
            conn = sqlite3.connect(db_path)
            conn.execute(
                "CREATE TABLE events (id INTEGER PRIMARY KEY, ts TEXT, screenshot TEXT, "
                "status TEXT, activity TEXT, description TEXT)"
            )
            conn.commit()
            conn.close()
            with patch.dict(os.environ, {"DATA_DIR": tmpdir}), _patch_data_dir(tmpdir):
                from web.cli.main import cli
                runner = CliRunner()
                result = runner.invoke(cli, ["stats", "--date", "2024-01-01"])
                assert result.exit_code == 0
                assert "无活动记录" in result.output

    def test_stats_with_data(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _create_db(tmpdir)
            with patch.dict(os.environ, {"DATA_DIR": tmpdir}), _patch_data_dir(tmpdir):
                from web.cli.main import cli
                runner = CliRunner()
                result = runner.invoke(cli, ["stats", "--date", "2024-01-01"])
                assert result.exit_code == 0
                assert "2024-01-01" in result.output
                assert "活动统计" in result.output
                assert "coding" in result.output
                assert "reading" in result.output

    def test_report_not_found(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "see-screen.db")
            conn = sqlite3.connect(db_path)
            conn.execute(
                "CREATE TABLE summaries (id INTEGER PRIMARY KEY, date TEXT, total_events INTEGER, "
                "activities TEXT, summary TEXT, todo_inferred TEXT, focus_score INTEGER, "
                "raw_llm TEXT, created_at TEXT, updated_at TEXT)"
            )
            conn.commit()
            conn.close()
            with patch.dict(os.environ, {"DATA_DIR": tmpdir}), _patch_data_dir(tmpdir):
                from web.cli.main import cli
                runner = CliRunner()
                result = runner.invoke(cli, ["report", "--date", "2099-01-01"])
                assert result.exit_code == 0
                assert "暂无总结" in result.output

    def test_report_with_data(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _create_db(tmpdir)
            with patch.dict(os.environ, {"DATA_DIR": tmpdir}), _patch_data_dir(tmpdir):
                from web.cli.main import cli
                runner = CliRunner()
                result = runner.invoke(cli, ["report", "--date", "2024-01-01"])
                assert result.exit_code == 0
                assert "每日总结" in result.output
                assert "事件数" in result.output
                assert "85/100" in result.output
                assert "今天主要写代码和读文档" in result.output
                assert "完成代码审查" in result.output
                assert "更新文档" in result.output

    def test_ask_connection_error(self):
        with patch.dict(os.environ, {"DATA_DIR": "/tmp"}):
            from web.cli.main import cli
            runner = CliRunner()
            result = runner.invoke(cli, ["ask", "你好"])
            assert result.exit_code == 0
            assert "查询失败" in result.output
