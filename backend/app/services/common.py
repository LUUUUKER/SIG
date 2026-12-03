"""
概览 / Overview
---------------
写操作共用的小工具。/ Small helpers shared by write operations.

包含 / Contents
- commit_or_conflict(session, message)：提交；若撞上唯一约束（并发下预检查漏网）则回滚并抛 ConflictError。
  Commit; if a unique constraint fires (a race slipped past the pre-check) roll back and raise ConflictError.
- apply_order(items_by_id, ordered_ids)：校验 ids 恰好是全部对象且不重复，然后按顺序写 sort_order = 10, 20, 30…
  Validate the ids are exactly all objects without duplicates, then assign sort_order 10, 20, 30…
"""

import uuid
from collections.abc import Mapping, Sequence
from typing import Protocol

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, InvalidInputError

SORT_ORDER_STEP = 10


class Sortable(Protocol):
    sort_order: int


def commit_or_conflict(session: Session, message: str) -> None:
    """
    提交或报冲突 / Commit or report a conflict.
    异常 / Raises: ConflictError（唯一约束冲突时，事务已回滚）。/ when a unique constraint fails.
    """
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise ConflictError(message) from error


def apply_order(items_by_id: Mapping[uuid.UUID, Sortable], ordered_ids: Sequence[uuid.UUID]) -> None:
    """
    按给定顺序排序 / Apply an order.
    输入 / Input: items_by_id（应参与排序的全部对象）、ordered_ids（期望顺序）。
    步骤 / Steps
    1. ids 有重复，或与全部对象不完全一致 → InvalidInputError。/ Reject duplicates or a mismatched set.
    2. 依次写 sort_order = (位置 + 1) × 10，留出插入空间。/ Assign spaced sort orders.
    """
    if len(set(ordered_ids)) != len(ordered_ids) or set(ordered_ids) != set(items_by_id):  # 步骤 1
        raise InvalidInputError("排序列表必须恰好包含全部对象且不重复")
    for position, item_id in enumerate(ordered_ids):  # 步骤 2 / Step 2
        items_by_id[item_id].sort_order = (position + 1) * SORT_ORDER_STEP
