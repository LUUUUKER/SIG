"""
概览 / Overview
---------------
管理清单测试 MG1（阶段 3c-1，sig_test 库，事务回滚）：演示数据 + 归档"影视"（经领域服务，会解除 BFI 的标签）+
停用一个信息源后生成清单——领域按管理页顺序编号（启用的在前、已归档的在后），信息源按名称编号，状态与标签正确，
清单文本中 BFI 显示"无标签"。
Snapshot test: numbering follows the management page, statuses and tags are correct.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.demo.seed import seed_demo
from app.models import Domain, Source
from app.services.chat_management import build_management_snapshot, render_snapshot
from app.services.domains import archive_domain

NOW = datetime(2026, 12, 2, 19, 0, tzinfo=UTC)


def test_snapshot_numbers_domains_and_sources_like_the_management_page(db_session: Session) -> None:
    """MG1"""
    seed_demo(db_session, NOW)
    film = db_session.scalars(select(Domain).where(Domain.slug == "film")).one()
    archive_domain(db_session, film.id, NOW)
    nba = db_session.scalars(select(Source).where(Source.name == "NBA Stats")).one()
    nba.enabled = False
    db_session.flush()

    snapshot = build_management_snapshot(db_session)

    assert [(entry.ref, entry.name, entry.archived) for entry in snapshot.domains] == [
        ("D1", "AI", False),
        ("D2", "科技", False),
        ("D3", "GitHub", False),
        ("D4", "金融", False),
        ("D5", "中美政治", False),
        ("D6", "体育", False),
        ("D7", "影视", True),
    ]
    assert [entry.ref for entry in snapshot.sources] == [f"S{number}" for number in range(1, 9)]
    sources_by_name = {entry.name: entry for entry in snapshot.sources}
    assert sources_by_name["BFI"].domain_ids == () and sources_by_name["BFI"].domain_names == ()
    assert sources_by_name["NBA Stats"].enabled is False
    assert sources_by_name["NBA Stats"].domain_names == ("体育",)
    assert snapshot.domain("d6") == snapshot.domains[5] and snapshot.source(" s1 ") == snapshot.sources[0]

    text = render_snapshot(snapshot)
    bfi = sources_by_name["BFI"]
    assert f"{bfi.ref} BFI · web · https://www.bfi.org.uk/ · 启用 · 无标签" in text
    assert "D7 ▤ 影视 · 已归档" in text
