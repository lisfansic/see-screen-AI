from datetime import datetime, timezone
from fastapi import APIRouter, Query
from ..db import get_conn

router = APIRouter(prefix="/api/summaries", tags=["summaries"])


@router.get("")
def list_summaries():
    conn = get_conn()
    cur = conn.execute("SELECT id, date, total_events, focus_score, created_at FROM summaries ORDER BY date DESC")
    items = [dict(r) for r in cur.fetchall()]

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if not any(i["date"] == today for i in items):
        cur2 = conn.execute("SELECT COUNT(*) FROM events WHERE status='done' AND date(ts) = ?", (today,))
        if cur2.fetchone()[0] > 0:
            items.insert(0, {"date": today, "total_events": None, "focus_score": None})

    return {"items": items}


@router.get("/{date}")
def get_summary(date: str):
    conn = get_conn()
    cur = conn.execute("SELECT * FROM summaries WHERE date=?", (date,))
    row = cur.fetchone()
    if row:
        return dict(row)
    cur2 = conn.execute(
        "SELECT status, error FROM summary_jobs WHERE date=?", (date,)
    )
    job = cur2.fetchone()
    if job:
        return {"status": job["status"], "date": date, "error": job["error"]}
    return {"status": "not_found", "date": date}


@router.post("/generate")
def trigger_summary_generation(date: str = Query(None)):
    if not date:
        date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    conn = get_conn()
    conn.execute(
        "INSERT OR IGNORE INTO summary_jobs (date, status, requested_at) "
        "VALUES (?, 'pending', datetime('now'))",
        (date,),
    )
    conn.commit()
    return {"status": "pending", "date": date}
