"""
概览 / Overview
---------------
更新记录：每次后台更新（自动或手动）一条。部分唯一索引保证同一时间最多一条 running，防止重复发起。
Refresh runs, one per background refresh (auto or manual). A partial unique index allows at most one
running row at a time, preventing duplicate runs.

包含 / Contents
- RUN_STATUSES、RUN_TRIGGERS：允许的取值。/ allowed values.
- RefreshRun：refresh_runs 表。/ the refresh_runs table.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, Integer, String, Text, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

RUN_STATUSES = ("running", "succeeded", "failed")
RUN_TRIGGERS = ("auto", "manual")


class RefreshRun(Base):
    """更新记录 / Refresh run."""

    __tablename__ = "refresh_runs"
    __table_args__ = (
        CheckConstraint("status IN ('running', 'succeeded', 'failed')", name="status"),
        CheckConstraint("triggered_by IN ('auto', 'manual')", name="triggered_by"),
        CheckConstraint("new_article_count >= 0", name="new_article_count"),
        Index("uq_refresh_runs_single_running", "status", unique=True, postgresql_where=text("status = 'running'")),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    status: Mapped[str] = mapped_column(String(16))
    triggered_by: Mapped[str] = mapped_column(String(16))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    new_article_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    error_message: Mapped[str | None] = mapped_column(Text)
