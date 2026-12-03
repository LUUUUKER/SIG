"""
概览 / Overview
---------------
测试夹具：数据库测试使用同一 Postgres 服务器上的独立库 sig_test。整个测试会话开始时确保该库存在并迁移到最新；
每个测试在一个事务里运行，结束时回滚，测试之间互不影响。不需要数据库的测试不会触发这些夹具。
Fixtures: database tests use a separate sig_test database on the same server. The session ensures it
exists and is migrated to head; each test runs inside a transaction that is rolled back. Tests that do
not request these fixtures never touch the database.

包含 / Contents
- resolve_test_database_url()：TEST_DATABASE_URL，或把 DATABASE_URL 的库名换成 sig_test。
- alembic_config：从 app.db.admin 重新导出（2d-2 起与 e2e 脚本共用）。/ re-exported from app.db.admin.
- ensure_test_database(url)：调用 app.db.admin.ensure_database；连不上时给出启动提示并让测试失败。
- test_database_url（会话级）：确保测试库存在并迁移到 head。/ ensure + migrate once per session.
- test_engine（会话级）：测试库 Engine。/ engine for the test database.
- db_session（函数级）：绑定到外层事务的 Session，测试结束回滚。/ a rolled-back Session per test.
"""

from collections.abc import Iterator

import pytest
from alembic import command
from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.admin import alembic_config, ensure_database

__all__ = ["alembic_config"]

TEST_DATABASE_NAME = "sig_test"
DATABASE_NOT_RUNNING_HINT = "无法连接测试数据库：请先在仓库根目录运行 `docker compose up -d db`。"


def resolve_test_database_url() -> URL:
    """
    测试库地址 / Test database URL.
    输出 / Output: 配置了 TEST_DATABASE_URL 就用它；否则用 DATABASE_URL 并把库名换成 sig_test。
    """
    settings = get_settings()
    if settings.test_database_url:
        return make_url(settings.test_database_url)
    return make_url(settings.database_url).set(database=TEST_DATABASE_NAME)


def ensure_test_database(url: URL) -> None:
    """
    确保测试库存在 / Ensure the test database exists.
    步骤 / Steps
    1. ensure_database：库不存在则创建。/ Create it when missing.
    2. 连接失败 → pytest.fail 并提示先启动数据库。/ Fail with a start-the-database hint.
    """
    try:
        ensure_database(url)  # 步骤 1 / Step 1
    except OperationalError as error:  # 步骤 2 / Step 2
        pytest.fail(f"{DATABASE_NOT_RUNNING_HINT}\n{error}")


@pytest.fixture(scope="session")
def test_database_url() -> URL:
    """会话级：测试库存在并已迁移到 head / Session-scoped: test DB exists and is at head."""
    url = resolve_test_database_url()
    ensure_test_database(url)
    command.upgrade(alembic_config(url), "head")
    return url


@pytest.fixture(scope="session")
def test_engine(test_database_url: URL) -> Iterator[Engine]:
    """会话级测试库 Engine / Session-scoped engine for the test database."""
    engine = create_engine(test_database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(test_engine: Engine) -> Iterator[Session]:
    """
    事务回滚的 Session / Rolled-back Session.
    步骤 / Steps
    1. 取连接并开启外层事务。/ Open a connection and an outer transaction.
    2. Session 以保存点方式加入该事务：测试里的 commit / 嵌套回滚都不会真正提交。
       The Session joins via savepoints, so commits inside the test never really commit.
    3. 测试结束：关闭 Session，回滚外层事务。/ Close the Session and roll back.
    """
    connection = test_engine.connect()  # 步骤 1 / Step 1
    outer_transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)  # 步骤 2
    try:
        yield session
    finally:
        session.close()  # 步骤 3 / Step 3
        outer_transaction.rollback()
        connection.close()
