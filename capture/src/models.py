from pydantic import BaseModel
from typing import Optional

from shared.db.schema import EVENTS_DDL as SQL_CREATE_EVENTS


class EventCreate(BaseModel):
    screenshot: str
    phash: str = ""
    phash_dist: Optional[int] = None
    hist: str = ""
    hist_sim: Optional[float] = None
    embed: str = ""
    embed_sim: Optional[float] = None


class Event(BaseModel):
    id: int
    ts: str
    screenshot: str
    phash: str
    phash_dist: Optional[int]
    hist: str
    hist_sim: Optional[float]
    embed: str
    embed_sim: Optional[float]
    status: str
    activity: Optional[str]
    description: Optional[str]
    window_title: Optional[str]
    content: Optional[str]
