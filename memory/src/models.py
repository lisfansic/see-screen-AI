from pydantic import BaseModel
from typing import Dict, List, Literal

from shared.db.schema import ACTIVITIES_DDL as SQL_CREATE_ACTIVITIES

ACTIVITY_TYPE_IDS = ("coding", "browsing", "reading", "meeting", "idle", "other")


class VlmResult(BaseModel):
    activity: Literal["coding", "browsing", "reading", "meeting", "idle", "other"]
    window_title: str
    description: str
    content_summary: str
    is_active: bool


class DailySummary(BaseModel):
    date: str
    total_events: int
    activities: List[Dict]
    summary: str
    todo_inferred: List[str]
    focus_score: int
