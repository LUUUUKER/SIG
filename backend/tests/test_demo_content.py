"""
概览 / Overview
---------------
演示内容纯函数测试 DC1（不需要数据库）。
Pure-function test DC1 for the demo content (no database).

包含 / Contents
- test_build_demo_articles_covers_domains_and_window (DC1)：覆盖 7 个领域；新闻与名人动态都在 24h 内，
  唯一例外是 30h 前的过期新闻；每篇都有原文链接并指向某个演示信息源；时间必须带时区。
  Covers all seven domains; news/people inside 24h except the single 30h stale item; every article
  links to a demo source; naive datetimes are rejected.
"""

from datetime import UTC, datetime, timedelta

import pytest

from app.demo.demo_content import (
    CONTENT_TYPE_CODES,
    DEFAULT_DOMAINS,
    DEMO_SOURCES,
    build_demo_articles,
    demo_cluster_id,
)

NOW = datetime(2026, 12, 2, 19, 0, tzinfo=UTC)
STALE_ARTICLE_ID = "news-github-stale"


def test_build_demo_articles_covers_domains_and_window() -> None:
    """DC1"""
    articles = build_demo_articles(NOW)
    demo_source_urls = {source.url for source in DEMO_SOURCES}

    assert len(articles) == 17
    assert {article.domain_slug for article in articles} == {domain.slug for domain in DEFAULT_DOMAINS}
    assert {article.content_type for article in articles} <= set(CONTENT_TYPE_CODES.values())
    assert len({article.id for article in articles}) == len(articles)

    time_bound = [article for article in articles if article.content_type in ("news", "people")]
    outside_window = [article.id for article in time_bound if NOW - article.published_at > timedelta(hours=24)]
    assert outside_window == [STALE_ARTICLE_ID]
    assert all(article.published_at <= NOW for article in articles)

    assert all(article.link.url and article.link.source_url in demo_source_urls for article in articles)
    assert demo_cluster_id("news-ai-agents") == demo_cluster_id("news-ai-agents")
    assert demo_cluster_id("news-ai-agents") != demo_cluster_id("news-sports-nba")

    with pytest.raises(ValueError):
        build_demo_articles(datetime(2026, 12, 2, 19, 0))
