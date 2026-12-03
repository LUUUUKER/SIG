"""
概览 / Overview
---------------
信息源接口测试 SR1–SR4：新建、标签规则、部分修改、删除。
Source API tests SR1–SR4: create, tagging rules, partial update, delete.
"""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ArticleSource


def _domain_ids(client: TestClient) -> dict[str, str]:
    """slug → id（含归档）/ slug → id, archived included."""
    domains = client.get("/api/domains", params={"includeArchived": "true"}).json()
    return {domain["slug"]: domain["id"] for domain in domains}


def test_create_source(client: TestClient) -> None:
    """SR1：标签、general、启用状态正确；url 格式错误 → 422；url 重复 → 409。"""
    domains = _domain_ids(client)
    created = client.post(
        "/api/sources",
        json={"name": "Hacker News", "url": "https://news.ycombinator.com/rss", "kind": "rss", "domainIds": [domains["tech"], domains["github"]]},
    )
    assert created.status_code == 201
    body = created.json()
    assert [tag["slug"] for tag in body["domains"]] == ["tech", "github"]
    assert (body["isGeneral"], body["enabled"], body["lastFetchStatus"]) == (False, True, None)
    assert "Hacker News" in [source["name"] for source in client.get("/api/sources").json()]

    bad_url = client.post("/api/sources", json={"name": "坏", "url": "not a url", "kind": "rss", "isGeneral": True})
    assert bad_url.status_code == 422
    duplicate = client.post("/api/sources", json={"name": "重复", "url": "https://news.ycombinator.com/rss", "kind": "rss", "isGeneral": True})
    assert duplicate.status_code == 409


def test_source_tagging_rules(client: TestClient) -> None:
    """SR2：既不 general 也无标签 → 422；含已归档或不存在的领域 → 422；只 general 可以。"""
    domains = _domain_ids(client)
    untagged = client.post("/api/sources", json={"name": "无标签", "url": "https://a.example/rss", "kind": "rss"})
    assert untagged.status_code == 422 and untagged.json()["error"]["code"] == "validation_error"

    client.delete(f"/api/domains/{domains['film']}")
    archived = client.post("/api/sources", json={"name": "归档", "url": "https://b.example/rss", "kind": "rss", "domainIds": [domains["film"]]})
    assert archived.status_code == 422
    unknown = client.post(
        "/api/sources",
        json={"name": "未知", "url": "https://c.example/rss", "kind": "rss", "domainIds": ["00000000-0000-0000-0000-000000000000"]},
    )
    assert unknown.status_code == 422

    general = client.post("/api/sources", json={"name": "综合", "url": "https://d.example/rss", "kind": "rss", "isGeneral": True})
    assert general.status_code == 201 and general.json()["domains"] == []


def test_update_source(client: TestClient) -> None:
    """SR3：传 domainIds 时整体替换标签；只改备注时标签不变；改后违反标签规则 → 422。"""
    domains = _domain_ids(client)
    source = client.post(
        "/api/sources", json={"name": "源", "url": "https://e.example/rss", "kind": "rss", "domainIds": [domains["ai"]]}
    ).json()

    replaced = client.patch(f"/api/sources/{source['id']}", json={"domainIds": [domains["finance"]]}).json()
    assert [tag["slug"] for tag in replaced["domains"]] == ["finance"]

    noted = client.patch(f"/api/sources/{source['id']}", json={"notes": "每天看"}).json()
    assert noted["notes"] == "每天看"
    assert [tag["slug"] for tag in noted["domains"]] == ["finance"]

    assert client.patch(f"/api/sources/{source['id']}", json={"domainIds": []}).status_code == 422


def test_delete_source_keeps_article_links(client: TestClient, seeded_session: Session) -> None:
    """SR4：删除 → 204；已有文章的原文链接保留，source_id 为空；再删 → 404。"""
    bfi = next(source for source in client.get("/api/sources").json() if source["name"] == "BFI")

    assert client.delete(f"/api/sources/{bfi['id']}").status_code == 204
    seeded_session.expire_all()
    film_link = seeded_session.scalar(select(ArticleSource).where(ArticleSource.article_id == "news-film-weekend"))
    assert film_link is not None and film_link.source_id is None
    assert client.get("/api/articles/news-film-weekend").status_code == 200
    assert client.delete(f"/api/sources/{bfi['id']}").status_code == 404
