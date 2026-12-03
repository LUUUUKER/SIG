"""
概览 / Overview
---------------
命令行查看大模型月度用量（阶段 3a）：按用途、供应商、模型列出调用次数、失败次数、输入 / 输出 token 合计，
供上线前估算月成本与比价（费用 = token 数 × 当时定价，本脚本不内置价格，避免价格过期）。
CLI for monthly LLM usage per purpose / vendor / model, for cost estimates before launch. Prices are not
built in, so they never go stale.

用法 / Usage
    uv run python -m app.scripts.llm_usage                  # 本月（UTC）/ this month (UTC)
    uv run python -m app.scripts.llm_usage --month 2026-12  # 指定月份 / a given month

包含 / Contents
- format_usage(month_start, rows)：把汇总排成文本表格；没有记录时给出说明。/ render the summary.
- main(argv)：解析参数、连接开发库、打印。/ parse args, query the dev DB, print.
"""

import argparse
from datetime import UTC, date, datetime

from app.core.config import get_settings
from app.db.session import make_engine, make_session_factory
from app.services.llm_usage import UsageRow, parse_month, usage_summary

HEADER = ("用途", "供应商", "模型", "调用", "失败", "输入 token", "输出 token")


def format_usage(month_start: date, rows: list[UsageRow]) -> str:
    """
    排版月度用量 / Render monthly usage.
    输入 / Input: month_start、rows（usage_summary 的结果）。
    输出 / Output: 标题行 + 表格 + 合计行；没有记录时为"YYYY-MM 还没有模型调用记录"。
    """
    title = f"{month_start:%Y-%m} 大模型用量（UTC）"
    if not rows:
        return f"{month_start:%Y-%m} 还没有模型调用记录"
    table = [HEADER] + [
        (
            row.purpose,
            row.provider,
            row.model,
            str(row.calls),
            str(row.failed_calls),
            str(row.input_tokens),
            str(row.output_tokens),
        )
        for row in rows
    ]
    table.append(
        (
            "合计",
            "",
            "",
            str(sum(row.calls for row in rows)),
            str(sum(row.failed_calls for row in rows)),
            str(sum(row.input_tokens for row in rows)),
            str(sum(row.output_tokens for row in rows)),
        )
    )
    widths = [max(len(line[column]) for line in table) for column in range(len(HEADER))]
    lines = ["  ".join(cell.ljust(widths[column]) for column, cell in enumerate(line)).rstrip() for line in table]
    return "\n".join([title, *lines])


def main(argv: list[str] | None = None) -> None:
    """
    入口 / Entry point.
    步骤 / Steps: 1. 解析 --month（默认本月 UTC）。2. 连接开发库并汇总。3. 打印。
    """
    parser = argparse.ArgumentParser(description="查看大模型月度用量 / Monthly LLM usage")
    parser.add_argument("--month", help="YYYY-MM，默认本月（UTC）/ default: this month (UTC)")
    args = parser.parse_args(argv)
    month_start = parse_month(args.month) if args.month else datetime.now(UTC).date().replace(day=1)  # 步骤 1

    engine = make_engine(get_settings().database_url)  # 步骤 2 / Step 2
    session_factory = make_session_factory(engine)
    with session_factory() as session:
        rows = usage_summary(session, month_start)
    engine.dispose()

    print(format_usage(month_start, rows))  # 步骤 3 / Step 3


if __name__ == "__main__":
    main()
