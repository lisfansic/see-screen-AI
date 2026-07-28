from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
import threading
import queue
from datetime import datetime, timezone

from .activity import ActivityAggregator
from .summarizer import generate_daily_summary
from .vlm import analyze_event
from .event_status import EventRepo, EventStatus
from shared.db.schema import apply_schema

DATA_DIR = os.getenv("DATA_DIR", "/data")
POLL_INTERVAL = int(os.getenv("POLL_INTERVAL", "1"))
WORKER_COUNT = int(os.getenv("WORKER_COUNT", "2"))
_FALLBACK_SUMMARY_HOUR = int(os.getenv("SUMMARY_HOUR", "23"))
_FALLBACK_SUMMARY_MINUTE = int(os.getenv("SUMMARY_MINUTE", "30"))
_LAST_SUMMARY_DATE: str = ""
_LAST_WEEKLY_DATE: str = ""
_LAST_MONTHLY_DATE: str = ""
CAPTURE_INTERVAL = int(os.getenv("CAPTURE_INTERVAL", "5"))


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(os.path.join(DATA_DIR, "see-screen.db"))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.row_factory = sqlite3.Row
    return conn

_analysis_queue: queue.Queue = queue.Queue()
_merge_queue: queue.Queue = queue.Queue()
_analysis_event_processed: threading.Event = threading.Event()


def log(msg: str) -> None:
    print(f"[memory] {msg}", file=sys.stderr, flush=True)


def _seed_settings(conn: sqlite3.Connection) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
        ("summary_hour", str(_FALLBACK_SUMMARY_HOUR)),
    )
    conn.execute(
        "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
        ("summary_minute", str(_FALLBACK_SUMMARY_MINUTE)),
    )
    conn.commit()


def _read_summary_time(conn: sqlite3.Connection):
    cur = conn.execute("SELECT key, value FROM settings WHERE key IN ('summary_hour','summary_minute')")
    d = {r[0]: int(r[1]) for r in cur.fetchall()}
    h = d.get("summary_hour", _FALLBACK_SUMMARY_HOUR)
    m = d.get("summary_minute", _FALLBACK_SUMMARY_MINUTE)
    return h, m


def _should_generate_summary(conn: sqlite3.Connection) -> bool:
    global _LAST_SUMMARY_DATE
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")
    if today == _LAST_SUMMARY_DATE:
        return False
    summary_hour, summary_minute = _read_summary_time(conn)
    trigger_reached = (now.hour * 60 + now.minute) >= (summary_hour * 60 + summary_minute)
    if trigger_reached:
        _LAST_SUMMARY_DATE = today
        return True
    return False


def ensure_tables(conn: sqlite3.Connection) -> None:
    apply_schema(conn)
    _seed_settings(conn)


def _analysis_worker(worker_id: int):
    conn = _connect()
    log(f"worker {worker_id} started")
    while True:
        try:
            task = _analysis_queue.get(timeout=1)
            if task is None:
                break
            event_id, screenshot, event_ts = task
            result = analyze_event(event_id, screenshot)
            if result:
                repo = EventRepo(conn)
                if repo.transition(event_id, EventStatus.PROCESSING, EventStatus.ANALYZED):
                    conn.execute(
                        "UPDATE events SET activity=?, description=?, window_title=?, content=? WHERE id=?",
                        (result.activity, result.description, result.window_title, result.content_summary, event_id),
                    )
                    conn.commit()
                    _merge_queue.put((event_id, event_ts, result.activity, result.description))
                    log(f"event {event_id} -> {result.activity}: {result.description[:60]}")
                    _analysis_event_processed.set()
                else:
                    log(f"event {event_id} stale; skip merge")
            else:
                repo = EventRepo(conn)
                if repo.transition(event_id, EventStatus.PROCESSING, EventStatus.FAILED):
                    log(f"event {event_id} -> failed")
                    _analysis_event_processed.set()
                else:
                    log(f"event {event_id} stale failure")
        except queue.Empty:
            continue
        except Exception as e:
            log(f"worker {worker_id} error: {e}")
    log(f"worker {worker_id} stopped")


