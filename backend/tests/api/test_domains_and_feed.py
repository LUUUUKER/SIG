"""
概览 / Overview
---------------
领域与信息流接口测试 A1–A4。/ Domain and feed API tests A1–A4.
"""

from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.demo.demo_content import DEFAULT_DOMAINS
from app.models import Domain, RefreshRun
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
