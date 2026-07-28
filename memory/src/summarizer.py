from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from shared.harness import get_llm_harness, TaskType
from .models import DailySummary


SUMMARIZE_SYSTEM = """你是桌面活动分析助手，根据今日活动记录生成结构化总结。所有输出内容必须使用中文。

必须返回严格按照以下格式的 JSON，不要包含任何 markdown 代码块标记。所有 6 个字段都必须出现，缺失会导致验证失败：
{
  "date": "YYYY-MM-DD（今日日期）",
  "total_events": 整数（事件总数）,
  "activities": [{"type": "活动类型", "count": 次数}],
  "summary": "一句话总结今日活动",
  "todo_inferred": ["建议的待办1", "建议的待办2"],
  "focus_score": 85
}"""


def generate_daily_summary(conn: sqlite3.Connection, date_str: str | None = None) -> DailySummary | None:
    if date_str is None:
        date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    cur = conn.execute(
        "SELECT ts, activity, description FROM events WHERE status='done' AND date(ts) = ? ORDER BY ts",
        (date_str,),
    )
    rows = cur.fetchall()
    if not rows:
        return None

    total = len(rows)
    activity_stats: dict[str, int] = {}
    for _, act, _ in rows:
        act = act or "unknown"
        activity_stats[act] = activity_stats.get(act, 0) + 1

    activities_str = json.dumps([{"type": k, "count": v} for k, v in activity_stats.items()], ensure_ascii=False)

    import sys, time
    _ti = time.monotonic()
    result = get_llm_harness().analyze(
        task=TaskType.SUMMARIZE,
        response_schema=DailySummary,
        system_prompt=SUMMARIZE_SYSTEM,
        user_prompt=f"今日({date_str})活动记录：{activities_str}",
        event_ref=f"summary:{date_str}",
    )

    _lat = int((time.monotonic() - _ti) * 1000)
    if not isinstance(result, DailySummary):
        print(f"[memory] [daily_summary] date={date_str} total_events={total} FAIL no_result latency={_lat}ms", file=sys.stderr, flush=True)
        return None

    conn.execute(
        "INSERT OR REPLACE INTO summaries (date, total_events, activities, summary, todo_inferred, focus_score, raw_llm) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (date_str, total, activities_str, result.summary,
         json.dumps(result.todo_inferred, ensure_ascii=False), result.focus_score,
         result.model_dump_json()),
    )
    conn.commit()
    print(f"[memory] [daily_summary] date={date_str} total_events={total} focus_score={result.focus_score} latency={_lat}ms", file=sys.stderr, flush=True)
    return result
