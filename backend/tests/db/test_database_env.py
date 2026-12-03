"""
概览 / Overview
---------------
数据库环境测试（原阶段 0 的集成测试 I1、I2，现在随常规测试一起运行）。
Database environment tests (formerly the phase-0 integration tests I1 and I2, now part of the normal run).

包含 / Contents
- test_check_db_true_for_running_database (I1)：测试库在运行时 check_db 返回 True。
- test_pgvector_extension_available (I2)：可以启用 vector 扩展（阶段 4 事件去重要用）；随事务回滚。
"""

from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from app.db.session import check_db


def test_check_db_true_for_running_database(test_engine: Engine) -> None:
    """I1"""
    assert check_db(test_engine) is True


def test_pgvector_extension_available(db_session: Session) -> None:
    """I2"""
    db_session.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    installed = db_session.scalar(text("SELECT extname FROM pg_extension WHERE extname = 'vector'"))

    assert installed == "vector"
