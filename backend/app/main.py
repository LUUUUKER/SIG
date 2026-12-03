"""
概览 / Overview
---------------
后端入口：创建 FastAPI 应用，注册启动钩子、统一错误处理与各路由。uvicorn 通过 `app.main:app` 启动它。
Backend entry point: build the FastAPI app with its startup hook, unified error handling and routers.
uvicorn starts `app.main:app`.

包含 / Contents
- recover_on_startup()：启动时修复上次中断的后台更新；数据库不可用时只记日志，不阻止启动。
  Repair runs interrupted by the last shutdown; logs instead of failing when the database is down.
- lifespan(app)：启动时调用 recover_on_startup。/ calls recover_on_startup at startup.
- create_app()：创建并返回配置好的 FastAPI 实例（测试也用它创建独立实例）。
- app：供 uvicorn 使用的模块级实例。/ module-level instance for uvicorn.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.exc import SQLAlchemyError

from app.api import articles, chat, collections, domains, events, feed, health, refresh, sources
from app.api.errors import register_error_handlers
from app.core.clock import get_now
from app.db.session import get_session_factory
from app.services.refresh import recover_interrupted_runs

logger = logging.getLogger(__name__)


def recover_on_startup() -> None:
    """
    启动修复 / Startup repair.
    步骤 / Steps: 1. 开会话调用 recover_interrupted_runs。2. 有修复则记日志。3. 数据库错误只记日志。
    """
    try:
        with get_session_factory()() as session:  # 步骤 1 / Step 1
            repaired = recover_interrupted_runs(session, get_now())
        if repaired:  # 步骤 2 / Step 2
            logger.warning("已把 %d 条中断的更新标为失败 / marked %d interrupted refresh runs as failed", repaired, repaired)
    except SQLAlchemyError:  # 步骤 3 / Step 3
        logger.exception("启动修复失败：数据库不可用 / startup repair skipped: database unavailable")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """生命周期 / Lifespan: repair on startup, nothing on shutdown."""
    recover_on_startup()
    yield


def create_app() -> FastAPI:
    """
    创建应用 / Create the application.

    输入 / Input: 无。/ none.
    输出 / Output: 已注册启动钩子、错误处理与路由的 FastAPI 实例。创建时不连数据库（启动时才连）。
                   A FastAPI instance; the database is touched only at startup, not at creation.

    步骤 / Steps
    1. 新建 FastAPI 实例并挂上 lifespan（自动文档在 /docs）。/ New instance with lifespan.
    2. 注册统一错误处理。/ Register unified error handlers.
    3. 注册路由。/ Register routers.
    """
    application = FastAPI(title="SIG API", version="0.4.0", lifespan=lifespan)  # 步骤 1 / Step 1
    register_error_handlers(application)  # 步骤 2 / Step 2
    for router_module in (health, domains, sources, feed, articles, collections, refresh, events, chat):  # 步骤 3
        application.include_router(router_module.router)
    return application


app = create_app()
