"""
概览 / Overview
---------------
信息流接口。/ Feed route.

包含 / Contents
- GET /api/feed：最近 24 小时的新闻与名人动态 + 最近 14 天的精选文章（排除归档领域；真实模式不含演示文章，4b-2）、
  头版、上次成功更新时间。/ News/people inside 24h plus long reads from 14 days, headlines and last run time.
"""

from fastapi import APIRouter

from app.api.deps import DbSession, IncludeDemo, Now
from app.schemas.article import article_to_out
from app.schemas.feed import FeedOut
from app.services import feed as feed_service

router = APIRouter(prefix="/api", tags=["feed"])


@router.get("/feed", response_model=FeedOut)
def get_feed(session: DbSession, now: Now, include_demo: IncludeDemo) -> FeedOut:
    """
    信息流 / Feed.
    步骤 / Steps: 1. 交给 feed_service 组装。2. ORM 对象转成接口模型。
    """
    result = feed_service.get_feed(session, now, include_demo)  # 步骤 1 / Step 1
    return FeedOut(  # 步骤 2 / Step 2
        last_run_at=result.last_run_at,
        articles=[article_to_out(article) for article in result.articles],
        headlines=[article_to_out(article) for article in result.headlines],
    )
