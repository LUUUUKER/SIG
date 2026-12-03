"""
概览 / Overview
---------------
领域接口（增删改查）。删除即归档；slug 创建后不变。
Domain routes (CRUD). Deleting archives; the slug never changes.

包含 / Contents
- GET    /api/domains?includeArchived=true   列表（默认只含启用领域）。/ list (active only by default).
- POST   /api/domains                        新建 → 201；启用领域重名 → 409。/ create.
- PUT    /api/domains/order                  批量重排（必须恰好是全部启用领域）。/ bulk reorder.
- PATCH  /api/domains/{domain_id}            部分修改。/ partial update.
- DELETE /api/domains/{domain_id}            归档并解除信息源标签 → 204（幂等）。/ archive.
- POST   /api/domains/{domain_id}/restore    恢复；名称被占用 → 409。/ restore.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import DbSession, Now
from app.schemas.common import OrderUpdate
from app.schemas.domain import DomainCreate, DomainOut, DomainUpdate
from app.services import domains as domains_service

router = APIRouter(prefix="/api/domains", tags=["domains"])


@router.get("", response_model=list[DomainOut])
def list_domains(
    session: DbSession,
    include_archived: Annotated[bool, Query(alias="includeArchived")] = False,
) -> list[DomainOut]:
    """领域列表 / Domain list."""
    return [DomainOut.model_validate(domain) for domain in domains_service.list_domains(session, include_archived)]


@router.post("", response_model=DomainOut, status_code=status.HTTP_201_CREATED)
def create_domain(payload: DomainCreate, session: DbSession) -> DomainOut:
    """新建领域 / Create a domain."""
    return DomainOut.model_validate(domains_service.create_domain(session, payload))


@router.put("/order", response_model=list[DomainOut])
def reorder_domains(payload: OrderUpdate, session: DbSession) -> list[DomainOut]:
    """重排领域 / Reorder domains."""
    return [DomainOut.model_validate(domain) for domain in domains_service.reorder_domains(session, payload.ids)]


@router.patch("/{domain_id}", response_model=DomainOut)
def update_domain(domain_id: uuid.UUID, payload: DomainUpdate, session: DbSession) -> DomainOut:
    """
    修改领域 / Update a domain.
    说明 / Note: exclude_unset 只取请求里出现的字段；显式传 null 的字段也忽略。
                 Only fields present in the request are applied; explicit nulls are ignored.
    """
    changes = {field: value for field, value in payload.model_dump(exclude_unset=True).items() if value is not None}
    return DomainOut.model_validate(domains_service.update_domain(session, domain_id, changes))


@router.delete("/{domain_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_domain(domain_id: uuid.UUID, session: DbSession, now: Now) -> None:
    """归档领域 / Archive a domain."""
    domains_service.archive_domain(session, domain_id, now)


@router.post("/{domain_id}/restore", response_model=DomainOut)
def restore_domain(domain_id: uuid.UUID, session: DbSession) -> DomainOut:
    """恢复领域 / Restore a domain."""
    return DomainOut.model_validate(domains_service.restore_domain(session, domain_id))
