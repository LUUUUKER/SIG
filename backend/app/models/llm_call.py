"""
概览 / Overview
---------------
大模型调用记录（阶段 3a）：每次调用一行（成功或失败都记），用于统计 token 用量、估算月成本、比价。
不保存提示词与回复内容，只保存用途、供应商、模型、token 数、耗时、状态与失败类型。
LLM call log: one row per call (successes and failures) for token usage, monthly cost estimates and
vendor comparison. Prompts and replies are not stored, only purpose, vendor, model, tokens, latency,
status and failure kind.

包含 / Contents
- LLM_CALL_STATUSES：允许的状态。/ allowed statuses.
- LLMCall：llm_calls 表。/ the llm_calls table.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, Index, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at_column

LLM_CALL_STATUSES = ("ok", "failed")


class LLMCall(Base):
    """大模型调用记录 / LLM call record."""

    __tablename__ = "llm_calls"
    __table_args__ = (
        CheckConstraint("status IN ('ok', 'failed')", name="status"),
        CheckConstraint("input_tokens >= 0", name="input_tokens"),
        CheckConstraint("output_tokens >= 0", name="output_tokens"),
        CheckConstraint("latency_ms >= 0", name="latency_ms"),
        Index("ix_llm_calls_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = created_at_column()
    purpose: Mapped[str] = mapped_column(String(32))
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(16))
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    error_kind: Mapped[str | None] = mapped_column(String(32))
