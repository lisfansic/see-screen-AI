from __future__ import annotations

import json
import math
import os
import sqlite3
from datetime import datetime, timedelta, timezone

from .format import format_activities
from .time_parser import TimeRange, parse_time_reference


def _conn() -> sqlite3.Connection:
    from shared.db.connection import get_conn
    return get_conn()


def fetch_today_activities() -> str | None:
    """Return formatted JSON for today's activities."""
    conn = _conn()
    rows = conn.execute(
        "SELECT activity, description, start_ts, end_ts, duration_s "
        "FROM activities WHERE date(start_ts) = date('now') "
        "ORDER BY start_ts DESC LIMIT 20"
    ).fetchall()
    if not rows:
        return None
    return json.dumps(format_activities(rows), ensure_ascii=False)


def fetch_activities_by_date(start_date: datetime, end_date: datetime) -> str | None:
    """Return formatted JSON for activities within a date range.

    Args:
        start_date: naive datetime in LOCAL time
        end_date:   naive datetime in LOCAL time
    Returns:
        JSON string or None
    """
    tz_offset = int(os.getenv("TZ_OFFSET", "8"))
    delta = timedelta(hours=tz_offset)

    start_utc = (start_date - delta).isoformat()
    end_utc = (end_date - delta).isoformat()

    conn = _conn()
    rows = conn.execute(
        "SELECT activity, description, start_ts, end_ts, duration_s "
        "FROM activities WHERE start_ts >= ? AND start_ts < ? "
        "ORDER BY start_ts DESC LIMIT 20",
        (start_utc, end_utc),
    ).fetchall()
    if not rows:
        return None
    return json.dumps(format_activities(rows), ensure_ascii=False)


def semantic_search(query: str, top_k: int = 5) -> str | None:
    """Encode the query and return semantically similar activities as JSON."""
    from .embedding import encode
    from .vector_index import ensure_loaded, search
    import sys
    import time
    ti = time.monotonic()
    from .format import _utc_to_local, _format_duration

    try:
        query_vec = encode(query)
    except Exception:
        lat = int((time.monotonic() - ti) * 1000)
        print(f"[memory] [semantic] FAIL error=\"encode error\" latency={lat}ms", file=sys.stderr, flush=True)
        return None

    conn = _conn()
    ensure_loaded(conn)
    hits = search(query_vec, top_k=top_k)
    if not hits:
        lat = int((time.monotonic() - ti) * 1000)
        print(f"[memory] [semantic] no_results latency={lat}ms", file=sys.stderr, flush=True)
        return None

    result = []
    for aid, score in hits:
        row = conn.execute(
            "SELECT activity, description, start_ts, end_ts, duration_s "
            "FROM activities WHERE id=?", (aid,)
        ).fetchone()
        if row:
            result.append({
                "score": round(score, 4),
                "id": aid,
                "activity": row["activity"],
                "description": row["description"],
                "start_ts": _utc_to_local(row["start_ts"]),
                "end_ts": _utc_to_local(row["end_ts"]),
                "duration_s": row["duration_s"],
                "duration": _format_duration(row["duration_s"]),
            })

    lat = int((time.monotonic() - ti) * 1000)
    print(f"[memory] [semantic] ok results={len(result)} top_score={round(result[0]['score'], 3) if result else 0} latency={lat}ms", file=sys.stderr, flush=True)
    return json.dumps(result, ensure_ascii=False) if result else None
