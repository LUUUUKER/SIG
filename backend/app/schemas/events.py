"""
概览 / Overview
---------------
活动搜索的接口模型，校验规则与前端 lib/eventFilters.ts 一致。
API models for event search; validation mirrors the frontend lib/eventFilters.ts.

包含 / Contents
- EventQueryIn：地点非空（≤128）、范围 1–500 的整数、开始 / 结束日期（结束不早于开始）、
  每人预算 ≥0 或 null（null = 不限，0 = 只看免费）。
- EventSearchOut：{status: "not_connected", query}——阶段 2 不检索、不伪造任何活动。
"""

from datetime import date
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator

from app.schemas.common import CamelModel

Location = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]


class EventQueryIn(CamelModel):
    """活动搜索条件 / Event search query."""

    location: Location
    radius_miles: int = Field(ge=1, le=500)
    start_date: date
    end_date: date
    max_budget_per_person: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def check_date_order(self) -> "EventQueryIn":
        """结束日期不能早于开始日期 / The end date may not be before the start date."""
        if self.end_date < self.start_date:
            raise ValueError("结束日期不能早于开始日期")
        return self


class EventSearchOut(CamelModel):
    """活动搜索结果 / Event search result."""

    status: Literal["not_connected"]
    query: EventQueryIn
