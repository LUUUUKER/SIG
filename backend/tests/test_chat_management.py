"""
概览 / Overview
---------------
对话管理测试 MG2–MG3（阶段 3c-1，不需要数据库，不联网；清单手工构造）：
- MG2：build_proposal——7 种操作各自生成正确的说明、对象 ID 与请求内容（与现有接口一致）；各种不合规的调用被拦下并
  附原因（编号不存在、已归档 / 未归档、网址不是用户给的、网址重复、标签是已归档领域、没有标签也不是 general、重名、
  没有改动、修改后没有标签、不支持的工具、必填为空）；超过 10 项的部分被拦下；没有工具调用 → None。
- MG3：render_snapshot——每个领域、信息源一行，状态与标签正确；清单为空时有说明。
Proposal building and snapshot rendering tests with a hand-built snapshot.

包含 / Contents
- 辅助 / Helpers: SNAPSHOT（3 个领域、2 个信息源）、call(name, **arguments)。
"""

import uuid
from typing import Any

from app.llm.provider import LLMToolCall
from app.services.chat_management import (
    DomainEntry,
    ManagementSnapshot,
    ProposedAction,
    RejectedAction,
    SourceEntry,
    build_proposal,
    render_snapshot,
)

AI_ID, TECH_ID, FILM_ID = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
BFI_ID, NEWS_ID = uuid.uuid4(), uuid.uuid4()
SNAPSHOT = ManagementSnapshot(
    domains=[
        DomainEntry(ref="D1", id=AI_ID, name="AI", mark="✳", description="人工智能", archived=False),
        DomainEntry(ref="D2", id=TECH_ID, name="科技", mark="⌘", description="", archived=False),
        DomainEntry(ref="D3", id=FILM_ID, name="影视", mark="▤", description="", archived=True),
    ],
    sources=[
        SourceEntry(
            ref="S1",
            id=BFI_ID,
            name="BFI",
            url="https://bfi.org.uk/feed",
            kind="rss",
            enabled=True,
            is_general=False,
            notes="",
            domain_ids=(TECH_ID,),
            domain_names=("科技",),
        ),
        SourceEntry(
            ref="S2",
            id=NEWS_ID,
            name="General News",
            url="https://news.example.com/",
            kind="web",
            enabled=False,
            is_general=True,
            notes="",
            domain_ids=(),
            domain_names=(),
        ),
    ],
)
HN_URL = "https://news.ycombinator.com/rss"
USER_TEXTS = [f"把 {HN_URL} 加进来", "这个也加：https://bfi.org.uk/feed/ 和 https://example.com/new.xml"]


def call(tool_name: str, /, **arguments: Any) -> LLMToolCall:
    """
    一次工具调用 / One tool call.
    tool_name 只能按位置传，这样工具参数里也可以有 name（领域 / 信息源名称）。
    tool_name is positional-only so tool arguments may include `name`.
    """
    return LLMToolCall(name=tool_name, arguments=arguments)


def test_build_proposal_turns_each_tool_call_into_an_action() -> None:
    """MG2（通过的 7 种操作）"""
    calls = [
        call("create_domain", name=" 游戏 ", description=None, mark="🎮"),
        call("update_domain", domain="d1", name="人工智能", description=None, mark=None),
        call("archive_domain", domain="D2"),
        call("restore_domain", domain="D3"),
        call("create_source", name="Hacker News", url=HN_URL, kind="rss", is_general=False, domains=["D1", "D2", "D1"], notes=None),
        call("update_source", source="S1", name=None, enabled=False, is_general=None, domains=["D1"], notes=None),
        call("delete_source", source="S2"),
    ]

    proposal = build_proposal(calls, SNAPSHOT, USER_TEXTS)

    assert proposal is not None and proposal.rejected == []
    assert proposal.actions == [
        ProposedAction("create_domain", "新建领域「🎮 游戏」", None, {"name": "游戏", "description": "", "mark": "🎮"}),
        ProposedAction("update_domain", "修改领域「AI」：名称改为「人工智能」", str(AI_ID), {"name": "人工智能"}),
        ProposedAction("archive_domain", "归档领域「科技」（可恢复）", str(TECH_ID), None),
        ProposedAction("restore_domain", "恢复领域「影视」", str(FILM_ID), None),
        ProposedAction(
            "create_source",
            f"新建信息源「Hacker News」{HN_URL}（rss，标签：AI、科技）",
            None,
            {
                "name": "Hacker News",
                "url": HN_URL,
                "kind": "rss",
                "isGeneral": False,
                "domainIds": [str(AI_ID), str(TECH_ID)],
                "enabled": True,
                "notes": "",
            },
        ),
        ProposedAction("update_source", "修改信息源「BFI」：停用；标签改为 AI", str(BFI_ID), {"enabled": False, "domainIds": [str(AI_ID)]}),
        ProposedAction("delete_source", "删除信息源「General News」（不可恢复，已有文章保留）", str(NEWS_ID), None, irreversible=True),
    ]
    assert build_proposal([], SNAPSHOT, USER_TEXTS) is None


