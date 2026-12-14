"""
概览 / Overview
---------------
原始条目（阶段 4a）：从信息源抓到的每一条都存下来，之后由 AI 筛选、撰写。被过滤的条目连同原因一起保留，可以追溯
"这条新闻为什么没出现"。
Raw items: every fetched entry is stored, then filtered and written up by the AI. Filtered items keep
their reason, so it is always possible to trace why something did not appear.

包含 / Contents
- RAW_ITEM_STATUSES：处理状态。/ processing statuses.
  - pending 待处理（4a 抓到的都是它）、published 已成为文章、merged 并入已有文章（4b-1 起：同一网址已有文章；4c 起也包括
    同一事件）、filtered 被过滤、failed 处理失败。
- RawItem：raw_items 表。/ the raw_items table.

规则 / Rules
- 同一信息源内 external_id 不重复。/ external_id is unique within a source.
- 信息源被删时 source_id 置空、条目保留，source_name 仍能看出来自哪里。
  Deleting a source keeps its items; source_name still tells where they came from.
- article_id（4b-1）：published / merged 的条目指向对应文章；文章被删时置空、条目保留。
  published / merged items point at their article; deleting the article sets it to NULL.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

RAW_ITEM_STATUSES = ("pending", "published", "merged", "filtered", "failed")


class RawItem(Base):
    """原始条目 / Raw item."""

    __tablename__ = "raw_items"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'published', 'merged', 'filtered', 'failed')", name="status"),
        UniqueConstraint("source_id", "external_id"),
        Index("ix_raw_items_status_published", "status", "published_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sources.id", ondelete="SET NULL"))
    source_name: Mapped[str] = mapped_column(String(128))
    external_id: Mapped[str] = mapped_column(String(512))
    url: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text, default="", server_default="")
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    reason: Mapped[str | None] = mapped_column(Text)
    article_id: Mapped[str | None] = mapped_column(ForeignKey("articles.id", ondelete="SET NULL"))
