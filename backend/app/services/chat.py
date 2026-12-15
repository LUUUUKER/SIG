"""
概览 / Overview
---------------
对话回复：可替换的 ChatResponder。
- 未配置模型（没有 OPENAI_API_KEY 或 OPENAI_MODEL）→ DemoChatResponder：固定模板的演示回复，明确标注未连接模型
  （与前端 mockApi 一致）。
- 已配置 → LLMChatResponder（阶段 3b）：组装材料与历史 → 经 call_llm 调用模型（记录用量）→ 解析 [n] 引用。
  3c-1：同时附上管理清单与工具，模型的工具调用经校验后变成确认卡（proposal），由用户确认后在前端执行。
  模型失败时抛 ModelUnavailableError（503），不退回演示回复，避免把预设文字当成真实回答。
Chat replies through a swappable ChatResponder: a demo template when no model is configured, otherwise
an LLM-backed responder that builds materials and history, calls the model with usage logging and
parses [n] citations. Model failures become 503 errors, never a silent demo reply.

包含 / Contents
- ChatReplyResult：content、is_demo、citations、uses_demo_content、proposal（3c-1）。/ the reply.
- DEMO_MANAGEMENT_NOTE、PROPOSAL_DEFAULT_TEXT、PROPOSAL_REJECTED_TEXT：演示回复的管理说明与确认卡的默认文字。
- ChatResponder（Protocol）：reply(request, session, now)。
- DemoChatResponder、LLMChatResponder(provider, include_demo=True)（4b-2：真实模式下信息流材料不含演示文章）。
- get_chat_responder()：路由依赖，按是否配置模型选择；include_demo 取自 is_demo_mode()。/ route dependency.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

from sqlalchemy.orm import Session

from app.core.config import is_demo_mode
from app.core.errors import ModelUnavailableError
from app.llm.factory import get_llm_provider
from app.llm.provider import LLMError, LLMProvider
from app.schemas.chat import ChatRequestIn
from app.services.chat_context import build_chat_context
from app.services.chat_management import Proposal, build_management_snapshot, build_proposal
from app.services.chat_prompt import build_llm_request
from app.services.citations import Citation, extract_citations
from app.services.llm_usage import call_llm

DEMO_REPLY_BODY = "可以从事实依据、背景和潜在影响三个角度继续展开，并回到原始来源核对。"
DEMO_REPLY_FOOTER = "（演示回复：尚未连接模型。）"
DEMO_MANAGEMENT_NOTE = "对话管理信息源与领域需要连接模型，现在请在左栏「信息源与领域」管理页操作。"
PROPOSAL_DEFAULT_TEXT = "我准备了以下修改，请确认："
PROPOSAL_REJECTED_TEXT = "这些修改无法执行，原因见下方。"


@dataclass(frozen=True)
class ChatReplyResult:
    content: str
    is_demo: bool
    citations: list[Citation] = field(default_factory=list)
    uses_demo_content: bool = False
    proposal: Proposal | None = None


class ChatResponder(Protocol):
    def reply(self, request: ChatRequestIn, session: Session, now: datetime) -> ChatReplyResult: ...


class DemoChatResponder:
    """演示回复 / Demo responder."""

    def reply(self, request: ChatRequestIn, session: Session, now: datetime) -> ChatReplyResult:
        """
        演示回复 / Demo reply.
        输出 / Output: 文章上下文 →「我们正在讨论「标题」。」；其他 →「当前关联：标签。」，后接固定正文、演示说明
                       与对话管理说明（3c-1）。不读数据库，没有引用与确认卡。/ No database access, citations or card.
        """
        context = request.context_ref
        intro = f"我们正在讨论「{context.label}」。" if context.kind == "article" else f"当前关联：{context.label}。"
        content = f"{intro}\n\n{DEMO_REPLY_BODY}\n\n{DEMO_REPLY_FOOTER}\n{DEMO_MANAGEMENT_NOTE}"
        return ChatReplyResult(content=content, is_demo=True)


class LLMChatResponder:
    """模型回复 / LLM-backed responder."""

    def __init__(self, provider: LLMProvider, include_demo: bool = True) -> None:
        self.provider = provider
        self.include_demo = include_demo

    def reply(self, request: ChatRequestIn, session: Session, now: datetime) -> ChatReplyResult:
        """
        模型回复 / LLM reply.
        输入 / Input: request（消息、上下文、历史）、session、now。
        输出 / Output: ChatReplyResult（is_demo=False）。
        异常 / Raises: ModelUnavailableError（503，details 为 [{"kind": 失败类型}]）。
        步骤 / Steps
        1. 按用户所在页面组装材料；生成管理清单（3c-1）。/ Build the materials and the snapshot.
        2. 拼装模型请求（规则、材料、清单、历史、本条消息、管理工具）。/ Build the LLM request.
        3. call_llm 调用并记录用量；失败转成 ModelUnavailableError。/ Call with usage logging.
        4. 解析引用。/ Extract citations.
        5. 工具调用 → 确认卡（用户亲自写的文字用于核对网址）；正文为空时用默认文字。/ Tool calls → card.
        """
        context = build_chat_context(session, request.context_ref, now, self.include_demo)  # 步骤 1 / Step 1
        snapshot = build_management_snapshot(session)
        llm_request = build_llm_request(request, context, now, snapshot)  # 步骤 2 / Step 2
        try:
            result = call_llm(session, self.provider, llm_request)  # 步骤 3 / Step 3
        except LLMError as error:
            raise ModelUnavailableError(error.message, details=[{"kind": error.kind}]) from None
        content, citations = extract_citations(result.text, context.materials)  # 步骤 4 / Step 4
        user_texts = [item.content for item in request.history if item.role == "user"] + [request.text]  # 步骤 5
        proposal = build_proposal(result.tool_calls, snapshot, user_texts)
        if content == "" and proposal is not None:
            content = PROPOSAL_DEFAULT_TEXT if proposal.actions else PROPOSAL_REJECTED_TEXT
        return ChatReplyResult(
            content=content,
            is_demo=False,
            citations=citations,
            uses_demo_content=context.uses_demo_content,
            proposal=proposal,
        )


def get_chat_responder() -> ChatResponder:
    """当前回复器 / The responder in use: LLM when configured, otherwise the demo."""
    provider = get_llm_provider()
    return DemoChatResponder() if provider is None else LLMChatResponder(provider, include_demo=is_demo_mode())
