"""
概览 / Overview
---------------
活动搜索接口。/ Event search route.

包含 / Contents
- POST /api/events/search：条件不合法 → 422（含逐项原因）；合法 → {status: "not_connected", query}。
"""

from fastapi import APIRouter

from app.schemas.events import EventQueryIn, EventSearchOut
from app.services import events as events_service

router = APIRouter(prefix="/api/events", tags=["events"])


@router.post("/search", response_model=EventSearchOut)
def search_events(query: EventQueryIn) -> EventSearchOut:
    """搜索活动 / Search events."""
    return EventSearchOut(status=events_service.search_events(query), query=query)
