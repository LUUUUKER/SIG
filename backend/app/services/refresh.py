"""
概览 / Overview
---------------
后台更新：发起（同一时间只允许一条进行中）、后台执行（调用可替换的采集器）、查询、启动时修复中断的记录。
后台任务在响应发出后运行，请求的数据库会话那时已关闭，所以它通过 session_scope 自己开会话。
Background refresh: start (one running at a time), execute in the background via a swappable collector,
query, and repair interrupted runs on startup. The background task runs after the response, when the
request's session is already closed, so it opens its own through session_scope.

包含 / Contents
- Collector（Protocol）：collect(session, now) → 新增条数。演示模式为 DemoCollector；真实模式为 LiveCollector（4b-2）。
- SessionScope：返回"可用 with 的 Session"的工厂。/ factory returning a Session usable with `with`.
- get_collector()、get_session_scope()：路由依赖（测试可替换）。/ route dependencies, overridable.
- LIVE_MODE_NEEDS_MODEL_MESSAGE：真实模式但没配置模型时的说明（503）。/ live mode without a model (503).
- start_refresh(session, trigger, now)：返回 (记录, 是否新建)。/ returns (run, created).
- run_refresh(run_id, session_scope, collector, clock)：后台执行一次更新。/ execute one run.
- get_refresh_run(session, run_id)：不存在抛 NotFoundError。
- recover_interrupted_runs(session, now)：把遗留的 running 标为 failed，返回条数。/ repair stale runs.
"""

import uuid
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime
from typing import Literal, Protocol

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.core.config import get_settings
from app.core.errors import ModelUnavailableError, NotFoundError
from app.db.session import get_session_factory
from app.demo.collector import DemoCollector
from app.llm.factory import build_llm_provider
from app.models import RefreshRun
from app.repositories import refresh_runs as refresh_runs_repo
from app.services.live_collector import LiveCollector

INTERRUPTED_MESSAGE = "服务重启中断，请重新发起更新"
MAX_ERROR_MESSAGE_LENGTH = 500
LIVE_MODE_NEEDS_MODEL_MESSAGE = (
    "真实模式需要配置模型：请在仓库根目录 .env 中填写 OPENAI_API_KEY 与 OPENAI_MODEL，或把 NEWS_MODE 改回 demo"
)

SessionScope = Callable[[], AbstractContextManager[Session]]


class Collector(Protocol):
    def collect(self, session: Session, now: datetime) -> int: ...


def get_collector() -> Collector:
    """
    当前采集器 / The collector in use.
    输出 / Output: 演示模式 → DemoCollector；真实模式 → LiveCollector（筛选、撰写模型按用途构建，4b-2）。
    异常 / Raises: 真实模式但筛选或撰写模型没配置 → ModelUnavailableError（503，details 为 not_configured），
                   不会退回演示采集器，避免把演示内容当成真实新闻。/ never falls back to the demo collector.
    步骤 / Steps: 1. 演示模式 → 演示采集器。2. 构建两个模型，缺一个就报错。3. 返回真实采集器。
    """
    settings = get_settings()
    if settings.news_mode == "demo":  # 步骤 1 / Step 1
        return DemoCollector(delay_seconds=settings.demo_refresh_delay_seconds)
    filter_provider = build_llm_provider(settings, "filter")  # 步骤 2 / Step 2
    writer_provider = build_llm_provider(settings, "writer")
    if filter_provider is None or writer_provider is None:
        raise ModelUnavailableError(LIVE_MODE_NEEDS_MODEL_MESSAGE, details=[{"kind": "not_configured"}])
    return LiveCollector(filter_provider, writer_provider, settings.news_min_importance)  # 步骤 3 / Step 3


def get_session_scope() -> SessionScope:
    """后台任务用的会话工厂 / Session factory for background work."""
    return get_session_factory()


def get_refresh_run(session: Session, run_id: uuid.UUID) -> RefreshRun:
    """取更新记录，不存在抛 NotFoundError / Get a run or raise NotFoundError."""
    run = refresh_runs_repo.get(session, run_id)
    if run is None:
        raise NotFoundError(f"找不到更新记录：{run_id}")
    return run


def start_refresh(session: Session, trigger: Literal["auto", "manual"], now: datetime) -> tuple[RefreshRun, bool]:
    """
    发起更新 / Start a refresh.
    输出 / Output: (记录, 是否新建)。已有进行中的更新时返回它且不新建。/ (run, created).
    步骤 / Steps
    1. 已有 running → 直接返回。/ Return an existing running run.
    2. 新建 running 并提交。/ Insert a running run and commit.
    3. 并发时被"只能一条 running"约束拒绝 → 回滚，返回已存在的那条。
       If the single-running constraint rejects it under concurrency, roll back and return the existing one.
    """
    running = refresh_runs_repo.get_running(session)  # 步骤 1 / Step 1
    if running is not None:
        return running, False
    run = RefreshRun(status="running", triggered_by=trigger, started_at=now)  # 步骤 2 / Step 2
    session.add(run)
    try:
        session.commit()
    except IntegrityError:  # 步骤 3 / Step 3
        session.rollback()
        running = refresh_runs_repo.get_running(session)
        if running is None:
            raise
        return running, False
    return run, True


def run_refresh(run_id: uuid.UUID, session_scope: SessionScope, collector: Collector, clock: Clock) -> None:
    """
    执行更新（后台）/ Execute a refresh (background).
    步骤 / Steps
    1. 自己开会话，调用采集器。/ Open a session and run the collector.
    2. 成功：succeeded、完成时间、新增条数，提交。/ Success: mark succeeded and commit.
    3. 失败：先回滚（撤销采集到一半写入的内容），再标为 failed 并写原因，提交。
       Failure: roll back partial writes, then mark failed with the reason and commit.
    """
    with session_scope() as session:
        try:
            added = collector.collect(session, clock())  # 步骤 1 / Step 1
            run = get_refresh_run(session, run_id)  # 步骤 2 / Step 2
            run.status, run.finished_at, run.new_article_count = "succeeded", clock(), added
            session.commit()
        except Exception as error:  # 步骤 3 / Step 3
            session.rollback()
            run = get_refresh_run(session, run_id)
            run.status, run.finished_at = "failed", clock()
            run.error_message = (str(error) or error.__class__.__name__)[:MAX_ERROR_MESSAGE_LENGTH]
            session.commit()


def recover_interrupted_runs(session: Session, now: datetime) -> int:
    """
    修复中断的更新 / Repair interrupted runs.
    说明 / Note: 服务启动时调用；此刻不可能有真正在跑的任务，遗留的 running 一定是上次中断留下的。
                 Called on startup, when no run can genuinely be in progress.
    输出 / Output: 修复的条数。/ number of runs repaired.
    """
    result = session.execute(
        update(RefreshRun)
        .where(RefreshRun.status == "running")
        .values(status="failed", finished_at=now, error_message=INTERRUPTED_MESSAGE)
    )
    session.commit()
    return result.rowcount or 0
