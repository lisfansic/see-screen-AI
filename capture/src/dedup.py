from __future__ import annotations

import io
import json
from typing import Any

import numpy as np
from PIL import Image

from .embedding import MobileCLIPEmbedder


def phash(image: Image.Image) -> str:
    gray = image.convert("L").resize((32, 32), Image.LANCZOS)
    pixels = np.array(gray, dtype=np.float64)
    dct = np.empty_like(pixels)
    try:
        from scipy.fftpack import dctn
        dct = dctn(pixels)
    except ImportError:
        dct = pixels
    dct_low = dct[:8, :8]
    med = np.median(dct_low)
    bits = (dct_low > med).flatten()
    hex_str = "".join(str(int(b)) for b in bits)
    return hex_str


def hamming_distance(a: str, b: str) -> int:
    return sum(1 for x, y in zip(a, b) if x != y)


def histogram(image: Image.Image) -> list[float]:
    hist = image.histogram()
    total = sum(hist)
    return [h / total for h in hist]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    arr_a = np.array(a, dtype=np.float64)
    arr_b = np.array(b, dtype=np.float64)
    return float(np.dot(arr_a, arr_b) / (np.linalg.norm(arr_a) * np.linalg.norm(arr_b) + 1e-8))


class DedupResult:
    def __init__(self, is_new: bool, phash_val: str, phash_dist: int | None,
                 hist_val: list[float], hist_sim: float | None,
                 embed_val: list[float], embed_sim: float | None):
        self.is_new = is_new
        self.phash_val = phash_val
        self.phash_dist = phash_dist
        self.hist_val = hist_val
        self.hist_sim = hist_sim
        self.embed_val = embed_val
        self.embed_sim = embed_sim


class DedupPipeline:
    def __init__(self, phash_threshold: int = 8, hist_threshold: float = 0.95, semantic_threshold: float = 0.92):
        self.phash_threshold = phash_threshold
        self.hist_threshold = hist_threshold
        self.semantic_threshold = semantic_threshold
        self.embedder = MobileCLIPEmbedder.get_instance()
        self._last_phash: str = ""
        self._last_hist: list[float] = []
        self._last_embed: list[float] = []

    def check(self, image: Image.Image) -> DedupResult:
        ph = phash(image)
        ph_dist = hamming_distance(ph, self._last_phash) if self._last_phash else None
        if ph_dist is not None and ph_dist <= self.phash_threshold:
            return DedupResult(False, ph, ph_dist, [], None, [], None)

        hist = histogram(image)
        hist_sim = cosine_similarity(hist, self._last_hist) if self._last_hist else None
        if hist_sim is not None and hist_sim >= self.hist_threshold:
            self._last_phash = ph
            self._last_hist = hist
            return DedupResult(False, ph, ph_dist, hist, hist_sim, [], None)

        embed = self.embedder.encode(image)
        embed_sim = cosine_similarity(embed, self._last_embed) if self._last_embed else None
        if embed_sim is not None and embed_sim >= self.semantic_threshold:
            self._last_phash = ph
            self._last_hist = hist
            self._last_embed = embed
            return DedupResult(False, ph, ph_dist, hist, hist_sim, embed, embed_sim)

        self._last_phash = ph
        self._last_hist = hist
        self._last_embed = embed
        return DedupResult(True, ph, ph_dist, hist, hist_sim, embed, embed_sim)
