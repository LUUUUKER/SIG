"""
概览 / Overview
---------------
Alembic 运行环境：决定连接哪个数据库、用哪份模型元数据做对比，然后执行迁移。
Alembic runtime environment: choose the database and the model metadata, then run migrations.

包含 / Contents
- resolve_database_url()：优先用调用方传入的 sqlalchemy.url（测试传测试库），否则读 app 配置。
  Prefer an explicitly passed sqlalchemy.url (tests), otherwise read the app settings.
- run_migrations_offline()：只生成 SQL，不连接数据库。/ emit SQL without connecting.
- run_migrations_online()：连接数据库执行迁移。/ connect and migrate.
"""

from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context
from app.core.config import get_settings
from app.models import Base

config = context.config

if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def resolve_database_url() -> str:
    """
    数据库地址 / Database URL.
    输出 / Output: 显式传入的 sqlalchemy.url；为空时用 get_settings().database_url。
                   The explicit sqlalchemy.url, or get_settings().database_url when empty.
    """
    explicit_url = config.get_main_option("sqlalchemy.url")
    return explicit_url or get_settings().database_url


def run_migrations_offline() -> None:
    """离线模式：输出 SQL 脚本 / Offline mode: emit SQL."""
    context.configure(
        url=resolve_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    在线模式 / Online mode.
    步骤 / Steps: 1. 用解析出的地址创建引擎（不使用连接池）。2. 在事务中执行迁移。
    1. Build an engine for the resolved URL without pooling. 2. Run migrations in a transaction.
    """
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = resolve_database_url()  # 步骤 1 / Step 1
    connectable = engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool)

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():  # 步骤 2 / Step 2
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
