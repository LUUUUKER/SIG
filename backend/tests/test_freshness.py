"""
概览 / Overview
---------------
新鲜度规则测试 FR1（与前端 L9 相同边界）。/ Freshness test FR1, same boundaries as frontend L9.
"""

from datetime import UTC, datetime, timedelta

from app.services.freshness import feed_window, is_within_24h

NOW = datetime(2026, 12, 2, 19, 0, tzinfo=UTC)


def test_is_within_24h_boundaries() -> None:
    """FR1：23h59m、恰好 24h → 是；24h+1s → 否；未来 ≤5 分钟 → 是；更远未来 → 否；窗口与判断一致。"""
    assert is_within_24h(NOW - timedelta(hours=23, minutes=59), NOW)
    assert is_within_24h(NOW - timedelta(hours=24), NOW)
    assert not is_within_24h(NOW - timedelta(hours=24, seconds=1), NOW)
    assert is_within_24h(NOW + timedelta(minutes=5), NOW)
    assert not is_within_24h(NOW + timedelta(minutes=5, seconds=1), NOW)

    window_start, window_end = feed_window(NOW)
    assert (window_start, window_end) == (NOW - timedelta(hours=24), NOW + timedelta(minutes=5))
