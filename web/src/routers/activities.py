from fastapi import APIRouter, Query
from typing import Optional
from ..db import get_conn

router = APIRouter(prefix="/api/activities", tags=["activities"])


@router.get("")
def list_activities(
    from_: Optional[str] = Query(None, alias="from"),
    to: Optional[str] = Query(None),
):
    conn = get_conn()
    conditions = []
    params: list = []
    if from_:
        conditions.append("start_ts >= ?")
        params.append(from_)
    if to:
        conditions.append("end_ts <= ?")
        params.append(to)
    where = " AND ".join(conditions) if conditions else "1=1"
    sql = (
        f"SELECT a.*, e.screenshot FROM activities a"
        f" LEFT JOIN events e ON e.id = CAST(json_extract(a.event_ids, '$[0]') AS INTEGER)"
        f" WHERE {where} ORDER BY a.start_ts DESC"
    )
    cur = conn.execute(sql, params)
    return {"items": [dict(r) for r in cur.fetchall()]}


@router.get("/{activity_id}")
def get_activity(activity_id: int):
    conn = get_conn()
    cur = conn.execute(
        "SELECT a.*, e.screenshot FROM activities a"
        " LEFT JOIN events e ON e.id = CAST(json_extract(a.event_ids, '$[0]') AS INTEGER)"
        " WHERE a.id=?",
        (activity_id,),
    )
    row = cur.fetchone()
    if not row:
        return {"error": "not found"}
    return dict(row)
