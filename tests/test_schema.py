from __future__ import annotations

import sqlite3

from shared.db.schema import (
    ACTIVITIES_DDL,
    ACTIVITY_EMBEDDINGS_DDL,
    ALL_DDL,
    CHAT_MESSAGES_DDL,
    COST_LOG_DDL,
    EVENTS_DDL,
    PERIODIC_SUMMARIES_DDL,
    SEMANTIC_CACHE_DDL,
    SETTINGS_DDL,
    SUMMARIES_DDL,
    SUMMARY_JOBS_DDL,
    SCHEMA_VERSION,
    apply_schema,
)


def test_apply_schema_is_idempotent(tmp_path):
    db = tmp_path / "test.db"
    conn = sqlite3.connect(db)
    apply_schema(conn)
    apply_schema(conn)
    for ddl in ALL_DDL:
        conn.executescript(ddl)
    conn.close()


def test_apply_schema_creates_all_tables(tmp_path):
    conn = sqlite3.connect(tmp_path / "test.db")
    apply_schema(conn)
    tables = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    expected = {"events", "activities", "summaries", "settings",
                "cost_log", "semantic_cache", "summary_jobs",
                "chat_messages", "activity_embeddings",
                "periodic_summaries", "_schema_version"}
    assert expected <= tables
    conn.close()


def test_no_duplicate_indexes(tmp_path):
    conn = sqlite3.connect(tmp_path / "test.db")
    apply_schema(conn)
    apply_schema(conn)
    indexes = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='index' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    names = [row[0] for row in indexes]
    assert len(names) == len(set(names)), f"duplicate indexes: {names}"
    conn.close()


def test_ddl_constants_have_expected_table_names():
    assert "CREATE TABLE IF NOT EXISTS events" in EVENTS_DDL
    assert "CREATE TABLE IF NOT EXISTS activities" in ACTIVITIES_DDL
    assert "CREATE TABLE IF NOT EXISTS summaries" in SUMMARIES_DDL
    assert "CREATE TABLE IF NOT EXISTS settings" in SETTINGS_DDL
    assert "CREATE TABLE IF NOT EXISTS cost_log" in COST_LOG_DDL
    assert "CREATE TABLE IF NOT EXISTS semantic_cache" in SEMANTIC_CACHE_DDL
    assert "CREATE TABLE IF NOT EXISTS summary_jobs" in SUMMARY_JOBS_DDL
    assert "CREATE TABLE IF NOT EXISTS chat_messages" in CHAT_MESSAGES_DDL
    assert "CREATE TABLE IF NOT EXISTS activity_embeddings" in ACTIVITY_EMBEDDINGS_DDL
    assert "CREATE TABLE IF NOT EXISTS periodic_summaries" in PERIODIC_SUMMARIES_DDL


def test_schema_version_table_exists(tmp_path):
    conn = sqlite3.connect(tmp_path / "test.db")
    apply_schema(conn)
    row = conn.execute("SELECT MAX(version) FROM _schema_version").fetchone()
    assert row[0] == SCHEMA_VERSION, f"Expected version {SCHEMA_VERSION}, got {row[0]}"


def test_migration_idempotent(tmp_path):
    conn = sqlite3.connect(tmp_path / "test.db")
    apply_schema(conn)
    apply_schema(conn)
    row = conn.execute("SELECT MAX(version) FROM _schema_version").fetchone()
    assert row[0] == SCHEMA_VERSION
    assert conn.execute("SELECT COUNT(*) FROM _schema_version").fetchone()[0] == SCHEMA_VERSION
