"""Phase 5: 全链路端到端评测

模拟半日工作会话，生成合成截图 → 写入 events → Memory 处理 → Web API 查询。
输出量化指标到 [e2e] 标签。

运行环境: web 容器 (bash eval.sh --phases e2e)
"""
from __future__ import annotations

import json
import os
import sqlite3
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

_DATA_DIR = "/data"
_DB_PATH = os.path.join(_DATA_DIR, "see-screen.db")
_SCREENSHOTS_DIR = os.path.join(_DATA_DIR, "screenshots")
_POLL_INTERVAL = 2
_POLL_TIMEOUT = 300  # 5 min: VLM ~3-5s each × 18 events + margin

# ---------------------------------------------------------------------------
# 场景定义: (t_minutes, act, text_lines, bg_rgb, dedup_of_idx)
#   t — 基准时间 09:00 后的偏移分钟
#   dedup_of_idx — 如果非 None，表示这是前一帧的重复（用于测试去重）
# ---------------------------------------------------------------------------
_SCENES: list[dict[str, Any]] = [
    {"t": 0, "act": "coding", "bg": (30, 30, 35),
     "lines": ["VS Code — main.py", "def handle_request():", "    return jsonify(result)"],
     "dedup": None},
    {"t": 1, "act": "coding", "bg": (30, 30, 35),
     "lines": ["VS Code — main.py", "def handle_request():", "    return jsonify(result)"],
     "dedup": 0},
    {"t": 5, "act": "coding", "bg": (30, 30, 35),
     "lines": ["VS Code — test_api.py", "def test_handler():", "    assert resp.status == 200"],
     "dedup": None},
    {"t": 30, "act": "browsing", "bg": (245, 245, 240),
     "lines": ["Chrome — Python 文档", "docs.python.org/3/  |  Python 3.12"],
     "dedup": None},
    {"t": 32, "act": "browsing", "bg": (245, 245, 240),
     "lines": ["Chrome — Python 文档", "docs.python.org/3/  |  Python 3.12"],
     "dedup": 3},
    {"t": 45, "act": "meeting", "bg": (45, 50, 85),
     "lines": ["Zoom — Sprint 评审", "参与人: 前端 / 后端 / PM", "日程: 演示本周功能"],
     "dedup": None},
    {"t": 50, "act": "meeting", "bg": (45, 50, 85),
     "lines": ["Zoom — Sprint 评审", "参与人: 前端 / 后端 / PM", "日程: 演示本周功能"],
     "dedup": 5},
    {"t": 60, "act": "meeting", "bg": (45, 50, 85),
     "lines": ["Zoom — 会议笔记", "Action: 修复 API 鉴权 bug", "Action: 补充测试"],
     "dedup": None},
    {"t": 90, "act": "coding", "bg": (30, 30, 35),
     "lines": ["VS Code — api/auth.py", "def verify_token():", "    return jwt.decode(token)"],
     "dedup": None},
    {"t": 95, "act": "coding", "bg": (30, 30, 35),
     "lines": ["VS Code — api/auth.py", "def verify_token():", "    return jwt.decode(token)"],
     "dedup": 8},
    {"t": 120, "act": "coding", "bg": (20, 20, 25),
     "lines": ["终端 — pdb 调试", "> main.py(42)handle_request()", "(Pdb) print(response)"],
     "dedup": None},
    {"t": 150, "act": "reading", "bg": (250, 245, 235),
     "lines": ["PDF — 系统架构设计 v2", "1.  整体架构概览", "2.  模块间通信协议"],
     "dedup": None},
    {"t": 155, "act": "reading", "bg": (250, 245, 235),
     "lines": ["PDF — 系统架构设计 v2", "1.  整体架构概览", "2.  模块间通信协议"],
     "dedup": 11},
    {"t": 180, "act": "idle", "bg": (10, 10, 15),
     "lines": ["锁屏", "", "按下 Enter 继续"],
     "dedup": None},
    {"t": 240, "act": "coding", "bg": (32, 36, 42),
     "lines": ["VS Code — utils/helpers.js", "function formatDate(d) {", "    return d.toISOString()"],
     "dedup": None},
    {"t": 245, "act": "coding", "bg": (32, 36, 42),
     "lines": ["VS Code — utils/helpers.js", "function formatDate(d) {", "    return d.toISOString()"],
     "dedup": 14},
    {"t": 255, "act": "coding", "bg": (32, 36, 42),
     "lines": ["VS Code — styles.css", ".container {", "    display: flex; gap: 16px;"],
     "dedup": None},
    {"t": 285, "act": "browsing", "bg": (240, 245, 245),
     "lines": ["Chrome — Pull Request #42", "github.com/org/repo/pull/42", "Review: 重构数据库层"],
     "dedup": None},
]


