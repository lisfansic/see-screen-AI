from fastapi import APIRouter, Query
from pydantic import BaseModel
from typing import Optional
from ..db import get_conn

router = APIRouter(prefix="/api/events", tags=["events"])


class EventOut(BaseModel):
    id: int
    ts: str
    screenshot: str
    status: str
    activity: Optional[str]
    description: Optional[str]
    window_title: Optional[str]
    content: Optional[str]


@router.get("")
def list_events(
    from_: Optional[str] = Query(None, alias="from"),
    to: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
) -> dict:
    conn = get_conn()
    conditions = []
    params: list = []
    if from_:
        conditions.append("ts >= ?")
        params.append(from_)
    if to:
        conditions.append("ts <= ?")
        params.append(to)
    where = " AND ".join(conditions) if conditions else "1=1"
    offset = (page - 1) * size
    cur = conn.execute(
        f"SELECT id, ts, screenshot, status, activity, description, window_title, content "
        f"FROM events WHERE {where} ORDER BY ts DESC LIMIT ? OFFSET ?",
        (*params, size, offset),
    )
    rows = cur.fetchall()
    count = conn.execute(f"SELECT COUNT(*) FROM events WHERE {where}", params).fetchone()[0]
    return {"items": [dict(r) for r in rows], "total": count, "page": page, "size": size}


@router.get("/{event_id}")
def get_event(event_id: int) -> dict:
    conn = get_conn()
    cur = conn.execute("SELECT * FROM events WHERE id=?", (event_id,))
    row = cur.fetchone()
    if not row:
        return {"error": "not found"}
    return dict(row)
