"""Faiss 向量搜索 + 语义搜索集成基准测试"""
from __future__ import annotations

import faiss
import numpy as np

_DIM = 512


def _build_fake_index(n: int = 1000):
    """构建纯内存 Faiss 索引（不涉及磁盘和 SQLite。用于延迟基准。）"""
    base = faiss.IndexFlatIP(_DIM)
    idx = faiss.IndexIDMap(base)
    vecs = np.random.rand(n, _DIM).astype(np.float32)
    faiss.normalize_L2(vecs)
    ids = np.arange(n, dtype=np.int64)
    idx.add_with_ids(vecs, ids)
    return idx


class TestFaissBenchmark:
    """Faiss 搜索引擎隔离基准（不依赖 SQLite）"""

    def test_faiss_search_1k(self, benchmark):
        """搜索 1k 向量"""
        idx = _build_fake_index(1000)
        q = np.random.rand(1, _DIM).astype(np.float32)
        faiss.normalize_L2(q)
        benchmark(idx.search, q, 5)

    def test_faiss_search_10k(self, benchmark):
        """搜索 10k 向量"""
        idx = _build_fake_index(10000)
        q = np.random.rand(1, _DIM).astype(np.float32)
        faiss.normalize_L2(q)
        benchmark(idx.search, q, 5)

    def test_faiss_add_single(self, benchmark):
        """新增单条向量"""
        idx = _build_fake_index(100)
        v = np.random.rand(1, _DIM).astype(np.float32)
        faiss.normalize_L2(v)
        benchmark(idx.add_with_ids, v, np.array([9999], dtype=np.int64))

    def test_faiss_add_batch(self, benchmark):
        """批量新增 100 条"""
        vs = np.random.rand(100, _DIM).astype(np.float32)
        faiss.normalize_L2(vs)
        ids = np.arange(1000, 1100, dtype=np.int64)

        def _run():
            idx = _build_fake_index(100)
            idx.add_with_ids(vs, ids)

        benchmark(_run)
