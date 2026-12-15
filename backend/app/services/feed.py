"""
概览 / Overview
---------------
信息流的业务逻辑。/ Business logic for the feed.

包含 / Contents
- FeedResult：信息流结果（ORM 对象，交给接口层序列化）。/ feed result as ORM objects.
- get_feed(session, now, include_demo=True)：组装信息流（4b-2：精选文章只取 14 天内；真实模式不含演示文章）。
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Article
from app.repositories import articles as articles_repo
from app.repositories import domains as domains_repo
from app.repositories import refresh_runs as refresh_runs_repo
from app.services.freshness import curated_since, feed_window
from app.services.headlines import pick_headlines


@dataclass
class FeedResult:
    last_run_at: datetime | None
    articles: list[Article]
    headlines: list[Article]


def get_feed(session: Session, now: datetime, include_demo: bool = True) -> FeedResult:
    """
    组装信息流 / Assemble the feed.
    输入 / Input: session、now、include_demo（演示模式为 True；真实模式为 False，演示文章只留在收藏夹）。
    输出 / Output: FeedResult。
    步骤 / Steps
    1. 按 24 小时窗口取候选文章（SQL 过滤；精选文章取最近 14 天；排除归档领域；按 include_demo 决定是否含演示文章）。
       Load candidates: 24h for news, 14 days for long reads, archived domains excluded, demo optional.
    2. 按启用领域的顺序挑头版。/ Pick headlines in active-domain order.
    3. 取上次成功更新的时间。/ Read the last successful refresh time.
    """
    window_start, window_end = feed_window(now)
    articles = articles_repo.list_feed_candidates(  # 步骤 1 / Step 1
        session, window_start, window_end, curated_since(now), include_demo
    )
    domain_order = [domain.id for domain in domains_repo.list_active(session)]
    headlines = pick_headlines(articles, now, domain_order)  # 步骤 2 / Step 2
    last_run_at = refresh_runs_repo.latest_succeeded_finished_at(session)  # 步骤 3 / Step 3
    return FeedResult(last_run_at=last_run_at, articles=articles, headlines=headlines)
