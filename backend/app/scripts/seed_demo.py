"""
概览 / Overview
---------------
命令行入口：把演示数据写进开发库。
Command-line entry that writes demo data into the development database.

用法 / Usage
    uv run python -m app.scripts.seed_demo           # 补齐缺失的演示数据 / fill in missing demo data
    uv run python -m app.scripts.seed_demo --reset   # 刷新未收藏的演示文章时间 / refresh unsaved demo articles

包含 / Contents
- main(argv)：解析参数，在一个事务中执行 seed_demo，打印摘要；返回退出码。/ parse args, seed, print; exit code.
- LIVE_MODE_REFUSAL_MESSAGE：真实模式下拒绝运行的说明（4b-2）。/ refusal in live mode (4b-2).
"""

import argparse
import sys
from datetime import UTC, datetime

from app.core.config import get_settings
from app.db.session import make_engine, make_session_factory
from app.demo.seed import seed_demo

LIVE_MODE_REFUSAL_MESSAGE = "当前是真实模式（NEWS_MODE=live），不写入演示数据。需要演示数据时请先把 NEWS_MODE 改回 demo。"


def main(argv: list[str] | None = None) -> int:
    """
    入口 / Entry point.
    输入 / Input: argv —— 命令行参数（测试可传入）。/ CLI args (tests may pass them).
    输出 / Output: 退出码——真实模式下拒绝运行为 1，否则 0。/ 1 when refused in live mode, else 0.
    步骤 / Steps: 1. 解析 --reset；真实模式 → 打印说明并返回 1（4b-2）。2. 连接开发库。3. 在一个事务中写入并提交。
    4. 打印摘要。
    """
    parser = argparse.ArgumentParser(description="写入 SIG 演示数据 / Seed SIG demo data")
    parser.add_argument("--reset", action="store_true", help="刷新未被收藏的演示文章 / refresh unsaved demo articles")
    args = parser.parse_args(argv)  # 步骤 1 / Step 1
    settings = get_settings()
    if settings.news_mode == "live":
        print(LIVE_MODE_REFUSAL_MESSAGE)
        return 1

    engine = make_engine(settings.database_url)  # 步骤 2 / Step 2
    session_factory = make_session_factory(engine)

    with session_factory.begin() as session:  # 步骤 3 / Step 3
        summary = seed_demo(session, now=datetime.now(UTC), reset=args.reset)
    engine.dispose()

    print(  # 步骤 4 / Step 4
        f"领域 +{summary.domains_created} · 系统文件夹 {'新建' if summary.system_collection_created else '已存在'} · "
        f"信息源 +{summary.sources_created} · 文章 新增 {summary.articles_inserted} / 刷新 {summary.articles_replaced} "
        f"/ 保留已收藏 {summary.articles_kept_saved}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
