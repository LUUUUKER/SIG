"""
概览 / Overview
---------------
种子数据测试 SD1–SD4：首次写入内容正确；重复执行不重复；reset 刷新时间但保留已收藏；不动用户自建数据。
Seed tests SD1–SD4: correct first run; idempotent; reset refreshes timestamps but keeps saved items;
user-created data is never touched.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.demo.demo_content import DEFAULT_DOMAINS, DEMO_SOURCES, build_demo_articles
from app.demo.seed import seed_demo
from app.models import Article, ArticleSource, Collection, CollectionItem, Domain, EventCluster, Source
from tests.db.factories import make_collection, make_domain, make_source

FIRST_RUN = datetime(2026, 12, 2, 19, 0, tzinfo=UTC)
TWO_DAYS_LATER = FIRST_RUN + timedelta(days=2)
DEMO_ARTICLE_COUNT = len(build_demo_articles(FIRST_RUN))


def _count(session: Session, model: type) -> int:
    """表行数 / Row count."""
    return session.scalar(select(func.count()).select_from(model)) or 0


def test_seed_on_empty_database(db_session: Session) -> None:
    """SD1：7 个领域按顺序、系统文件夹、演示信息源与标签、演示文章、聚类与原文链接齐全。"""
    summary = seed_demo(db_session, FIRST_RUN)

    slugs = list(db_session.scalars(select(Domain.slug).order_by(Domain.sort_order)))
    assert slugs == [domain.slug for domain in DEFAULT_DOMAINS]
    system_folder = db_session.scalar(select(Collection).where(Collection.is_system.is_(True)))
    assert system_folder is not None and system_folder.name == "稍后阅读"

    sources = list(db_session.scalars(select(Source)))
    assert len(sources) == len(DEMO_SOURCES)
    assert all(len(source.domains) == 1 for source in sources)

    articles = list(db_session.scalars(select(Article)))
    assert len(articles) == DEMO_ARTICLE_COUNT
    assert all(article.is_demo for article in articles)
    assert _count(db_session, EventCluster) == DEMO_ARTICLE_COUNT
    links = list(db_session.scalars(select(ArticleSource)))
    assert len(links) == DEMO_ARTICLE_COUNT
    assert all(link.source_id is not None for link in links)

    assert (summary.domains_created, summary.sources_created, summary.articles_inserted) == (
        len(DEFAULT_DOMAINS),
        len(DEMO_SOURCES),
        DEMO_ARTICLE_COUNT,
    )


def test_seed_twice_creates_no_duplicates(db_session: Session) -> None:
    """SD2：连续执行两次，第二次什么都不新增。"""
    seed_demo(db_session, FIRST_RUN)
    counts_after_first = [_count(db_session, model) for model in (Domain, Collection, Source, Article, EventCluster)]

    second = seed_demo(db_session, FIRST_RUN)

    assert [_count(db_session, model) for model in (Domain, Collection, Source, Article, EventCluster)] == counts_after_first
    assert (second.domains_created, second.sources_created, second.articles_inserted) == (0, 0, 0)
    assert second.system_collection_created is False


def test_reset_refreshes_unsaved_and_keeps_saved(db_session: Session) -> None:
    """SD3：reset 后未收藏的演示文章时间刷新；已收藏的保持原样。"""
    seed_demo(db_session, FIRST_RUN)
    system_folder = db_session.scalar(select(Collection).where(Collection.is_system.is_(True)))
    db_session.add(CollectionItem(collection_id=system_folder.id, article_id="news-ai-agents"))
    db_session.flush()

    summary = seed_demo(db_session, TWO_DAYS_LATER, reset=True)
    db_session.expire_all()

    saved = db_session.get(Article, "news-ai-agents")
    refreshed = db_session.get(Article, "news-sports-nba")
    assert saved.published_at == FIRST_RUN - timedelta(hours=3)
    assert refreshed.published_at == TWO_DAYS_LATER - timedelta(hours=14)
    assert summary.articles_kept_saved == 1
    assert summary.articles_replaced == DEMO_ARTICLE_COUNT - 1
    assert _count(db_session, Article) == DEMO_ARTICLE_COUNT


def test_seed_keeps_user_created_data(db_session: Session) -> None:
    """SD4：自建领域、信息源、文件夹以及归档状态，在 seed 与 reset 之后都保持不变。"""
    games = make_domain(db_session, slug="games", name="游戏")
    make_source(db_session, url="https://example.com/games.xml", domains=[games])
    make_collection(db_session, name="周末读")
    seed_demo(db_session, FIRST_RUN)
    film = db_session.scalar(select(Domain).where(Domain.slug == "film"))
    film.archived_at = FIRST_RUN
    db_session.flush()

    seed_demo(db_session, TWO_DAYS_LATER)
    seed_demo(db_session, TWO_DAYS_LATER, reset=True)
    db_session.expire_all()

    assert db_session.scalar(select(Domain).where(Domain.slug == "games")) is not None
    assert db_session.scalar(select(Source).where(Source.url == "https://example.com/games.xml")) is not None
    assert db_session.scalar(select(Collection).where(Collection.name == "周末读")) is not None
    assert db_session.scalar(select(Domain).where(Domain.slug == "film")).archived_at == FIRST_RUN
    assert _count(db_session, Domain) == len(DEFAULT_DOMAINS) + 1
