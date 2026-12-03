"""
概览 / Overview
---------------
信息源的接口模型。/ API models for sources.

包含 / Contents
- SourceKind：rss / github / web / other。
- SourceDomainTag：信息源上的领域标签（带 id，编辑标签时用）。/ a domain tag with its id for editing.
- SourceOut：信息源（含标签、启用状态、上次抓取情况）。/ a source with tags and fetch status.
- SourceCreate：新建请求。url 必须是 http(s)；"general 或至少一个领域标签"在 service 中检查。
  Create request; the URL must be http(s); "general or at least one domain tag" is checked in the service.
- SourceUpdate：部分修改；传了 domainIds 就整体替换标签。/ partial update; domainIds replaces all tags.
"""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import HttpUrl

from app.schemas.common import CamelModel, LongText, Name

SourceKind = Literal["rss", "github", "web", "other"]


class SourceDomainTag(CamelModel):
    """领域标签 / Domain tag."""

    id: uuid.UUID
    slug: str
    name: str


class SourceOut(CamelModel):
    """信息源 / Source."""

    id: uuid.UUID
    name: str
    url: str
    kind: SourceKind
    enabled: bool
    is_general: bool
    notes: str
    domains: list[SourceDomainTag]
    last_fetched_at: datetime | None
    last_fetch_status: Literal["ok", "failed"] | None
    last_fetch_error: str | None
    created_at: datetime


class SourceCreate(CamelModel):
    """新建信息源 / Create a source."""

    name: Name
    url: HttpUrl
    kind: SourceKind
    is_general: bool = False
    domain_ids: list[uuid.UUID] = []
    enabled: bool = True
    notes: LongText = ""


class SourceUpdate(CamelModel):
    """修改信息源（只改传入的字段）/ Update a source (only the fields sent)."""

    name: Name | None = None
    url: HttpUrl | None = None
    kind: SourceKind | None = None
    is_general: bool | None = None
    domain_ids: list[uuid.UUID] | None = None
    enabled: bool | None = None
    notes: LongText | None = None
