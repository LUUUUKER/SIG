"""
概览 / Overview
---------------
数据库管理工具：创建 / 重建数据库、生成指向某个库的 Alembic 配置。供后端测试（sig_test）与集成 e2e（sig_e2e）
共用，原先写在 tests/conftest.py 里。
Database admin helpers: create / recreate a database and build an Alembic config for a given database.
Shared by backend tests (sig_test) and integration e2e (sig_e2e); previously lived in tests/conftest.py.

包含 / Contents
- BACKEND_DIR：backend 目录（alembic.ini 所在处）。/ the backend directory holding alembic.ini.
- DISPOSABLE_DATABASE_SUFFIXES：允许被整库重建的库名后缀（_test、_e2e）。/ suffixes allowed to be recreated.
- alembic_config(url)：指向 url 的 Alembic 配置。/ Alembic config targeting url.
- ensure_database(url)：库不存在则创建，返回是否新建。/ create when missing; returns whether it was created.
- recreate_database(url)：删除并重新创建一次性库；非 _test / _e2e 结尾的库拒绝执行。
  Drop and recreate a disposable database; refuses names without a _test / _e2e suffix.
- 内部 / Internal: _admin_engine(url)。
"""

from pathlib import Path

from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL

BACKEND_DIR = Path(__file__).resolve().parents[2]
DISPOSABLE_DATABASE_SUFFIXES = ("_test", "_e2e")


def alembic_config(url: URL) -> Config:
    """
    Alembic 配置 / Alembic config.
    输入 / Input: url —— 目标数据库。/ target database.
    输出 / Output: 读取 backend/alembic.ini、显式指定连接串、不改动调用方日志配置的 Config。
                   A Config reading backend/alembic.ini with the URL set and logging left untouched.
    """
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url.render_as_string(hide_password=False).replace("%", "%%"))
    config.attributes["configure_logger"] = False
    return config


def _admin_engine(url: URL) -> Engine:
    """
    管理连接 / Admin engine.
    输入 / Input: url —— 目标库地址。输出 / Output: 连接同服务器 postgres 管理库、自动提交模式的 Engine
    （CREATE / DROP DATABASE 不能在事务里执行）。
    An autocommit Engine on the server's postgres database (CREATE / DROP DATABASE cannot run in a transaction).
    """
    return create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")


def ensure_database(url: URL) -> bool:
    """
    确保数据库存在 / Ensure a database exists.
    输入 / Input: url —— 目标库地址。/ target database URL.
    输出 / Output: True = 本次新建；False = 已存在。连不上服务器时抛 sqlalchemy OperationalError（由调用方处理）。
                   True when created now, False when it already existed; OperationalError if unreachable.
    步骤 / Steps
    1. 连接管理库。/ Connect to the admin database.
    2. 查询 pg_database，不存在则 CREATE DATABASE。/ Create it when missing.
    """
    admin_engine = _admin_engine(url)  # 步骤 1 / Step 1
    try:
        with admin_engine.connect() as connection:
            exists = connection.scalar(text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": url.database})
            if exists is not None:
                return False
            connection.execute(text(f'CREATE DATABASE "{url.database}"'))  # 步骤 2 / Step 2
            return True
    finally:
        admin_engine.dispose()


def recreate_database(url: URL) -> None:
    """
    重建一次性数据库 / Recreate a disposable database.
    输入 / Input: url —— 目标库地址，库名必须以 _test 或 _e2e 结尾。/ name must end with _test or _e2e.
    输出 / Output: 无。库被删除（断开其现有连接）后重新创建为空库。
                   None; the database is dropped (forcing off its connections) and created empty.
    异常 / Raises: ValueError —— 库名不是一次性库，防止误删开发库。/ refuses non-disposable names.
    步骤 / Steps
    1. 检查库名后缀（在连接之前）。/ Check the suffix before connecting.
    2. DROP DATABASE IF EXISTS ... WITH (FORCE)。
    3. CREATE DATABASE。
    """
    database_name = url.database or ""
    if not database_name.endswith(DISPOSABLE_DATABASE_SUFFIXES):  # 步骤 1 / Step 1
        raise ValueError(f"拒绝重建非一次性数据库 / refusing to recreate a non-disposable database: {database_name!r}")
    admin_engine = _admin_engine(url)
    try:
        with admin_engine.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)'))  # 步骤 2 / Step 2
            connection.execute(text(f'CREATE DATABASE "{database_name}"'))  # 步骤 3 / Step 3
    finally:
        admin_engine.dispose()
