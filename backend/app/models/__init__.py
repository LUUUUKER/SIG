"""
概览 / Overview
---------------
汇总导入全部模型：Alembic 与测试通过 Base.metadata 看到所有表，必须先导入每个模型模块。
Import every model so Base.metadata knows all tables (needed by Alembic and the tests).

包含 / Contents
- Base 与全部模型类。/ Base and all model classes.
"""

from app.models.article import Article, ArticleAnalysis, ArticleSource, EventCluster
from app.models.base import Base
from app.models.collection import Collection, CollectionItem
from app.models.domain import Domain
from app.models.llm_call import LLMCall
from app.models.raw_item import RawItem
from app.models.refresh_run import RefreshRun
from app.models.source import Source, source_domains

__all__ = [
    "Article",
    "ArticleAnalysis",
    "ArticleSource",
    "Base",
    "Collection",
    "CollectionItem",
    "Domain",
    "EventCluster",
    "LLMCall",
    "RawItem",
    "RefreshRun",
    "Source",
    "source_domains",
]
