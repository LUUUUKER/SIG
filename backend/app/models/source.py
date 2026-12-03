"""
概览 / Overview
---------------
信息源总表与它的领域标签。标签有两种：general（is_general = true，内容可进入任一启用领域）
和领域标签（source_domains 多对多，作为 AI 分类的优先提示）。
The source registry and its domain tags: general (is_general = true, content may go to any enabled
domain) and domain tags (many-to-many via source_domains, used as soft hints for AI classification).

包含 / Contents
- SOURCE_KINDS、FETCH_STATUSES：允许的取值。/ allowed values.
- source_domains：信息源 ↔ 领域关联表（删除任一端时标签一起删除）。/ association table, cascading.
- Source：sources 表。/ the sources table.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    String,
    Table,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, created_at_column, updated_at_column
from app.models.domain import Domain

SOURCE_KINDS = ("rss", "github", "web", "other")
FETCH_STATUSES = ("ok", "failed")

source_domains = Table(
    "source_domains",
    Base.metadata,
    Column("source_id", Uuid, ForeignKey("sources.id", ondelete="CASCADE"), primary_key=True),
    Column("domain_id", Uuid, ForeignKey("domains.id", ondelete="CASCADE"), primary_key=True),
)


def _in_list(column: str, values: tuple[str, ...]) -> str:
    """生成 "列 IN (...)" 检查表达式 / Build a "column IN (...)" check expression."""
    quoted = ", ".join(f"'{value}'" for value in values)
    return f"{column} IN ({quoted})"


class Source(Base):
    """信息源 / Information source."""

    __tablename__ = "sources"
    __table_args__ = (
        CheckConstraint(_in_list("kind", SOURCE_KINDS), name="kind"),
        CheckConstraint(f"last_fetch_status IS NULL OR {_in_list('last_fetch_status', FETCH_STATUSES)}", name="fetch_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(128))
    url: Mapped[str] = mapped_column(Text, unique=True)
    kind: Mapped[str] = mapped_column(String(16))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    is_general: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    notes: Mapped[str] = mapped_column(Text, default="", server_default="")
    last_fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_fetch_status: Mapped[str | None] = mapped_column(String(16))
    last_fetch_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()

    domains: Mapped[list[Domain]] = relationship(secondary=source_domains, passive_deletes=True)
