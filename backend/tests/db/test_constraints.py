"""
概览 / Overview
---------------
数据库约束测试 DB1–DB8：唯一性、取值范围、外键删除行为与部分唯一索引都由数据库强制执行。
Constraint tests DB1–DB8: uniqueness, value ranges, foreign-key delete rules and partial unique
indexes are enforced by the database itself.
"""

from datetime import UTC, datetime

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models import ArticleAnalysis, ArticleSource, CollectionItem, Domain, RefreshRun, Source, source_domains
from tests.db.factories import (
    expect_integrity_error,
    make_article,
    make_collection,
    make_domain,
    make_source,
)


def test_domain_slug_and_active_name_unique(db_session: Session) -> None:
    """DB1：slug 不可重复；未归档领域不可重名；归档后可再建同名领域。"""
    games = make_domain(db_session, slug="games", name="游戏")

    expect_integrity_error(db_session, lambda: db_session.add(Domain(slug="games", name="游戏 2")))
    expect_integrity_error(db_session, lambda: db_session.add(Domain(slug="games-2", name="游戏")))

    games.archived_at = datetime(2026, 12, 1, tzinfo=UTC)
    db_session.flush()
    make_domain(db_session, slug="games-new", name="游戏")


def test_source_url_unique_and_kind_checked(db_session: Session) -> None:
    """DB2：url 不可重复；kind 只能取 rss / github / web / other。"""
    make_source(db_session, url="https://example.com/a.xml")

    expect_integrity_error(
        db_session, lambda: db_session.add(Source(name="重复", url="https://example.com/a.xml", kind="rss"))
    )
    expect_integrity_error(
        db_session, lambda: db_session.add(Source(name="坏类型", url="https://example.com/b.xml", kind="podcast"))
    )


def test_deleting_source_removes_tags_and_keeps_links(db_session: Session) -> None:
    """DB3：删除信息源 → 领域标签一起删除；文章原文链接保留但 source_id 置空。"""
    domain = make_domain(db_session)
    source = make_source(db_session, domains=[domain])
    article = make_article(db_session, domain)
    link = ArticleSource(article_id=article.id, source_id=source.id, url="https://example.com/post", publisher="示例", title="t")
    db_session.add(link)
    db_session.flush()

    db_session.delete(source)
    db_session.flush()
    db_session.expire_all()

    remaining_tags = db_session.scalar(select(func.count()).select_from(source_domains))
    assert remaining_tags == 0
    reloaded_link = db_session.get(ArticleSource, link.id)
    assert reloaded_link is not None
    assert reloaded_link.source_id is None


def test_article_value_checks(db_session: Session) -> None:
    """DB4：内容类型、重要度 0–10、阅读时长 > 0、必须有领域。"""
    domain = make_domain(db_session)

    expect_integrity_error(db_session, lambda: make_article(db_session, domain, "bad-type", content_type="video"))
    expect_integrity_error(db_session, lambda: make_article(db_session, domain, "bad-score", importance_score=11))
    expect_integrity_error(db_session, lambda: make_article(db_session, domain, "bad-minutes", reading_minutes=0))
    expect_integrity_error(db_session, lambda: make_article(db_session, domain, "no-domain", domain_id=None))


def test_collection_items_rules(db_session: Session) -> None:
    """DB5：一篇文章可进多个文件夹；同一文件夹不重复；删文件夹不删文章；被收藏的文章不可删除。"""
    domain = make_domain(db_session)
    article = make_article(db_session, domain)
    reading_list = make_collection(db_session, name="稍后读")
    favourites = make_collection(db_session, name="最爱")

    db_session.add_all(
        [
            CollectionItem(collection_id=reading_list.id, article_id=article.id),
            CollectionItem(collection_id=favourites.id, article_id=article.id, note="很有启发"),
        ]
    )
    db_session.flush()

    expect_integrity_error(
        db_session, lambda: db_session.add(CollectionItem(collection_id=favourites.id, article_id=article.id))
    )
    expect_integrity_error(db_session, lambda: db_session.delete(article))

    db_session.delete(favourites)
    db_session.flush()
    db_session.expire_all()
    assert db_session.get(type(article), article.id) is not None
    remaining = db_session.scalar(select(func.count()).select_from(CollectionItem))
    assert remaining == 1


def test_only_one_system_collection(db_session: Session) -> None:
    """DB6：最多一个系统文件夹。"""
    make_collection(db_session, name="稍后阅读", is_system=True)

    expect_integrity_error(db_session, lambda: make_collection(db_session, name="另一个系统夹", is_system=True))


def test_only_one_running_refresh(db_session: Session) -> None:
    """DB7：同一时间只允许一条 running；succeeded 可以有多条。"""
    db_session.add(RefreshRun(status="running", triggered_by="auto"))
    db_session.flush()

    expect_integrity_error(db_session, lambda: db_session.add(RefreshRun(status="running", triggered_by="manual")))

    db_session.add_all(
        [RefreshRun(status="succeeded", triggered_by="auto"), RefreshRun(status="succeeded", triggered_by="manual")]
    )
    db_session.flush()


def test_analysis_deleted_with_unsaved_article(db_session: Session) -> None:
    """DB8：删除未被收藏的文章 → 它的分析一起删除。"""
    domain = make_domain(db_session)
    article = make_article(db_session, domain)
    db_session.add(ArticleAnalysis(article_id=article.id, analysis="分析", open_questions="问题", generator="demo"))
    db_session.flush()

    db_session.delete(article)
    db_session.flush()

    remaining = db_session.scalar(text("SELECT count(*) FROM article_analyses"))
    assert remaining == 0
