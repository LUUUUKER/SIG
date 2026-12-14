"""
概览 / Overview
---------------
迁移测试 M1–M4：建表齐全、可往返升级回退、模型与迁移一致（防止改了模型忘了写迁移）、原始条目可指向文章（4b-1）。
Migration tests M1–M3: all tables exist, upgrade/downgrade round-trips, and models match migrations.

包含 / Contents
- EXPECTED_TABLES：阶段 2a 的 10 张表 + 3a 的 llm_calls + 4a 的 raw_items。/ phase-2a tables, llm_calls (3a), raw_items (4a).
- test_upgrade_creates_all_tables (M1)
- test_downgrade_then_upgrade_round_trip (M2)
- test_models_match_migrations (M3)
- test_raw_items_link_to_articles (M4，4b-1)：raw_items.article_id → articles.id，文章被删时置空。
"""

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, create_engine, inspect
from sqlalchemy.engine import URL

from app.models import Base
from app.db.admin import alembic_config

EXPECTED_TABLES = {
    "domains",
    "sources",
    "source_domains",
    "event_clusters",
    "articles",
    "article_sources",
    "article_analyses",
    "collections",
    "collection_items",
    "refresh_runs",
    "llm_calls",
    "raw_items",
}


def _table_names(url: URL) -> set[str]:
    """当前库中的表名 / Table names in the database."""
    engine = create_engine(url)
    try:
        return set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


def test_upgrade_creates_all_tables(test_database_url: URL) -> None:
    """M1：迁移到 head 后 12 张表都在。/ All twelve tables exist at head."""
    assert EXPECTED_TABLES <= _table_names(test_database_url)


def test_downgrade_then_upgrade_round_trip(test_database_url: URL, test_engine: Engine) -> None:
    """M2：回退到空库再升级回来，两步都成功。/ Downgrade to base and upgrade back."""
    test_engine.dispose()  # 释放会话级连接池中的空闲连接 / release pooled idle connections
    config = alembic_config(test_database_url)

    command.downgrade(config, "base")
    assert _table_names(test_database_url) & EXPECTED_TABLES == set()

    command.upgrade(config, "head")
    assert EXPECTED_TABLES <= _table_names(test_database_url)


def test_models_match_migrations(test_engine: Engine) -> None:
    """M3：自动对比模型与数据库，差异为空。/ Autogenerate comparison finds no differences."""
    with test_engine.connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)

    assert differences == []


def test_raw_items_link_to_articles(test_engine: Engine) -> None:
    """M4：raw_items.article_id 指向 articles.id，删除文章时置空。/ article_id references articles, SET NULL."""
    inspector = inspect(test_engine)
    columns = {column["name"]: column for column in inspector.get_columns("raw_items")}
    links = [key for key in inspector.get_foreign_keys("raw_items") if key["referred_table"] == "articles"]

    assert columns["article_id"]["nullable"] is True
    assert [(key["constrained_columns"], key["referred_columns"], key["options"].get("ondelete")) for key in links] == [
        (["article_id"], ["id"], "SET NULL")
    ]
