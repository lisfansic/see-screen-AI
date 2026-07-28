from __future__ import annotations

import json
import os
import warnings
from typing import Literal

from pydantic import BaseModel

from shared.harness import get_llm_harness, TaskType
from shared.harness.types import TASK_ROUTES
from web.src.chat_memory import load_recent_messages

from .time_parser import parse_time_reference
from .retrieval import fetch_today_activities, fetch_activities_by_date, semantic_search

MAX_CONTEXT_CHARS = 8000

CLASSIFY_MODEL = os.getenv("CLASSIFY_MODEL", "gpt-4o-mini")


class IntentList(BaseModel):
    intents: list[Literal["time_ref", "semantic", "stats", "cold", "general"]]


CLASSIFY_PROMPT = """你是查询意图分析器。分析用户消息，决定需要激活哪些记忆层。

记忆层说明：
- time_ref: 用户提到具体时间（昨天/上周/3小时前/上周二…）
- semantic: 用户想"查找"特定内容或事件（"那个bug"、"Python项目"、"XX那个"）
- stats:  用户要求统计或对比（"多久"、"几次"、"多少"、"对比"、"趋势"、"最多"）
- cold:   用户要求长周期总结或模式（"这周"、"这个月"、"最近30天"…时间跨度 >1天）
- general: 简单问答或闲聊（总是激活）

规则：
- "搜索"、"查"出现在描述中 ≠ semantic 意图
- 多个意图可以同时激活
- 只返回数组，不要包含不在列表中的意图

示例：
用户: 昨天和上周对比，编程多了吗 → ["time_ref", "stats"]
用户: 那个bug后来修好了吗       → ["semantic"]
用户: 搜索了一下文档，发现API变了 → ["general"]
用户: 这周编程多久              → ["stats", "cold"]
用户: 帮我看一下                → ["general"]
用户: 上周二下午我在做什么        → ["time_ref", "semantic"]
"""


def _classify(query: str) -> set[str]:
    """Classify the user query into intent labels via LLM."""
    warnings.warn("_classify is deprecated; use ReAct agent instead", DeprecationWarning, stacklevel=2)
    import sys
    import time
    ti = time.monotonic()
    model = CLASSIFY_MODEL or f"{TASK_ROUTES[TaskType.CLASSIFY]['priority'][0]} (route default)"
    print(f"[memory] [classify] model={model} query_len={len(query)}", file=sys.stderr, flush=True)
    try:
        result = get_llm_harness().analyze(
            task=TaskType.CLASSIFY,
            response_schema=IntentList,
            system_prompt=CLASSIFY_PROMPT,
            user_prompt=f"用户: {query}",
            model=CLASSIFY_MODEL or None,
        )
        intents = set(result.intents) if isinstance(result, IntentList) else {"general"}
        lat = int((time.monotonic() - ti) * 1000)
        print(f"[memory] [classify] ok intents={list(intents)} latency={lat}ms", file=sys.stderr, flush=True)
        return intents
    except Exception as e:
        lat = int((time.monotonic() - ti) * 1000)
        print(f"[memory] [classify] FAIL fallback=general error=\"{e}\" latency={lat}ms", file=sys.stderr, flush=True)
        return {"general"}


def _truncate(sections: list[str]) -> str:
    """Truncate context to stay within MAX_CONTEXT_CHARS.

    Priority (highest → lowest): conversation history → time/ today → stats/semantic
    First shortens each section; if still over limit, drops lowest priority entirely.
    """
    warnings.warn("_truncate is deprecated; use ReAct agent instead", DeprecationWarning, stacklevel=2)
    PRIORITY = {
        "## 历史统计": 1,
        "## 相关活动": 1,
        "## 今日": 2,
        "## 对话历史": 3,
    }

    def joined() -> str:
        return "\n\n".join(sections)

    def _prio(idx: int) -> int:
        tag = sections[idx][:16] if sections[idx].startswith("##") else ""
        return max(PRIORITY.get(tag, 1), 0)

    # Pass 1: trim long low-priority sections
    for i in sorted(range(len(sections)), key=_prio):
        if len(sections[i]) > 600 and _prio(i) <= 2:
            sections[i] = sections[i][:600] + "\n…（已裁剪）"
        if len(joined()) <= MAX_CONTEXT_CHARS:
            return joined()

    # Pass 2: drop lowest-priority sections entirely
    for i in sorted(range(len(sections)), key=_prio):
        if _prio(i) <= 1:
            continue
        if len(joined()) <= MAX_CONTEXT_CHARS:
            return joined()
        # Try shortening further
        if len(sections[i]) > 300:
            sections[i] = sections[i][:300] + "\n…（已裁剪）"

    return joined()


def _fetch_periodic_stats(conn) -> str | None:
    """Return recent periodic summaries (Phase 4 placeholder)."""
    try:
        rows = conn.execute(
            "SELECT period, period_start, period_end, summary, total_duration_s, focus_trend "
            "FROM periodic_summaries ORDER BY period_start DESC LIMIT 4"
        ).fetchall()
        if not rows:
            return None
        return json.dumps([dict(r) for r in rows], ensure_ascii=False)
    except Exception:
        return None


def assemble_context(query: str, conn) -> str:
    """Assemble all memory layers into a prompt context string.

    Phase 5 — LLM-driven intent classification:
    - Classify query → multi-label intent set
    - Activate layers per intent
    - Truncate if context exceeds MAX_CONTEXT_CHARS
    """
    warnings.warn("assemble_context is deprecated; use ReAct agent instead", DeprecationWarning, stacklevel=2)
    intents = _classify(query)

    sections: list[str] = []

    # Layer 1: conversation history (all intents)
    conv = load_recent_messages(conn, limit=10)
    if conv:
        sections.append(f"## 对话历史\n{conv}")

    # Layer 1b: today (general, stats)
    if "general" in intents or "stats" in intents or "cold" in intents:
        today = fetch_today_activities()
        if today:
            sections.append(f"## 今日活动\n{today}")

    # Layer 2a: time reference
    if "time_ref" in intents:
        tr = parse_time_reference(query)
        if tr:
            data = fetch_activities_by_date(tr.start, tr.end)
            if data:
                sections.append(f"## {tr.label}\n{data}")

    # Layer 2b: semantic search
    if "semantic" in intents:
        data = semantic_search(query, top_k=3)
        if data:
            sections.append(f"## 相关活动\n{data}")

    # Layer 3: cold memory (periodic stats)
    if "cold" in intents:
        data = _fetch_periodic_stats(conn)
        if data:
            sections.append(f"## 历史统计\n{data}")

    return _truncate(sections)
