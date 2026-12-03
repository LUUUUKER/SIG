"""
概览 / Overview
---------------
活动搜索。阶段 2 没有接入任何活动数据源，因此只返回"尚未接入"，绝不伪造场次、票价或链接（阶段 5 接入真实来源）。
Event search. No event source is connected in phase 2, so it reports "not_connected" and never
fabricates listings, prices or links (real sources arrive in phase 5).

包含 / Contents
- EVENT_SEARCH_STATUS：当前状态 "not_connected"。/ current status.
- search_events(query)：返回状态（条件已由 EventQueryIn 校验）。/ return the status for a validated query.
"""

from typing import Literal

from app.schemas.events import EventQueryIn

EVENT_SEARCH_STATUS: Literal["not_connected"] = "not_connected"


def search_events(query: EventQueryIn) -> Literal["not_connected"]:
    """
    搜索活动 / Search events.
    输入 / Input: 已通过校验的条件。/ a validated query.
    输出 / Output: "not_connected"。
    """
    del query  # 阶段 5 起使用 / used from phase 5
    return EVENT_SEARCH_STATUS
