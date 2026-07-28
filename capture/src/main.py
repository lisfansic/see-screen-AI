from __future__ import annotations

import json
import os
import sqlite3
import sys
import time

from datetime import datetime, timezone

from .dedup import DedupPipeline
from .screen import ScreenGrabber

from shared.db.schema import apply_schema


DATA_DIR = os.getenv("DATA_DIR", "/data")
CAPTURE_INTERVAL = int(os.getenv("CAPTURE_INTERVAL", "5"))
PHASH_THRESHOLD = int(os.getenv("PHASH_THRESHOLD", "8"))
HIST_THRESHOLD = float(os.getenv("HIST_THRESHOLD", "0.95"))
SEMANTIC_THRESHOLD = float(os.getenv("SEMANTIC_THRESHOLD", "0.92"))


def log(msg: str) -> None:
    print(f"[capture] {msg}", file=sys.stderr, flush=True)


def main() -> None:
    log("starting")
    os.makedirs(os.path.join(DATA_DIR, "screenshots"), exist_ok=True)
    conn = sqlite3.connect(os.path.join(DATA_DIR, "see-screen.db"))
    conn.execute("PRAGMA journal_mode=WAL;")
    apply_schema(conn)

    try:
        grabber = ScreenGrabber()
        log(f"screen grabber ready")
    except Exception as e:
        log(f"screen grabber init failed: {e}")
        grabber = None

    dedup = DedupPipeline(
        phash_threshold=PHASH_THRESHOLD,
        hist_threshold=HIST_THRESHOLD,
        semantic_threshold=SEMANTIC_THRESHOLD,
    )
    log(f"dedup pipeline ready, interval={CAPTURE_INTERVAL}s")

    while True:
        try:
            if grabber is None:
                raise RuntimeError("screen grabber not initialized")
            img = grabber.grab()
            result = dedup.check(img)

            if result.is_new:
                ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")
                screenshot_path = f"screenshots/{ts}.png"
                full_path = os.path.join(DATA_DIR, screenshot_path)
                img.save(full_path, "PNG")

                conn.execute(
                    "INSERT INTO events (ts, screenshot, phash, phash_dist, hist, hist_sim, embed, embed_sim, status) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending')",
                    (
                        ts,
                        screenshot_path,
                        result.phash_val,
                        result.phash_dist,
                        json.dumps(result.hist_val) if result.hist_val else "",
                        result.hist_sim,
                        json.dumps(result.embed_val) if result.embed_val else "",
                        result.embed_sim,
                    ),
                )
                conn.commit()
        except Exception as e:
            log(f"error: {e}")

        time.sleep(CAPTURE_INTERVAL)

if __name__ == "__main__":
    main()
