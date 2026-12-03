"""
概览 / Overview
---------------
接口测试夹具：在回滚事务中写入演示数据，固定"当前时间"，并把应用的 get_db / get_now 依赖替换掉。
API fixtures: seed demo data inside the rolled-back transaction, pin "now", and override the app's
get_db / get_now dependencies.

包含 / Contents
- FIXED_NOW：接口测试统一使用的当前时间（与种子写入时间相同）。/ the pinned current time.
- seeded_session：已写入演示数据的 db_session。/ db_session with demo data.
- client：依赖已替换的 TestClient。/ TestClient with overridden dependencies.
"""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.clock import get_now
from app.demo.seed import seed_demo
from app.main import create_app

FIXED_NOW = datetime(2026, 12, 2, 19, 0, tzinfo=UTC)


@pytest.fixture
def seeded_session(db_session: Session) -> Session:
    """写入演示数据 / Seed demo data at FIXED_NOW."""
    seed_demo(db_session, FIXED_NOW)
    return db_session


@pytest.fixture
def client(seeded_session: Session) -> TestClient:
    """
    测试客户端 / Test client.
    步骤 / Steps: 1. 新建应用。2. get_db 返回测试 Session，get_now 返回 FIXED_NOW。
    """
    application = create_app()  # 步骤 1 / Step 1
    application.dependency_overrides[get_db] = lambda: seeded_session  # 步骤 2 / Step 2
    application.dependency_overrides[get_now] = lambda: FIXED_NOW
    return TestClient(application)
