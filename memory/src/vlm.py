from __future__ import annotations

import os
import sys
from shared.harness import get_llm_harness, TaskType
from .models import VlmResult


def _log(msg: str) -> None:
    print(f"[memory:vlm] {msg}", file=sys.stderr, flush=True)


DATA_DIR = os.getenv("DATA_DIR", "/data")

VLM_SYSTEM_PROMPT = "你是一个桌面屏幕分析助手。分析屏幕截图，只返回JSON。所有输出内容必须使用中文。"
VLM_USER_PROMPT = (
    "分析这张屏幕截图，返回JSON：\n"
    "  \"activity\": \"coding|browsing|reading|meeting|idle|other\",\n"
    "  \"window_title\": \"用中文写推测的窗口标题\",\n"
    "  \"description\": \"用中文一句话描述用户当前在做什么\",\n"
    "  \"content_summary\": \"用中文总结屏幕上的关键内容\",\n"
    "  \"is_active\": true/false"
)


def analyze_event(event_id: int, screenshot_relative: str) -> VlmResult | None:
    img_path = os.path.join(DATA_DIR, screenshot_relative)
    if not os.path.exists(img_path):
        _log(f"event {event_id}: screenshot not found: {img_path}")
        return None
    try:
        result = get_llm_harness().analyze(
            task=TaskType.VLM_ANALYZE,
            images=[img_path],
            response_schema=VlmResult,
            system_prompt=VLM_SYSTEM_PROMPT,
            user_prompt=VLM_USER_PROMPT,
            event_ref=str(event_id),
        )
        return result
    except Exception as e:
        _log(f"event {event_id}: {type(e).__name__}: {e}")
        return None
