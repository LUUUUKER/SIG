"""
概览 / Overview
---------------
文章相关的接口模型。内容类型返回稳定代码 news / curated / people，中文显示名由前端映射。
API models for articles. Content types are returned as stable codes; the frontend maps display labels.

包含 / Contents
- ContentTypeCode：内容类型代码。/ content type code.
- ArticleLinkOut：原文链接。/ original link.
- ArticleOut：文章；article_to_out(article) 从已预加载领域、聚类与链接的 ORM 对象构造。
  The article; article_to_out builds it from an ORM article with domain, cluster and links loaded.
- AnalysisOut：深度分析。/ deep analysis.
- ArticleCollectionsOut：包含该文章的文件夹 ID。/ ids of folders containing the article.
"""

import uuid
from datetime import datetime
from typing import Literal

from app.models import Article
from app.schemas.common import CamelModel
from app.schemas.domain import DomainRef

ContentTypeCode = Literal["news", "curated", "people"]


class ArticleLinkOut(CamelModel):
    """原文链接 / Original link."""

    url: str
    publisher: str
    title: str
    published_at: datetime | None


class ArticleOut(CamelModel):
    """文章 / Article."""

    id: str
    domain: DomainRef
    content_type: ContentTypeCode
    title: str
    summary: str
    key_points: list[str]
    published_at: datetime
    first_seen_at: datetime
    event_cluster_id: uuid.UUID
    latest_development_at: datetime
    importance_score: int
    reading_minutes: int
    sources: list[ArticleLinkOut]
    is_demo: bool


def article_to_out(article: Article) -> ArticleOut:
    """
    ORM 文章 → 接口模型 / ORM article → API model.
    输入 / Input: article —— 需已加载 domain、event_cluster、sources。/ with relations loaded.
    输出 / Output: ArticleOut；latest_development_at 取自所属事件聚类。/ taken from its event cluster.
    """
    return ArticleOut(
        id=article.id,
        domain=DomainRef.model_validate(article.domain),
        content_type=article.content_type,  # type: ignore[arg-type]
        title=article.title,
        summary=article.summary,
        key_points=list(article.key_points),
        published_at=article.published_at,
        first_seen_at=article.first_seen_at,
        event_cluster_id=article.event_cluster_id,
        latest_development_at=article.event_cluster.latest_development_at,
        importance_score=article.importance_score,
        reading_minutes=article.reading_minutes,
        sources=[ArticleLinkOut.model_validate(link) for link in article.sources],
        is_demo=article.is_demo,
    )


class AnalysisOut(CamelModel):
    """深度分析 / Deep analysis."""

    article_id: str
    analysis: str
    open_questions: str
    generator: str
    is_demo: bool


class ArticleCollectionsOut(CamelModel):
    """包含该文章的文件夹 / Folders containing the article."""

    collection_ids: list[uuid.UUID]
