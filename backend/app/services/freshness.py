"""
概览 / Overview
---------------
新鲜度规则（与前端 lib/freshness.ts 一致）：内容是否属于最近 24 小时，含恰好 24 小时，容忍未来 5 分钟的时钟误差。
Freshness rule (same as the frontend lib/freshness.ts): within the last 24h, inclusive, tolerating
5 minutes of future clock skew.

包含 / Contents
- FRESHNESS_WINDOW、FUTURE_TOLERANCE：24 小时与 5 分钟。
- is_within_24h(published_at, now)：单条判断。/ single check.
- feed_window(now)：(now − 24h, now + 5min)，供 SQL 过滤使用，与 is_within_24h 含义相同。
  The SQL filter bounds, equivalent to is_within_24h.
- CURATED_WINDOW、curated_since(now)：精选文章在信息流中只显示最近 14 天（4b-2；收藏夹不受影响）。
  Long reads stay in the feed for 14 days (4b-2; saved items are unaffected).
"""

from datetime import datetime, timedelta

FRESHNESS_WINDOW = timedelta(hours=24)
FUTURE_TOLERANCE = timedelta(minutes=5)
CURATED_WINDOW = timedelta(days=14)


def is_within_24h(published_at: datetime, now: datetime) -> bool:
    """
    是否在最近 24 小时 / Inside the last 24 hours.
    规则 / Rules: 1. 比现在晚超过 5 分钟 → False。2. 距今 ≤ 24 小时 → True。
    """
    age = now - published_at
    if age < -FUTURE_TOLERANCE:  # 规则 1 / Rule 1
        return False
    return age <= FRESHNESS_WINDOW  # 规则 2 / Rule 2


def feed_window(now: datetime) -> tuple[datetime, datetime]:
    """
    信息流时间窗口 / Feed window.
    输出 / Output: (最早发布时间, 最晚发布时间)，两端都包含。/ inclusive bounds.
    """
    return now - FRESHNESS_WINDOW, now + FUTURE_TOLERANCE


def curated_since(now: datetime) -> datetime:
    """精选文章最早发布时间（含）/ Earliest publish time for long reads in the feed: now − 14 days, inclusive."""
    return now - CURATED_WINDOW
