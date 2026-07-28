from __future__ import annotations

import hashlib
import math
import os
import sqlite3
import struct
import time

from shared.db.schema import apply_schema


class SemanticCache:
    def __init__(self, db_path: str = "", ttl: int = 300):
        self.ttl = ttl
        db_path = db_path or os.getenv("DATA_DIR", "/data")
        self.conn = sqlite3.connect(os.path.join(db_path, "cache.db"), check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL;")
        apply_schema(self.conn)

    def get(self, task: str, embedding: list[float], threshold: float = 0.98, system_prompt_hash: str = "") -> str | None:
        rows = self.conn.execute(
            "SELECT embedding, response, created_at FROM semantic_cache WHERE cache_key LIKE ?",
            (f"{task}:%:{system_prompt_hash}",),
        ).fetchall()
        if not rows:
            return None
        for row_emb_blob, response, created_at in rows:
            if time.time() - created_at > self.ttl:
                continue
            if not row_emb_blob:
                continue
            n_floats = len(row_emb_blob) // 4
            row_emb = list(struct.unpack(f"{n_floats}f", row_emb_blob))
            sim = self._cosine(embedding, row_emb)
            if sim >= threshold:
                return response
        return None

    def set(self, task: str, embedding: list[float], response: str, model: str, system_prompt_hash: str = "") -> None:
        key = self._make_key(task, hashlib.md5(str(embedding).encode()).hexdigest()[:16], system_prompt_hash)
        emb_bytes = bytes(b for e in embedding for b in self._float_to_bytes(e))
        self.conn.execute(
            "INSERT OR REPLACE INTO semantic_cache VALUES (?, ?, ?, ?, ?)",
            (key, emb_bytes, response, model, time.time()),
        )
        self.conn.commit()

    @staticmethod
    def _make_key(task: str, img_hash: str, system_prompt_hash: str) -> str:
        return f"{task}:{img_hash}:{system_prompt_hash}"

    @staticmethod
    def _cosine(a: list[float], b: list[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(y * y for y in b))
        denom = norm_a * norm_b
        return dot / (denom + 1e-8) if denom > 0 else 0.0

    @staticmethod
    def _float_to_bytes(value: float) -> bytes:
        return struct.pack("f", value)
