"""
概览 / Overview
---------------
信息源接口（增删改查）。/ Source routes (CRUD).

包含 / Contents
- GET    /api/sources               全部信息源（含标签），按名称。/ all sources with tags.
- POST   /api/sources               新建 → 201；url 重复 → 409；标签规则不满足或领域无效 → 422。
- PATCH  /api/sources/{source_id}   部分修改；domainIds 出现时整体替换标签。/ partial update.
- DELETE /api/sources/{source_id}   删除 → 204；已有文章的原文链接保留。/ delete; article links stay.
"""

import uuid

from fastapi import APIRouter, status

from app.api.deps import DbSession
from app.schemas.source import SourceCreate, SourceOut, SourceUpdate
from app.services import sources as sources_service

router = APIRouter(prefix="/api/sources", tags=["sources"])


@router.get("", response_model=list[SourceOut])
def list_sources(session: DbSession) -> list[SourceOut]:
    """信息源列表 / Source list."""
    return [SourceOut.model_validate(source) for source in sources_service.list_sources(session)]


@router.post("", response_model=SourceOut, status_code=status.HTTP_201_CREATED)
def create_source(payload: SourceCreate, session: DbSession) -> SourceOut:
    """新建信息源 / Create a source."""
    return SourceOut.model_validate(sources_service.create_source(session, payload))


@router.patch("/{source_id}", response_model=SourceOut)
def update_source(source_id: uuid.UUID, payload: SourceUpdate, session: DbSession) -> SourceOut:
    """修改信息源（只改请求中出现且非 null 的字段）/ Update a source."""
    changes = {field: value for field, value in payload.model_dump(exclude_unset=True).items() if value is not None}
    return SourceOut.model_validate(sources_service.update_source(session, source_id, changes))


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_source(source_id: uuid.UUID, session: DbSession) -> None:
    """删除信息源 / Delete a source."""
    sources_service.delete_source(session, source_id)
