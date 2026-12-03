"""
概览 / Overview
---------------
文章、分析与收藏夹接口测试 A5–A8。/ Article, analysis and collection API tests A5–A8.
"""

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ArticleAnalysis, Collection, CollectionItem, Domain
from tests.api.conftest import FIXED_NOW
from tests.db.factories import make_collection


def test_article_detail_and_not_found(client: TestClient, seeded_session: Session) -> None:
    """A5：字段齐全；不存在与未知路由都是统一的 404 格式；归档领域的文章仍可打开。"""
    body = client.get("/api/articles/news-ai-agents").json()
    assert body["domain"]["slug"] == "ai"
    assert body["contentType"] == "news"
    assert body["keyPoints"] and body["sources"][0]["url"].startswith("https://")
    assert body["latestDevelopmentAt"] > body["publishedAt"]  # 该演示文章 1 小时前有新进展

    missing = client.get("/api/articles/missing")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"
    assert client.get("/api/nope").json() == {"error": {"code": "not_found", "message": "资源不存在"}}

    film = seeded_session.scalar(select(Domain).where(Domain.slug == "film"))
    film.archived_at = FIXED_NOW
    seeded_session.flush()
    assert client.get("/api/articles/news-film-weekend").status_code == 200


def test_analysis_generated_once_and_cached(client: TestClient, seeded_session: Session) -> None:
    """A6：首次生成并写库；再次请求返回同一份；不存在的文章 404。"""
    first = client.get("/api/articles/news-ai-agents/analysis")
    assert first.status_code == 200
    assert first.json()["generator"] == "demo" and first.json()["isDemo"] is True

    second = client.get("/api/articles/news-ai-agents/analysis")
    assert second.json() == first.json()
    stored = seeded_session.scalar(
        select(func.count()).select_from(ArticleAnalysis).where(ArticleAnalysis.article_id == "news-ai-agents")
    )
    assert stored == 1

    assert client.get("/api/articles/missing/analysis").status_code == 404


def test_collections_and_items(client: TestClient, seeded_session: Session) -> None:
    """A7：系统文件夹在前、数量正确；文章按加入时间倒序并带备注；404 与 422 均为统一格式。"""
    system_folder = seeded_session.scalar(select(Collection).where(Collection.is_system.is_(True)))
    must_read = make_collection(seeded_session, name="AI 必读")
    seeded_session.add_all(
        [
            CollectionItem(collection_id=must_read.id, article_id="news-ai-agents", added_at=FIXED_NOW - timedelta(hours=2), note="边界问题"),
            CollectionItem(collection_id=must_read.id, article_id="curated-1", added_at=FIXED_NOW - timedelta(hours=1)),
        ]
    )
    seeded_session.flush()

    folders = client.get("/api/collections").json()
    assert [folder["name"] for folder in folders] == [system_folder.name, "AI 必读"]
    assert [folder["itemCount"] for folder in folders] == [0, 2]
    assert folders[0]["isSystem"] is True

    items = client.get(f"/api/collections/{must_read.id}/items").json()
    assert [item["article"]["id"] for item in items] == ["curated-1", "news-ai-agents"]
    assert items[1]["note"] == "边界问题"

    missing = client.get("/api/collections/00000000-0000-0000-0000-000000000000/items")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "not_found"
    invalid = client.get("/api/collections/abc/items")
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "validation_error"
    assert invalid.json()["error"]["details"][0]["loc"] == ["path", "collection_id"]


def test_article_collections(client: TestClient, seeded_session: Session) -> None:
    """A8：返回包含该文章的文件夹 ID；文章不存在 404。"""
    system_folder = seeded_session.scalar(select(Collection).where(Collection.is_system.is_(True)))
    favourites = make_collection(seeded_session, name="最爱")
    seeded_session.add_all(
        [
            CollectionItem(collection_id=system_folder.id, article_id="news-sports-nba"),
            CollectionItem(collection_id=favourites.id, article_id="news-sports-nba"),
        ]
    )
    seeded_session.flush()

    body = client.get("/api/articles/news-sports-nba/collections").json()
    assert set(body["collectionIds"]) == {str(system_folder.id), str(favourites.id)}
    assert client.get("/api/articles/news-ai-agents/collections").json() == {"collectionIds": []}
    assert client.get("/api/articles/missing/collections").status_code == 404
