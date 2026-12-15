"""
概览 / Overview
---------------
接口测试夹具：在回滚事务中写入演示数据，固定"当前时间"，并替换应用的依赖：数据库会话、当前时间、
后台任务用的会话工厂（复用同一测试会话）、采集器（无等待）、时钟。
API fixtures: seed demo data inside the rolled-back transaction, pin "now", and override the app's
dependencies: session, now, the background session scope (reusing the test session), the collector
(no delay) and the clock.

包含 / Contents
- FIXED_NOW：接口测试统一使用的当前时间（与种子写入时间相同）。/ the pinned current time.
- test_session_scope(session)：把测试会话包装成"可用 with、但退出时不关闭"的工厂。
  Wrap the test session as a `with`-able factory that does not close it.
- seeded_session：已写入演示数据的 db_session。/ db_session with demo data.
- client：依赖已替换的 TestClient（不进入 lifespan，因此不会连接开发库）。对话回复器固定为演示回复
  （3b），即使 .env 里配置了 OPENAI key 也不会联网；需要模型的测试再用假模型覆盖。
  TestClient with overrides; lifespan is not entered, so the dev database is never touched. The chat
  responder is pinned to the demo (3b), so a key in .env never causes network calls; LLM tests override
  it with a fake provider. 4b-2：演示模式也固定为开（is_demo_mode → True），.env 里设了 NEWS_MODE=live 也不影响；
  需要真实模式的测试自己覆盖。/ Demo mode is pinned on as well; live-mode tests override it.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.clock import get_clock, get_now
from app.core.config import is_demo_mode
from app.demo.collector import DemoCollector
from app.demo.seed import seed_demo
from app.main import create_app
from app.services.chat import DemoChatResponder, get_chat_responder
from app.services.refresh import SessionScope, get_collector, get_session_scope

FIXED_NOW = datetime(2026, 12, 2, 19, 0, tzinfo=UTC)


def test_session_scope(session: Session) -> SessionScope:
    """测试会话工厂 / Session scope reusing the test session."""

    @contextmanager
    def scope() -> Iterator[Session]:
        yield session

    return scope


test_session_scope.__test__ = False  # 不是测试函数 / not a test


@pytest.fixture
def seeded_session(db_session: Session) -> Session:
    """写入演示数据 / Seed demo data at FIXED_NOW."""
    seed_demo(db_session, FIXED_NOW)
    return db_session


@pytest.fixture
def client(seeded_session: Session) -> TestClient:
    """
    测试客户端 / Test client.
    步骤 / Steps: 1. 新建应用。2. 替换会话、时间、后台会话工厂、采集器、时钟、对话回复器（演示）与演示模式（开，4b-2）。
    """
    application = create_app()  # 步骤 1 / Step 1
    application.dependency_overrides[get_db] = lambda: seeded_session  # 步骤 2 / Step 2
    application.dependency_overrides[get_now] = lambda: FIXED_NOW
    application.dependency_overrides[get_session_scope] = lambda: test_session_scope(seeded_session)
    application.dependency_overrides[get_collector] = lambda: DemoCollector(delay_seconds=0)
    application.dependency_overrides[get_clock] = lambda: (lambda: FIXED_NOW)
    application.dependency_overrides[get_chat_responder] = DemoChatResponder
    application.dependency_overrides[is_demo_mode] = lambda: True
    return TestClient(application)
