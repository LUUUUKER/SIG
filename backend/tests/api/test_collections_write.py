"""
概览 / Overview
---------------
收藏夹写操作测试 CL1–CL6：文件夹增改删与系统文件夹保护、收藏幂等、备注、删除文件夹、一次性设定、重排。
Collection write tests CL1–CL6.
"""

from fastapi.testclient import TestClient


def _system_folder_id(client: TestClient) -> str:
    """系统文件夹 ID / The system folder id."""
    return next(folder["id"] for folder in client.get("/api/collections").json() if folder["isSystem"])


def test_folder_create_update_and_system_protection(client: TestClient) -> None:
    """CL1：新建、改名、重名 409；"稍后阅读"不能改名、不能删 → 403，但可以改说明。"""
    created = client.post("/api/collections", json={"name": "AI 必读", "description": "值得反复看"})
    assert created.status_code == 201 and created.json()["itemCount"] == 0
    folder_id = created.json()["id"]

    renamed = client.patch(f"/api/collections/{folder_id}", json={"name": "AI 精选"})
    assert renamed.json()["name"] == "AI 精选"
    assert client.post("/api/collections", json={"name": "AI 精选"}).status_code == 409

    system_id = _system_folder_id(client)
    forbidden = client.patch(f"/api/collections/{system_id}", json={"name": "改名"})
    assert forbidden.status_code == 403 and forbidden.json()["error"]["code"] == "forbidden"
    assert client.delete(f"/api/collections/{system_id}").status_code == 403
    assert client.patch(f"/api/collections/{system_id}", json={"description": "待读"}).json()["description"] == "待读"


def test_save_item_is_idempotent(client: TestClient) -> None:
    """CL2：重复收藏不产生第二条、保留原加入时间；可顺带写备注；文章或文件夹不存在 → 404。"""
    system_id = _system_folder_id(client)
    first = client.put(f"/api/collections/{system_id}/items/news-ai-agents")
    assert first.status_code == 200 and first.json()["note"] == ""

    second = client.put(f"/api/collections/{system_id}/items/news-ai-agents", json={"note": "周末读"})
    assert second.json()["addedAt"] == first.json()["addedAt"]
    assert second.json()["note"] == "周末读"
    assert len(client.get(f"/api/collections/{system_id}/items").json()) == 1

    assert client.put(f"/api/collections/{system_id}/items/missing").status_code == 404
    assert client.put("/api/collections/00000000-0000-0000-0000-000000000000/items/news-ai-agents").status_code == 404


def test_update_note_and_unsave(client: TestClient) -> None:
    """CL3：修改备注；不在文件夹里的文章改备注 → 404；取消收藏幂等。"""
    system_id = _system_folder_id(client)
    client.put(f"/api/collections/{system_id}/items/news-sports-nba")

    noted = client.patch(f"/api/collections/{system_id}/items/news-sports-nba", json={"note": "看战术"})
    assert noted.json()["note"] == "看战术"
    assert client.patch(f"/api/collections/{system_id}/items/news-ai-agents", json={"note": "x"}).status_code == 404

    assert client.delete(f"/api/collections/{system_id}/items/news-sports-nba").status_code == 204
    assert client.delete(f"/api/collections/{system_id}/items/news-sports-nba").status_code == 204
    assert client.get(f"/api/collections/{system_id}/items").json() == []


def test_delete_folder_keeps_articles_and_other_saves(client: TestClient) -> None:
    """CL4：删除文件夹 → 204；文章仍在，它在其他文件夹的收藏不受影响。"""
    system_id = _system_folder_id(client)
    folder_id = client.post("/api/collections", json={"name": "临时"}).json()["id"]
    client.put(f"/api/collections/{folder_id}/items/news-ai-agents")
    client.put(f"/api/collections/{system_id}/items/news-ai-agents")

    assert client.delete(f"/api/collections/{folder_id}").status_code == 204
    assert client.get("/api/articles/news-ai-agents").status_code == 200
    assert client.get("/api/articles/news-ai-agents/collections").json() == {"collectionIds": [system_id]}
    assert client.get(f"/api/collections/{folder_id}/items").status_code == 404


def test_set_article_collections(client: TestClient) -> None:
    """CL5：一次性设定——新增、移除、保留原备注；文件夹不存在 → 422；文章不存在 → 404。"""
    system_id = _system_folder_id(client)
    keep_id = client.post("/api/collections", json={"name": "保留"}).json()["id"]
    drop_id = client.post("/api/collections", json={"name": "移除"}).json()["id"]
    client.put(f"/api/collections/{keep_id}/items/curated-1", json={"note": "原备注"})
    client.put(f"/api/collections/{drop_id}/items/curated-1")

    result = client.put("/api/articles/curated-1/collections", json={"collectionIds": [keep_id, system_id]})
    assert result.status_code == 200
    assert set(result.json()["collectionIds"]) == {keep_id, system_id}
    assert client.get(f"/api/collections/{keep_id}/items").json()[0]["note"] == "原备注"
    assert client.get(f"/api/collections/{drop_id}/items").json() == []

    unknown = client.put("/api/articles/curated-1/collections", json={"collectionIds": ["00000000-0000-0000-0000-000000000000"]})
    assert unknown.status_code == 422
    assert client.put("/api/articles/missing/collections", json={"collectionIds": []}).status_code == 404
    assert client.put("/api/articles/curated-1/collections", json={"collectionIds": []}).json() == {"collectionIds": []}


def test_reorder_collections(client: TestClient) -> None:
    """CL6：重排用户文件夹生效，系统文件夹始终第一；不完整 → 422。"""
    first_id = client.post("/api/collections", json={"name": "甲"}).json()["id"]
    second_id = client.post("/api/collections", json={"name": "乙"}).json()["id"]

    reordered = client.put("/api/collections/order", json={"ids": [second_id, first_id]})
    assert reordered.status_code == 200
    names = [folder["name"] for folder in reordered.json()]
    assert names == ["稍后阅读", "乙", "甲"]
    assert client.put("/api/collections/order", json={"ids": [second_id]}).status_code == 422
