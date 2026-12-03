"""
概览 / Overview
---------------
对话回复：可替换的 ChatResponder。阶段 2 是固定模板的演示回复（与前端 mockApi 一致，明确标注未连接模型），
阶段 3 换成调用 OpenAI 的实现，路由与前端都不用改。
Chat replies through a swappable ChatResponder: a fixed demo template now (same as the frontend
mockApi, clearly saying no model is connected), an OpenAI-backed one from phase 3.

包含 / Contents
- ChatReplyResult、ChatResponder（Protocol）、DemoChatResponder。
- get_chat_responder()：路由依赖。/ route dependency.
"""

from dataclasses import dataclass
from typing import Protocol

from app.schemas.chat import ChatRequestIn

DEMO_REPLY_BODY = "可以从事实依据、背景和潜在影响三个角度继续展开，并回到原始来源核对。"
DEMO_REPLY_FOOTER = "（演示回复：尚未连接模型。）"


@dataclass(frozen=True)
class ChatReplyResult:
    content: str
    is_demo: bool


class ChatResponder(Protocol):
    def reply(self, request: ChatRequestIn) -> ChatReplyResult: ...


class DemoChatResponder:
    """演示回复 / Demo responder."""

    def reply(self, request: ChatRequestIn) -> ChatReplyResult:
        """
        演示回复 / Demo reply.
        输出 / Output: 文章上下文 →「我们正在讨论「标题」。」；其他 →「当前关联：标签。」，后接固定正文与演示说明。
        """
        context = request.context_ref
        intro = f"我们正在讨论「{context.label}」。" if context.kind == "article" else f"当前关联：{context.label}。"
        return ChatReplyResult(content=f"{intro}\n\n{DEMO_REPLY_BODY}\n\n{DEMO_REPLY_FOOTER}", is_demo=True)


def get_chat_responder() -> ChatResponder:
    """当前回复器（阶段 2 为演示）/ The responder in use (demo in phase 2)."""
    return DemoChatResponder()
