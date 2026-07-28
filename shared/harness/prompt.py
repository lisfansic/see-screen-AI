from __future__ import annotations

import os
from typing import Any


PROMPT_TEMPLATES: dict[str, dict[str, Any]] = {
    "vlm_analyze/v1": {
        "system": "你是一个桌面屏幕分析助手。分析屏幕截图，输出结构化JSON。所有输出内容必须使用中文。",
        "user": ("分析这张屏幕截图，返回JSON：\n"
                 "  \"activity\": \"coding|browsing|reading|meeting|idle|other\",\n"
                 "  \"window_title\": \"用中文写推测的窗口标题\",\n"
                 "  \"description\": \"用中文一句话描述用户当前在做什么\",\n"
                 "  \"content_summary\": \"用中文总结屏幕上的关键内容\",\n"
                 "  \"is_active\": true/false"),
    },
    "summarize/v1": {
        "system": "你是桌面活动分析助手，根据用户今日活动记录生成总结。所有输出内容必须使用中文。",
        "user": "以下是今日活动记录：\n{activities}\n请生成结构化总结JSON。",
    },
    "todo_infer/v1": {
        "system": "根据用户今日活动推断可能的待办事项。所有输出内容必须使用中文。",
        "user": "今日活动总结：{summary}\n推断未完成的待办事项列表。",
    },
    "chat/v1": {
        "system": "你是桌面活动查询助手。用中文回答。以下为今日活动上下文：\n{context}",
        "user": "{message}",
    },
}


def get_prompt(task: str, version: str = "v1", **kwargs: str) -> tuple[str, str]:
    key = f"{task}/{version}"
    template = PROMPT_TEMPLATES.get(key)
    if not template:
        raise ValueError(f"Unknown prompt template: {key}")
    system = template["system"]
    user = template["user"].format(**kwargs)
    return system, user
