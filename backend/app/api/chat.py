"""
概览 / Overview
---------------
对话接口。/ Chat route.

包含 / Contents
- POST /api/chat：{text, contextRef, history?} → {content, isDemo, usesDemoContent, citations}；
  回复器通过依赖注入（未配置模型为演示回复，已配置为 LLM）；模型失败 → 503 model_unavailable。
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, Now
from app.schemas.chat import ChatReplyOut, ChatRequestIn, CitationOut
from app.services.chat import ChatResponder, get_chat_responder

router = APIRouter(prefix="/api", tags=["chat"])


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
    )
