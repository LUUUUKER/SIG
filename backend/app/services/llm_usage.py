"""
概览 / Overview
---------------
带用量记录的模型调用与用量统计（阶段 3a）。业务代码一律通过 call_llm 调用模型：成功或失败都写一行 llm_calls
并立即提交（失败也要留下记录，即使调用方随后回滚自己的改动）。usage_summary 按月汇总，供上线前估算成本与比价。
LLM calls with usage logging, and usage statistics. Business code always calls models through call_llm:
every call writes and commits one llm_calls row, failures included (so the record survives even if the
caller rolls back its own work). usage_summary aggregates a month for cost estimates.

包含 / Contents
- call_llm(session, provider, request)：计时、调用、记录、返回结果或重新抛出 LLMError。
- UsageRow：一组（用途、供应商、模型）的调用次数、失败次数、输入 / 输出 token 合计。
- parse_month(text)、month_bounds(month_start)：解析 "YYYY-MM"，求该月的 UTC 起止时间。
- usage_summary(session, month_start)：该月按用途、供应商、模型汇总（按用途、模型排序）。
- 内部 / Internal: record_call(...)。
"""

import time
from dataclasses import dataclass
from datetime import UTC, date, datetime

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.llm.provider import LLMError, LLMProvider, LLMRequest, LLMResult
from app.models import LLMCall


def record_call(
    session: Session,
    *,
    provider: LLMProvider,
    purpose: str,
    model: str,
    status: str,
    latency_ms: int,
    input_tokens: int = 0,
    output_tokens: int = 0,
    error_kind: str | None = None,
) -> None:
    """写入一行调用记录并提交 / Insert one call record and commit."""
    session.add(
        LLMCall(
            purpose=purpose,
            provider=provider.name,
            model=model,
            status=status,
            latency_ms=max(latency_ms, 0),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            error_kind=error_kind,
        )
    )
    session.commit()


def call_llm(session: Session, provider: LLMProvider, request: LLMRequest) -> LLMResult:
    """
    调用模型并记录用量 / Call the model and log usage.
    输入 / Input: session、provider、request。
    输出 / Output: LLMResult；失败时重新抛出 LLMError。/ the result, or re-raises LLMError.
    步骤 / Steps
    1. 开始计时，调用 provider.complete。/ Time the call.
    2. 失败：写一行 failed（带 error_kind，模型为配置的模型名），重新抛出。/ Log a failed row and re-raise.
    3. 成功：写一行 ok（实际模型名、token 数、耗时），返回结果。/ Log an ok row and return.
    """
    started = time.perf_counter()  # 步骤 1 / Step 1
    try:
        result = provider.complete(request)
    except LLMError as error:
        record_call(  # 步骤 2 / Step 2
            session,
            provider=provider,
            purpose=request.purpose,
            model=provider.model,
            status="failed",
            latency_ms=round((time.perf_counter() - started) * 1000),
            error_kind=error.kind,
        )
        raise
    record_call(  # 步骤 3 / Step 3
        session,
        provider=provider,
        purpose=request.purpose,
        model=result.model,
        status="ok",
        latency_ms=round((time.perf_counter() - started) * 1000),
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
    )
    return result


@dataclass(frozen=True)
class UsageRow:
    """一组用量合计 / Usage totals for one (purpose, provider, model)."""

    purpose: str
    provider: str
    model: str
    calls: int
    failed_calls: int
    input_tokens: int
    output_tokens: int


def parse_month(text: str) -> date:
    """
    解析月份 / Parse a month.
    输入 / Input: "YYYY-MM"。
    输出 / Output: 该月 1 日；格式不对抛 ValueError。/ the first day; ValueError on bad input.
    """
    parsed = datetime.strptime(text, "%Y-%m")
    return date(parsed.year, parsed.month, 1)


def month_bounds(month_start: date) -> tuple[datetime, datetime]:
    """该月的 UTC 起止时间 [起, 止) / UTC start (inclusive) and end (exclusive) of the month."""
    start = datetime(month_start.year, month_start.month, 1, tzinfo=UTC)
    next_year, next_month = (month_start.year + 1, 1) if month_start.month == 12 else (month_start.year, month_start.month + 1)
    return start, datetime(next_year, next_month, 1, tzinfo=UTC)


def usage_summary(session: Session, month_start: date) -> list[UsageRow]:
    """
    月度用量 / Monthly usage.
    输入 / Input: session、month_start（该月任意一天都按所在月计算）。/ any day of the month.
    输出 / Output: 按用途、供应商、模型分组的合计，按用途、模型排序；没有记录返回 []。
    """
    start, end = month_bounds(month_start)
    statement = (
        select(
            LLMCall.purpose,
            LLMCall.provider,
            LLMCall.model,
            func.count(),
            func.sum(case((LLMCall.status == "failed", 1), else_=0)),
            func.sum(LLMCall.input_tokens),
            func.sum(LLMCall.output_tokens),
        )
        .where(LLMCall.created_at >= start, LLMCall.created_at < end)
        .group_by(LLMCall.purpose, LLMCall.provider, LLMCall.model)
        .order_by(LLMCall.purpose, LLMCall.model)
    )
    return [
        UsageRow(
            purpose=purpose,
            provider=provider,
            model=model,
            calls=int(calls),
            failed_calls=int(failed or 0),
            input_tokens=int(input_tokens or 0),
            output_tokens=int(output_tokens or 0),
        )
        for purpose, provider, model, calls, failed, input_tokens, output_tokens in session.execute(statement)
    ]
