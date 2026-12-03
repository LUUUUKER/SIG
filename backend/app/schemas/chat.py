"""
概览 / Overview
---------------
对话的接口模型。/ API models for chat.

包含 / Contents
- ContextRefIn：阅读上下文 {kind: feed | article | events, id?, label}。/ reading context.
- ChatRequestIn：{text（去空白后 1–4000 字）, contextRef}。/ message and context.
- ChatReplyOut：{content, isDemo}。/ the reply.
"""

from typing import Annotated, Literal

from pydantic import StringConstraints

from app.schemas.common import CamelModel

MessageText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
ContextLabel = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class ContextRefIn(CamelModel):
    """阅读上下文 / Reading context."""

    kind: Literal["feed", "article", "events"]
    id: str | None = None
    label: ContextLabel


class ChatRequestIn(CamelModel):
    """对话请求 / Chat request."""

    text: MessageText
    context_ref: ContextRefIn


class ChatReplyOut(CamelModel):
    """对话回复 / Chat reply."""

    content: str
    is_demo: bool
