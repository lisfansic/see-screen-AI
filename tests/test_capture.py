from __future__ import annotations

from typing import List
from unittest.mock import patch, MagicMock

import numpy as np
import pytest
from PIL import Image

from capture.src.models import EventCreate, Event, SQL_CREATE_EVENTS
from capture.src.screen import ScreenGrabber
from capture.src.dedup import (
    phash,
    hamming_distance,
    histogram,
    cosine_similarity,
    DedupPipeline,
    DedupResult,
)


def _make_image(seed: int, size: tuple = (64, 64)) -> Image.Image:
    rng = np.random.RandomState(seed)
    arr = (rng.rand(size[0], size[1], 3) * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


# --- Models ---

class TestEventCreate:
    def test_defaults(self):
        e = EventCreate(screenshot="data:image/png;base64,abc")
        assert e.screenshot == "data:image/png;base64,abc"
        assert e.phash == ""
        assert e.phash_dist is None
        assert e.hist == ""
        assert e.hist_sim is None
        assert e.embed == ""
        assert e.embed_sim is None

    def test_all_fields(self):
        e = EventCreate(
            screenshot="ss1",
            phash="abc123",
            phash_dist=5,
            hist="[0.1]",
            hist_sim=0.96,
            embed="[0.2,0.3]",
            embed_sim=0.93,
        )
        assert e.phash_dist == 5
        assert e.hist_sim == 0.96
        assert e.embed_sim == 0.93


class TestEvent:
    def test_full_event(self):
        e = Event(
            id=1, ts="2024-01-01T00:00:00", screenshot="ss1",
            phash="abc", phash_dist=None, hist="[]", hist_sim=None,
            embed="[]", embed_sim=None, status="pending",
            activity=None, description=None, window_title=None, content=None,
        )
        assert e.id == 1
        assert e.status == "pending"
        assert e.phash_dist is None

    def test_with_optional_fields(self):
        e = Event(
            id=2, ts="2024-01-01T00:00:01", screenshot="ss2",
            phash="def", phash_dist=3, hist="[0.5]", hist_sim=0.97,
            embed="[0.1]", embed_sim=0.94, status="analyzed",
            activity="coding", description="writing tests",
            window_title="terminal", content="some content",
        )
        assert e.activity == "coding"
        assert e.window_title == "terminal"


class TestSQLSchema:
    def test_contains_create_table(self):
        assert "CREATE TABLE IF NOT EXISTS events" in SQL_CREATE_EVENTS

    def test_contains_indexes(self):
        assert "idx_events_ts" in SQL_CREATE_EVENTS
        assert "idx_events_status" in SQL_CREATE_EVENTS

    def test_has_required_columns(self):
        for col in ["id", "ts", "screenshot", "phash", "hist", "embed", "status"]:
            assert col in SQL_CREATE_EVENTS


# --- ScreenGrabber ---

class TestScreenGrabber:
    def test_no_mss_backend(self, monkeypatch):
        import capture.src.screen as screen_mod
        monkeypatch.setattr(screen_mod, "_MSS_AVAILABLE", False)
        grabber = ScreenGrabber()
        assert grabber._mss is None
        with pytest.raises(RuntimeError, match="No screen capture backend"):
            grabber.grab()

    def test_with_mss_backend(self):
        import capture.src.screen as screen_mod
        screen_mod._MSS_AVAILABLE = True
        screen_mod.mss = MagicMock()
        mock_mss = MagicMock()
        screen_mod.mss.mss.return_value = mock_mss
        mock_monitor = {"left": 0, "top": 0, "width": 100, "height": 100}
        mock_mss.monitors = [mock_monitor, mock_monitor]
        mock_sct = MagicMock()
        mock_sct.size = (100, 100)
        mock_sct.rgb = b"\xff\x00\x00" * 10000
        mock_mss.grab.return_value = mock_sct
        grabber = screen_mod.ScreenGrabber()
        img = grabber.grab()
        assert isinstance(img, Image.Image)
        assert img.size == (100, 100)
        screen_mod._MSS_AVAILABLE = False
        del screen_mod.mss


# --- phash ---

class TestPhash:
    def test_phash_returns_string(self):
        img = Image.new("RGB", (64, 64), color="red")
        result = phash(img)
        assert isinstance(result, str)
        assert len(result) == 64

    def test_phash_deterministic(self):
        img = _make_image(42)
        assert phash(img) == phash(img)

    def test_different_images_different_hashes(self):
        assert phash(_make_image(1)) != phash(_make_image(999))


# --- hamming_distance ---

class TestHammingDistance:
    def test_identical(self):
        assert hamming_distance("1010", "1010") == 0

    def test_all_different(self):
        assert hamming_distance("0000", "1111") == 4

    def test_some_different(self):
        assert hamming_distance("1010", "1110") == 1

    def test_empty_strings(self):
        assert hamming_distance("", "") == 0


# --- histogram ---

class TestHistogram:
    def test_histogram_length(self):
        img = Image.new("RGB", (10, 10), color="red")
        h = histogram(img)
        assert len(h) == 768

    def test_histogram_sums_to_one(self):
        img = Image.new("RGB", (100, 100), color="green")
        h = histogram(img)
        assert abs(sum(h) - 1.0) < 1e-6

    def test_histogram_deterministic(self):
        img = Image.new("RGB", (32, 32), color="white")
        assert histogram(img) == histogram(img)


# --- cosine_similarity ---

class TestCosineSimilarity:
    def test_identical_vectors(self):
        assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)

    def test_orthogonal_vectors(self):
        sim = cosine_similarity([1.0, 0.0], [0.0, 1.0])
        assert sim == pytest.approx(0.0, abs=1e-8)

    def test_opposite_vectors(self):
        sim = cosine_similarity([1.0, 0.0], [-1.0, 0.0])
        assert sim == pytest.approx(-1.0)

    def test_zero_vectors(self):
        sim = cosine_similarity([0.0, 0.0], [1.0, 0.0])
        assert sim == pytest.approx(0.0, abs=1e-8)


