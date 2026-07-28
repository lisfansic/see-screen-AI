from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone

from pydantic import BaseModel

from shared.harness import get_llm_harness, TaskType
from shared.memory.format import _format_duration


PERIODIC_SYSTEM = """你是桌面活动分析助手，根据多天的活动记录生成周期总结。所有输出内容必须使用中文。

必须返回严格按照以下格式的 JSON，不要包含任何 markdown 代码块标记，所有字段都必须出现：
{
  "summary": "一段对本周期活动的全面总结（3-5句），包括主要成果、习惯模式、值得注意的变化",
  "highlights": ["亮点1", "亮点2", "亮点3"]
}"""


class PeriodicSummary(BaseModel):
    summary: str
    highlights: list[str]


def generate_periodic_summary(conn: sqlite3.Connection, period: str) -> PeriodicSummary | None:
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")

    if period == "weekly":
        period_start = (now - timedelta(days=7)).strftime("%Y-%m-%d")
        period_end = today
        label = "周"
    elif period == "monthly":
        period_end = today
        end_day = now.replace(day=1) - timedelta(days=1)
        start_day = end_day.replace(day=1)
        period_start = start_day.strftime("%Y-%m-%d")
        period_end = end_day.strftime("%Y-%m-%d")
        label = "月"
    else:
        return None

    summaries_rows = conn.execute(
        "SELECT date, summary, focus_score FROM summaries "
        "WHERE date >= ? AND date < ? ORDER BY date",
        (period_start, period_end),
    ).fetchall()

    activity_rows = conn.execute(
        "SELECT activity, SUM(duration_s) as total_dur, COUNT(*) as cnt "
        "FROM activities WHERE date(start_ts) >= ? AND date(start_ts) < ? "
        "AND duration_s > 0 GROUP BY activity ORDER BY total_dur DESC",
        (period_start, period_end),
    ).fetchall()

    if not activity_rows and not summaries_rows:
        return None

    summaries_text = "\n".join(
        [f"- {r['date']}: {r['summary']}（专注度:{r['focus_score']}）" for r in summaries_rows]
    ) if summaries_rows else "本周无每日总结数据"

    activities_text = "\n".join(
        [f"- {r['activity']}: {_format_duration(r['total_dur'])}（{r['cnt']}次）" for r in activity_rows]
    ) if activity_rows else "本周无活动记录"

    total_events = conn.execute(
        "SELECT COUNT(*) FROM events WHERE date(ts) >= ? AND date(ts) < ?",
        (period_start, period_end),
    ).fetchone()[0]

    total_duration = sum(r["total_dur"] for r in activity_rows) if activity_rows else 0

    focus_trend = [{"date": r["date"], "score": r["focus_score"]} for r in summaries_rows if r["focus_score"] is not None]

    try:
        import sys, time
        _ti = time.monotonic()
        result = get_llm_harness().analyze(
            task=TaskType.SUMMARIZE,
            response_schema=PeriodicSummary,
            system_prompt=PERIODIC_SYSTEM,
            user_prompt=(
                f"以下是最近一{label}的活动记录和每日总结，请生成一份周期总结。\n\n"
                f"## 每日总结\n{summaries_text}\n\n"
                f"## 活动统计\n{activities_text}\n\n"
                f"## 总览\n- 事件总数: {total_events}\n- 活跃时长: {_format_duration(total_duration)}"
            ),
        )

        if not isinstance(result, PeriodicSummary):
            return None

        top_activities = [
            {"activity": r["activity"], "duration_s": round(r["total_dur"], 1), "count": r["cnt"]}
            for r in activity_rows[:5]
        ] if activity_rows else []

        conn.execute(
            "INSERT INTO periodic_summaries "
            "(period, period_start, period_end, total_events, total_duration_s, "
            " top_activities, focus_trend, summary, highlights, raw_llm) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                period, period_start, period_end,
                total_events, round(total_duration, 1),
                json.dumps(top_activities, ensure_ascii=False),
                json.dumps(focus_trend, ensure_ascii=False) if focus_trend else "",
                result.summary,
                json.dumps(result.highlights, ensure_ascii=False),
                result.model_dump_json(),
            ),
        )
        conn.commit()
        _lat = int((time.monotonic() - _ti) * 1000)
        print(f"[memory] [periodic] period={period} start={period_start} end={period_end} total_events={total_events} total_duration_s={round(total_duration, 1)} latency={_lat}ms", file=sys.stderr, flush=True)
        return result

    except Exception as e:
        import sys
        print(f"[memory] [periodic] period={period} FAIL error=\"{e}\"", file=sys.stderr, flush=True)
        return None
