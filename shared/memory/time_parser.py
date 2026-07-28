from __future__ import annotations

import os
import re
from datetime import datetime, timedelta, timezone

TZ_OFFSET = int(os.getenv("TZ_OFFSET", "8"))

_WEEKDAYS = {
    "一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6, "天": 6,
    "mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6,
}


class TimeRange:
    """Date range in local time. start and end are naive (no tz)."""

    def __init__(self, start: datetime, end: datetime, label: str):
        self.start = start
        self.end = end
        self.label = label


def _now_local() -> datetime:
    utc = datetime.now(timezone.utc)
    return utc + timedelta(hours=TZ_OFFSET)


def _today_local() -> datetime:
    now = _now_local()
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def _parse_number(s: str) -> int | None:
    cn = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
          "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
    if s.isdigit():
        return int(s)
    return cn.get(s)


def parse_time_reference(query: str) -> TimeRange | None:
    """Extract a date range from a Chinese natural-language query.

    Returns a TimeRange in local (naive) datetimes, or None if no
    time reference is detected.
    """
    now = _now_local()
    today = _today_local()

    # "N天前" / "最近N天"
    m = re.search(r'(\d+|一|二|两|三|四|五|六|七|八|九|十)天前', query)
    if m:
        n = _parse_number(m.group(1))
        if n:
            start = today - timedelta(days=n)
            return TimeRange(start, now, f"最近{n}天的活动")

    # "N小时前"
    m = re.search(r'(\d+)小时前', query)
    if m:
        n = int(m.group(1))
        start = now - timedelta(hours=n)
        return TimeRange(start, now, f"最近{n}小时内的活动")

    # "上周X" — specific day last week
    m = re.search(r'上周([一二三四五六日天]|mon|tue|wed|thu|fri|sat|sun)', query)
    if m:
        wd = _WEEKDAYS.get(m.group(1))
        if wd is not None:
            this_monday = today - timedelta(days=today.weekday())
            last_monday = this_monday - timedelta(days=7)
            day = last_monday + timedelta(days=wd)
            start = day.replace(hour=0, minute=0, second=0, microsecond=0)
            end = start + timedelta(days=1)
            return TimeRange(start, end, f"上周{m.group(1)}的活动")

    # "这周X" / "星期X"
    m = re.search(r'(?:这周|星期)([一二三四五六日天]|mon|tue|wed|thu|fri|sat|sun)', query)
    if m:
        wd = _WEEKDAYS.get(m.group(1))
        if wd is not None:
            this_monday = today - timedelta(days=today.weekday())
            day = this_monday + timedelta(days=wd)
            if day <= now:
                start = day.replace(hour=0, minute=0, second=0, microsecond=0)
                end = now if day.date() == today.date() else start + timedelta(days=1)
                return TimeRange(start, end, f"这周{m.group(1)}的活动")

    # "上周" (整个上周)
    m = re.search(r'上[周个]', query)
    if m:
        this_monday = today - timedelta(days=today.weekday())
        last_monday = this_monday - timedelta(days=7)
        start = last_monday
        end = this_monday
        return TimeRange(start, end, "上周的活动")

    # "这周" (本周一到今天)
    m = re.search(r'这周|本周', query)
    if m:
        this_monday = today - timedelta(days=today.weekday())
        start = this_monday
        end = now
        return TimeRange(start, end, "这周的活动")

    # "昨天" / "昨天下午" etc
    if re.search(r'昨天', query):
        start = today - timedelta(days=1)
        end = today
        return TimeRange(start, end, "昨天的活动")

    # "前天"
    if re.search(r'前天', query):
        start = today - timedelta(days=2)
        end = today - timedelta(days=1)
        return TimeRange(start, end, "前天的活动")

    # "今天" / explicit "今天"
    if re.search(r'今天', query):
        start = today
        end = now
        return TimeRange(start, end, "今天的活动")

    return None
