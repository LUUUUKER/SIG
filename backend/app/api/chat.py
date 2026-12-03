"""
概览 / Overview
---------------
对话接口。/ Chat route.

包含 / Contents
- POST /api/chat：{text, contextRef} → {content, isDemo}；回复器通过依赖注入（阶段 3 换成 LLM）。
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.schemas.chat import ChatReplyOut, ChatRequestIn
from app.services.chat import ChatResponder, get_chat_responder

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatReplyOut)
def chat(request: ChatRequestIn, responder: Annotated[ChatResponder, Depends(get_chat_responder)]) -> ChatReplyOut:
    """发送消息并取得回复 / Send a message and get the reply."""
    result = responder.reply(request)
    return ChatReplyOut(content=result.content, is_demo=result.is_demo)
