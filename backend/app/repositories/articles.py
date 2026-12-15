"""
概览 / Overview
---------------
文章查询。查询时一并预加载领域、事件聚类与原文链接，避免序列化时逐条再查数据库（N+1 问题）。
Article queries. Domain, event cluster and links are eager-loaded so serialization never triggers one
extra query per article (the N+1 problem).

包含 / Contents
- with_relations()：预加载选项。/ eager-loading options.
- list_feed_candidates(session, window_start, window_end, curated_since, include_demo)：信息流候选——窗口内的新闻与
  名人动态 + curated_since 之后的精选文章（4b-2 起不再是全部），排除已归档领域；include_demo=False 时不含演示文章
  （4b-2），按发布时间倒序。/ feed candidates, newest first; long reads since curated_since; demo optional.
- get(session, article_id)：按 ID 取文章（含关系），不存在返回 None。/ one article or None.
- list_cluster_siblings(session, article, limit)：同一事件聚类中的其他文章（排除归档领域，最新在前；3b）。
  Other articles in the same event cluster, archived domains excluded, newest first (3b).
- article_id_for_url(session, url)：已有哪篇文章用这个原文网址（4b-1，用来避免同一网址写两篇）。
  The article already linked to this URL, if any (4b-1, avoids writing the same URL twice).
"""

from datetime import datetime

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload
from sqlalchemy.orm.interfaces import LoaderOption

from app.models import Article, ArticleSource, Domain


def with_relations() -> list[LoaderOption]:
    """预加载领域、聚类（一对一，用 JOIN）与原文链接（一对多，单独一次 IN 查询）。"""
    return [joinedload(Article.domain), joinedload(Article.event_cluster), selectinload(Article.sources)]


def list_feed_candidates(
    session: Session,
    window_start: datetime,
    window_end: datetime,
    curated_since: datetime,
    include_demo: bool = True,
) -> list[Article]:
    """
    信息流候选 / Feed candidates.
    输入 / Input: window_start、window_end —— 新闻与名人动态的发布时间范围（含两端）；curated_since —— 精选文章的
                  最早发布时间（含，4b-2）；include_demo —— 是否包含演示文章（4b-2）。
    输出 / Output: 文章列表（发布时间倒序，同一时间按 ID 稳定排序）。/ newest first, stable by id.
    """
    time_bound = and_(
        Article.content_type.in_(("news", "people")),
        Article.published_at >= window_start,
        Article.published_at <= window_end,
    )
    curated_bound = and_(Article.content_type == "curated", Article.published_at >= curated_since)
    statement = (
        select(Article)
        .join(Domain, Article.domain_id == Domain.id)
        .where(Domain.archived_at.is_(None))
        .where(or_(curated_bound, time_bound))
        .options(*with_relations())
        .order_by(Article.published_at.desc(), Article.id)
    )
    if not include_demo:
        statement = statement.where(Article.is_demo.is_(False))
    return list(session.scalars(statement).unique())


def get(session: Session, article_id: str) -> Article | None:
    """按 ID 取文章 / Get an article by id, with relations, or None."""
    statement = select(Article).where(Article.id == article_id).options(*with_relations())
    return session.scalars(statement).unique().one_or_none()


def list_cluster_siblings(session: Session, article: Article, limit: int) -> list[Article]:
    """
    同一事件的其他文章 / Other articles about the same event.
    输入 / Input: article（取其聚类）、limit（最多几篇）。/ the article and a limit.
    输出 / Output: 同一聚类、不含它自己、领域未归档的文章，发布时间倒序。/ newest first.
    """
    statement = (
        select(Article)
        .join(Domain, Article.domain_id == Domain.id)
        .where(Domain.archived_at.is_(None))
        .where(Article.event_cluster_id == article.event_cluster_id, Article.id != article.id)
        .options(*with_relations())
        .order_by(Article.published_at.desc(), Article.id)
        .limit(limit)
    )
    return list(session.scalars(statement).unique())


def article_id_for_url(session: Session, url: str) -> str | None:
    """
    已有文章 / Existing article for a URL.
    输入 / Input: url（原文网址，按原样比较）。/ compared as is.
    输出 / Output: 任意一篇带这个原文链接的文章 ID；没有 → None。/ an article id or None.
    """
    statement = select(ArticleSource.article_id).where(ArticleSource.url == url).limit(1)
    return session.scalars(statement).first()
