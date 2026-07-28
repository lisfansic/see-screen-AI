import os
from fastapi import APIRouter
from pydantic import BaseModel
from ..db import get_conn

router = APIRouter(prefix="/api/settings", tags=["settings"])


class SettingsUpdate(BaseModel):
    summary_hour: int | None = None
    summary_minute: int | None = None


@router.get("")
def get_settings():
    conn = get_conn()
    cur = conn.execute("SELECT key, value FROM settings")
    data = {r["key"]: r["value"] for r in cur.fetchall()}

    cur2 = conn.execute("SELECT COUNT(*) FROM events WHERE status='done' AND date(ts) = date('now')")
    events_today = cur2.fetchone()[0]
    cur3 = conn.execute("SELECT COUNT(*) FROM events WHERE screenshot != '' AND date(ts) = date('now')")
    screenshots_today = cur3.fetchone()[0]

    return {
        "summary_hour": int(data.get("summary_hour", "23")),
        "summary_minute": int(data.get("summary_minute", "30")),
        "capture_interval": int(os.getenv("CAPTURE_INTERVAL", "5")),
        "phash_threshold": int(os.getenv("PHASH_THRESHOLD", "8")),
        "hist_threshold": float(os.getenv("HIST_THRESHOLD", "0.95")),
        "semantic_threshold": float(os.getenv("SEMANTIC_THRESHOLD", "0.92")),
        "vlm_backend": os.getenv("VLM_BACKEND", "openai"),
        "events_today": events_today,
        "screenshots_today": screenshots_today,
    }


@router.put("")
def update_settings(body: SettingsUpdate):
    conn = get_conn()
    if body.summary_hour is not None:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('summary_hour', ?)",
            (str(max(0, min(23, body.summary_hour))),),
        )
    if body.summary_minute is not None:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('summary_minute', ?)",
            (str(max(0, min(59, body.summary_minute))),),
        )
    conn.commit()
    return {"status": "ok"}
