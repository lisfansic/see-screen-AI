from __future__ import annotations

import os
from typing import Optional

import numpy as np

_INDEX: Optional = None
_INDEX_PATH: str = os.getenv(
    "VECTOR_INDEX_PATH",
    os.path.join(os.getenv("DATA_DIR", "/data"), "models/activity_embeddings.faiss"),
)
_EMPTY = False


def ensure_loaded(conn) -> None:
    """Load index from file, or rebuild from SQLite activity_embeddings."""
    global _INDEX, _EMPTY
    if _INDEX is not None:
        return

    import faiss

    if os.path.isfile(_INDEX_PATH):
        _INDEX = faiss.read_index(_INDEX_PATH)
        return

    _rebuild_from_db(conn)


def _rebuild_from_db(conn) -> None:
    """Rebuild the index from SQLite activity_embeddings table."""
    global _INDEX, _EMPTY

    import faiss
    from .embedding import deserialize

    rows = conn.execute(
        "SELECT activity_id, embedding FROM activity_embeddings"
    ).fetchall()

    base = faiss.IndexFlatIP(512)
    _INDEX = faiss.IndexIDMap(base)

    if not rows:
        _EMPTY = True
        return

    vecs = np.array([deserialize(r[1]) for r in rows], dtype=np.float32)
    faiss.normalize_L2(vecs)
    ids = np.array([r[0] for r in rows], dtype=np.int64)
    _INDEX.add_with_ids(vecs, ids)
    faiss.write_index(_INDEX, _INDEX_PATH)


def add(activity_id: int, embedding: list[float]) -> None:
    """Add a single vector to the index and persist.

    Caller must ensure ensure_loaded() was called first.
    """
    global _EMPTY
    _EMPTY = False

    import faiss

    vec = np.array([embedding], dtype=np.float32)
    faiss.normalize_L2(vec)
    _INDEX.add_with_ids(vec, np.array([activity_id], dtype=np.int64))
    faiss.write_index(_INDEX, _INDEX_PATH)


def search(
    query_vec: list[float], top_k: int = 5
) -> list[tuple[int, float]]:
    """Search the index and return [(activity_id, score), ...]."""
    if _INDEX is None or _EMPTY:
        return []

    import faiss

    vec = np.array([query_vec], dtype=np.float32)
    faiss.normalize_L2(vec)
    distances, ids = _INDEX.search(vec, top_k)

    results = []
    for i in range(len(ids[0])):
        if ids[0][i] == -1:
            break
        results.append((int(ids[0][i]), float(distances[0][i])))
    return results
