"""
概览 / Overview
---------------
收藏夹的业务逻辑。规则："稍后阅读"系统文件夹不能改名、不能删除；文件夹不可重名；收藏与取消收藏都是幂等的；
删除文件夹只删收藏关系，文章本身永久保留。
Collection logic. The system folder can't be renamed or deleted; names are unique; saving and unsaving are
idempotent; deleting a folder removes only its memberships, never the articles.

包含 / Contents
- 读取 / Reads：list_collections、list_items、collection_ids_for_article、get_collection。
- 文件夹 / Folders：create_collection、update_collection、delete_collection、reorder_collections。
- 收藏 / Items：save_item、update_note、remove_item、set_article_collections。
"""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import ConflictError, ForbiddenError, InvalidInputError, NotFoundError
from app.models import Collection, CollectionItem
from app.repositories import collections as collections_repo
from app.schemas.collection import CollectionCreate
from app.services.articles import get_article
from app.services.common import SORT_ORDER_STEP, apply_order, commit_or_conflict

DUPLICATE_NAME_MESSAGE = "已有同名的收藏文件夹"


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


def get_collection(session: Session, collection_id: uuid.UUID) -> Collection:
    """取文件夹，不存在抛 NotFoundError / Get a folder or raise NotFoundError."""
    collection = collections_repo.get(session, collection_id)
    if collection is None:
        raise NotFoundError(f"找不到收藏文件夹：{collection_id}")
    return collection


def create_collection(session: Session, payload: CollectionCreate) -> Collection:
    """
    新建文件夹 / Create a folder.
    步骤 / Steps: 1. 重名 → 409。2. 排在最后，写入并提交。
    """
    if collections_repo.name_taken(session, payload.name):  # 步骤 1 / Step 1
        raise ConflictError(DUPLICATE_NAME_MESSAGE)
    collection = Collection(  # 步骤 2 / Step 2
        name=payload.name,
        description=payload.description,
        sort_order=collections_repo.max_sort_order(session) + SORT_ORDER_STEP,
    )
    session.add(collection)
    commit_or_conflict(session, DUPLICATE_NAME_MESSAGE)
    return collection


def update_collection(session: Session, collection_id: uuid.UUID, changes: dict[str, Any]) -> Collection:
    """
    修改文件夹 / Update a folder.
    步骤 / Steps: 1. 取文件夹。2. 系统文件夹改名 → 403。3. 改名重名 → 409。4. 写入并提交。
    """
    collection = get_collection(session, collection_id)  # 步骤 1 / Step 1
    new_name = changes.get("name")
    if new_name is not None and new_name != collection.name:
        if collection.is_system:  # 步骤 2 / Step 2
            raise ForbiddenError("「稍后阅读」不能改名")
        if collections_repo.name_taken(session, new_name, exclude_id=collection.id):  # 步骤 3 / Step 3
            raise ConflictError(DUPLICATE_NAME_MESSAGE)
    for field, value in changes.items():  # 步骤 4 / Step 4
        setattr(collection, field, value)
    commit_or_conflict(session, DUPLICATE_NAME_MESSAGE)
    return collection


def delete_collection(session: Session, collection_id: uuid.UUID) -> None:
    """
    删除文件夹 / Delete a folder.
    说明 / Note: 系统文件夹 → 403；收藏关系随文件夹删除（数据库 CASCADE），文章保留。
    """
    collection = get_collection(session, collection_id)
    if collection.is_system:
        raise ForbiddenError("「稍后阅读」不能删除")
    session.delete(collection)
    session.commit()
    session.expire_all()


def reorder_collections(session: Session, ordered_ids: list[uuid.UUID]) -> None:
    """
    重排用户文件夹 / Reorder user folders.
    输入 / Input: ordered_ids —— 必须恰好是全部非系统文件夹（系统文件夹始终排第一）。
    """
    user_folders = collections_repo.list_non_system(session)
    apply_order({collection.id: collection for collection in user_folders}, ordered_ids)
    session.commit()


def save_item(session: Session, collection_id: uuid.UUID, article_id: str, note: str | None) -> CollectionItem:
    """
    收藏（幂等）/ Save an article (idempotent).
    步骤 / Steps
    1. 文件夹、文章都必须存在。/ Folder and article must exist.
    2. 已收藏 → 保留加入时间；传了 note 才更新备注。/ Existing: keep added_at; update note only if sent.
    3. 未收藏 → 新增。/ Otherwise insert.
    4. 提交后返回带文章的收藏记录。/ Commit and return the item with its article.
    """
    get_collection(session, collection_id)  # 步骤 1 / Step 1
    get_article(session, article_id)
    item = collections_repo.get_item(session, collection_id, article_id)
    if item is not None:  # 步骤 2 / Step 2
        if note is not None:
            item.note = note
    else:  # 步骤 3 / Step 3
        session.add(CollectionItem(collection_id=collection_id, article_id=article_id, note=note or ""))
    session.commit()  # 步骤 4 / Step 4
    saved = collections_repo.get_item(session, collection_id, article_id)
    if saved is None:  # 理论上不会发生 / should never happen
        raise NotFoundError(f"收藏写入失败：{article_id}")
    return saved


def update_note(session: Session, collection_id: uuid.UUID, article_id: str, note: str) -> CollectionItem:
    """
    修改备注 / Update a note.
    异常 / Raises: NotFoundError —— 文件夹不存在或这篇文章不在该文件夹里。/ folder or item missing.
    """
    get_collection(session, collection_id)
    item = collections_repo.get_item(session, collection_id, article_id)
    if item is None:
        raise NotFoundError(f"该文件夹中没有这篇文章：{article_id}")
    item.note = note
    session.commit()
    return item


def remove_item(session: Session, collection_id: uuid.UUID, article_id: str) -> None:
    """取消收藏（幂等）/ Unsave (idempotent); the folder must exist."""
    get_collection(session, collection_id)
    collections_repo.delete_item(session, collection_id, article_id)
    session.commit()


def set_article_collections(session: Session, article_id: str, collection_ids: list[uuid.UUID]) -> list[uuid.UUID]:
    """
    一次性设定文章所在文件夹 / Set all folders of an article at once.
    步骤 / Steps
    1. 文章必须存在（404）；文件夹 ID 去重后必须都存在（否则 422）。/ Validate article and folders.
    2. 不在目标里的收藏删除；目标里新增的收藏写入；已在的保留加入时间与备注。
       Remove memberships outside the target, add new ones, keep existing ones untouched.
    3. 提交并返回当前所在文件夹 ID。/ Commit and return the resulting folder ids.
    """
    get_article(session, article_id)  # 步骤 1 / Step 1
    target_ids = list(dict.fromkeys(collection_ids))
    found_ids = {collection.id for collection in collections_repo.list_by_ids(session, target_ids)}
    missing = [str(collection_id) for collection_id in target_ids if collection_id not in found_ids]
    if missing:
        raise InvalidInputError(f"收藏文件夹不存在：{', '.join(missing)}")

    current_ids = {item.collection_id for item in collections_repo.items_for_article(session, article_id)}  # 步骤 2
    for collection_id in current_ids - set(target_ids):
        collections_repo.delete_item(session, collection_id, article_id)
    for collection_id in target_ids:
        if collection_id not in current_ids:
            session.add(CollectionItem(collection_id=collection_id, article_id=article_id))
    session.commit()  # 步骤 3 / Step 3
    return collections_repo.collection_ids_for_article(session, article_id)
