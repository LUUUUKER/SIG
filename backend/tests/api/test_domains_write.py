"""
概览 / Overview
---------------
领域写操作测试 DM1–DM5：新建与 slug、部分修改、归档、恢复、重排。
Domain write tests DM1–DM5: create and slugs, partial update, archive, restore, reorder.
"""

import re

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Domain, Source, source_domains


def _domain_id(client: TestClient, slug: str) -> str:
    """按 slug 找 ID（含归档）/ Find a domain id by slug, archived included."""
    domains = client.get("/api/domains", params={"includeArchived": "true"}).json()
    return next(domain["id"] for domain in domains if domain["slug"] == slug)


def test_create_domain_slugs_conflicts_and_order(client: TestClient) -> None:
    """DM1：英文名 → 可读 slug；中文名 → d-xxxxxx；同名 409；空白 422；新领域排在最后。"""
    games = client.post("/api/domains", json={"name": "Board Games!", "description": "桌游", "mark": "♟"})
    assert games.status_code == 201
    assert games.json()["slug"] == "board-games"
    assert games.json()["mark"] == "♟"

    chinese = client.post("/api/domains", json={"name": "游戏"}).json()
    assert re.fullmatch(r"d-[0-9a-f]{6}", chinese["slug"])
    assert chinese["mark"] == "◇"

    duplicate = client.post("/api/domains", json={"name": "AI"})
    assert duplicate.status_code == 409 and duplicate.json()["error"]["code"] == "conflict"
    blank = client.post("/api/domains", json={"name": "   "})
    assert blank.status_code == 422 and blank.json()["error"]["code"] == "validation_error"

    slugs = [domain["slug"] for domain in client.get("/api/domains").json()]
    assert slugs[-2:] == ["board-games", chinese["slug"]]


def test_update_domain_partial_and_slug_stable(client: TestClient) -> None:
    """DM2：只改说明时其他不变；改名后 slug 不变；改成别的启用领域的名字 → 409。"""
    ai_id = _domain_id(client, "ai")
    before = client.get("/api/domains").json()[0]

    described = client.patch(f"/api/domains/{ai_id}", json={"description": "新说明"}).json()
    assert described["description"] == "新说明"
    assert (described["name"], described["mark"], described["sortOrder"]) == (before["name"], before["mark"], before["sortOrder"])

    renamed = client.patch(f"/api/domains/{ai_id}", json={"name": "人工智能"}).json()
    assert (renamed["name"], renamed["slug"]) == ("人工智能", "ai")

    clash = client.patch(f"/api/domains/{ai_id}", json={"name": "科技"})
    assert clash.status_code == 409
    assert client.patch("/api/domains/00000000-0000-0000-0000-000000000000", json={"name": "x"}).status_code == 404


def test_archive_domain_hides_it_and_drops_tags(client: TestClient, seeded_session: Session) -> None:
    """DM3：归档后默认列表不显示、includeArchived 可见；信息源上的该标签解除；重复归档仍 204。"""
    ai_id = _domain_id(client, "ai")

    assert client.delete(f"/api/domains/{ai_id}").status_code == 204
    assert "ai" not in [domain["slug"] for domain in client.get("/api/domains").json()]
    archived = next(d for d in client.get("/api/domains", params={"includeArchived": "true"}).json() if d["slug"] == "ai")
    assert archived["archivedAt"] is not None

    remaining_ai_tags = seeded_session.scalar(
        select(func.count()).select_from(source_domains).join(Domain).where(Domain.slug == "ai")
    )
    assert remaining_ai_tags == 0
    assert client.delete(f"/api/domains/{ai_id}").status_code == 204


def test_restore_domain(client: TestClient, seeded_session: Session) -> None:
    """DM4：恢复后回到列表；同名被占用 → 409；标签不会自动加回。"""
    film_id = _domain_id(client, "film")
    client.delete(f"/api/domains/{film_id}")

    restored = client.post(f"/api/domains/{film_id}/restore")
    assert restored.status_code == 200 and restored.json()["archivedAt"] is None
    assert "film" in [domain["slug"] for domain in client.get("/api/domains").json()]
    bfi = seeded_session.scalar(select(Source).where(Source.name == "BFI"))
    seeded_session.refresh(bfi)
    assert bfi.domains == []

    client.delete(f"/api/domains/{film_id}")
    client.post("/api/domains", json={"name": "影视"})
    assert client.post(f"/api/domains/{film_id}/restore").status_code == 409


def test_reorder_domains(client: TestClient) -> None:
    """DM5：按传入顺序排序；不完整或含未知 ID → 422。"""
    ids = [domain["id"] for domain in client.get("/api/domains").json()]
    reversed_ids = list(reversed(ids))

    reordered = client.put("/api/domains/order", json={"ids": reversed_ids})
    assert reordered.status_code == 200
    assert [domain["id"] for domain in reordered.json()] == reversed_ids
    assert [domain["id"] for domain in client.get("/api/domains").json()] == reversed_ids

    assert client.put("/api/domains/order", json={"ids": ids[:-1]}).status_code == 422
    unknown = ids[:-1] + ["00000000-0000-0000-0000-000000000000"]
    assert client.put("/api/domains/order", json={"ids": unknown}).status_code == 422
