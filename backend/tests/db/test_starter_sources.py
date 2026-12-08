"""
概览 / Overview
---------------
推荐信息源测试 SS1（阶段 4a，sig_test 库，事务回滚）：添加 14 个中领域可用的；领域已归档的跳过；类型、标签、general 正确；
再次运行不重复添加，也不覆盖用户的修改。
Starter source test: adds sources with available domains, skips archived ones, and re-running changes nothing.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.demo.seed import seed_demo
from app.models import Domain, Source
from app.scripts.add_starter_sources import STARTER_SOURCES, add_starter_sources
from app.services.domains import archive_domain

NOW = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)


def test_starter_sources_are_added_once(db_session: Session) -> None:
    """SS1"""
    assert len({starter.url for starter in STARTER_SOURCES}) == len(STARTER_SOURCES) == 14
    seed_demo(db_session, NOW)
    film = db_session.scalars(select(Domain).where(Domain.slug == "film")).one()
    archive_domain(db_session, film.id, NOW)

    first = add_starter_sources(db_session)

    assert len(first.added) == 12
    assert first.skipped == ["Variety（领域已归档或不存在）", "IndieWire（领域已归档或不存在）"]
    added = {source.name: source for source in db_session.scalars(select(Source).where(Source.name.in_(first.added)))}
    assert len(added) == 12 and all(source.kind == "rss" and source.enabled for source in added.values())
    assert [domain.slug for domain in added["ESPN NBA"].domains] == ["sports"] and not added["ESPN NBA"].is_general
    assert added["Hacker News"].domains == [] and added["Hacker News"].is_general

    added["CNBC"].enabled = False  # 用户停用 / the user disables one
    db_session.commit()
    total_before = len(db_session.scalars(select(Source)).all())

    second = add_starter_sources(db_session)

    assert second.added == [] and len(second.skipped) == 14
    assert "CNBC（已存在）" in second.skipped
    db_session.expire_all()
    assert added["CNBC"].enabled is False
    assert len(db_session.scalars(select(Source)).all()) == total_before
