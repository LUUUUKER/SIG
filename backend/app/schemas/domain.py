"""
概览 / Overview
---------------
领域的接口模型。/ API models for domains.

包含 / Contents
- DomainOut：领域（含 archivedAt，管理页据此显示"已归档"）。/ a domain, including archivedAt.
- DomainRef：文章里引用的领域（只带显示所需字段）。/ the domain as referenced by an article.
- DomainCreate：新建请求（slug 由服务端生成）。/ create request; the server generates the slug.
- DomainUpdate：部分修改请求（slug 不可改）。/ partial update; the slug never changes.
"""

import uuid
from datetime import datetime

from pydantic import Field

from app.schemas.common import CamelModel, Mark, Name, ShortText


class DomainOut(CamelModel):
    """领域 / Domain."""

    id: uuid.UUID
    slug: str
    name: str
    mark: str
    description: str
    sort_order: int
    archived_at: datetime | None


class DomainRef(CamelModel):
    """文章所属领域 / An article's domain."""

    slug: str
    name: str
    mark: str


class DomainCreate(CamelModel):
    """新建领域 / Create a domain."""

    name: Name
    description: ShortText = ""
    mark: Mark = "◇"


class DomainUpdate(CamelModel):
    """修改领域（只改传入的字段）/ Update a domain (only the fields sent)."""

    name: Name | None = None
    description: ShortText | None = None
    mark: Mark | None = None
    sort_order: int | None = Field(default=None, ge=0)
