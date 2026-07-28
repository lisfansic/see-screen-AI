"""SQLite 并发和工作线程压力测试"""
from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

from shared.db.schema import apply_schema


class TestDBConcurrency:
    """SQLite WAL 模式下的多连接并发读写"""

    def setup_method(self):
        self.db_path = "/tmp/eval_concurrency_test.db"
        conn = sqlite3.connect(self.db_path)
        apply_schema(conn)
        conn.close()

    def teardown_method(self):
        import os
        try:
            os.remove(self.db_path)
        except OSError:
            pass

    def _writer(self, n: int, results: list):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        t0 = time.monotonic()
        for i in range(n):
            conn.execute(
                "INSERT INTO events (ts, screenshot, status) VALUES (?, ?, 'pending')",
                (f"2026-07-16T{i:06d}", f"shot_{i}.png"),
            )
        conn.commit()
        results.append(time.monotonic() - t0)
        conn.close()

    def _reader(self, results: list):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        t0 = time.monotonic()
        for _ in range(100):
            conn.execute("SELECT COUNT(*) FROM events").fetchone()
        results.append(time.monotonic() - t0)
        conn.close()

    def test_writer_1000_rows(self):
        """单线程写入 1000 条事件"""
        results = []
        self._writer(1000, results)
        print(f"\n[stress] writer_1000_rows latency={results[0]:.3f}s")
        assert results[0] < 2.0, f"too slow: {results[0]:.3f}s"

    def test_concurrent_3_readers(self):
        """3 线程并发读取"""
        import os
        # 先写入 500 行数据
        w_results = []
        self._writer(500, w_results)
        t0 = time.monotonic()
        threads = [threading.Thread(target=self._reader, args=([],)) for _ in range(3)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        elapsed = time.monotonic() - t0
        print(f"\n[stress] concurrent_3_readers elapsed={elapsed:.3f}s")
        assert elapsed < 3.0, f"too slow: {elapsed:.3f}s"

    def test_concurrent_1w1r(self):
        """1 写 1 读同时进行"""
        import os
        # 先写入 200 行
        self._writer(200, [])
        r_results = []
        w_results = []
        w = threading.Thread(target=self._writer, args=(200, w_results))
        r = threading.Thread(target=self._reader, args=(r_results,))
        t0 = time.monotonic()
        w.start(); r.start()
        w.join(); r.join()
        elapsed = time.monotonic() - t0
        print(f"\n[stress] concurrent_1w1r elapsed={elapsed:.3f}s")
        assert elapsed < 5.0, f"too slow: {elapsed:.3f}s"
