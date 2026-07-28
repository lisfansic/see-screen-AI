from __future__ import annotations

import os
import sqlite3
import tempfile
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from PIL import Image

from capture.src.dedup import DedupResult
from capture.src.main import main


def _make_image(seed: int = 0) -> Image.Image:
    rng = np.random.RandomState(seed)
    arr = (rng.rand(64, 64, 3) * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


class TestDatabaseInit:
    def test_creates_schema_and_dirs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch("capture.src.main.DATA_DIR", tmpdir):
                with patch("capture.src.main.time.sleep", side_effect=KeyboardInterrupt):
                    with pytest.raises(KeyboardInterrupt):
                        main()

            db_path = os.path.join(tmpdir, "see-screen.db")
            assert os.path.exists(db_path)

            conn = sqlite3.connect(db_path)
            tables = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='events'"
            ).fetchall()
            assert len(tables) == 1

            cols = {row[1] for row in conn.execute("PRAGMA table_info(events)")}
            expected = {
                "id", "ts", "screenshot", "phash", "phash_dist",
                "hist", "hist_sim", "embed", "embed_sim",
                "status", "created_at",
            }
            assert cols.issuperset(expected)

            idx = {row[1] for row in conn.execute("PRAGMA index_list(events)")}
            assert "idx_events_ts" in idx
            assert "idx_events_status" in idx
            conn.close()

            assert os.path.isdir(os.path.join(tmpdir, "screenshots"))


class TestMainLoop:
    def test_new_frame_inserts_event_and_saves_screenshot(self):
        img = _make_image(42)
        result = DedupResult(
            is_new=True,
            phash_val="a" * 64,
            phash_dist=None,
            hist_val=[0.1, 0.2],
            hist_sim=None,
            embed_val=[0.3, 0.4],
            embed_sim=None,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            with patch("capture.src.main.DATA_DIR", tmpdir), \
                 patch("capture.src.main.time.sleep", side_effect=KeyboardInterrupt), \
                 patch("capture.src.main.ScreenGrabber") as mock_grabber_cls, \
                 patch("capture.src.main.DedupPipeline") as mock_dedup_cls:

                mock_grabber = MagicMock()
                mock_grabber.grab.return_value = img
                mock_grabber_cls.return_value = mock_grabber

                mock_dedup = MagicMock()
                mock_dedup.check.return_value = result
                mock_dedup_cls.return_value = mock_dedup

                with pytest.raises(KeyboardInterrupt):
                    main()

            db_path = os.path.join(tmpdir, "see-screen.db")
            conn = sqlite3.connect(db_path)
            rows = conn.execute("SELECT * FROM events").fetchall()
            assert len(rows) == 1

            row = rows[0]
            assert row[0] == 1          # id
            assert row[3] == "a" * 64   # phash
            assert row[4] is None       # phash_dist
            assert row[6] is None       # hist_sim
            assert row[8] is None       # embed_sim
            assert row[9] == "pending"  # status
            assert row[5] == "[0.1, 0.2]"  # hist (json-serialized)
            conn.close()

            screenshot_rel = row[2]  # screenshot path relative to DATA_DIR
            screenshot_abs = os.path.join(tmpdir, screenshot_rel)
            assert os.path.exists(screenshot_abs)

            saved = Image.open(screenshot_abs)
            assert list(saved.getdata()) == list(img.getdata())

    def test_duplicate_frame_skips_event(self):
        img = _make_image(42)
        result = DedupResult(
            is_new=False,
            phash_val="a" * 64,
            phash_dist=0,
            hist_val=[0.1, 0.2],
            hist_sim=0.99,
            embed_val=[0.3, 0.4],
            embed_sim=0.98,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            with patch("capture.src.main.DATA_DIR", tmpdir), \
                 patch("capture.src.main.time.sleep", side_effect=KeyboardInterrupt), \
                 patch("capture.src.main.ScreenGrabber") as mock_grabber_cls, \
                 patch("capture.src.main.DedupPipeline") as mock_dedup_cls:

                mock_grabber = MagicMock()
                mock_grabber.grab.return_value = img
                mock_grabber_cls.return_value = mock_grabber

                mock_dedup = MagicMock()
                mock_dedup.check.return_value = result
                mock_dedup_cls.return_value = mock_dedup

                with pytest.raises(KeyboardInterrupt):
                    main()

            db_path = os.path.join(tmpdir, "see-screen.db")
            conn = sqlite3.connect(db_path)
            rows = conn.execute("SELECT * FROM events").fetchall()
            assert len(rows) == 0
            conn.close()

            screenshots_dir = os.path.join(tmpdir, "screenshots")
            assert os.path.isdir(screenshots_dir)
            assert len(os.listdir(screenshots_dir)) == 0
