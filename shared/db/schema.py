from __future__ import annotations

import sqlite3


EVENTS_DDL: str = """
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  screenshot TEXT NOT NULL,
  phash TEXT DEFAULT '',
  phash_dist INTEGER,
  hist TEXT DEFAULT '',
  hist_sim REAL,
  embed TEXT DEFAULT '',
  embed_sim REAL,
  status TEXT DEFAULT 'pending',
  activity TEXT,
  description TEXT,
  window_title TEXT,
  content TEXT,
  created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts);
CREATE INDEX IF NOT EXISTS idx_events_status ON events(status);
"""


ACTIVITIES_DDL: str = """
CREATE TABLE IF NOT EXISTS activities (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  start_ts TEXT NOT NULL,
  end_ts TEXT,
  duration_s REAL,
  activity TEXT NOT NULL,
  description TEXT,
  event_ids TEXT,
  created_at TEXT DEFAULT (datetime('now'))
);
"""


SUMMARIES_DDL: str = """
CREATE TABLE IF NOT EXISTS summaries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  date TEXT NOT NULL UNIQUE,
  total_events INTEGER,
  activities TEXT,
  summary TEXT NOT NULL,
  todo_inferred TEXT,
  focus_score INTEGER,
  raw_llm TEXT,
  created_at TEXT DEFAULT (datetime('now')),
  updated_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_summaries_date ON summaries(date);
"""


SETTINGS_DDL: str = """
CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL,
  updated_at TEXT DEFAULT (datetime('now'))
);
"""


COST_LOG_DDL: str = """
CREATE TABLE IF NOT EXISTS cost_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  task TEXT NOT NULL,
  model TEXT NOT NULL,
  prompt_toks INTEGER DEFAULT 0,
  completion_toks INTEGER DEFAULT 0,
  cost_usd REAL DEFAULT 0.0,
  cached INTEGER DEFAULT 0,
  success INTEGER DEFAULT 1,
  error_msg TEXT,
  event_ref TEXT,
  created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_cost_log_task ON cost_log(task);
"""


SEMANTIC_CACHE_DDL: str = """
CREATE TABLE IF NOT EXISTS semantic_cache (
  cache_key TEXT PRIMARY KEY,
  embedding BLOB,
  response TEXT,
  model TEXT,
  created_at REAL
);
"""


SUMMARY_JOBS_DDL: str = """
CREATE TABLE IF NOT EXISTS summary_jobs (
  date         TEXT PRIMARY KEY,
  status       TEXT NOT NULL DEFAULT 'pending',
  requested_at TEXT DEFAULT (datetime('now')),
  started_at   TEXT,
  completed_at TEXT,
  error        TEXT
);
"""


CHAT_MESSAGES_DDL: str = """
CREATE TABLE IF NOT EXISTS chat_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT NOT NULL,
  role TEXT NOT NULL,
  content TEXT NOT NULL,
  created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_chat_session ON chat_messages(session_id, created_at);
"""


ACTIVITY_EMBEDDINGS_DDL: str = """
CREATE TABLE IF NOT EXISTS activity_embeddings (
  activity_id INTEGER PRIMARY KEY,
  embedding BLOB NOT NULL,
  model TEXT NOT NULL,
  created_at TEXT DEFAULT (datetime('now'))
);
"""


PERIODIC_SUMMARIES_DDL: str = """
CREATE TABLE IF NOT EXISTS periodic_summaries (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  period          TEXT NOT NULL,
  period_start    TEXT NOT NULL,
  period_end      TEXT NOT NULL,
  total_events    INTEGER,
  total_duration_s REAL,
  top_activities  TEXT,
  focus_trend     TEXT,
  summary         TEXT NOT NULL,
  highlights      TEXT,
  raw_llm         TEXT,
  created_at      TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_periodic_period ON periodic_summaries(period, period_start);
"""


ALL_DDL: tuple[str, ...] = (
    EVENTS_DDL,
    ACTIVITIES_DDL,
    SUMMARIES_DDL,
    SETTINGS_DDL,
    COST_LOG_DDL,
    SEMANTIC_CACHE_DDL,
    SUMMARY_JOBS_DDL,
    CHAT_MESSAGES_DDL,
    ACTIVITY_EMBEDDINGS_DDL,
    PERIODIC_SUMMARIES_DDL,
)


def apply_schema(conn: sqlite3.Connection) -> None:
    """Apply the full schema to a connection. Idempotent."""
    for ddl in ALL_DDL:
        conn.executescript(ddl)
    conn.commit()
    _apply_migrations(conn)


# --- Migration system ---

SCHEMA_VERSION = 1

MIGRATIONS: dict[int, str] = {
    # Future migrations will be added here, e.g.:
    # 2: "ALTER TABLE events ADD COLUMN new_field TEXT DEFAULT '';",
}


def _apply_migrations(conn: sqlite3.Connection) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS _schema_version (version INTEGER PRIMARY KEY, applied_at TEXT)"
    )
    cur = conn.execute("SELECT MAX(version) FROM _schema_version")
    row = cur.fetchone()
    current_version = row[0] if row and row[0] else 0

    for version in range(current_version + 1, SCHEMA_VERSION + 1):
        ddl = MIGRATIONS.get(version)
        if ddl:
            conn.executescript(ddl)
        conn.execute(
            "INSERT INTO _schema_version (version, applied_at) VALUES (?, datetime('now'))",
            (version,),
        )
    conn.commit()
