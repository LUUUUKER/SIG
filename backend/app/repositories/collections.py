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
- name_taken(session, name, exclude_id)：是否有其他文件夹叫这个名字。/ name clash check.
- max_sort_order(session)：当前最大排序值。/ current max sort order.
- list_non_system(session)：全部用户文件夹。/ all user folders.
- list_by_ids(session, collection_ids)：按 ID 批量取。/ fetch several by id.
- get_item(session, collection_id, article_id)：取一条收藏（含文章及关系），不存在返回 None。
- delete_item(session, collection_id, article_id)：删除一条收藏（不存在也不报错）。/ idempotent delete.
- items_for_article(session, article_id)：该文章的全部收藏记录。/ all saves of an article.
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import delete, func, select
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


def name_taken(session: Session, name: str, exclude_id: uuid.UUID | None = None) -> bool:
    """其他文件夹是否已叫这个名字 / Whether another folder uses the name."""
    statement = select(Collection.id).where(Collection.name == name)
    if exclude_id is not None:
        statement = statement.where(Collection.id != exclude_id)
    return session.scalar(statement) is not None


def max_sort_order(session: Session) -> int:
    """最大排序值 / Max sort order (0 when empty)."""
    return session.scalar(select(func.coalesce(func.max(Collection.sort_order), 0))) or 0


def list_non_system(session: Session) -> list[Collection]:
    """用户文件夹 / All non-system folders."""
    return list(session.scalars(select(Collection).where(Collection.is_system.is_(False))))


def list_by_ids(session: Session, collection_ids: Sequence[uuid.UUID]) -> list[Collection]:
    """按 ID 批量取 / Fetch folders by ids."""
    if not collection_ids:
        return []
    return list(session.scalars(select(Collection).where(Collection.id.in_(collection_ids))))


def get_item(session: Session, collection_id: uuid.UUID, article_id: str) -> CollectionItem | None:
    """取一条收藏 / Get one saved item with its article loaded."""
    statement = (
        select(CollectionItem)
        .where(CollectionItem.collection_id == collection_id, CollectionItem.article_id == article_id)
        .options(joinedload(CollectionItem.article).options(*with_relations()))
    )
    return session.scalars(statement).unique().one_or_none()


def delete_item(session: Session, collection_id: uuid.UUID, article_id: str) -> None:
    """删除一条收藏（幂等）/ Delete one saved item; no error when absent."""
    session.execute(
        delete(CollectionItem).where(
            CollectionItem.collection_id == collection_id, CollectionItem.article_id == article_id
        )
    )


def items_for_article(session: Session, article_id: str) -> list[CollectionItem]:
    """该文章的全部收藏 / Every saved item of an article."""
    return list(session.scalars(select(CollectionItem).where(CollectionItem.article_id == article_id)))