def _summary_worker(today: str):
    try:
        conn = _connect()
        generate_daily_summary(conn, today)
        conn.close()
    except Exception as e:
        log(f"summary worker error: {e}")


def _periodic_summary_worker(period: str) -> None:
    try:
        conn = _connect()
        from .periodic_summarizer import generate_periodic_summary
        result = generate_periodic_summary(conn, period)
        if result:
            log(f"{period} summary generated: {result.summary[:60]}")
        else:
            log(f"{period} summary skipped (no data)")
        conn.close()
    except Exception as e:
        log(f"{period} summary error: {e}")


def _summary_job_worker(date_str: str) -> None:
    conn = _connect()
    try:
        result = generate_daily_summary(conn, date_str)
        if result is None:
            conn.execute(
                "UPDATE summary_jobs SET status='failed', completed_at=datetime('now'), "
                "error='no events to summarize' WHERE date=?",
                (date_str,),
            )
        else:
            conn.execute(
                "UPDATE summary_jobs SET status='done', completed_at=datetime('now') "
                "WHERE date=?",
                (date_str,),
            )
        conn.commit()
    except Exception as e:
        try:
            conn.execute(
                "UPDATE summary_jobs SET status='failed', completed_at=datetime('now'), "
                "error=? WHERE date=?",
                (str(e)[:500], date_str),
            )
            conn.commit()
        except Exception:
            pass
        log(f"summary job for {date_str} failed: {e}")
    finally:
        conn.close()


