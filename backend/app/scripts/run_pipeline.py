"""
概览 / Overview
---------------
命令行：让 AI 处理一次待处理的原始条目（筛选 → 需要时抓原文 → 撰写 → 存成文章），打印每条的结果。
会调用真实模型并产生费用（用量记在 llm_calls，可用 llm_usage 查看）；没有配置模型时直接退出，不做任何事。
建议先用 --dry-run 小批量试跑：照常调用模型，但不写文章、不改条目状态。
CLI: let the AI process pending raw items once (filter → fetch the page when needed → write → publish)
and print each result. It calls the real models and costs money (usage goes to llm_calls); without a
configured model it exits without doing anything. Try --dry-run first: models are called, nothing is saved.

用法 / Usage
    uv run python -m app.scripts.run_pipeline --limit 10 --dry-run   # 试跑 10 条，只看不存 / preview 10
    uv run python -m app.scripts.run_pipeline --limit 10             # 处理 10 条并存成文章 / process 10
    uv run python -m app.scripts.run_pipeline                        # 处理全部待处理条目 / process all

包含 / Contents
- NOT_CONFIGURED_MESSAGE、NOTHING_PENDING_MESSAGE：提示文字。/ messages.
- parse_args(argv)：--limit N（正整数）、--dry-run。
- format_summary(summary)：把结果排成文本。/ render the summary.
- main(argv=None)：检查配置、连接开发库、运行、打印；返回退出码。/ check, connect, run, print; exit code.
"""

import argparse
import sys
from datetime import UTC, datetime

from app.core.config import get_settings
from app.db.session import make_engine, make_session_factory
from app.llm.factory import build_llm_provider
from app.pipeline.feed_client import make_client
from app.services.chat_prompt import CONTENT_TYPE_NAMES
from app.services.news_pipeline import PipelineSummary, run_pipeline

NOT_CONFIGURED_MESSAGE = "尚未配置模型：请在仓库根目录 .env 中填写 OPENAI_API_KEY 与 OPENAI_MODEL（可另设 OPENAI_FILTER_MODEL、OPENAI_WRITER_MODEL）。"
NOTHING_PENDING_MESSAGE = "没有待处理的条目。可先运行 uv run python -m app.scripts.fetch_sources 抓取。"
STATUS_LABELS = {"merged": "↺ 合并", "filtered": "× 过滤", "failed": "! 失败"}


def positive_int(text: str) -> int:
    """argparse 用：正整数 / A positive integer for argparse."""
    value = int(text)
    if value <= 0:
        raise argparse.ArgumentTypeError("必须是正整数")
    return value


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """解析参数 / Parse arguments: --limit N、--dry-run。"""
    parser = argparse.ArgumentParser(description="让 AI 处理一次待处理的原始条目 / Run the AI pipeline once.")
    parser.add_argument("--limit", type=positive_int, default=None, help="最多处理几条（最新的在前）")
    parser.add_argument("--dry-run", action="store_true", help="只预览：调用模型，但不写文章、不改条目状态")
    return parser.parse_args(argv)


def format_summary(summary: PipelineSummary) -> str:
    """
    排版结果 / Render the summary.
    输出 / Output
    - 试跑时第一行注明不写入数据库。/ A dry-run notice first.
    - 发布：✓ [领域 · 类型 · 重要度] 中文标题，下面是原标题（来源）、摘要与要点；只写一句话的注明。
    - 合并 / 过滤 / 失败：一行，带原标题、来源与原因。/ One line each with the reason.
    - 最后：合计，以及停止原因与未处理条数（如有）。/ Totals, then why it stopped.
    - 没有任何条目 → NOTHING_PENDING_MESSAGE。
    """
    if not summary.results and summary.unprocessed_count == 0 and summary.stopped_reason is None:
        return NOTHING_PENDING_MESSAGE
    lines = ["（试跑：不写入数据库）"] if summary.dry_run else []
    for result in summary.results:
        if result.preview is None:
            lines.append(f"{STATUS_LABELS[result.status]} {result.raw_title}（{result.source_name}）：{result.reason}")
            continue
        preview = result.preview
        type_name = CONTENT_TYPE_NAMES[preview.content_type]
        lines.append(f"✓ [{preview.domain_name} · {type_name} · {preview.importance}] {preview.title}")
        lines.append(f"    原文：{result.raw_title}（{result.source_name}）")
        lines.append(f"    摘要：{preview.summary}" + ("（资料太短，只写一句）" if preview.brief else ""))
        lines.extend(f"    - {point}" for point in preview.key_points)
    published_label = "可发布" if summary.dry_run else "发布"
    lines.append(
        f"合计：{published_label} {summary.count('published')}，合并 {summary.count('merged')}，"
        f"过滤 {summary.count('filtered')}，失败 {summary.count('failed')}"
    )
    if summary.stopped_reason is not None:
        lines.append(f"已停止：{summary.stopped_reason}；还有 {summary.unprocessed_count} 条未处理，下次继续")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """
    入口 / Entry point.
    输出 / Output: 退出码——没有配置模型为 1，否则 0。/ 1 when no model is configured, else 0.
    步骤 / Steps
    1. 解析参数；按用途构建筛选、撰写模型，任一缺失 → 打印说明并返回 1。/ Build providers or stop.
    2. 连接开发库，运行流水线（每条自行提交）。/ Connect and run.
    3. 打印结果。/ Print.
    """
    args = parse_args(argv)  # 步骤 1 / Step 1
    settings = get_settings()
    filter_provider = build_llm_provider(settings, "filter")
    writer_provider = build_llm_provider(settings, "writer")
    if filter_provider is None or writer_provider is None:
        print(NOT_CONFIGURED_MESSAGE)
        return 1
    engine = make_engine(settings.database_url)  # 步骤 2 / Step 2
    with make_session_factory(engine)() as session, make_client() as client:
        summary = run_pipeline(
            session,
            datetime.now(UTC),
            filter_provider=filter_provider,
            writer_provider=writer_provider,
            client=client,
            min_importance=settings.news_min_importance,
            limit=args.limit,
            dry_run=args.dry_run,
        )
    engine.dispose()
    print(format_summary(summary))  # 步骤 3 / Step 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
