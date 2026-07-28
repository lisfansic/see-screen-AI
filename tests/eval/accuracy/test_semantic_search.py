"""语义搜索召回率评估 — 自包含测试环境

在 setup_method 中创建临时 SQLite 数据库，灌入测试活动 + 干扰活动，
用真实 BGE 模型计算 embedding，重建 Faiss index，然后跑 semantic_search。
"""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from pathlib import Path

from shared.db.schema import apply_schema

_DATA = Path(__file__).parent.parent / "data" / "search_cases.json"


def _load_cases():
    if not _DATA.exists():
        return []
    with open(_DATA) as f:
        return json.load(f)


def _bge_available() -> bool:
    """Check if BGE model files exist without triggering model load."""
    from shared.memory.embedding import _resolve_model_path
    model_dir = _resolve_model_path()
    return (
        os.path.isfile(os.path.join(model_dir, "model_fp16.onnx"))
        and os.path.isfile(os.path.join(model_dir, "tokenizer.json"))
    )


def _make_distractors() -> list[tuple[str, str]]:
    """12 条干扰活动（语义上不匹配查询的关键词）。"""
    return [
        ("idle", "午休睡觉"),
        ("idle", "喝水休息"),
        ("other", "整理工位"),
        ("other", "刷手机"),
        ("other", "填写报销单"),
        ("other", "收拾背包准备下班"),
        ("browsing", "收发工作邮件"),
        ("browsing", "回复即时消息"),
        ("meeting", "和同事闲聊"),
        ("reading", "参加技术培训"),
        ("other", "整理文档归档"),
        ("other", "计划明天的工作安排"),
    ]


class TestSemanticSearchAccuracy:
    """评估语义搜索的 Recall@K，使用自建测试数据库"""

    CASES = _load_cases()

    @classmethod
    def setup_class(cls):
        cls._bge_ok = _bge_available()

    def setup_method(self):
        if not self.CASES or not self._bge_ok:
            return

        self.tmpdir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.tmpdir, "test.db")
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        apply_schema(self.conn)

        # ---------- monkeypatch ----------
        import shared.memory.retrieval as _retrieval
        self._orig_conn_fn = _retrieval._conn
        _retrieval._conn = lambda: self.conn

        import shared.memory.vector_index as _vi
        self._orig_index_path = _vi._INDEX_PATH
        self._orig_index = _vi._INDEX
        self._orig_empty = _vi._EMPTY
        _vi._INDEX = None
        _vi._EMPTY = False
        _vi._INDEX_PATH = os.path.join(self.tmpdir, "test_index.faiss")

        # ---------- seed activities ----------
        from shared.memory.embedding import encode, serialize

        for i, case in enumerate(self.CASES):
            desc = case.get("expected_desc", case["query"])
            hour = 8 + i // 10
            minute = i % 60
            start_ts = f"2026-07-16T{hour:02d}:{minute:02d}:00"
            end_min = minute + 30
            end_ts = f"2026-07-16T{hour:02d}:{end_min:02d}:00"
            cur = self.conn.execute(
                "INSERT INTO activities (start_ts, end_ts, activity, description, duration_s) "
                "VALUES (?, ?, ?, ?, ?)",
                (start_ts, end_ts, case["expected_activity"], desc, 1800),
            )
            aid = cur.lastrowid
            vec = encode(desc)
            self.conn.execute(
                "INSERT INTO activity_embeddings (activity_id, embedding, model) "
                "VALUES (?, ?, 'bge-small-zh-v1.5')",
                (aid, serialize(vec)),
            )

        # ---------- seed distractors ----------
        for i, (act, desc) in enumerate(_make_distractors()):
            start_ts = f"2026-07-16T12:{i + 30:02d}:00"
            end_ts = f"2026-07-16T12:{i + 30 + 15:02d}:00"
            cur = self.conn.execute(
                "INSERT INTO activities (start_ts, end_ts, activity, description, duration_s) "
                "VALUES (?, ?, ?, ?, ?)",
                (start_ts, end_ts, act, desc, 600),
            )
            aid = cur.lastrowid
            vec = encode(desc)
            self.conn.execute(
                "INSERT INTO activity_embeddings (activity_id, embedding, model) "
                "VALUES (?, ?, 'bge-small-zh-v1.5')",
                (aid, serialize(vec)),
            )

        self.conn.commit()

    def teardown_method(self):
        import shared.memory.retrieval as _retrieval
        _retrieval._conn = self._orig_conn_fn

        import shared.memory.vector_index as _vi
        _vi._INDEX = self._orig_index
        _vi._EMPTY = self._orig_empty
        _vi._INDEX_PATH = self._orig_index_path

        if hasattr(self, "conn") and self.conn:
            self.conn.close()
        if hasattr(self, "tmpdir") and self.tmpdir:
            import shutil
            shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_semantic_search_recall_at_3(self):
        """Recall@3: 查询是否在前 3 条结果中找到期望活动"""
        if not self.CASES:
            return
        if not self._bge_ok:
            print("  [skip] BGE model not available")
            return

        from shared.memory.retrieval import semantic_search

        hits = 0
        total = len(self.CASES)
        per_type = {}

        for case in self.CASES:
            q = case["query"]
            expected = case["expected_activity"]

            result = semantic_search(q, top_k=3)
            if result:
                items = json.loads(result)
                found = any(it.get("activity") == expected for it in items)
            else:
                found = False

            if found:
                hits += 1
            per_type.setdefault(expected, {"hits": 0, "total": 0})
            per_type[expected]["total"] += 1
            if found:
                per_type[expected]["hits"] += 1

        recall = hits / total if total else 0
        print(f"\n[accuracy] semantic_search recall@3={recall:.3f} ({hits}/{total})")

        for act, v in sorted(per_type.items()):
            r = v["hits"] / v["total"] if v["total"] else 0
            print(f"[accuracy]   {act:>12s}  recall@{v['total']}={r:.3f} ({v['hits']}/{v['total']})")

        assert recall > 0.5, f"recall@3 too low: {recall}"