def _extend_active_activity(conn: sqlite3.Connection) -> None:
    """Extend the most recent activity's end_ts to now if stale.

    When capture produces no new events (static screen), no merge happens
    and the activity end_ts stops updating. This function is called
    periodically (every CAPTURE_INTERVAL seconds) to keep the active
    session's end_ts current.
    """
    cur = conn.execute(
        "SELECT id, start_ts, end_ts FROM activities ORDER BY id DESC LIMIT 1"
    )
    row = cur.fetchone()
    if not row or not row[2]:
        return

    activity_id, start_ts, end_ts = row[0], row[1], row[2]
    end_dt = datetime.strptime(end_ts[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    now_dt = datetime.now(timezone.utc)

    if (now_dt - end_dt).total_seconds() < CAPTURE_INTERVAL:
        return

    start_dt = datetime.strptime(start_ts[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    new_duration = (now_dt - start_dt).total_seconds()
    now_str = now_dt.strftime("%Y-%m-%dT%H:%M:%S.%f")

    conn.execute(
        "UPDATE activities SET end_ts=?, duration_s=? WHERE id=?",
        (now_str, new_duration, activity_id),
    )
    conn.commit()


_embed_check_tick = 0


def _embed_pending(conn: sqlite3.Connection) -> None:
    """Generate embeddings for activities that don't have one yet.

    Processes at most 3 per call to avoid blocking the poll loop.
    The model is loaded lazily on the first call.
    """
    global _embed_check_tick
    ti = time.monotonic()

    try:
        cur = conn.execute(
            "SELECT a.id, a.activity, a.description FROM activities a "
            "LEFT JOIN activity_embeddings e ON e.activity_id = a.id "
            "WHERE e.activity_id IS NULL LIMIT 3"
        )
        rows = cur.fetchall()
        if not rows:
            return

        from shared.memory.embedding import encode, serialize
        from shared.memory.vector_index import add as index_add, ensure_loaded

        ensure_loaded(conn)
        count = 0
        for r in rows:
            text = f"{r[1]}: {r[2]}"
            vec = encode(text)
            conn.execute(
                "INSERT OR IGNORE INTO activity_embeddings (activity_id, embedding, model) "
                "VALUES (?, ?, ?)",
                (r[0], serialize(vec), 'bge-small-zh-v1.5'),
            )
            index_add(r[0], vec)
            count += 1
        conn.commit()
        lat = int((time.monotonic() - ti) * 1000)
        log(f"embed generated={count} model=bge-small-zh-v1.5 dim=512 latency={lat}ms")
    except Exception as e:
        log(f"embed error: {e}")


def _stop_workers() -> int:
    """Send sentinel to all worker queues to stop them. Returns count."""
    count = 0
    while not _analysis_queue.empty():
        try:
            _analysis_queue.get_nowait()
        except queue.Empty:
            break
    for _ in range(WORKER_COUNT * 2):
        _analysis_queue.put(None)
        count += 1
    return count


def main() -> None:
    global _LAST_WEEKLY_DATE, _LAST_MONTHLY_DATE, _embed_check_tick
    log("starting")
    conn = _connect()
    ensure_tables(conn)

    EventRepo(conn).reset_to_pending({EventStatus.PROCESSING, EventStatus.ANALYZED})

    aggregator = ActivityAggregator(conn)

    sh, sm = _read_summary_time(conn)
    tbl_count = conn.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table'"
    ).fetchone()[0]
    log(f"startup schema_tables={tbl_count} workers={WORKER_COUNT} poll_interval={POLL_INTERVAL}s summary_scheduled={sh:02d}:{sm:02d} UTC")

    workers = []
    for i in range(WORKER_COUNT):
        t = threading.Thread(target=_analysis_worker, args=(i,), daemon=True)
        t.start()
        workers.append(t)
    log(f"started {WORKER_COUNT} analysis workers")

    _last_extend = 0.0
    _tick = 0
    while True:
        _tick += 1
        try:
            cur = conn.execute(
                "SELECT id, screenshot, ts FROM events WHERE status='pending' LIMIT 10"
            )
            pending = cur.fetchall()
            for event_id, screenshot, event_ts in pending:
                if EventRepo(conn).transition(event_id, EventStatus.PENDING, EventStatus.PROCESSING):
                    _analysis_queue.put((event_id, screenshot, event_ts))

            pending_merges = []
            while True:
                try:
                    pending_merges.append(_merge_queue.get_nowait())
                except queue.Empty:
                    break
            if pending_merges:
                pending_merges.sort(key=lambda x: x[1])
                for event_id, event_ts, activity, description in pending_merges:
                    aggregator.merge(event_id, activity, description, event_ts)
                    EventRepo(conn).transition(event_id, EventStatus.ANALYZED, EventStatus.DONE)
                conn.commit()

            if not pending and not pending_merges and time.monotonic() - _last_extend > CAPTURE_INTERVAL:
                _extend_active_activity(conn)
                _last_extend = time.monotonic()

            _embed_check_tick += 1
            if _embed_check_tick % 3 == 0:
                _embed_pending(conn)

            if _should_generate_summary(conn):
                today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
                log(f"triggering daily summary for {today}")
                t = threading.Thread(target=_summary_worker, args=(today,), daemon=True)
                t.start()

            # Phase 4: periodic summary trigger
            now_dt = datetime.now(timezone.utc)
            today_str = now_dt.strftime("%Y-%m-%d")
            if now_dt.weekday() == 0 and now_dt.hour == 1 and today_str != _LAST_WEEKLY_DATE:
                _LAST_WEEKLY_DATE = today_str
                log("triggering weekly summary")
                t = threading.Thread(target=_periodic_summary_worker, args=("weekly",), daemon=True)
                t.start()
            if now_dt.day == 1 and now_dt.hour == 2 and today_str != _LAST_MONTHLY_DATE:
                _LAST_MONTHLY_DATE = today_str
                log("triggering monthly summary")
                t = threading.Thread(target=_periodic_summary_worker, args=("monthly",), daemon=True)
                t.start()

            cur2 = conn.execute(
                "SELECT date FROM summary_jobs WHERE status='pending' "
                "ORDER BY requested_at LIMIT 1"
            )
            job = cur2.fetchone()
            if job:
                job_date = job[0]
                cur3 = conn.execute(
                    "UPDATE summary_jobs SET status='running', started_at=datetime('now') "
                    "WHERE date=? AND status='pending'",
                    (job_date,),
                )
                if cur3.rowcount > 0:
                    conn.commit()
                    t = threading.Thread(
                        target=_summary_job_worker, args=(job_date,), daemon=True
                    )
                    t.start()
                    log(f"claimed summary job for {job_date}")
        except Exception as e:
            log(f"error: {e}")

        time.sleep(POLL_INTERVAL)

if __name__ == "__main__":
    main()
