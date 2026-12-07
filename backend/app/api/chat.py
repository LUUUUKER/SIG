"""
概览 / Overview
---------------
对话接口。/ Chat route.

包含 / Contents
- POST /api/chat：{text, contextRef, history?} → {content, isDemo, usesDemoContent, citations, proposal}；
  回复器通过依赖注入（未配置模型为演示回复，已配置为 LLM）；模型失败 → 503 model_unavailable。
- to_proposal_out(proposal)：确认卡 → 接口模型（3c-1）。/ card to API model.
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, Now
from app.schemas.chat import (
    ChatReplyOut,
    ChatRequestIn,
    CitationOut,
    ProposalOut,
    ProposedActionOut,
    RejectedActionOut,
)
from app.services.chat import ChatResponder, get_chat_responder
from app.services.chat_management import Proposal

router = APIRouter(prefix="/api", tags=["chat"])


def to_proposal_out(proposal: Proposal | None) -> ProposalOut | None:
    """确认卡 → 接口模型 / Convert the card to its API model (None stays None)."""
    if proposal is None:
        return None
    return ProposalOut(
        actions=[
            ProposedActionOut(
                kind=action.kind,
                summary=action.summary,
                target_id=action.target_id,
                payload=action.payload,
                irreversible=action.irreversible,
            )
            for action in proposal.actions
        ],
        rejected=[RejectedActionOut(summary=item.summary, reason=item.reason) for item in proposal.rejected],
    )


@router.post("/chat", response_model=ChatReplyOut)
def chat(
    request: ChatRequestIn,
    session: DbSession,
    now: Now,
    responder: Annotated[ChatResponder, Depends(get_chat_responder)],
) -> ChatReplyOut:
    """发送消息并取得回复 / Send a message and get the reply."""
    result = responder.reply(request, session, now)
    return ChatReplyOut(
        content=result.content,
        is_demo=result.is_demo,
        uses_demo_content=result.uses_demo_content,
        citations=[
            CitationOut(index=item.index, article_id=item.article_id, title=item.title, url=item.url)
            for item in result.citations
        ],
        proposal=to_proposal_out(result.proposal),
    )
