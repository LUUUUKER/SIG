"""
概览 / Overview
---------------
领域与信息流接口测试 A1–A4。/ Domain and feed API tests A1–A4.
A9（4b-2）：精选文章只显示最近 14 天（14 天整仍在、15 天不在）；真实模式下信息流与头版不含演示文章、对话的信息流材料
也不含，已收藏的演示文章仍在收藏夹里。/ 14-day long-read window; live mode hides demo articles outside saved items.
"""

from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import is_demo_mode
from app.demo.demo_content import DEFAULT_DOMAINS
from app.models import Article, Collection, CollectionItem, Domain, RefreshRun
from app.schemas.chat import ContextRefIn
from app.services.chat_context import build_chat_context
from tests.api.conftest import FIXED_NOW
from tests.db.factories import make_article

DEFAULT_SLUGS = [domain.slug for domain in DEFAULT_DOMAINS]


def _parse(value: str) -> datetime:
    """解析接口返回的 ISO 时间 / Parse an ISO timestamp from the API."""
    return datetime.fromisoformat(value)


def _archive(session: Session, slug: str) -> None:
    """归档领域 / Archive a domain."""
    session.scalar(select(Domain).where(Domain.slug == slug)).archived_at = FIXED_NOW
    session.flush()


def test_domains_list(client: TestClient, seeded_session: Session) -> None:
    """A1：7 个领域按顺序，字段为 camelCase；归档的领域不出现。"""
    response = client.get("/api/domains")
    assert response.status_code == 200
    body = response.json()
    assert [domain["slug"] for domain in body] == DEFAULT_SLUGS
    assert set(body[0]) == {"id", "slug", "name", "mark", "description", "sortOrder", "archivedAt"}

    _archive(seeded_session, "film")
    assert [domain["slug"] for domain in client.get("/api/domains").json()] == DEFAULT_SLUGS[:-1]


def test_feed_contents_order_headlines_and_last_run(client: TestClient, seeded_session: Session) -> None:
    """A2：过期新闻不在、精选全在、时间倒序、代码与领域信息、7 条头版、lastRunAt 规则。"""
    body = client.get("/api/feed").json()
    articles = body["articles"]
    ids = [article["id"] for article in articles]

    assert "news-github-stale" not in ids
    assert len([article for article in articles if article["contentType"] == "curated"]) == 7
    assert len(articles) == 16
    published = [_parse(article["publishedAt"]) for article in articles]
    assert published == sorted(published, reverse=True)
    assert {article["contentType"] for article in articles} == {"news", "people", "curated"}
    assert articles[0]["domain"].keys() == {"slug", "name", "mark"}
    assert all(article["isDemo"] for article in articles)

    headlines = body["headlines"]
    assert [headline["domain"]["slug"] for headline in headlines] == DEFAULT_SLUGS
    assert headlines[0]["id"] == "news-ai-agents"
    assert body["lastRunAt"] is None

    succeeded_at = FIXED_NOW - timedelta(hours=3)
    seeded_session.add_all(
        [
            RefreshRun(status="succeeded", triggered_by="auto", finished_at=succeeded_at),
            RefreshRun(status="failed", triggered_by="manual", finished_at=FIXED_NOW - timedelta(hours=1)),
        ]
    )
    seeded_session.flush()
    assert _parse(client.get("/api/feed").json()["lastRunAt"]) == succeeded_at


def test_feed_hides_archived_domains(client: TestClient, seeded_session: Session) -> None:
    """A3：归档领域的文章与头版从信息流消失。"""
    _archive(seeded_session, "film")
    body = client.get("/api/feed").json()

    assert all(article["domain"]["slug"] != "film" for article in body["articles"])
    assert [headline["domain"]["slug"] for headline in body["headlines"]] == DEFAULT_SLUGS[:-1]


def test_feed_window_boundaries(client: TestClient, seeded_session: Session) -> None:
    """A4：恰好 24h 在、24h+1s 不在；未来 5 分钟在、6 分钟不在。"""
    ai = seeded_session.scalar(select(Domain).where(Domain.slug == "ai"))
    cases = {
        "edge-24h": FIXED_NOW - timedelta(hours=24),
        "past-24h": FIXED_NOW - timedelta(hours=24, seconds=1),
        "future-5m": FIXED_NOW + timedelta(minutes=5),
        "future-6m": FIXED_NOW + timedelta(minutes=6),
    }
    for article_id, published_at in cases.items():
        make_article(seeded_session, ai, article_id, published_at=published_at, importance_score=1)

    ids = {article["id"] for article in client.get("/api/feed").json()["articles"]}

    assert {"edge-24h", "future-5m"} <= ids
    assert not {"past-24h", "future-6m"} & ids


def test_curated_window_and_live_mode_hide_old_and_demo_articles(client: TestClient, seeded_session: Session) -> None:
    """A9"""
    ai = seeded_session.scalar(select(Domain).where(Domain.slug == "ai"))
    for article_id, age in {"curated-13d": 13, "curated-14d": 14, "curated-15d": 15}.items():
        make_article(seeded_session, ai, article_id, content_type="curated", published_at=FIXED_NOW - timedelta(days=age))
    make_article(seeded_session, ai, "real-news", published_at=FIXED_NOW - timedelta(hours=1))
    demo_article = seeded_session.scalars(select(Article).where(Article.is_demo.is_(True)).order_by(Article.id)).first()
    system = seeded_session.scalars(select(Collection).where(Collection.is_system.is_(True))).one()
    if seeded_session.get(CollectionItem, (system.id, demo_article.id)) is None:  # type: ignore[union-attr]
        seeded_session.add(CollectionItem(collection_id=system.id, article_id=demo_article.id))  # type: ignore[union-attr]
        seeded_session.flush()

    demo_feed = client.get("/api/feed").json()
    demo_ids = {article["id"] for article in demo_feed["articles"]}
    assert {"curated-13d", "curated-14d", "real-news"} <= demo_ids and "curated-15d" not in demo_ids
    assert any(article["isDemo"] for article in demo_feed["articles"])

    client.app.dependency_overrides[is_demo_mode] = lambda: False  # type: ignore[attr-defined]
    live_feed = client.get("/api/feed").json()
    assert {article["id"] for article in live_feed["articles"]} == {"curated-13d", "curated-14d", "real-news"}
    assert all(not article["isDemo"] for article in live_feed["headlines"])
    saved_ids = {item["article"]["id"] for item in client.get(f"/api/collections/{system.id}/items").json()}
    assert demo_article.id in saved_ids  # type: ignore[union-attr]

    context_ref = ContextRefIn.model_validate({"kind": "feed", "label": "为你精选"})
    live_context = build_chat_context(seeded_session, context_ref, FIXED_NOW, include_demo=False)
    assert {material.article_id for material in live_context.materials} == {"curated-13d", "curated-14d", "real-news"}
