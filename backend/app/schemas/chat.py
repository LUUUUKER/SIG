"""
概览 / Overview
---------------
对话的接口模型。/ API models for chat.

包含 / Contents
- ContextRefIn：阅读上下文 {kind: feed | article | events, id?, label}。/ reading context.
- ChatHistoryMessageIn：一条历史消息 {role: user | assistant, content（1–4000 字）}（3b）。/ one history message.
- ChatRequestIn：{text（去空白后 1–4000 字）, contextRef, history（最多 10 条，可省略）}。/ message, context, history.
- CitationOut：一条引用 {index, articleId, title, url}（3b）。/ one citation.
- ProposedActionOut、RejectedActionOut、ProposalOut：确认卡（3c-1）——可执行的项（kind、summary、targetId、payload、
  irreversible）与被拦下的项（summary、reason）。payload 与现有接口的请求体一致（camelCase）。/ the confirmation card.
- ChatReplyOut：{content, isDemo, usesDemoContent, citations, proposal}。/ the reply.
"""

from typing import Annotated, Any, Literal

from pydantic import Field, StringConstraints

from app.schemas.common import CamelModel

MAX_HISTORY_MESSAGES = 10

MessageText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
ContextLabel = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class ContextRefIn(CamelModel):
    """阅读上下文 / Reading context."""

    kind: Literal["feed", "article", "events"]
    id: str | None = None
    label: ContextLabel


class ChatHistoryMessageIn(CamelModel):
    """历史消息 / One earlier message of the session (system messages are not accepted)."""

    role: Literal["user", "assistant"]
    content: MessageText


class ChatRequestIn(CamelModel):
    """对话请求 / Chat request. history 省略时视为空（兼容 3b 之前的请求）。/ history defaults to []."""

    text: MessageText
    context_ref: ContextRefIn
    history: list[ChatHistoryMessageIn] = Field(default_factory=list, max_length=MAX_HISTORY_MESSAGES)


class CitationOut(CamelModel):
    """引用 / A citation: material number, article id, title and the first original link (may be null)."""

    index: int
    article_id: str
    title: str
    url: str | None


class ProposedActionOut(CamelModel):
    """确认卡中的一项 / One action on the card; payload is the REST body (camelCase) or null."""

    kind: str
    summary: str
    target_id: str | None
    payload: dict[str, Any] | None
    irreversible: bool


class RejectedActionOut(CamelModel):
    """被拦下的一项 / An action the backend refused."""

    summary: str
    reason: str


class ProposalOut(CamelModel):
    """确认卡 / The confirmation card."""

    actions: list[ProposedActionOut]
    rejected: list[RejectedActionOut]


class ChatReplyOut(CamelModel):
    """
    对话回复 / Chat reply.
    - is_demo：预设的演示回复（未连接模型）。/ a preset demo reply.
    - uses_demo_content：给模型的材料里有演示文章。/ the materials included demo articles.
    - proposal：模型提出的修改（确认卡，3c-1）；没有时为 null。/ the confirmation card, or null.
    """

    content: str
    is_demo: bool
    uses_demo_content: bool = False
    citations: list[CitationOut] = Field(default_factory=list)
    proposal: ProposalOut | None = None
