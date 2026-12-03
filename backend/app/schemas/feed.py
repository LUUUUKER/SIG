"""
概览 / Overview
---------------
信息流的接口模型。/ API model for the feed.

包含 / Contents
- FeedOut：上次成功更新时间（没有则 null）、文章（时间倒序）、头版（按领域顺序）。
  Last successful refresh time (null if none), articles (newest first) and headlines (domain order).
"""

from datetime import datetime

from app.schemas.article import ArticleOut
from app.schemas.common import CamelModel


class FeedOut(CamelModel):
    """信息流 / Feed."""

    last_run_at: datetime | None
    articles: list[ArticleOut]
    headlines: list[ArticleOut]
