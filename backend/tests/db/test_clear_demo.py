"""
概览 / Overview
---------------
清理演示数据测试 CD1（阶段 4b-2，sig_test 库、事务回滚）：演示数据 + 一篇已收藏的演示文章 + 一篇有深度分析的演示文章
+ 一篇和演示文章共用事件聚类的真实文章 + 一篇独立的真实文章：
- 预览不改数据；计划包含全部未收藏的演示文章、只被它们使用的聚类、8 个演示信息源；
- 执行后：只剩已收藏的演示文章与真实文章；被共用的聚类保留；深度分析随文章删除；已收藏文章的原文链接 source_id 置空；
- 再算一次计划为空（重复运行没有副作用）；format_plan 文字正确；演示模式下 --apply 被拒绝（返回 1）。
SD5：真实模式下 seed_demo 拒绝运行（返回 1，不连数据库）。
Demo cleanup tests plus the live-mode refusal of seed_demo.
"""

from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.demo.cleanup import DEMO_SOURCE_URLS, apply_clear_demo, plan_clear_demo
from app.demo.seed import seed_demo
from app.models import Article, ArticleAnalysis, ArticleSource, Collection, CollectionItem, EventCluster, Source
from app.scripts import clear_demo as clear_demo_script
from app.scripts import seed_demo as seed_demo_script
from tests.db.factories import make_article

NOW = datetime(2026, 12, 2, 19, 0, tzinfo=UTC)
DATABASE_URL = "postgresql+psycopg://sig:secret@db:5432/sig"


def count(session: Session, model: type) -> int:
    """行数 / Row count."""
    return session.scalar(select(func.count()).select_from(model)) or 0


def test_clear_demo_keeps_saved_and_real_articles(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """CD1"""
    seed_demo(db_session, NOW)
    demo_articles = db_session.scalars(select(Article).where(Article.is_demo.is_(True)).order_by(Article.id)).all()
    saved, analysed, shared = demo_articles[0], demo_articles[1], demo_articles[2]
    system = db_session.scalars(select(Collection).where(Collection.is_system.is_(True))).one()
    db_session.add(CollectionItem(collection_id=system.id, article_id=saved.id))
    db_session.add(ArticleAnalysis(article_id=analysed.id, analysis="a", open_questions="q", generator="demo", is_demo=True))
    real_shared = make_article(db_session, saved.domain, "real-shared", event_cluster_id=shared.event_cluster_id)
    real_alone = make_article(db_session, saved.domain, "real-alone")
    db_session.commit()
    saved_cluster, shared_cluster = saved.event_cluster_id, shared.event_cluster_id
    sources_before, articles_before = count(db_session, Source), count(db_session, Article)

    plan = plan_clear_demo(db_session)

    assert count(db_session, Article) == articles_before
    assert set(plan.article_ids) == {article.id for article in demo_articles} - {saved.id}
    assert plan.kept_saved_count == 1
    assert saved_cluster not in plan.cluster_ids and shared_cluster not in plan.cluster_ids
    assert len(plan.source_ids) == len(DEMO_SOURCE_URLS) == 8
    db_ordered_names = db_session.scalars(  # 按数据库的名称排序规则 / the database's collation order
        select(Source.name).where(Source.url.in_(DEMO_SOURCE_URLS)).order_by(Source.name)
    ).all()
    assert list(plan.source_names) == list(db_ordered_names)
    preview = clear_demo_script.format_plan(plan, applied=False).splitlines()
    assert preview[0] == "将删除：" and preview[-1] == "确认后加 --apply 执行。"
    assert f"- 未收藏的演示文章 {len(plan.article_ids)} 篇（连同原文链接与深度分析）" in preview

    apply_clear_demo(db_session, plan)
    db_session.commit()

    remaining = set(db_session.scalars(select(Article.id)))
    assert remaining == {saved.id, real_shared.id, real_alone.id}
    assert db_session.get(EventCluster, shared_cluster) is not None and db_session.get(EventCluster, saved_cluster) is not None
    assert all(db_session.get(EventCluster, cluster_id) is None for cluster_id in plan.cluster_ids)
    assert count(db_session, ArticleAnalysis) == 0
    assert count(db_session, Source) == sources_before - 8
    assert db_session.scalars(select(Source).where(Source.url.in_(DEMO_SOURCE_URLS))).all() == []
    saved_links = db_session.scalars(select(ArticleSource).where(ArticleSource.article_id == saved.id)).all()
    assert saved_links and all(link.source_id is None for link in saved_links)

    again = plan_clear_demo(db_session)
    assert again.is_empty and again.kept_saved_count == 1
    assert clear_demo_script.format_plan(again, applied=True).splitlines() == [
        clear_demo_script.NOTHING_TO_CLEAR_MESSAGE,
        "保留已收藏的演示文章 1 篇（只在收藏夹中显示）",
    ]

    demo_settings = Settings(_env_file=None, database_url=DATABASE_URL, news_mode="demo")
    monkeypatch.setattr(clear_demo_script, "get_settings", lambda: demo_settings)
    assert clear_demo_script.main(["--apply"]) == 1


def test_seed_demo_refuses_in_live_mode(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """SD5"""
    live_settings = Settings(_env_file=None, database_url=DATABASE_URL, news_mode="live")
    monkeypatch.setattr(seed_demo_script, "get_settings", lambda: live_settings)

    assert seed_demo_script.main([]) == 1
    assert capsys.readouterr().out.strip() == seed_demo_script.LIVE_MODE_REFUSAL_MESSAGE
