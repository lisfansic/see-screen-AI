"""LLM-as-Judge 评估器

使用强模型（默认 gpt-4o）对系统各模块的输出进行质量评分。
适用于无标注数据的开放任务：摘要质量、对话回复相关性等。

用法:
  from judge import Judge
  judge = Judge()
  score = judge.score_summary(summary_text, context_data)
  print(score.overall_faithfulness, score.overall_relevance)
"""
from __future__ import annotations

import json
import os
from typing import Literal

from pydantic import BaseModel, Field

from shared.harness import get_llm_harness, TaskType


# ---------------------------------------------------------------------------
# 评分 Schema
# ---------------------------------------------------------------------------

class SummaryScore(BaseModel):
    overall_faithfulness: int = Field(description="忠实度：总结内容是否基于提供的数据，1-5", ge=1, le=5)
    overall_relevance: int = Field(description="相关性：总结是否覆盖了当天重点活动，1-5", ge=1, le=5)
    insight_depth: int = Field(description="深度：是否提炼出了行为模式和变化，1-5", ge=1, le=5)
    reasoning: str = Field(description="评分依据，一句话说明")


class ChatScore(BaseModel):
    relevance: int = Field(description="相关性：回答是否直接针对问题，1-5", ge=1, le=5)
    accuracy: int = Field(description="准确度：回答中的数据是否与上下文一致，1-5", ge=1, le=5)
    helpfulness: int = Field(description="有用性：是否提供了有价值的额外信息，1-5", ge=1, le=5)
    reasoning: str = Field(description="评分依据")


# ---------------------------------------------------------------------------
# Judge 类
# ---------------------------------------------------------------------------

_JUDGE_MODEL = os.getenv("EVAL_JUDGE_MODEL", "gpt-4o")


class Judge:
    """LLM-as-Judge 评估器，使用强模型对系统输出做结构化评分。"""

    def __init__(self, model: str | None = None):
        self.model = model or _JUDGE_MODEL

    def score_summary(self, summary: str, date_str: str, events_count: int,
                      activities_text: str) -> SummaryScore:
        """评估每日/周/月总结的质量。

        Args:
            summary: 模型生成的总结文本
            date_str: 总结日期
            events_count: 当天事件数（唯一可核对的数值）
            activities_text: 当天的活动记录文本
        """
        sys_prompt = """你是一个严格的评估者，对AI生成的桌面活动总结进行评分。
评分标准：
- overall_faithfulness（忠实度）：总结内容是否基于提供的活动数据，有无编造
- overall_relevance（相关性）：总结是否覆盖了当天的重点活动
- insight_depth（深度）：是否提炼出了行为模式、变化趋势
- reasoning（理由）：用一句话说明评分的理由

输出JSON。必须是整数分数，1-5分（1=很差，5=很好）。"""

        result = get_llm_harness().analyze(
            task=TaskType.CLASSIFY,
            response_schema=SummaryScore,
            system_prompt=sys_prompt,
            user_prompt=(
                f"活动数据：\n事件总数={events_count}\n"
                f"活动概览：\n{activities_text}\n\n"
                f"生成的总结：\n{summary}"
            ),
            model=self.model,
        )
        if isinstance(result, SummaryScore):
            return result
        return SummaryScore(overall_faithfulness=1, overall_relevance=1,
                            insight_depth=1, reasoning="评估失败，未解析到有效评分")

    def score_chat(self, query: str, response: str, context: str) -> ChatScore:
        """评估 LLM 对话回复的质量。"""
        sys_prompt = """你是一个严格的评估者，对AI助手回复的质量进行评分。
评分标准：
- relevance（相关性）：回复是否直接针对用户问题
- accuracy（准确度）：回复中的数据是否与提供的上下文一致
- helpfulness（有用性）：是否提供了有价值的额外信息
- reasoning（理由）：评分依据

输出JSON，整数分数1-5。"""

        result = get_llm_harness().analyze(
            task=TaskType.CLASSIFY,
            response_schema=ChatScore,
            system_prompt=sys_prompt,
            user_prompt=(
                f"上下文：\n{context[:800]}\n\n"
                f"用户问题：{query}\n\n"
                f"AI回复：{response}"
            ),
            model=self.model,
        )
        if isinstance(result, ChatScore):
            return result
        return ChatScore(relevance=1, accuracy=1, helpfulness=1, reasoning="评估失败")

    def compare_summaries(self, summary_a: str, summary_b: str,
                          data_text: str) -> str:
        """A/B 比较两个总结，返回更好的那个及原因。"""
        sys_prompt = "你是一个严格的评估者。比较两个AI总结，指出哪个更好并说明理由。用中文回复。"
        response = get_llm_harness().analyze(
            task=TaskType.CHAT,
            response_schema=None,
            system_prompt=sys_prompt,
            user_prompt=f"活动数据：{data_text}\n\n--- 总结A ---\n{summary_a}\n\n--- 总结B ---\n{summary_b}\n\n哪个更好？为什么？",
            model=self.model,
        )
        return str(response) if not isinstance(response, str) else response
