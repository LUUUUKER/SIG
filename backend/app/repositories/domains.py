"""
概览 / Overview
---------------
领域查询。/ Domain queries.

包含 / Contents
- list_active(session)：未归档的领域，按 sort_order、名称排序。/ active domains in display order.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Domain


def list_active(session: Session) -> list[Domain]:
    """未归档领域 / Active domains, ordered by sort_order then name."""
    statement = select(Domain).where(Domain.archived_at.is_(None)).order_by(Domain.sort_order, Domain.name)
    return list(session.scalars(statement))
