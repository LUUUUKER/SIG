"""
概览 / Overview
---------------
信息源查询。/ Source queries.

包含 / Contents
- list_all(session)：全部信息源（预加载领域标签），按名称排序。/ all sources with tags, by name.
- get(session, source_id)：按 ID 取信息源（含标签），不存在返回 None。/ one source or None.
- list_fetchable(session)：启用且类型为 rss 的信息源，按名称排序（4a）。/ enabled RSS sources, by name (4a).
- url_taken(session, url, exclude_id)：是否有其他信息源使用该 url。/ URL clash check.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Source


def list_all(session: Session) -> list[Source]:
    """全部信息源 / All sources ordered by name."""
    statement = select(Source).options(selectinload(Source.domains)).order_by(Source.name, Source.url)
    return list(session.scalars(statement))


def get(session: Session, source_id: uuid.UUID) -> Source | None:
    """按 ID 取信息源 / Get a source by id, tags loaded."""
    statement = select(Source).where(Source.id == source_id).options(selectinload(Source.domains))
    return session.scalars(statement).one_or_none()


def list_fetchable(session: Session) -> list[Source]:
    """可抓取的信息源：启用且为 RSS（4a）/ Enabled RSS sources ordered by name (4a)."""
    statement = select(Source).where(Source.enabled.is_(True), Source.kind == "rss").order_by(Source.name, Source.url)
    return list(session.scalars(statement))


def url_taken(session: Session, url: str, exclude_id: uuid.UUID | None = None) -> bool:
    """url 是否被其他信息源使用 / Whether another source uses the URL."""
    statement = select(Source.id).where(Source.url == url)
    if exclude_id is not None:
        statement = statement.where(Source.id != exclude_id)
    return session.scalar(statement) is not None
