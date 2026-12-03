"""
概览 / Overview
---------------
领域查询。/ Domain queries.

包含 / Contents
- list_active(session)：未归档的领域，按 sort_order、名称排序。/ active domains in display order.
- list_all(session, include_archived)：同上，可包含已归档的（排在启用的之后）。/ optionally with archived.
- get(session, domain_id)：按 ID 取领域，不存在返回 None。/ one domain or None.
- list_by_ids(session, domain_ids)：按 ID 批量取。/ fetch several by id.
- slug_exists(session, slug)：slug 是否已被任何领域（含归档）使用。/ whether any domain uses the slug.
- active_name_taken(session, name, exclude_id)：是否有其他启用领域叫这个名字。/ active name clash check.
- max_sort_order(session)：当前最大排序值（没有领域时为 0）。/ current max sort order.
- remove_tags(session, domain_id)：解除所有信息源上的该领域标签。/ drop the tag from every source.
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import Domain, source_domains


def list_active(session: Session) -> list[Domain]:
    """未归档领域 / Active domains, ordered by sort_order then name."""
    return list_all(session, include_archived=False)


def list_all(session: Session, include_archived: bool) -> list[Domain]:
    """领域列表 / Domains; archived ones (if included) come after the active ones."""
    statement = select(Domain)
    if not include_archived:
        statement = statement.where(Domain.archived_at.is_(None))
    statement = statement.order_by(Domain.archived_at.is_not(None), Domain.sort_order, Domain.name)
    return list(session.scalars(statement))


def get(session: Session, domain_id: uuid.UUID) -> Domain | None:
    """按 ID 取领域 / Get a domain by id."""
    return session.get(Domain, domain_id)


def list_by_ids(session: Session, domain_ids: Sequence[uuid.UUID]) -> list[Domain]:
    """按 ID 批量取 / Fetch domains by ids (order not guaranteed)."""
    if not domain_ids:
        return []
    return list(session.scalars(select(Domain).where(Domain.id.in_(domain_ids))))


def slug_exists(session: Session, slug: str) -> bool:
    """slug 是否已存在 / Whether the slug is taken (archived domains included)."""
    return session.scalar(select(Domain.id).where(Domain.slug == slug)) is not None


def active_name_taken(session: Session, name: str, exclude_id: uuid.UUID | None = None) -> bool:
    """其他启用领域是否已叫这个名字 / Whether another active domain uses the name."""
    statement = select(Domain.id).where(Domain.name == name, Domain.archived_at.is_(None))
    if exclude_id is not None:
        statement = statement.where(Domain.id != exclude_id)
    return session.scalar(statement) is not None


def max_sort_order(session: Session) -> int:
    """最大排序值 / Max sort order (0 when there are no domains)."""
    return session.scalar(select(func.coalesce(func.max(Domain.sort_order), 0))) or 0


def remove_tags(session: Session, domain_id: uuid.UUID) -> None:
    """解除该领域的全部标签 / Remove the domain tag from every source."""
    session.execute(delete(source_domains).where(source_domains.c.domain_id == domain_id))
