"""
概览 / Overview
---------------
活动搜索与演示对话测试 EV1–EV2、CH1–CH2（3b 起 CH1 也检查新字段：无引用、usesDemoContent=false）。
Event search and demo chat tests (CH1 also checks the 3b fields).
"""

from fastapi.testclient import TestClient

VALID_QUERY = {
    "location": " 洛杉矶 ",
    "radiusMiles": 60,
    "startDate": "2026-12-02",
    "endDate": "2027-01-02",
    "maxBudgetPerPerson": None,
}


def test_event_search_not_connected(client: TestClient) -> None:
    """EV1：合法条件 → not_connected，条件原样（去空白）返回；预算 0 保留为 0。"""
    body = client.post("/api/events/search", json=VALID_QUERY).json()
    assert body["status"] == "not_connected"
    assert body["query"] == {**VALID_QUERY, "location": "洛杉矶"}
    assert "events" not in body

    free_only = client.post("/api/events/search", json={**VALID_QUERY, "maxBudgetPerPerson": 0}).json()
    assert free_only["query"]["maxBudgetPerPerson"] == 0


def test_event_search_validation(client: TestClient) -> None:
    """EV2：日期反向、范围 0 / 501 / 1.5、预算负数、地点空白 → 422 并带逐项原因。"""
    invalid_queries = [
        {**VALID_QUERY, "endDate": "2026-12-01"},
        {**VALID_QUERY, "radiusMiles": 0},
        {**VALID_QUERY, "radiusMiles": 501},
        {**VALID_QUERY, "radiusMiles": 1.5},
        {**VALID_QUERY, "maxBudgetPerPerson": -1},
        {**VALID_QUERY, "location": "   "},
    ]
    for query in invalid_queries:
        response = client.post("/api/events/search", json=query)
        assert response.status_code == 422, query
        assert response.json()["error"]["details"], query


def test_chat_demo_reply(client: TestClient) -> None:
    """CH1：文章上下文 → 含标题与"演示"、isDemo、无引用、usesDemoContent=false；信息流上下文 → "当前关联"。"""
    article_reply = client.post(
        "/api/chat",
        json={"text": "背景是什么？", "contextRef": {"kind": "article", "id": "news-ai-agents", "label": "文章 A"}},
    ).json()
    assert "我们正在讨论「文章 A」" in article_reply["content"]
    assert "演示" in article_reply["content"] and article_reply["isDemo"] is True
    assert article_reply["citations"] == [] and article_reply["usesDemoContent"] is False

    feed_reply = client.post(
        "/api/chat", json={"text": "最近有什么？", "contextRef": {"kind": "feed", "label": "为你精选 · 新闻"}}
    ).json()
    assert feed_reply["content"].startswith("当前关联：为你精选 · 新闻。")


def test_chat_validation(client: TestClient) -> None:
    """CH2：空白文本、缺少 contextRef、kind 非法 → 422。"""
    context = {"kind": "feed", "label": "为你精选"}
    assert client.post("/api/chat", json={"text": "   ", "contextRef": context}).status_code == 422
    assert client.post("/api/chat", json={"text": "你好"}).status_code == 422
    assert client.post("/api/chat", json={"text": "你好", "contextRef": {**context, "kind": "video"}}).status_code == 422