def _make_screenshot(scene: dict, save_dir: str) -> str:
    """用 PIL 生成合成截图，保存到 save_dir，返回绝对路径。"""
    W, H = 800, 500
    img = Image.new("RGB", (W, H), scene["bg"])
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default()
    lines = scene["lines"]
    for i, text in enumerate(lines):
        y = 50 + i * 40
        color = (180, 210, 120) if scene["act"] == "coding" else (200, 200, 200)
        draw.text((40, y), text, fill=color, font=font)
    ts_part = f"{scene['t']:04d}"
    fname = f"e2e_test_{ts_part}.png"
    path = os.path.join(save_dir, fname)
    img.save(path)
    return path


def _get_conn() -> sqlite3.Connection:
    """连接到共享 SQLite 数据库。"""
    conn = sqlite3.connect(_DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=10000")
    return conn


def _ts(minutes_offset: int) -> str:
    """基准时间 09:00 + offset 分钟的 ISO 格式。"""
    base = datetime(2026, 7, 16, 9, 0, 0, tzinfo=timezone.utc)
    dt = base + timedelta(minutes=minutes_offset)
    return dt.isoformat()


def _log(name: str, value):
    print(f"[e2e] {name}={value}")


class TestE2EPipeline:
    """全链路端到端测试：截图 → events → Memory → 查询验证"""

    def setup_method(self):
        self._created_events: list[int] = []
        self._created_screenshots: list[str] = []
        self._timings: dict[str, float] = {}

    def teardown_method(self):
        conn = _get_conn()
        try:
            if self._created_events:
                ids_joined = ",".join(str(i) for i in self._created_events)
                # Find activities created from our events
                act_rows = conn.execute(
                    "SELECT id, event_ids FROM activities WHERE event_ids IS NOT NULL"
                ).fetchall()
                our_act_ids = []
                for a in act_rows:
                    try:
                        eids = json.loads(a["event_ids"])
                    except (json.JSONDecodeError, TypeError):
                        continue
                    if any(e in self._created_events for e in eids):
                        our_act_ids.append(a["id"])
                if our_act_ids:
                    act_ids_joined = ",".join(str(i) for i in our_act_ids)
                    conn.execute(f"DELETE FROM activity_embeddings WHERE activity_id IN ({act_ids_joined})")
                    conn.execute(f"DELETE FROM activities WHERE id IN ({act_ids_joined})")
                conn.execute(f"DELETE FROM events WHERE id IN ({ids_joined})")
                conn.commit()
            for p in self._created_screenshots:
                try:
                    os.remove(p)
                except OSError:
                    pass
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # 子测试 1: 写数据 + 等处理
    # ------------------------------------------------------------------
    def test_1_seed_and_process(self):
        """生成合成截图 → 写入 events → 等待 Memory 处理完成"""
        start = time.monotonic()
        os.makedirs(_SCREENSHOTS_DIR, exist_ok=True)
        conn = _get_conn()
        unique_count = 0
        dedup_count = 0

        try:
            # --- 生成截图并写入 events ---
            for idx, scene in enumerate(_SCENES):
                is_dedup = scene["dedup"] is not None
                shot_path = _make_screenshot(scene, _SCREENSHOTS_DIR)
                self._created_screenshots.append(shot_path)
                rel_path = os.path.relpath(shot_path, _DATA_DIR)

                cur = conn.execute(
                    "INSERT INTO events (ts, screenshot, status, activity, description) "
                    "VALUES (?, ?, 'pending', ?, ?)",
                    (
                        _ts(scene["t"]),
                        rel_path,
                        scene["act"],
                        scene["lines"][0] if scene["lines"] else "",
                    ),
                )
                eid = cur.lastrowid
                if eid is not None:
                    self._created_events.append(eid)
                if is_dedup:
                    dedup_count += 1
                else:
                    unique_count += 1
            conn.commit()
            t_write = time.monotonic()

            _log("events_written", len(self._created_events))
            _log("events_unique", unique_count)
            _log("events_dedup_expected", dedup_count)

            # --- 轮询等待 Memory 处理完成 ---
            poll_start = time.monotonic()
            event_ids_joined = ",".join(str(e) for e in self._created_events)
            while time.monotonic() - poll_start < _POLL_TIMEOUT:
                row = conn.execute(
                    f"SELECT COUNT(*) AS cnt FROM events WHERE id IN ({event_ids_joined}) AND status NOT IN ('done','failed')"
                ).fetchone()
                if row["cnt"] == 0:
                    break
                time.sleep(_POLL_INTERVAL)

            t_done = time.monotonic()
            processing_time = t_done - t_write

            # --- 收集处理状态分布 ---
            rows = conn.execute(
                f"SELECT id, status, activity, description FROM events WHERE id IN ({event_ids_joined}) ORDER BY id"
            ).fetchall()
            self._timings["write"] = t_write - start
            self._timings["wait"] = t_done - poll_start
            _log("processing_time_s", round(processing_time, 1))

            from collections import Counter
            status_dist = Counter(r["status"] for r in rows)
            for s, cnt in sorted(status_dist.items()):
                _log(f"status_{s}", cnt)
            completed = status_dist.get("done", 0)
            still_pending = status_dist.get("pending", 0)
            _log("events_completed", f"{completed}/{len(rows)}")
            _log("events_pending", still_pending)

            # --- 分类准确率 (仅统计 completed events) ---
            correct = 0
            total_analyzed = 0
            for r, scene in zip(rows, _SCENES):
                if r["status"] != "done":
                    continue
                total_analyzed += 1
                actual = (r["activity"] or "").strip()
                expected = scene["act"]
                if actual == expected:
                    correct += 1
            acc = correct / total_analyzed if total_analyzed else 0
            _log("classification_accuracy", f"{correct}/{total_analyzed} ({acc:.1%})")

            # --- 活动合并 (只统计由我们的 events 创建的活动) ---
            # activities.event_ids 是 JSON 数组，包含该活动的 event_id 列表
            my_eid_set = set(str(e) for e in self._created_events)
            act_rows = conn.execute(
                f"SELECT id, activity, event_ids, start_ts FROM activities "
                f"WHERE event_ids IS NOT NULL ORDER BY start_ts"
            ).fetchall()
            our_act = []
            for a in act_rows:
                try:
                    eids = json.loads(a["event_ids"])
                except (json.JSONDecodeError, TypeError):
                    continue
                if any(str(eid) in my_eid_set for eid in eids):
                    our_act.append(a)
            _log("activities_merged", len(our_act))
            if len(rows) > 0:
                _log("merge_ratio", f"{round(len(rows) / max(len(our_act), 1), 2)}")

            # --- Embedding 覆盖率 (只统计我们的 activities) ---
            if our_act:
                our_act_ids = [a["id"] for a in our_act]
                embed_rows = conn.execute(
                    f"SELECT COUNT(*) AS cnt FROM activity_embeddings "
                    f"WHERE activity_id IN ({','.join(str(i) for i in our_act_ids)})"
                ).fetchone()
                embed_count = embed_rows["cnt"]
                _log("embedding_count", f"{embed_count}/{len(our_act)}")
            else:
                _log("embedding_count", "0/0")

            # --- 健康断言 ---
            assert completed > 0, (
                f"所有 events 均未完成处理！"
                f" 状态分布: {dict(status_dist)}"
                f" 请检查 Memory 容器是否正常运行、VLM API 是否可用"
            )
            assert len(our_act) > 0, "没有 activities 被创建！请检查活动合并逻辑"

        finally:
            conn.close()

    # ------------------------------------------------------------------
    # 子测试 2: 语义搜索可用性
    # ------------------------------------------------------------------
    def test_2_search_works(self):
        """验证 semantic_search 在测试数据上能返回结果"""
        from shared.memory.retrieval import semantic_search
        queries = ["今天做了什么", "Python 编程", "开会"]
        found_any = False
        for q in queries:
            result = semantic_search(q, top_k=3)
            if result:
                found_any = True
                items = json.loads(result)
                _log(f"search_top3", f"query={q} results={len(items)} top_score={items[0]['score']:.3f}")
                break
        _log("faiss_searchable", "yes" if found_any else "no")

    # ------------------------------------------------------------------
    # 子测试 3: Chat API
    # ------------------------------------------------------------------
    def test_3_chat_api(self):
        """调用 /api/chat 验证回复包含活动信息"""
        import httpx
        base_url = "http://localhost:8000"
        query = "今天做了什么"
        t0 = time.monotonic()
        try:
            resp = httpx.post(
                f"{base_url}/api/chat",
                json={"message": query},
                timeout=30,
            )
            latency = int((time.monotonic() - t0) * 1000)
            _log("chat_latency_ms", latency)
            if resp.status_code == 200:
                body = resp.json()
                reply = body.get("reply", "")
                _log("chat_has_reply", "yes" if reply else "no")
                _log("chat_reply_length", len(reply))
                has_activity = any(
                    kw in reply for kw in ["代码", "编程", "coding", "会议", "meeting", "浏览", "browsing"]
                )
                _log("chat_mentions_activity", "yes" if has_activity else "no")
            else:
                _log("chat_status", resp.status_code)
        except Exception as e:
            _log("chat_error", str(e))
