"""
概览 / Overview
---------------
收藏夹接口。/ Collection routes.

包含 / Contents
- GET    /api/collections                                   文件夹与文章数，系统文件夹在前。/ folders.
- POST   /api/collections                                   新建 → 201；重名 → 409。/ create.
- PUT    /api/collections/order                             重排用户文件夹。/ reorder user folders.
- PATCH  /api/collections/{collection_id}                   部分修改；"稍后阅读"改名 → 403。/ update.
- DELETE /api/collections/{collection_id}                   删除 → 204（文章保留）；"稍后阅读" → 403。/ delete.
- GET    /api/collections/{collection_id}/items             文件夹里的文章，最近加入在前。/ items.
- PUT    /api/collections/{collection_id}/items/{article_id}  收藏（幂等，可带备注）。/ save.
- PATCH  /api/collections/{collection_id}/items/{article_id}  修改备注。/ update note.
- DELETE /api/collections/{collection_id}/items/{article_id}  取消收藏（幂等）→ 204。/ unsave.
ID 不是 UUID → 422；文件夹或文章不存在 → 404。/ non-UUID id → 422; missing folder or article → 404.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Body, status

from app.api.deps import DbSession
from app.models import Collection, CollectionItem
from app.schemas.article import article_to_out
from app.schemas.collection import (
    CollectionCreate,
    CollectionItemNoteUpdate,
    CollectionItemOut,
    CollectionItemWrite,
    CollectionOut,
    CollectionUpdate,
)
from app.schemas.common import OrderUpdate
from app.services import collections as collections_service

router = APIRouter(prefix="/api/collections", tags=["collections"])


def _collection_out(collection: Collection, item_count: int) -> CollectionOut:
    """文件夹 → 接口模型 / Folder → API model."""
    return CollectionOut(
        id=collection.id,
        name=collection.name,
        description=collection.description,
        is_system=collection.is_system,
        sort_order=collection.sort_order,
        item_count=item_count,
    )


def _item_out(item: CollectionItem) -> CollectionItemOut:
    """收藏记录 → 接口模型 / Saved item → API model."""
    return CollectionItemOut(article=article_to_out(item.article), added_at=item.added_at, note=item.note)


def _collection_with_count(session: DbSession, collection_id: uuid.UUID) -> CollectionOut:
    """取单个文件夹及其文章数 / One folder with its item count."""
    for collection, item_count in collections_service.list_collections(session):
        if collection.id == collection_id:
            return _collection_out(collection, item_count)
    return _collection_out(collections_service.get_collection(session, collection_id), 0)


@router.get("", response_model=list[CollectionOut])
def list_collections(session: DbSession) -> list[CollectionOut]:
    """文件夹列表 / Folder list."""
    return [_collection_out(collection, count) for collection, count in collections_service.list_collections(session)]


@router.post("", response_model=CollectionOut, status_code=status.HTTP_201_CREATED)
def create_collection(payload: CollectionCreate, session: DbSession) -> CollectionOut:
    """新建文件夹 / Create a folder."""
    return _collection_out(collections_service.create_collection(session, payload), 0)


@router.put("/order", response_model=list[CollectionOut])
def reorder_collections(payload: OrderUpdate, session: DbSession) -> list[CollectionOut]:
    """重排文件夹 / Reorder folders."""
    collections_service.reorder_collections(session, payload.ids)
    return list_collections(session)


@router.patch("/{collection_id}", response_model=CollectionOut)
def update_collection(collection_id: uuid.UUID, payload: CollectionUpdate, session: DbSession) -> CollectionOut:
    """修改文件夹（只改请求中出现且非 null 的字段）/ Update a folder."""
    changes = {field: value for field, value in payload.model_dump(exclude_unset=True).items() if value is not None}
    collections_service.update_collection(session, collection_id, changes)
    return _collection_with_count(session, collection_id)


@router.delete("/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_collection(collection_id: uuid.UUID, session: DbSession) -> None:
    """删除文件夹 / Delete a folder."""
    collections_service.delete_collection(session, collection_id)


@router.get("/{collection_id}/items", response_model=list[CollectionItemOut])
def list_collection_items(collection_id: uuid.UUID, session: DbSession) -> list[CollectionItemOut]:
    """文件夹里的文章 / Items in a folder."""
    return [_item_out(item) for item in collections_service.list_items(session, collection_id)]


@router.put("/{collection_id}/items/{article_id}", response_model=CollectionItemOut)
def save_item(
    collection_id: uuid.UUID,
    article_id: str,
    session: DbSession,
    payload: Annotated[CollectionItemWrite | None, Body()] = None,
) -> CollectionItemOut:
    """收藏（请求体可省略）/ Save an article; the body is optional."""
    note = payload.note if payload is not None else None
    return _item_out(collections_service.save_item(session, collection_id, article_id, note))


@router.patch("/{collection_id}/items/{article_id}", response_model=CollectionItemOut)
def update_note(
    collection_id: uuid.UUID, article_id: str, payload: CollectionItemNoteUpdate, session: DbSession
) -> CollectionItemOut:
    """修改备注 / Update a note."""
    return _item_out(collections_service.update_note(session, collection_id, article_id, payload.note))


@router.delete("/{collection_id}/items/{article_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_item(collection_id: uuid.UUID, article_id: str, session: DbSession) -> None:
    """取消收藏 / Unsave."""
    collections_service.remove_item(session, collection_id, article_id)
