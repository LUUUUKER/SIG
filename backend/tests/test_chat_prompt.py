"""
概览 / Overview
---------------
对话请求拼装与引用解析测试 CP1、CI1（阶段 3b，不需要数据库，不联网）：
- CP1：build_llm_request——消息顺序（规则 → 材料 → 历史 → 本条）；规则中有洛杉矶时间与用户所在页面；
  材料文本带编号、演示标记、来源、要点、深度分析；只有存在演示材料时才写演示警告；无材料时写明并附说明。
- CI1：extract_citations——有效编号保留并按首次出现排序、重复只算一次；不存在的编号（含 [0]）从正文删除；
  没有编号时返回原文与空列表。
- CP2（3c-1）：给了管理清单 → 第三条 system 为清单文本、附 7 个管理工具（参数均为严格模式：全部必填、无额外属性），
  规则第 6 条要求用工具提出修改并等确认；没给清单 → 没有工具。
Request assembly and citation parsing tests.

包含 / Contents
- 辅助 / Helpers: material(...)、chat_request(...)。
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from app.schemas.chat import ChatRequestIn
from app.services.chat_context import EVENTS_NOTE, ChatContext, ChatMaterial
from app.services.chat_management import DomainEntry, ManagementSnapshot, render_snapshot
from app.services.chat_prompt import DEMO_WARNING, SYSTEM_RULES, build_llm_request
from app.services.chat_tools import MANAGEMENT_TOOLS
from app.services.citations import Citation, extract_citations

NOW = datetime(2026, 12, 2, 19, 0, tzinfo=UTC)  # 洛杉矶 2026-12-02 11:00


def material(index: int, **overrides: Any) -> ChatMaterial:
    """一篇材料 / A material with sensible defaults."""
    values: dict[str, Any] = {
        "index": index,
        "article_id": f"article-{index}",
        "title": f"标题{index}",
        "domain_name": "AI",
        "content_type": "news",
        "published_at": datetime(2026, 12, 2, 16, 0, tzinfo=UTC),
        "summary": f"摘要{index}",
    }
    values.update(overrides)
    return ChatMaterial(**values)


def chat_request(text: str, history: list[dict[str, str]] | None = None) -> ChatRequestIn:
    """对话请求（camelCase 输入）/ A chat request built from camelCase input."""
    return ChatRequestIn.model_validate(
        {"text": text, "contextRef": {"kind": "article", "id": "article-1", "label": "文章 A"}, "history": history or []}
    )


def test_build_llm_request_orders_messages_and_renders_materials() -> None:
    """CP1"""
    context = ChatContext(
        kind="article",
        label="文章 A",
        materials=[
            material(
                1,
                key_points=("要点甲", "要点乙"),
                publisher="出版方",
                url="https://example.com/a",
                analysis="分析正文",
                is_demo=True,
            ),
            material(2, content_type="curated"),
        ],
    )
    history = [{"role": "user", "content": "背景是什么？"}, {"role": "assistant", "content": "背景是……"}]

    request = build_llm_request(chat_request("接下来呢？", history), context, NOW)

    assert request.purpose == "chat" and request.max_output_tokens is None
    assert [message.role for message in request.messages] == ["system", "system", "user", "assistant", "user"]
    rules = request.messages[0].content
    assert rules.startswith(SYSTEM_RULES)
    assert "当前时间：2026-12-02 11:00（洛杉矶时间）" in rules
    assert "用户正在看：文章页「文章 A」" in rules
    materials_text = request.messages[1].content
    assert materials_text.startswith(DEMO_WARNING)
    assert "[1]（演示内容，不是真实新闻） 标题1\n领域：AI · 类型：新闻 · 发布：2026-12-02 08:00" in materials_text
    assert "来源：出版方 https://example.com/a\n摘要：摘要1\n要点：\n- 要点甲\n- 要点乙\n深度分析：分析正文" in materials_text
    assert "[2] 标题2\n领域：AI · 类型：精选文章" in materials_text
    assert "[2]（演示内容" not in materials_text
    assert [message.content for message in request.messages[2:]] == ["背景是什么？", "背景是……", "接下来呢？"]

    real_only = build_llm_request(chat_request("你好"), ChatContext(kind="feed", label="为你精选", materials=[material(1)]), NOW)
    assert DEMO_WARNING not in real_only.messages[1].content
    assert "用户正在看：信息流页面「为你精选」" in real_only.messages[0].content

    events = build_llm_request(chat_request("有什么活动？"), ChatContext(kind="events", label="近期活动", note=EVENTS_NOTE), NOW)
    assert events.messages[1].content == f"{EVENTS_NOTE}\n\n这次没有可引用的文章材料。"


def test_extract_citations_keeps_known_numbers_in_first_seen_order() -> None:
    """CI1"""
    materials = [material(1, url="https://example.com/1"), material(2), material(3, url="https://example.com/3")]

    text, citations = extract_citations("  结论 [2]。依据 [1][2]，另见 [9] 与 [0]；最后 [3]。 ", materials)

    assert text == "结论 [2]。依据 [1][2]，另见  与 ；最后 [3]。"
    assert citations == [
        Citation(index=2, article_id="article-2", title="标题2", url=None),
        Citation(index=1, article_id="article-1", title="标题1", url="https://example.com/1"),
        Citation(index=3, article_id="article-3", title="标题3", url="https://example.com/3"),
    ]
    assert extract_citations("没有引用。", materials) == ("没有引用。", [])
    assert extract_citations("材料为空 [1]", []) == ("材料为空", [])


def test_build_llm_request_adds_the_snapshot_and_management_tools() -> None:
    """CP2"""
    snapshot = ManagementSnapshot(
        domains=[DomainEntry(ref="D1", id=uuid.uuid4(), name="AI", mark="✳", description="", archived=False)], sources=[]
    )
    context = ChatContext(kind="feed", label="为你精选", materials=[material(1)])

    request = build_llm_request(chat_request("把 AI 归档"), context, NOW, snapshot)

    assert [message.role for message in request.messages] == ["system", "system", "system", "user"]
    assert request.messages[2].content == render_snapshot(snapshot)
    assert "调用对应的工具提出修改" in request.messages[0].content and "确认执行" in request.messages[0].content
    assert [tool.name for tool in request.tools] == [
        "create_domain",
        "update_domain",
        "archive_domain",
        "restore_domain",
        "create_source",
        "update_source",
        "delete_source",
    ]
    assert request.tools == MANAGEMENT_TOOLS
    for tool in request.tools:
        schema = tool.parameters
        assert schema["type"] == "object" and schema["additionalProperties"] is False, tool.name
        assert schema["required"] == list(schema["properties"]), tool.name

    assert build_llm_request(chat_request("你好"), context, NOW).tools == []

