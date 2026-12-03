"""
概览 / Overview
---------------
收藏夹查询。/ Collection queries.

包含 / Contents
- list_with_item_counts(session)：全部文件夹及文章数；系统文件夹在前，其余按 sort_order、名称。
  All folders with item counts; the system folder first, then by sort_order and name.
- get(session, collection_id)：按 ID 取文件夹，不存在返回 None。/ one folder or None.
- list_items(session, collection_id)：文件夹里的文章（预加载文章及其关系），最近加入在前。
  Items in a folder with their articles loaded, most recently added first.
- collection_ids_for_article(session, article_id)：包含该文章的文件夹 ID。/ folders containing an article.
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import Collection, CollectionItem
from app.repositories.articles import with_relations


def list_with_item_counts(session: Session) -> list[tuple[Collection, int]]:
    """文件夹与文章数 / Folders with item counts."""
    statement = (
        select(Collection, func.count(CollectionItem.article_id))
        .outerjoin(CollectionItem, CollectionItem.collection_id == Collection.id)
        .group_by(Collection.id)
        .order_by(Collection.is_system.desc(), Collection.sort_order, Collection.name)
    )
    return [(collection, item_count) for collection, item_count in session.execute(statement)]


def get(session: Session, collection_id: uuid.UUID) -> Collection | None:
    """按 ID 取文件夹 / Get a folder by id."""
    return session.get(Collection, collection_id)


def list_items(session: Session, collection_id: uuid.UUID) -> list[CollectionItem]:
    """文件夹里的文章 / Items in a folder, newest first."""
    statement = (
        select(CollectionItem)
        .where(CollectionItem.collection_id == collection_id)
        .options(joinedload(CollectionItem.article).options(*with_relations()))
        .order_by(CollectionItem.added_at.desc(), CollectionItem.article_id)
    )
    return list(session.scalars(statement).unique())


def collection_ids_for_article(session: Session, article_id: str) -> list[uuid.UUID]:
    """包含该文章的文件夹 / Folder ids containing the article."""
    statement = select(CollectionItem.collection_id).where(CollectionItem.article_id == article_id)
    return list(session.scalars(statement))
