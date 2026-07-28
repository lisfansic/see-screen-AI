from __future__ import annotations

import json
import sqlite3
import time


class ActivityAggregator:
    MERGE_WINDOW_S = 300

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def merge(self, event_id: int, activity: str, description: str, event_ts: str) -> None:
        cur = self.conn.execute(
            "SELECT id, start_ts, event_ids, activity FROM activities ORDER BY id DESC LIMIT 1"
        )
        row = cur.fetchone()

        if row and row[3] == activity:
            ts_clean = event_ts.split('.')[0] if '.' in event_ts else event_ts
            merge_ts = time.mktime(time.strptime(row[1][:19], "%Y-%m-%dT%H:%M:%S"))
            event_time = time.mktime(time.strptime(ts_clean, "%Y-%m-%dT%H:%M:%S"))
            if 0 <= event_time - merge_ts < self.MERGE_WINDOW_S:
                ids = json.loads(row[2]) if row[2] else []
                ids.append(event_id)
                duration = event_time - merge_ts
                self.conn.execute(
                    "UPDATE activities SET end_ts=?, duration_s=?, event_ids=? WHERE id=?",
                    (event_ts, duration, json.dumps(ids), row[0]),
                )
                self.conn.commit()
                return

        self.conn.execute(
            "INSERT INTO activities (start_ts, end_ts, duration_s, activity, description, event_ids) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (event_ts, event_ts, 0.0, activity, description, json.dumps([event_id])),
        )
        self.conn.commit()
