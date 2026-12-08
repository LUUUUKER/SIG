"""
概览 / Overview
---------------
命令行：抓取一次全部启用的 RSS 信息源，存进开发库的 raw_items，打印每个源的结果。不调用模型，不花钱；
网页内容不会变化（4b 起才由 AI 处理成文章）。
CLI: fetch every enabled RSS source once into the development database and print each result. No model is
called and the site does not change (the AI turns items into articles from 4b).

用法 / Usage
    uv run python -m app.scripts.fetch_sources

包含 / Contents
- format_outcomes(outcomes)：把结果排成文本。/ render the outcomes.
- main()：连接开发库、抓取、打印。/ connect, fetch, print.
"""

from datetime import UTC, datetime

from app.core.config import get_settings
from app.db.session import make_engine, make_session_factory
from app.pipeline.feed_client import make_client
from app.services.fetching import FetchOutcome, fetch_all

NO_SOURCES_MESSAGE = "没有启用的 RSS 信息源。可运行 uv run python -m app.scripts.add_starter_sources 添加一批。"


def format_outcomes(outcomes: list[FetchOutcome]) -> str:
    """
    排版结果 / Render outcomes.
    输出 / Output: 每个源一行（✓ 最近条数与新增数，✗ 原因），最后一行合计；没有源时给出说明。
    """
    if not outcomes:
        return NO_SOURCES_MESSAGE
    lines = [
        f"✓ {outcome.source_name}：最近 7 天 {outcome.recent_count} 条，新增 {outcome.added_count} 条"
        if outcome.error is None
        else f"✗ {outcome.source_name}：{outcome.error}"
        for outcome in outcomes
    ]
    failed_count = sum(outcome.error is not None for outcome in outcomes)
    added_total = sum(outcome.added_count for outcome in outcomes)
    lines.append(f"合计：{len(outcomes) - failed_count} 个成功，{failed_count} 个失败，新增 {added_total} 条")
    return "\n".join(lines)


def main() -> None:
    """
    入口 / Entry point.
    步骤 / Steps: 1. 连接开发库。2. 抓取（每个源自行提交）。3. 打印结果。
    """
    engine = make_engine(get_settings().database_url)  # 步骤 1 / Step 1
    with make_session_factory(engine)() as session, make_client() as client:
        outcomes = fetch_all(session, datetime.now(UTC), client)  # 步骤 2 / Step 2
    engine.dispose()
    print(format_outcomes(outcomes))  # 步骤 3 / Step 3


if __name__ == "__main__":
    main()