# --- DedupPipeline ---

class TestDedupPipeline:
    @pytest.fixture
    def pipeline(self):
        with patch(
            "capture.src.dedup.MobileCLIPEmbedder.get_instance",
            return_value=MagicMock(encode=lambda img: [0.5] * 256),
        ):
            yield DedupPipeline(semantic_threshold=2.0)

    def test_first_image_is_new(self, pipeline):
        img = _make_image(1)
        result = pipeline.check(img)
        assert result.is_new
        assert result.phash_dist is None
        assert result.hist_sim is None
        assert result.embed_sim is None

    def test_identical_image_phash_dedup(self, pipeline):
        img = _make_image(42)
        pipeline.check(img)
        result = pipeline.check(img)
        assert not result.is_new
        assert result.phash_dist is not None
        assert result.phash_dist <= pipeline.phash_threshold

    def test_similar_histogram_dedup(self, pipeline):
        rng = np.random.RandomState(0)
        arr = (rng.rand(64, 64, 3) * 255).astype(np.uint8)
        img_a = Image.fromarray(arr, "RGB")
        flat = arr.copy().reshape(-1, 3)
        rng.shuffle(flat)
        img_b = Image.fromarray(flat.reshape(64, 64, 3), "RGB")
        pipeline.check(img_a)
        result = pipeline.check(img_b)
        assert not result.is_new
        assert result.hist_sim is not None
        assert result.hist_sim >= pipeline.hist_threshold

    def test_semantic_dedup_on_embedding(self, pipeline):
        with patch(
            "capture.src.dedup.MobileCLIPEmbedder.get_instance",
            return_value=MagicMock(encode=lambda img: [1.0, 0.0, 0.0]),
        ):
            p = DedupPipeline(semantic_threshold=0.92)
            img_a = _make_image(1)
            p.check(img_a)
            img_b = _make_image(999)
            p._last_embed = [0.99, 0.01, 0.0]
            result = p.check(img_b)
            assert not result.is_new
            assert result.embed_sim is not None
            assert result.embed_sim >= p.semantic_threshold

    def test_new_image_after_different_images(self, pipeline):
        img_a = _make_image(1)
        pipeline.check(img_a)
        img_b = _make_image(999)
        result = pipeline.check(img_b)
        assert result.is_new

    def test_phash_dist_none_on_first_call(self, pipeline):
        img = _make_image(1)
        result = pipeline.check(img)
        assert result.phash_dist is None

    def test_hist_sim_none_on_first_call(self, pipeline):
        img = _make_image(1)
        result = pipeline.check(img)
        assert result.hist_sim is None
