"""
概览 / Overview
---------------
收藏夹：文件夹与文件夹里的文章。"稍后阅读"是唯一的系统文件夹（is_system = true，不可删除）。
一篇文章可在多个文件夹；同一文件夹内不重复。删除文件夹只删关系；被收藏的文章不可删除，以保证收藏永久保留。
Collections (folders) and their items. "稍后阅读" is the only system folder. An article may sit in many
folders but only once per folder. Deleting a folder removes only memberships; saved articles cannot be
deleted, so saves are permanent.

包含 / Contents
- Collection：collections 表；名称唯一；最多一个系统文件夹（部分唯一索引 uq_collections_single_system）。
- CollectionItem：collection_items 表；(collection_id, article_id) 复合主键；可写备注 note；
  article 关系用于读取收藏的文章（只读取，不级联删除）。/ article relationship for reading saved articles.
"""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.article import Article
from app.models.base import Base, created_at_column, updated_at_column

SYSTEM_COLLECTION_NAME = "稍后阅读"


class Collection(Base):
    """收藏文件夹 / Collection folder."""

    __tablename__ = "collections"
    __table_args__ = (
        Index("uq_collections_single_system", "is_system", unique=True, postgresql_where=text("is_system")),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(64), unique=True)
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class CollectionItem(Base):
    """文件夹中的一篇文章 / An article inside a folder."""

    __tablename__ = "collection_items"

    collection_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("collections.id", ondelete="CASCADE"), primary_key=True
    )
    article_id: Mapped[str] = mapped_column(ForeignKey("articles.id", ondelete="RESTRICT"), primary_key=True)
    added_at: Mapped[datetime] = created_at_column()
    note: Mapped[str] = mapped_column(Text, default="", server_default="")

    article: Mapped[Article] = relationship()