def test_build_proposal_rejects_invalid_calls_with_reasons() -> None:
    """MG2（被拦下的调用）"""
    source_defaults = {"kind": "rss", "is_general": False, "domains": ["D1"], "notes": None}
    calls = [
        call("archive_domain", domain="D3"),
        call("restore_domain", domain="D1"),
        call("archive_domain", domain="D9"),
        call("create_source", name="猜的", url="https://guessed.example.com/rss", **source_defaults),
        call("create_source", name="重复", url="https://bfi.org.uk/feed/", **source_defaults),
        call("create_source", name="新源", url="https://example.com/new.xml", kind="rss", is_general=False, domains=["D3"], notes=None),
        call("create_source", name="新源", url="https://example.com/new.xml", kind="rss", is_general=False, domains=[], notes=None),
        call("create_domain", name="科技", description=None, mark=None),
        call("create_domain", name=None, description=None, mark=None),
        call("update_domain", domain="D1", name="AI", description=None, mark=None),
        call("update_source", source="S1", name=None, enabled=None, is_general=None, domains=[], notes=None),
        call("reorder_domains", ids=["D2", "D1"]),
    ]

    proposal = build_proposal(calls, SNAPSHOT, USER_TEXTS)

    assert proposal is not None and proposal.actions == []
    assert proposal.rejected == [
        RejectedAction("归档领域「影视」（可恢复）", "「影视」已经归档"),
        RejectedAction("恢复领域「AI」", "「AI」没有归档"),
        RejectedAction("归档领域 D9", "清单里没有领域 D9"),
        RejectedAction("新建信息源「猜的」https://guessed.example.com/rss", "网址必须由你在对话中给出，sig 不会自己猜"),
        RejectedAction("新建信息源「重复」https://bfi.org.uk/feed/", "这个网址已经是信息源「BFI」"),
        RejectedAction("新建信息源「新源」https://example.com/new.xml", "领域「影视」已归档，不能作为标签"),
        RejectedAction("新建信息源「新源」https://example.com/new.xml", "需要至少一个领域标签，或设为 general"),
        RejectedAction("新建领域「科技」", "已有同名的启用领域"),
        RejectedAction("新建领域", "名称不能为空"),
        RejectedAction("修改领域「AI」", "没有要修改的内容"),
        RejectedAction("修改信息源「BFI」", "修改后需要至少一个领域标签，或设为 general"),
        RejectedAction("不支持的操作：reorder_domains", "只能新建、修改、归档、恢复领域，或新建、修改、删除信息源"),
    ]


def test_build_proposal_keeps_at_most_ten_actions() -> None:
    """MG2（上限 10 项）"""
    calls = [call("create_domain", name=f"领域{number}", description=None, mark=None) for number in range(1, 12)]

    proposal = build_proposal(calls, SNAPSHOT, USER_TEXTS)

    assert proposal is not None and len(proposal.actions) == 10
    assert proposal.rejected == [RejectedAction("新建领域「◇ 领域11」", "一次最多 10 项，这一项请确认后再说一次")]


def test_render_snapshot_lists_domains_and_sources() -> None:
    """MG3"""
    assert render_snapshot(SNAPSHOT).splitlines() == [
        "管理清单（提出修改时只能用下面的编号）：",
        "领域：",
        "D1 ✳ AI · 启用 · 说明：人工智能",
        "D2 ⌘ 科技 · 启用",
        "D3 ▤ 影视 · 已归档",
        "信息源：",
        "S1 BFI · rss · https://bfi.org.uk/feed · 启用 · 标签：科技",
        "S2 General News · web · https://news.example.com/ · 已停用 · 标签：general",
    ]
    assert render_snapshot(ManagementSnapshot(domains=[], sources=[])).splitlines() == [
        "管理清单（提出修改时只能用下面的编号）：",
        "领域：",
        "（还没有领域）",
        "信息源：",
        "（还没有信息源）",
    ]
