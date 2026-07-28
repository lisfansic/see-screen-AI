"""ReAct Agent tools wrapping existing memory retrieval functions."""
from langchain_core.tools import tool

from shared.memory.retrieval import fetch_today_activities, fetch_activities_by_date
from shared.memory.retrieval import semantic_search as retrieval_semantic_search
from web.src.chat_memory import load_recent_messages


@tool
def get_today_activities() -> str:
    """获取今天的所有活动记录"""
    result = fetch_today_activities()
    return result or "今天暂无活动记录"


@tool
def get_activities_by_date(start_date: str, end_date: str) -> str:
    """获取指定日期范围内的活动记录。参数：start_date 开始日期 YYYY-MM-DD, end_date 结束日期 YYYY-MM-DD"""
    from datetime import datetime
    try:
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
    except ValueError as e:
        return f"日期格式错误，应为 YYYY-MM-DD: {e}"
    result = fetch_activities_by_date(start, end)
    return result or f"{start_date} 到 {end_date} 期间暂无活动记录"


@tool
def semantic_search(query: str, top_k: int = 5) -> str:
    """语义搜索与查询相关的活动记录。参数：query 搜索关键词, top_k 返回条数（默认5）"""
    result = retrieval_semantic_search(query, top_k=top_k)
    return result or f"未找到与「{query}」相关的活动记录"


@tool
def get_statistics(metric: str = "", time_range: str = "", date: str = "") -> str:
    """获取活动统计数据。参数：metric 指标(events/activities/duration), time_range 范围(today/week/month), date 具体日期 YYYY-MM-DD"""
    from web.src.db import get_conn
    conn = get_conn()
    if date:
        query = "SELECT COUNT(*) as count, COUNT(DISTINCT activity) as activities, COALESCE(SUM(duration_s), 0) as duration FROM activities WHERE date(start_ts) = ?"
        row = conn.execute(query, (date,)).fetchone()
    elif time_range == "today":
        row = conn.execute("SELECT COUNT(*) as count, COUNT(DISTINCT activity) as activities, COALESCE(SUM(duration_s), 0) as duration FROM activities WHERE date(start_ts) = date('now')").fetchone()
    elif time_range == "week":
        row = conn.execute("SELECT COUNT(*) as count, COUNT(DISTINCT activity) as activities, COALESCE(SUM(duration_s), 0) as duration FROM activities WHERE start_ts >= datetime('now', '-7 days')").fetchone()
    elif time_range == "month":
        row = conn.execute("SELECT COUNT(*) as count, COUNT(DISTINCT activity) as activities, COALESCE(SUM(duration_s), 0) as duration FROM activities WHERE start_ts >= datetime('now', '-30 days')").fetchone()
    else:
        row = conn.execute("SELECT COUNT(*) as count, COUNT(DISTINCT activity) as activities, COALESCE(SUM(duration_s), 0) as duration FROM activities").fetchone()
    if not row:
        return "暂无统计数据"
    if metric == "events":
        return f"事件数量: {row['count']}"
    elif metric == "activities":
        return f"活动类型: {row['activities']}种"
    elif metric == "duration":
        return f"总时长: {row['duration']:.0f}秒"
    return f"事件数量: {row['count']}, 活动类型: {row['activities']}种, 总时长: {row['duration']:.0f}秒"


@tool
def get_periodic_summaries(period: str = "weekly") -> str:
    """获取周期总结。参数：period weekly/monthly"""
    from web.src.db import get_conn
    conn = get_conn()
    rows = conn.execute(
        "SELECT period, period_start, period_end, summary FROM periodic_summaries WHERE period = ? ORDER BY period_start DESC LIMIT 1",
        (period,),
    ).fetchall()
    if rows:
        import json
        return json.dumps([dict(r) for r in rows], ensure_ascii=False)
    return f"暂无{period}总结"


@tool
def get_conversation_history(limit: int = 10) -> str:
    """获取最近的对话历史。参数：limit 返回条数（默认10）"""
    from web.src.db import get_conn
    conn = get_conn()
    result = load_recent_messages(conn, limit=limit)
    return result or "暂无对话历史"


def get_tools() -> list:
    return [
        get_today_activities,
        get_activities_by_date,
        semantic_search,
        get_statistics,
        get_periodic_summaries,
        get_conversation_history,
    ]
