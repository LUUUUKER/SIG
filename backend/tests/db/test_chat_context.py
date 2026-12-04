"""
概览 / Overview
---------------
对话材料测试 CT1–CT2（阶段 3b，sig_test 库，事务回滚；演示数据写入时间与接口测试相同）：
- CT1：文章页——[1] 为当前文章（完整摘要、要点、来源、已缓存的深度分析、演示标记）；同一事件的其他文章
  最多 3 篇、最新在前、排除归档领域、只带简要摘要；文章不存在 → 信息流材料 + 说明；归档领域的文章仍可讨论。
- CT2：信息流页——按重要度、再按发布时间排序取前 20 篇，过期新闻与归档领域不进入，长摘要截到 200 字；
  活动页没有材料、附活动说明。
Chat material tests for the article, feed and events pages.

包含 / Contents
- 辅助 / Helpers: seed(session)、domain(session, slug)、archive(session, slug)、context_for(kind, id)。
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.demo.seed import seed_demo
from app.models import ArticleAnalysis, Domain
from app.repositories import articles as articles_repo
from app.schemas.chat import ContextRefIn
from app.services.chat_context import (
    ARTICLE_UNAVAILABLE_NOTE,
    EVENTS_NOTE,
    build_chat_context,
)
from tests.db.factories import make_article

NOW = datetime(2026, 12, 2, 19, 0, tzinfo=UTC)
DEMO_FEED_BY_RANK = [
    "news-ai-agents",
    "news-github-stars",
    "news-policy-source",
    "news-tech-ecosystem",
    "news-finance-capex",
    "news-ai-landing",
    "news-sports-nba",
    "people-ai-researchers",
    "news-film-weekend",
    *[f"curated-{number}" for number in range(1, 8)],
]


def domain(session: Session, slug: str) -> Domain:
    """按 slug 取领域 / Domain by slug."""
    return session.scalars(select(Domain).where(Domain.slug == slug)).one()


def archive(session: Session, slug: str) -> None:
    """归档领域 / Archive a domain."""
    domain(session, slug).archived_at = NOW
    session.flush()


def context_for(kind: str, article_id: str | None = None, label: str = "页面") -> ContextRefIn:
    """阅读上下文 / A reading context."""
    return ContextRefIn(kind=kind, id=article_id, label=label)  # type: ignore[arg-type]


def test_article_context_has_the_full_article_analysis_and_same_event_articles(db_session: Session) -> None:
    """CT1（文章页）"""
    seed_demo(db_session, NOW)
    article = articles_repo.get(db_session, "news-ai-agents")
    assert article is not None
    db_session.add(
        ArticleAnalysis(article_id=article.id, analysis="分析正文", open_questions="还要观察什么", generator="test")
    )
    ai, film = domain(db_session, "ai"), domain(db_session, "film")
    for hours_ago, sibling_id, sibling_domain in [
        (1, "sibling-film", film),
        (2, "sibling-a", ai),
        (3, "sibling-b", ai),
        (4, "sibling-c", ai),
        (5, "sibling-d", ai),
    ]:
        make_article(
            db_session,
            sibling_domain,
            sibling_id,
            event_cluster_id=article.event_cluster_id,
            published_at=NOW - timedelta(hours=hours_ago),
            summary="长" * 250,
        )
    archive(db_session, "film")

    context = build_chat_context(db_session, context_for("article", "news-ai-agents", "文章 A"), NOW)

    assert (context.kind, context.label, context.note, context.uses_demo_content) == ("article", "文章 A", None, True)
    first = context.materials[0]
    assert (first.index, first.article_id, first.title, first.summary) == (1, article.id, article.title, article.summary)
    assert first.key_points == tuple(article.key_points) and len(first.key_points) == 3
    assert (first.domain_name, first.publisher, first.is_demo) == ("AI", "研究阅读专题", True)
    assert first.url == "https://www.anthropic.com/engineering/building-effective-agents"
    assert first.analysis == "分析正文\n待观察：还要观察什么"
    siblings = context.materials[1:]
    assert [(item.index, item.article_id) for item in siblings] == [(2, "sibling-a"), (3, "sibling-b"), (4, "sibling-c")]
    assert all(item.key_points == () and item.analysis is None and not item.is_demo for item in siblings)
    assert siblings[0].summary == "长" * 200 + "…"


def test_article_context_falls_back_to_the_feed_and_keeps_archived_articles(db_session: Session) -> None:
    """CT1（文章不存在 / 归档领域）"""
    seed_demo(db_session, NOW)

    missing = build_chat_context(db_session, context_for("article", "no-such-article"), NOW)
    assert missing.note == ARTICLE_UNAVAILABLE_NOTE and missing.kind == "article"
    assert [item.article_id for item in missing.materials] == DEMO_FEED_BY_RANK

    archive(db_session, "film")
    archived = build_chat_context(db_session, context_for("article", "news-film-weekend"), NOW)
    assert archived.note is None
    assert [item.article_id for item in archived.materials] == ["news-film-weekend"]


def test_feed_context_ranks_top_twenty_and_events_have_no_materials(db_session: Session) -> None:
    """CT2"""
    seed_demo(db_session, NOW)
    archive(db_session, "film")
    ai = domain(db_session, "ai")
    make_article(db_session, ai, "extra-long", importance_score=10, published_at=NOW - timedelta(hours=1), summary="长" * 300)
    for number in range(1, 8):
        make_article(db_session, ai, f"extra-low-{number}", importance_score=1, published_at=NOW - timedelta(hours=number))

    context = build_chat_context(db_session, context_for("feed", label="为你精选 · 新闻"), NOW)

    expected = (
        ["extra-long"]
        + [item for item in DEMO_FEED_BY_RANK if item not in ("news-film-weekend", "curated-7")]
        + [f"extra-low-{number}" for number in range(1, 6)]
    )
    assert [item.article_id for item in context.materials] == expected
    assert [item.index for item in context.materials] == list(range(1, 21))
    assert context.materials[0].summary == "长" * 200 + "…" and context.materials[0].key_points == ()
    assert (context.kind, context.label, context.note, context.uses_demo_content) == ("feed", "为你精选 · 新闻", None, True)

    events = build_chat_context(db_session, context_for("events", label="近期活动"), NOW)
    assert (events.materials, events.note, events.uses_demo_content) == ([], EVENTS_NOTE, False)
