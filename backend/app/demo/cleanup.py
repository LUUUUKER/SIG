"""
概览 / Overview
---------------
清理演示数据（阶段 4b-2）：切到真实模式时删除未收藏的演示文章（原文链接与深度分析随之删除）、只被这些文章使用的
事件聚类，以及 8 个演示信息源（按演示内容中的网址识别）。已收藏的演示文章保留（收藏永久保留），仍带"演示"标记，
只在收藏夹里出现。真实文章、领域、文件夹、更新记录都不受影响。先算出计划（可预览），再按计划删除。
Demo cleanup for switching to live mode: delete unsaved demo articles (their links and analyses cascade),
event clusters used only by them, and the eight demo sources (matched by URL). Saved demo articles stay.
Real articles, domains, collections and refresh runs are untouched. A plan is computed first for preview.

包含 / Contents
- DEMO_SOURCE_URLS：演示信息源的网址。/ demo source URLs.
- ClearDemoPlan：要删除的文章、聚类、信息源与保留的已收藏篇数。/ what will be deleted and kept.
- plan_clear_demo(session)：只读，算出计划。/ read-only plan.
- apply_clear_demo(session, plan)：按计划删除（调用方提交）。/ delete per plan; the caller commits.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.demo.demo_content import DEMO_SOURCES
from app.models import Article, CollectionItem, EventCluster, Source

DEMO_SOURCE_URLS: tuple[str, ...] = tuple(demo_source.url for demo_source in DEMO_SOURCES)


@dataclass(frozen=True)
class ClearDemoPlan:
    """
    清理计划 / Cleanup plan.
    字段 / Fields: article_ids（未收藏的演示文章）、kept_saved_count（保留的已收藏演示文章数）、
    cluster_ids（只被要删的文章使用的事件聚类）、source_ids 与 source_names（演示信息源，按名称排序）。
    """

    article_ids: tuple[str, ...]
    kept_saved_count: int
    cluster_ids: tuple[uuid.UUID, ...]
    source_ids: tuple[uuid.UUID, ...]
    source_names: tuple[str, ...]

    @property
    def is_empty(self) -> bool:
        """没有可删的内容 / Nothing to delete."""
        return not (self.article_ids or self.cluster_ids or self.source_ids)


def plan_clear_demo(session: Session) -> ClearDemoPlan:
    """
    算出清理计划（只读）/ Compute the cleanup plan (read-only).
    步骤 / Steps
    1. 全部演示文章；其中被任何文件夹收藏的保留。/ All demo articles; saved ones are kept.
    2. 要删文章用到的事件聚类中，没有被其他文章使用的 → 一起删。/ Clusters used only by the deleted articles.
    3. 网址属于演示内容的信息源。/ Sources whose URL is a demo URL.
    """
    demo_ids = set(session.scalars(select(Article.id).where(Article.is_demo.is_(True))))  # 步骤 1 / Step 1
    saved_ids = set(session.scalars(select(CollectionItem.article_id).where(CollectionItem.article_id.in_(demo_ids))))
    delete_ids = sorted(demo_ids - saved_ids)

    touched_clusters = set(  # 步骤 2 / Step 2
        session.scalars(select(Article.event_cluster_id).where(Article.id.in_(delete_ids)))
    )
    still_used = set(
        session.scalars(
            select(Article.event_cluster_id)
            .where(Article.event_cluster_id.in_(touched_clusters))
            .where(Article.id.not_in(delete_ids))
        )
    )
    cluster_ids = sorted(touched_clusters - still_used, key=str)

    sources = session.scalars(  # 步骤 3 / Step 3
        select(Source).where(Source.url.in_(DEMO_SOURCE_URLS)).order_by(Source.name)
    ).all()
    return ClearDemoPlan(
        article_ids=tuple(delete_ids),
        kept_saved_count=len(saved_ids),
        cluster_ids=tuple(cluster_ids),
        source_ids=tuple(source.id for source in sources),
        source_names=tuple(source.name for source in sources),
    )


def apply_clear_demo(session: Session, plan: ClearDemoPlan) -> None:
    """
    按计划删除 / Delete per plan (the caller commits).
    步骤 / Steps（顺序有讲究：文章引用聚类，必须先删文章）/ Order matters: articles reference clusters.
    1. 删文章；原文链接与深度分析由数据库级联删除。/ Delete articles; links and analyses cascade.
    2. 删不再使用的事件聚类。/ Delete unused clusters.
    3. 删演示信息源；领域标签级联删除，其他文章原文链接上的 source_id 由数据库置空。
       Delete demo sources; tags cascade, other links get source_id set to NULL.
    """
    if plan.article_ids:
        session.execute(delete(Article).where(Article.id.in_(plan.article_ids)))  # 步骤 1 / Step 1
    if plan.cluster_ids:
        session.execute(delete(EventCluster).where(EventCluster.id.in_(plan.cluster_ids)))  # 步骤 2 / Step 2
    if plan.source_ids:
        session.execute(delete(Source).where(Source.id.in_(plan.source_ids)))  # 步骤 3 / Step 3
    session.expire_all()
