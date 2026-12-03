"""
概览 / Overview
---------------
当前时间：所有"按时间判断"的逻辑（24 小时窗口、头版）都通过这里取时间。接口通过依赖注入拿到它，
测试可以把时间固定在某一刻，结果因此可重复。
The current time. Every time-based rule (24h window, headlines) reads it from here; routes receive it
through dependency injection so tests can pin it to a fixed instant.

包含 / Contents
- get_now()：当前 UTC 时间（带时区）。/ current timezone-aware UTC time.
"""

from datetime import UTC, datetime


def get_now() -> datetime:
    """
    当前时间 / Current time.
    输出 / Output: datetime.now(UTC)，带时区。/ timezone-aware UTC now.
    """
    return datetime.now(UTC)
