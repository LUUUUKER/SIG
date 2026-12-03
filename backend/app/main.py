"""
概览 / Overview
---------------
后端入口：创建 FastAPI 应用，注册统一错误处理与各路由。uvicorn 通过 `app.main:app` 启动它。
Backend entry point: build the FastAPI app, register unified error handling and routers.
uvicorn starts `app.main:app`.

包含 / Contents
- create_app()：创建并返回配置好的 FastAPI 实例（测试也用它创建独立实例）。
  Build and return a configured FastAPI instance (tests use it to get isolated apps).
- app：供 uvicorn 使用的模块级实例。/ module-level instance for uvicorn.
"""

from fastapi import FastAPI

from app.api import articles, collections, domains, feed, health, sources
from app.api.errors import register_error_handlers


def create_app() -> FastAPI:
    """
    创建应用 / Create the application.

    输入 / Input: 无。/ none.
    输出 / Output: 已注册错误处理与路由的 FastAPI 实例。创建时不连数据库。
                   A FastAPI instance with error handlers and routers. Does not touch the database.

    步骤 / Steps
    1. 新建 FastAPI 实例（自动文档在 /docs）。/ New FastAPI instance (docs at /docs).
    2. 注册统一错误处理。/ Register unified error handlers.
    3. 注册路由：健康检查、领域、信息源、信息流、文章、收藏夹。/ Register routers.
    """
    application = FastAPI(title="SIG API", version="0.3.0")  # 步骤 1 / Step 1
    register_error_handlers(application)  # 步骤 2 / Step 2
    for router_module in (health, domains, sources, feed, articles, collections):  # 步骤 3 / Step 3
        application.include_router(router_module.router)
    return application


app = create_app()
