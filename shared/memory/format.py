from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone

TZ_OFFSET = int(os.getenv("TZ_OFFSET", "8"))


def _utc_to_local(ts_str: str) -> str:
    clean = ts_str.split(".")[0] if "." in ts_str else ts_str
    utc_dt = datetime.strptime(clean, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    local_dt = utc_dt + timedelta(hours=TZ_OFFSET)
    return local_dt.strftime("%Y-%m-%dT%H:%M:%S")


def _format_duration(seconds: float) -> str:
    if seconds < 1:
        return f"{seconds:.1f}秒"
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    if h > 0:
        return f"{h}时{m}分{s}秒" if s > 0 else f"{h}时{m}分"
    if m > 0:
        return f"{m}分{s}秒" if s > 0 else f"{m}分"
    return f"{s}秒"


def format_activities(rows: list[sqlite3.Row]) -> list[dict]:
    """Format activity rows with local time and human-readable duration."""
    items = []
    for r in rows:
        a = dict(r)
        if "start_ts" in a:
            a["start_ts"] = _utc_to_local(a["start_ts"])
        if "end_ts" in a:
            a["end_ts"] = _utc_to_local(a["end_ts"])
        if "duration_s" in a:
            a["duration"] = _format_duration(a["duration_s"])
        items.append(a)
    return items
