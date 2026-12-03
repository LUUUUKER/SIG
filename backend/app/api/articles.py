"""
概览 / Overview
---------------
文章接口。/ Article routes.

包含 / Contents
- GET /api/articles/{article_id}：文章详情（归档领域的文章同样可读）；不存在 404。
- GET /api/articles/{article_id}/analysis：深度分析；首次请求时生成并缓存。
- GET /api/articles/{article_id}/collections：包含该文章的收藏文件夹 ID。
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import DbSession
from app.schemas.article import AnalysisOut, ArticleCollectionsOut, ArticleOut, article_to_out
from app.services import articles as articles_service
from app.services import collections as collections_service
from app.services.articles import AnalysisGenerator, get_analysis_generator

router = APIRouter(prefix="/api/articles", tags=["articles"])


@router.get("/{article_id}", response_model=ArticleOut)
def get_article(article_id: str, session: DbSession) -> ArticleOut:
    """文章详情 / Article detail."""
    return article_to_out(articles_service.get_article(session, article_id))


@router.get("/{article_id}/analysis", response_model=AnalysisOut)
def get_analysis(
    article_id: str,
    session: DbSession,
    generator: Annotated[AnalysisGenerator, Depends(get_analysis_generator)],
) -> AnalysisOut:
    """深度分析（懒生成）/ Deep analysis, generated on first request."""
    return AnalysisOut.model_validate(articles_service.get_or_create_analysis(session, article_id, generator))


@router.get("/{article_id}/collections", response_model=ArticleCollectionsOut)
def get_article_collections(article_id: str, session: DbSession) -> ArticleCollectionsOut:
    """文章所在文件夹 / Folders containing the article."""
    return ArticleCollectionsOut(
        collection_ids=collections_service.collection_ids_for_article(session, article_id)
    )
