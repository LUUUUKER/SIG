"""
概览 / Overview
---------------
收藏夹接口（2b 只读）。/ Collection routes (read-only in 2b).

包含 / Contents
- GET /api/collections：文件夹与文章数，系统文件夹在前。/ folders with counts, system first.
- GET /api/collections/{collection_id}/items：文件夹里的文章，最近加入在前；ID 不是 UUID → 422，
  文件夹不存在 → 404。/ items newest first; non-UUID id → 422, missing folder → 404.
"""

import uuid

from fastapi import APIRouter

from app.api.deps import DbSession
from app.schemas.article import article_to_out
from app.schemas.collection import CollectionItemOut, CollectionOut
from app.services import collections as collections_service

router = APIRouter(prefix="/api/collections", tags=["collections"])


@router.get("", response_model=list[CollectionOut])
def list_collections(session: DbSession) -> list[CollectionOut]:
    """文件夹列表 / Folder list."""
    return [
        CollectionOut(
            id=collection.id,
            name=collection.name,
            description=collection.description,
            is_system=collection.is_system,
            sort_order=collection.sort_order,
            item_count=item_count,
        )
        for collection, item_count in collections_service.list_collections(session)
    ]


@router.get("/{collection_id}/items", response_model=list[CollectionItemOut])
def list_collection_items(collection_id: uuid.UUID, session: DbSession) -> list[CollectionItemOut]:
    """文件夹里的文章 / Items in a folder."""
    return [
        CollectionItemOut(article=article_to_out(item.article), added_at=item.added_at, note=item.note)
        for item in collections_service.list_items(session, collection_id)
    ]
