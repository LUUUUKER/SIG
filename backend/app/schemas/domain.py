"""
概览 / Overview
---------------
领域的接口模型。/ API models for domains.

包含 / Contents
- DomainOut：领域列表中的一项。/ one domain in the list.
- DomainRef：文章里引用的领域（只带显示所需字段）。/ the domain as referenced by an article.
"""

import uuid

from app.schemas.common import CamelModel


class DomainOut(CamelModel):
    """领域 / Domain."""

    id: uuid.UUID
    slug: str
    name: str
    mark: str
    description: str
    sort_order: int


class DomainRef(CamelModel):
    """文章所属领域 / An article's domain."""

    slug: str
    name: str
    mark: str
