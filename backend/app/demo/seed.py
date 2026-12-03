"""
概览 / Overview
---------------
写入演示数据（幂等）：默认领域、"稍后阅读"系统文件夹、演示信息源、演示文章。重复执行不会产生重复数据；
reset=True 时刷新未被收藏的演示文章（时间回到"最近"），被收藏的演示文章与用户自建数据一律不动。
Idempotent demo seed: default domains, the system "稍后阅读" folder, demo sources and demo articles.
Re-running never duplicates; reset=True refreshes unsaved demo articles (timestamps back to "recent")
while saved demo articles and anything the user created stay untouched.

包含 / Contents
- SeedSummary：本次写入的统计。/ counts for one run.
- seed_demo(session, now, reset)：总入口，按依赖顺序调用下列函数。/ entry point.
- ensure_default_domains(session, summary)：补齐缺失的默认领域（已存在或已归档的不改）。
- ensure_system_collection(session, summary)：确保存在唯一的系统文件夹。
- ensure_demo_sources(session, domains_by_slug, summary)：补齐演示信息源及其领域标签。
- upsert_demo_articles(session, demo_articles, domains_by_slug, sources_by_url, reset, summary)：写入演示文章。
- write_demo_article(session, demo_article, domain, sources_by_url)：写入一篇（演示采集器也复用）。/ write one (reused by the demo collector).
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.demo.demo_content import (
    DEFAULT_DOMAINS,
    DEMO_SOURCES,
    DemoArticle,
    build_demo_articles,
    demo_cluster_id,
)
from app.models import Article, ArticleSource, Collection, CollectionItem, Domain, EventCluster, Source
from app.models.collection import SYSTEM_COLLECTION_NAME


@dataclass
class SeedSummary:
    """写入统计 / Seed counts."""

    domains_created: int = 0
    system_collection_created: bool = False
    sources_created: int = 0
    articles_inserted: int = 0
    articles_replaced: int = 0
    articles_kept_saved: int = 0


def ensure_default_domains(session: Session, summary: SeedSummary) -> dict[str, Domain]:
    """
    默认领域 / Default domains.
    输入 / Input: session、summary。
    输出 / Output: slug → Domain（仅默认领域；包括已存在、已归档和本次新建的）。
                   slug → Domain for the default domains, whether existing, archived or new.
    步骤 / Steps
    1. 读出已有领域，按 slug 与"未归档名称"建索引。/ Index existing domains by slug and active name.
    2. 缺失的默认领域才新建；若用户已有同名的未归档领域则跳过，避免名称冲突。
       Create only missing defaults; skip when an active domain already uses the name.
    """
    existing_domains = list(session.scalars(select(Domain)))  # 步骤 1 / Step 1
    domains_by_slug = {domain.slug: domain for domain in existing_domains}
    active_names = {domain.name for domain in existing_domains if domain.archived_at is None}

    result: dict[str, Domain] = {}
    for default in DEFAULT_DOMAINS:  # 步骤 2 / Step 2
        if default.slug in domains_by_slug:
            result[default.slug] = domains_by_slug[default.slug]
            continue
        if default.name in active_names:
            continue
        domain = Domain(
            slug=default.slug,
            name=default.name,
            mark=default.mark,
            description=default.description,
            sort_order=default.sort_order,
        )
        session.add(domain)
        result[default.slug] = domain
        summary.domains_created += 1
    session.flush()
    return result


def ensure_system_collection(session: Session, summary: SeedSummary) -> None:
    """
    系统文件夹 / System folder.
    输出 / Output: 无；没有系统文件夹时新建"稍后阅读"。/ create "稍后阅读" when no system folder exists.
    """
    has_system = session.scalar(select(Collection.id).where(Collection.is_system.is_(True)))
    if has_system is not None:
        return
    session.add(Collection(name=SYSTEM_COLLECTION_NAME, is_system=True, sort_order=0))
    session.flush()
    summary.system_collection_created = True


def ensure_demo_sources(
    session: Session, domains_by_slug: dict[str, Domain], summary: SeedSummary
) -> dict[str, Source]:
    """
    演示信息源 / Demo sources.
    输入 / Input: session、domains_by_slug（用于打领域标签）、summary。
    输出 / Output: url → Source（仅演示信息源；已存在的保持用户的修改不变）。
                   url → Source for demo sources; existing ones keep the user's edits.
    """
    urls = [demo_source.url for demo_source in DEMO_SOURCES]
    existing = {source.url: source for source in session.scalars(select(Source).where(Source.url.in_(urls)))}

    for demo_source in DEMO_SOURCES:
        if demo_source.url in existing:
            continue
        source = Source(
            name=demo_source.name,
            url=demo_source.url,
            kind=demo_source.kind,
            is_general=demo_source.is_general,
            notes=demo_source.notes,
            domains=[domains_by_slug[slug] for slug in demo_source.domain_slugs if slug in domains_by_slug],
        )
        session.add(source)
        existing[demo_source.url] = source
        summary.sources_created += 1
    session.flush()
    return existing


def write_demo_article(
    session: Session,
    demo_article: DemoArticle,
    domain: Domain,
    sources_by_url: dict[str, Source],
) -> None:
    """
    写入一篇演示文章 / Write one demo article.
    步骤 / Steps: 1. 取或建固定 ID 的事件聚类并更新最新进展时间。2. 写入文章与原文链接。
    1. Get or create the deterministic cluster and update its latest development. 2. Insert article + link.
    """
    cluster_id = demo_cluster_id(demo_article.id)  # 步骤 1 / Step 1
    cluster = session.get(EventCluster, cluster_id)
    if cluster is None:
        cluster = EventCluster(id=cluster_id, latest_development_at=demo_article.latest_development_at)
        session.add(cluster)
    else:
        cluster.latest_development_at = demo_article.latest_development_at

    registry_source = sources_by_url.get(demo_article.link.source_url)  # 步骤 2 / Step 2
    session.add(
        Article(
            id=demo_article.id,
            domain_id=domain.id,
            content_type=demo_article.content_type,
            title=demo_article.title,
            summary=demo_article.summary,
            key_points=list(demo_article.key_points),
            published_at=demo_article.published_at,
            first_seen_at=demo_article.first_seen_at,
            event_cluster_id=cluster_id,
            importance_score=demo_article.importance_score,
            reading_minutes=demo_article.reading_minutes,
            is_demo=True,
            sources=[
                ArticleSource(
                    source_id=registry_source.id if registry_source is not None else None,
                    url=demo_article.link.url,
                    publisher=demo_article.link.publisher,
                    title=demo_article.link.title,
                    published_at=demo_article.link.published_at,
                )
            ],
        )
    )


def upsert_demo_articles(
    session: Session,
    demo_articles: list[DemoArticle],
    domains_by_slug: dict[str, Domain],
    sources_by_url: dict[str, Source],
    reset: bool,
    summary: SeedSummary,
) -> None:
    """
    写入演示文章 / Upsert demo articles.
    输入 / Input: demo_articles、domains_by_slug、sources_by_url、reset、summary。
    步骤 / Steps
    1. 查出已存在的演示文章，以及其中被收藏的。/ Find existing and saved demo articles.
    2. 对每篇：领域缺失（用户占用了同名领域）→ 跳过。/ Skip when its default domain is unavailable.
    3. 已存在且不 reset → 跳过；reset 时被收藏的保留，未收藏的删除后重写。
       Existing: skip unless reset; on reset keep saved ones, delete and rewrite the rest.
    4. 不存在 → 新写入。/ Missing → insert.
    """
    article_ids = [demo_article.id for demo_article in demo_articles]  # 步骤 1 / Step 1
    existing_ids = set(session.scalars(select(Article.id).where(Article.id.in_(article_ids))))
    saved_ids = set(
        session.scalars(select(CollectionItem.article_id).where(CollectionItem.article_id.in_(article_ids)))
    )

    for demo_article in demo_articles:
        domain = domains_by_slug.get(demo_article.domain_slug)  # 步骤 2 / Step 2
        if domain is None:
            continue
        if demo_article.id in existing_ids:  # 步骤 3 / Step 3
            if not reset:
                continue
            if demo_article.id in saved_ids:
                summary.articles_kept_saved += 1
                continue
            existing_article = session.get(Article, demo_article.id)
            session.delete(existing_article)
            session.flush()
            summary.articles_replaced += 1
        else:
            summary.articles_inserted += 1  # 步骤 4 / Step 4
        write_demo_article(session, demo_article, domain, sources_by_url)
    session.flush()


def seed_demo(session: Session, now: datetime, reset: bool = False) -> SeedSummary:
    """
    写入演示数据 / Seed demo data.
    输入 / Input: session（调用方负责提交）、now（带时区）、reset。/ caller commits; now must be aware.
    输出 / Output: SeedSummary。
    步骤 / Steps: 1. 默认领域。2. 系统文件夹。3. 演示信息源。4. 演示文章。
    """
    summary = SeedSummary()
    domains_by_slug = ensure_default_domains(session, summary)  # 步骤 1 / Step 1
    ensure_system_collection(session, summary)  # 步骤 2 / Step 2
    sources_by_url = ensure_demo_sources(session, domains_by_slug, summary)  # 步骤 3 / Step 3
    upsert_demo_articles(  # 步骤 4 / Step 4
        session, build_demo_articles(now), domains_by_slug, sources_by_url, reset, summary
    )
    return summary
