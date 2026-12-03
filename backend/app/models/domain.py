"""
概览 / Overview
---------------
领域（板块）表：由用户增删改查。删除即归档（archived_at 有值），归档后从页面隐藏、可恢复。
description 供 AI 分类时理解这个领域收什么内容。
Domains (sections), managed by the user. Deleting archives them (archived_at set): hidden but restorable.
The description tells the AI what belongs in the domain when classifying.

包含 / Contents
- Domain：domains 表。/ the domains table.

约束 / Constraints
- slug 全局唯一（URL 使用）。/ slug is globally unique (used in URLs).
- 未归档领域的 name 唯一（部分唯一索引 uq_domains_active_name）；归档后可再建同名领域。
  name is unique among non-archived domains; an archived name can be reused.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Index, Integer, String, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at_column, updated_at_column


class Domain(Base):
    """领域 / Domain."""

    __tablename__ = "domains"
    __table_args__ = (
        Index("uq_domains_active_name", "name", unique=True, postgresql_where=text("archived_at IS NULL")),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    mark: Mapped[str] = mapped_column(String(8), default="◇", server_default="◇")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()
