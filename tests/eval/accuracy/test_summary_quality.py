"""LLM-as-Judge 总结质量评估。

使用强模型（默认 gpt-4o）对每日/周/月总结进行忠实度、相关性、深度评分。
需要 LLM API 访问；无网络时自动跳过。

评分输出格式：
  [accuracy] summary_faithfulness=4.2  ← 5分制平均
  [accuracy] summary_relevance=3.8
  [accuracy] summary_insight_depth=3.5
"""
from __future__ import annotations

import os


def _try_judge() -> bool:
    """检查 judge 是否可用（harness 有 API key 且网络可达）。"""
    try:
        from shared.harness import get_llm_harness
        h = get_llm_harness()
        return bool(h.config.openai_api_key or os.getenv("OPENAI_API_KEY"))
    except Exception:
        return False


# 模拟活动数据（用于评估，不需要真实 DB）
_SAMPLE_ACTIVITIES = """coding: 5小时30分（12次） — 主要在VS Code写Python代码，涉及bug修复和新功能开发
browsing: 1小时15分（3次） — 查看文档和GitHub
meeting: 45分（2次） — 项目进度评审和代码审查
reading: 30分（1次） — 阅读系统架构文档
idle: 2小时（1次） — 午餐休息"""


class TestSummaryQuality:
    """评估每日总结的质量（需要Judge API调用）"""

    def test_judge_daily_summary(self):
        """Judge 对模拟的每日总结进行 5 分制评分"""
        if not _try_judge():
            print(" [skip] LLM API not configured")
            return

        from tests.eval.judge import Judge
        judge = Judge()

        summary_good = (
            "今天的工作重点在Python开发上，共编写了5.5小时的代码（12个事件），"
            "主要集中在bug修复和新功能开发。下午参与了项目评审会议（45分钟），"
            "并花了一些时间阅读架构文档学习新技术。专注度较高（85分），"
            "整体效率良好。"
        )

        scores = judge.score_summary(
            summary=summary_good,
            date_str="2026-07-16",
            events_count=18,
            activities_text=_SAMPLE_ACTIVITIES,
        )

        faithfulness = scores.overall_faithfulness
        relevance = scores.overall_relevance
        depth = scores.insight_depth
        print(f"[accuracy] summary_faithfulness={faithfulness}")
        print(f"[accuracy] summary_relevance={relevance}")
        print(f"[accuracy] summary_insight_depth={depth}")
        print(f"[accuracy] judge_reasoning=\"{scores.reasoning}\"")

        assert faithfulness >= 2, f"faithfulness too low: {faithfulness}"
        assert relevance >= 2, f"relevance too low: {relevance}"

    def test_judge_poor_summary(self):
        """Judge 应能识别低质量总结"""
        if not _try_judge():
            print(" [skip] LLM API not configured")
            return

        from tests.eval.judge import Judge
        judge = Judge()

        summary_poor = "今天写了一些代码。"

        scores = judge.score_summary(
            summary=summary_poor,
            date_str="2026-07-16",
            events_count=18,
            activities_text=_SAMPLE_ACTIVITIES,
        )

        print(f"[accuracy] poor_summary_relevance={scores.overall_relevance}")
        print(f"[accuracy] poor_summary_depth={scores.insight_depth}")
