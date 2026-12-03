"""
概览 / Overview
---------------
收藏夹读取的业务逻辑（2b 只读；增删改在 2c）。/ Collection reads (writes arrive in 2c).

包含 / Contents
- list_collections(session)：文件夹与文章数。/ folders with counts.
- list_items(session, collection_id)：文件夹里的文章；文件夹不存在抛 NotFoundError。
- collection_ids_for_article(session, article_id)：包含该文章的文件夹；文章不存在抛 NotFoundError。
"""

import uuid

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Collection, CollectionItem
from app.repositories import collections as collections_repo
from app.services.articles import get_article


def list_collections(session: Session) -> list[tuple[Collection, int]]:
    """文件夹与文章数 / Folders with item counts (system folder first)."""
    return collections_repo.list_with_item_counts(session)


def list_items(session: Session, collection_id: uuid.UUID) -> list[CollectionItem]:
    """
    文件夹里的文章 / Items in a folder.
    异常 / Raises: NotFoundError（文件夹不存在）。/ when the folder does not exist.
    """
    if collections_repo.get(session, collection_id) is None:
        raise NotFoundError(f"找不到收藏文件夹：{collection_id}")
    return collections_repo.list_items(session, collection_id)


def collection_ids_for_article(session: Session, article_id: str) -> list[uuid.UUID]:
    """
    包含该文章的文件夹 / Folders containing an article.
    异常 / Raises: NotFoundError（文章不存在）。/ when the article does not exist.
    """
    get_article(session, article_id)
    return collections_repo.collection_ids_for_article(session, article_id)
