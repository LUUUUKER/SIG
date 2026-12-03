"""
概览 / Overview
---------------
数据库测试用的小工厂：快速造出合法的领域、信息源、聚类、文章、文件夹，并提供"期望违反约束"的断言。
Small factories for database tests plus an assertion helper for expected constraint violations.

包含 / Contents
- make_domain / make_source / make_article / make_collection：写入并 flush 一条合法记录。
- expect_integrity_error(session, action)：在保存点中执行 action，断言抛出 IntegrityError，
  且只回滚该保存点，Session 仍可继续使用。
  Run action inside a savepoint, assert IntegrityError, and keep the session usable.
"""

from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Article, Collection, Domain, EventCluster, Source

FIXED_TIME = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)


def make_domain(session: Session, slug: str = "games", name: str = "游戏") -> Domain:
    """合法领域 / A valid domain."""
    domain = Domain(slug=slug, name=name, description="测试领域", sort_order=100)
    session.add(domain)
    session.flush()
    return domain


def make_source(session: Session, url: str = "https://example.com/feed.xml", domains: list[Domain] | None = None) -> Source:
    """合法信息源 / A valid source."""
    source = Source(name="示例源", url=url, kind="rss", domains=domains or [])
    session.add(source)
    session.flush()
    return source


def make_article(session: Session, domain: Domain, article_id: str = "test-article", **overrides: object) -> Article:
    """
    合法文章（自动建一个事件聚类）/ A valid article with its own event cluster.
    输入 / Input: overrides —— 覆盖任意字段，用于构造非法值。/ override any field to build invalid rows.
    """
    cluster = EventCluster(latest_development_at=FIXED_TIME)
    session.add(cluster)
    session.flush()
    values: dict[str, object] = {
        "id": article_id,
        "domain_id": domain.id,
        "content_type": "news",
        "title": "测试文章",
        "summary": "摘要",
        "key_points": ["要点"],
        "published_at": FIXED_TIME,
        "first_seen_at": FIXED_TIME,
        "event_cluster_id": cluster.id,
        "importance_score": 5,
        "reading_minutes": 3,
    }
    values.update(overrides)
    article = Article(**values)
    session.add(article)
    session.flush()
    return article


def make_collection(session: Session, name: str = "我的收藏", is_system: bool = False) -> Collection:
    """合法文件夹 / A valid collection."""
    collection = Collection(name=name, is_system=is_system)
    session.add(collection)
    session.flush()
    return collection


def expect_integrity_error(session: Session, action: Callable[[], None]) -> None:
    """
    期望违反约束 / Expect a constraint violation.
    步骤 / Steps: 1. 开保存点。2. 执行 action 并 flush。3. 断言 IntegrityError；只回滚保存点。
    """
    with pytest.raises(IntegrityError):
        with session.begin_nested():  # 步骤 1 / Step 1
            action()  # 步骤 2 / Step 2
            session.flush()
