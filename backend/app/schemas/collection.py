"""
概览 / Overview
---------------
收藏夹的接口模型。/ API models for collections.

包含 / Contents
- CollectionOut：文件夹（含文章数）。/ a folder with its item count.
- CollectionItemOut：文件夹里的一篇文章（含加入时间与备注）。/ one saved article with added time and note.
- CollectionCreate / CollectionUpdate：新建、部分修改文件夹。/ create and partially update a folder.
- CollectionItemWrite：收藏时可顺带写备注（不传则不改）。/ optional note when saving (omit = keep).
- CollectionItemNoteUpdate：修改备注。/ update a note.
- ArticleCollectionsUpdate：一次性设定文章所在的文件夹。/ set all folders of an article at once.
"""

import uuid
from datetime import datetime

from pydantic import Field

from app.schemas.article import ArticleOut
from app.schemas.common import CamelModel, LongText, Name, ShortText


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


class CollectionCreate(CamelModel):
    """新建文件夹 / Create a folder."""

    name: Name
    description: ShortText = ""


class CollectionUpdate(CamelModel):
    """修改文件夹（只改传入的字段）/ Update a folder (only the fields sent)."""

    name: Name | None = None
    description: ShortText | None = None
    sort_order: int | None = Field(default=None, ge=0)


class CollectionItemWrite(CamelModel):
    """收藏 / Save an article, optionally with a note."""

    note: LongText | None = None


class CollectionItemNoteUpdate(CamelModel):
    """修改备注 / Update a note."""

    note: LongText


class ArticleCollectionsUpdate(CamelModel):
    """设定文章所在文件夹 / Set an article's folders (empty list = remove from all)."""

    collection_ids: list[uuid.UUID]
