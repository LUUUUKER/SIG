"""
概览 / Overview
---------------
深度分析缓存的读写。/ Reads and writes for the cached deep analysis.

包含 / Contents
- get(session, article_id)：读取缓存，没有返回 None。/ cached analysis or None.
- insert_if_absent(session, article_id, analysis, open_questions, generator, is_demo)：
  INSERT … ON CONFLICT DO NOTHING —— 两个请求同时首次生成时，后到的那个不会报错。
  Insert unless present, so two simultaneous first requests never collide.
"""

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import ArticleAnalysis


def get(session: Session, article_id: str) -> ArticleAnalysis | None:
    """读取分析缓存 / Get the cached analysis."""
    return session.scalars(select(ArticleAnalysis).where(ArticleAnalysis.article_id == article_id)).one_or_none()


def insert_if_absent(
    session: Session, article_id: str, analysis: str, open_questions: str, generator: str, is_demo: bool
) -> None:
    """不存在才写入 / Insert unless a row already exists."""
    statement = (
        insert(ArticleAnalysis)
        .values(
            article_id=article_id,
            analysis=analysis,
            open_questions=open_questions,
            generator=generator,
            is_demo=is_demo,
        )
        .on_conflict_do_nothing(index_elements=[ArticleAnalysis.article_id])
    )
    session.execute(statement)
