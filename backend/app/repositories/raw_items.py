"""
概览 / Overview
---------------
原始条目的写入（阶段 4a）与读取待处理条目（4b-1）。/ Raw item writes (4a) and pending reads (4b-1).

包含 / Contents
- insert_new(session, source, entries, fetched_at)：写入新条目，已有的跳过，返回新增条数。
  Insert new entries, skip known ones, return how many were added.
- list_pending(session, limit)：待处理条目，最新发布的在前，可限制条数（4b-1）。
  Pending items, newest first, optionally limited (4b-1).
"""

import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import RawItem, Source
from app.pipeline.feed_parser import FeedEntry


def insert_new(session: Session, source: Source, entries: Sequence[FeedEntry], fetched_at: datetime) -> int:
    """
    写入新条目 / Insert new entries.
    输入 / Input: source、entries（published_at 必须已补齐）、fetched_at。/ published_at must be filled in.
    输出 / Output: 新增条数。/ number of rows added.
    算法 / Algorithm: 一条 INSERT … ON CONFLICT (source_id, external_id) DO NOTHING，由数据库判断是否已有。
                      A single insert; the database skips rows that already exist.
    """
    if not entries:
        return 0
    rows = [
        {
            "id": uuid.uuid4(),
            "source_id": source.id,
            "source_name": source.name,
            "external_id": entry.external_id,
            "url": entry.url,
            "title": entry.title,
            "content": entry.content,
            "published_at": entry.published_at,
            "fetched_at": fetched_at,
            "status": "pending",
        }
        for entry in entries
    ]
    statement = (
        insert(RawItem)
        .values(rows)
        .on_conflict_do_nothing(index_elements=["source_id", "external_id"])
        .returning(RawItem.id)
    )
    return len(session.execute(statement).all())


def list_pending(session: Session, limit: int | None = None) -> list[RawItem]:
    """
    待处理条目 / Pending items.
    输入 / Input: limit —— 最多取几条；None 为全部。/ max rows, None = all.
    输出 / Output: status 为 pending 的条目，按发布时间倒序（同一时间按 ID 稳定排序）。/ newest first, stable by id.
    """
    statement = (
        select(RawItem)
        .where(RawItem.status == "pending")
        .order_by(RawItem.published_at.desc(), RawItem.id)
        .limit(limit)
    )
    return list(session.scalars(statement))
