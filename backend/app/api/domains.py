"""
概览 / Overview
---------------
领域接口。/ Domain routes.

包含 / Contents
- GET /api/domains：启用中的领域，按显示顺序。/ active domains in display order.
"""

from fastapi import APIRouter

from app.api.deps import DbSession
from app.schemas.domain import DomainOut
from app.services import feed as feed_service

router = APIRouter(prefix="/api", tags=["domains"])


@router.get("/domains", response_model=list[DomainOut])
def list_domains(session: DbSession) -> list[DomainOut]:
    """领域列表 / Domain list."""
    return [DomainOut.model_validate(domain) for domain in feed_service.list_domains(session)]
