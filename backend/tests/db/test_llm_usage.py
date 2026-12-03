"""
概览 / Overview
---------------
大模型用量记录测试 LU1–LU3（阶段 3a，使用 sig_test 库，事务回滚）：
- LU1：call_llm 成功 → 返回结果，写入一行 ok（用途、供应商、实际模型名、token 数、耗时 ≥ 0、无失败类型）。
- LU2：call_llm 失败 → 写入一行 failed（error_kind、配置的模型名、token 为 0），并把 LLMError 继续抛出。
- LU3：usage_summary 只统计指定月份，按（用途、供应商、模型）合计调用 / 失败 / token，按用途、模型排序；
  parse_month、month_bounds（含 12 月跨年）；format_usage 的表格、合计行与"没有记录"说明。
Usage logging tests: success and failure rows, monthly aggregation, month parsing and the CLI text.
"""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.llm.fake_provider import FakeLLMProvider
from app.llm.provider import LLMError, LLMMessage, LLMRequest
from app.models import LLMCall
from app.scripts.llm_usage import format_usage
from app.services.llm_usage import call_llm, month_bounds, parse_month, usage_summary

REQUEST = LLMRequest(purpose="chat", messages=[LLMMessage("user", "你好")])


def test_call_llm_records_a_successful_call(db_session: Session) -> None:
    """LU1"""
    provider = FakeLLMProvider(replies=["你好！"], model="fake-model-2026", input_tokens=12, output_tokens=7)

    result = call_llm(db_session, provider, REQUEST)

    assert result.text == "你好！"
    rows = db_session.scalars(select(LLMCall)).all()
    assert len(rows) == 1
    row = rows[0]
    assert (row.purpose, row.provider, row.model, row.status) == ("chat", "fake", "fake-model-2026", "ok")
    assert (row.input_tokens, row.output_tokens, row.error_kind) == (12, 7, None)
    assert row.latency_ms >= 0
    assert row.created_at is not None


def test_call_llm_records_a_failed_call_and_reraises(db_session: Session) -> None:
    """LU2"""
    provider = FakeLLMProvider(error=LLMError("rate_limited", "太频繁"), model="fake-model-2026")

    with pytest.raises(LLMError) as raised:
        call_llm(db_session, provider, REQUEST)

    assert raised.value.kind == "rate_limited"
    row = db_session.scalars(select(LLMCall)).one()
    assert (row.status, row.error_kind, row.model, row.input_tokens, row.output_tokens) == (
        "failed",
        "rate_limited",
        "fake-model-2026",
        0,
        0,
    )


def test_usage_summary_months_and_formatting(db_session: Session) -> None:
    """LU3"""
    december = datetime(2026, 12, 15, 8, tzinfo=UTC)

    def add(purpose: str, model: str, status: str, tokens_in: int, tokens_out: int, at: datetime = december) -> None:
        db_session.add(
            LLMCall(
                purpose=purpose,
                provider="openai",
                model=model,
                status=status,
                input_tokens=tokens_in,
                output_tokens=tokens_out,
                latency_ms=100,
                created_at=at,
            )
        )

    add("chat", "model-b", "ok", 100, 20)
    add("chat", "model-b", "ok", 50, 10)
    add("chat", "model-b", "failed", 0, 0)
    add("analysis", "model-a", "ok", 300, 80)
    add("chat", "model-b", "ok", 999, 999, at=datetime(2026, 11, 30, 23, 59, tzinfo=UTC))  # 上个月 / last month
    add("chat", "model-b", "ok", 999, 999, at=datetime(2027, 1, 1, 0, 0, tzinfo=UTC))  # 下个月 / next month
    db_session.flush()

    rows = usage_summary(db_session, date(2026, 12, 15))

    assert [(row.purpose, row.model, row.calls, row.failed_calls, row.input_tokens, row.output_tokens) for row in rows] == [
        ("analysis", "model-a", 1, 0, 300, 80),
        ("chat", "model-b", 3, 1, 150, 30),
    ]
    assert usage_summary(db_session, date(2026, 10, 1)) == []

    assert parse_month("2026-12") == date(2026, 12, 1)
    with pytest.raises(ValueError):
        parse_month("2026/12")
    assert month_bounds(date(2026, 12, 1)) == (
        datetime(2026, 12, 1, tzinfo=UTC),
        datetime(2027, 1, 1, tzinfo=UTC),
    )

    text = format_usage(date(2026, 12, 1), rows)
    lines = text.splitlines()
    assert lines[0] == "2026-12 大模型用量（UTC）"
    assert lines[1].split() == ["用途", "供应商", "模型", "调用", "失败", "输入", "token", "输出", "token"]
    assert lines[2].split() == ["analysis", "openai", "model-a", "1", "0", "300", "80"]
    assert lines[-1].split() == ["合计", "4", "1", "450", "110"]
    assert format_usage(date(2026, 10, 1), []) == "2026-10 还没有模型调用记录"
