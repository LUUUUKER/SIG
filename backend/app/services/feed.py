"""
概览 / Overview
---------------
信息流与领域列表的业务逻辑。/ Business logic for the feed and the domain list.

包含 / Contents
- FeedResult：信息流结果（ORM 对象，交给接口层序列化）。/ feed result as ORM objects.
- list_domains(session)：启用中的领域。/ active domains.
- get_feed(session, now)：组装信息流。/ assemble the feed.
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Article, Domain
from app.repositories import articles as articles_repo
from app.repositories import domains as domains_repo
from app.repositories import refresh_runs as refresh_runs_repo
from app.services.freshness import feed_window
from app.services.headlines import pick_headlines


@dataclass
class FeedResult:
    last_run_at: datetime | None
    articles: list[Article]
    headlines: list[Article]


def list_domains(session: Session) -> list[Domain]:
    """启用中的领域 / Active domains in display order."""
    return domains_repo.list_active(session)


def get_feed(session: Session, now: datetime) -> FeedResult:
    """
    组装信息流 / Assemble the feed.
    输入 / Input: session、now。
    输出 / Output: FeedResult。
    步骤 / Steps
    1. 按 24 小时窗口取候选文章（SQL 过滤；精选文章不受窗口限制；排除归档领域）。
       Load candidates via the 24h window (long reads exempt; archived domains excluded).
    2. 按启用领域的顺序挑头版。/ Pick headlines in active-domain order.
    3. 取上次成功更新的时间。/ Read the last successful refresh time.
    """
    window_start, window_end = feed_window(now)
    articles = articles_repo.list_feed_candidates(session, window_start, window_end)  # 步骤 1 / Step 1
    domain_order = [domain.id for domain in domains_repo.list_active(session)]
    headlines = pick_headlines(articles, now, domain_order)  # 步骤 2 / Step 2
    last_run_at = refresh_runs_repo.latest_succeeded_finished_at(session)  # 步骤 3 / Step 3
    return FeedResult(last_run_at=last_run_at, articles=articles, headlines=headlines)
