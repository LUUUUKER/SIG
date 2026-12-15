"""
概览 / Overview
---------------
集成 e2e 用的后端入口：先把一次性库 sig_e2e 整库重建、迁移到最新、写入演示数据，再让后端连这个库启动。
由前端 playwright.integration.config.ts 的 webServer 调用。之所以把"准备库"和"启动"放在同一个进程里，是因为
Playwright 会先启动 webServer、后执行 globalSetup——若在 globalSetup 里重建库，后端早已连上旧库。
Backend entry for integration e2e: recreate the disposable sig_e2e database, migrate it, seed demo data,
then start the API against it. Called by the frontend's playwright.integration.config.ts webServer.
Preparing and serving live in one process because Playwright starts webServers before globalSetup.

用法 / Usage
    uv run python -m app.scripts.e2e_backend --port 8002          # 准备并启动 / prepare and serve
    uv run python -m app.scripts.e2e_backend --prepare-only       # 只准备库 / prepare only

包含 / Contents
- E2E_DATABASE_NAME：默认 e2e 库名 sig_e2e。/ default e2e database name.
- resolve_e2e_database_url()：E2E_DATABASE_URL，或把 DATABASE_URL 的库名换成 sig_e2e。
- prepare_e2e_database(url, now)：重建 → 迁移 → 写入演示数据 → 记录一次"刚刚成功"的基线更新。
  Recreate → migrate → seed → record a baseline "just succeeded" refresh run.
- main(argv)：解析参数；准备库；把 DATABASE_URL 指向 e2e 库、清空 OPENAI_API_KEY（集成测试永远用演示回复，
  不会因 .env 里有 key 而调用真实模型；3b）、NEWS_MODE 固定为 demo（.env 设了 live 也不影响集成测试；4b-2）后启动 uvicorn。
  Parse args; prepare; point DATABASE_URL at the e2e database, blank OPENAI_API_KEY so integration runs
  never call a real model (3b), then run uvicorn.
"""

import argparse
import os
from datetime import UTC, datetime

import uvicorn
from alembic import command
from sqlalchemy.engine import URL, make_url

from app.core.config import get_settings
from app.db.admin import alembic_config, recreate_database
from app.db.session import make_engine, make_session_factory
from app.demo.seed import SeedSummary, seed_demo
from app.models import RefreshRun

E2E_DATABASE_NAME = "sig_e2e"


def resolve_e2e_database_url() -> URL:
    """
    e2e 库地址 / E2E database URL.
    输出 / Output: 配置了 E2E_DATABASE_URL 就用它；否则用 DATABASE_URL 并把库名换成 sig_e2e。
                   E2E_DATABASE_URL when set; otherwise DATABASE_URL with the database renamed to sig_e2e.
    """
    settings = get_settings()
    if settings.e2e_database_url:
        return make_url(settings.e2e_database_url)
    return make_url(settings.database_url).set(database=E2E_DATABASE_NAME)


def prepare_e2e_database(url: URL, now: datetime) -> SeedSummary:
    """
    准备 e2e 库 / Prepare the e2e database.
    输入 / Input: url —— e2e 库地址（库名须以 _e2e 或 _test 结尾）；now —— 带时区的当前时刻。
    输出 / Output: 演示数据写入摘要。/ the seed summary.
    步骤 / Steps
    1. 整库重建（每次运行都从空库开始，用例之间的残留不会影响下一次）。/ Recreate from empty.
    2. alembic upgrade head。
    3. 在一个事务中写入演示数据，并记录一次 now 时刻成功、新增 0 条的基线更新——否则打开网页会因"从未更新"
       立即自动更新，让用例结果不确定。
       Seed and record a baseline succeeded run at `now`, so opening the site does not auto-refresh.
    """
    recreate_database(url)  # 步骤 1 / Step 1
    command.upgrade(alembic_config(url), "head")  # 步骤 2 / Step 2

    engine = make_engine(url.render_as_string(hide_password=False))
    try:
        with make_session_factory(engine).begin() as session:  # 步骤 3 / Step 3
            summary = seed_demo(session, now=now)
            session.add(
                RefreshRun(
                    status="succeeded",
                    triggered_by="auto",
                    started_at=now,
                    finished_at=now,
                    new_article_count=0,
                )
            )
    finally:
        engine.dispose()
    return summary


def main(argv: list[str] | None = None) -> None:
    """
    入口 / Entry point.
    输入 / Input: argv —— --host（默认 127.0.0.1）、--port（默认 8002）、--prepare-only。
    步骤 / Steps
    1. 解析参数、算出 e2e 库地址。/ Parse args and resolve the URL.
    2. 准备库并打印摘要。/ Prepare and print a summary.
    3. 除非 --prepare-only：把 DATABASE_URL 换成 e2e 库、OPENAI_API_KEY 置空、NEWS_MODE 设为 demo（4b-2），清掉配置缓存，
       再启动 uvicorn（不热重载）。
       Unless --prepare-only, point DATABASE_URL at the e2e database, blank the OpenAI key, clear the cached
       settings, run uvicorn.
    """
    parser = argparse.ArgumentParser(description="准备 sig_e2e 并启动后端 / Prepare sig_e2e and serve the API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8002)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args(argv)
    url = resolve_e2e_database_url()  # 步骤 1 / Step 1

    summary = prepare_e2e_database(url, datetime.now(UTC))  # 步骤 2 / Step 2
    print(f"e2e 库 {url.database} 已重建 · 领域 +{summary.domains_created} · 文章 +{summary.articles_inserted}")
    if args.prepare_only:
        return

    os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)  # 步骤 3 / Step 3
    os.environ["OPENAI_API_KEY"] = ""  # 环境变量优先于 .env → 不创建模型 / env beats .env → no model
    os.environ["NEWS_MODE"] = "demo"  # 集成测试只用演示数据（4b-2）/ integration runs stay on demo data
    get_settings.cache_clear()
    uvicorn.run("app.main:app", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
