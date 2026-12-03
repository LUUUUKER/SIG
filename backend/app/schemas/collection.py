"""
概览 / Overview
---------------
收藏夹的接口模型。/ API models for collections.

包含 / Contents
- CollectionOut：文件夹（含文章数）。/ a folder with its item count.
- CollectionItemOut：文件夹里的一篇文章（含加入时间与备注）。/ one saved article with added time and note.
"""

import uuid
from datetime import datetime

from app.schemas.article import ArticleOut
from app.schemas.common import CamelModel


class CollectionOut(CamelModel):
    """收藏文件夹 / Collection folder."""

    id: uuid.UUID
    name: str
    description: str
    is_system: bool
    sort_order: int
    item_count: int


class CollectionItemOut(CamelModel):
    """文件夹中的文章 / Saved article."""

    article: ArticleOut
    added_at: datetime
    note: str
