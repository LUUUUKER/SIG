"""
概览 / Overview
---------------
后台更新的接口模型。/ API models for background refreshes.

包含 / Contents
- RefreshRunCreate：{trigger: "auto" | "manual"}，默认 manual。/ trigger, manual by default.
- RefreshRunOut：更新记录，供前端轮询。/ a run, polled by the frontend.
"""

import uuid
from datetime import datetime
from typing import Literal

from app.schemas.common import CamelModel


class RefreshRunCreate(CamelModel):
    """发起更新 / Start a refresh."""

    trigger: Literal["auto", "manual"] = "manual"


class RefreshRunOut(CamelModel):
    """更新记录 / Refresh run."""

    id: uuid.UUID
    status: Literal["running", "succeeded", "failed"]
    triggered_by: Literal["auto", "manual"]
    started_at: datetime
    finished_at: datetime | None
    new_article_count: int
    error_message: str | None
