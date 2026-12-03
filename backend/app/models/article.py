"""
概览 / Overview
---------------
文章相关的表：事件聚类、文章、文章原文链接、深度分析缓存。
Article tables: event clusters, articles, an article's original links, and the cached deep analysis.

包含 / Contents
- CONTENT_TYPES：内容类型代码 news / curated / people（接口层再转成 新闻 / 精选文章 / 名人动态）。
  Content type codes; the API layer maps them to Chinese labels.
- EventCluster：同一事件的多篇报道共用一个聚类（阶段 4 再加向量字段）。/ one cluster per event.
- Article：文章；必须属于一个主领域（领域只归档不删除，因此 RESTRICT）。/ article with one primary domain.
- ArticleSource：文章的原文链接；source_id 指向信息源总表，信息源被删时置空、链接保留。
  An article's original link; source_id is set to NULL when the registry source is deleted.
- ArticleAnalysis：打开详情时生成并缓存的深度分析，随文章一起删除。/ cached analysis, cascades.

删除规则 / Delete rules
- 被收藏的文章不可删除（collection_items → articles 为 RESTRICT，见 collection.py）。
  Saved articles cannot be deleted (RESTRICT from collection_items).
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, created_at_column
from app.models.domain import Domain

CONTENT_TYPES = ("news", "curated", "people")


class EventCluster(Base):
    """事件聚类 / Event cluster."""

    __tablename__ = "event_clusters"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    latest_development_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_column()


class Article(Base):
    """文章 / Article."""

    __tablename__ = "articles"
    __table_args__ = (
        CheckConstraint("content_type IN ('news', 'curated', 'people')", name="content_type"),
        CheckConstraint("importance_score BETWEEN 0 AND 10", name="importance_score"),
        CheckConstraint("reading_minutes > 0", name="reading_minutes"),
        Index("ix_articles_type_published", "content_type", "published_at"),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    domain_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("domains.id", ondelete="RESTRICT"), index=True)
    content_type: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text)
    key_points: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    event_cluster_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_clusters.id", ondelete="RESTRICT"), index=True
    )
    importance_score: Mapped[int] = mapped_column(SmallInteger)
    reading_minutes: Mapped[int] = mapped_column(SmallInteger)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = created_at_column()

    domain: Mapped[Domain] = relationship()
    event_cluster: Mapped[EventCluster] = relationship()
    sources: Mapped[list["ArticleSource"]] = relationship(
        back_populates="article", cascade="all, delete-orphan", passive_deletes=True
    )


class ArticleSource(Base):
    """文章原文链接 / An article's original link."""

    __tablename__ = "article_sources"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    article_id: Mapped[str] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"), index=True)
    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sources.id", ondelete="SET NULL"))
    url: Mapped[str] = mapped_column(Text)
    publisher: Mapped[str] = mapped_column(String(128))
    title: Mapped[str] = mapped_column(Text)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retrieved_at: Mapped[datetime] = created_at_column()

    article: Mapped[Article] = relationship(back_populates="sources")


class ArticleAnalysis(Base):
    """深度分析缓存 / Cached deep analysis."""

    __tablename__ = "article_analyses"

    article_id: Mapped[str] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"), primary_key=True)
    analysis: Mapped[str] = mapped_column(Text)
    open_questions: Mapped[str] = mapped_column(Text)
    generator: Mapped[str] = mapped_column(String(64))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = created_at_column()
