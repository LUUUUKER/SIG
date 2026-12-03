"""
概览 / Overview
---------------
ORM 基类：所有数据表模型都继承 Base。约束命名规范让索引、外键、检查约束的名字稳定可预测，
Alembic 迁移文件里因此不会出现随机名字，升级与回退都能准确找到它们。
ORM base class shared by every table model. The naming convention gives indexes, foreign keys and
check constraints stable names, so Alembic migrations can reliably find them when upgrading or downgrading.

包含 / Contents
- NAMING_CONVENTION：约束命名规则。/ constraint naming rules.
- Base：声明式基类。/ declarative base.
- created_at_column() / updated_at_column()：统一的时间戳列（带时区，数据库默认 now()）。
  Shared timezone-aware timestamp columns defaulting to now() in the database.
"""

from datetime import datetime

from sqlalchemy import DateTime, MetaData, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """声明式基类 / Declarative base with the naming convention applied."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def created_at_column() -> Mapped[datetime]:
    """
    创建时间列 / Created-at column.
    输出 / Output: 带时区的时间列，插入时由数据库填入 now()。/ timestamptz filled by now() on insert.
    """
    return mapped_column(DateTime(timezone=True), server_default=func.now())


def updated_at_column() -> Mapped[datetime]:
    """
    更新时间列 / Updated-at column.
    输出 / Output: 插入时为 now()，通过 ORM 更新该行时自动刷新为 now()。
                   now() on insert, refreshed to now() whenever the ORM updates the row.
    """
    return mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
