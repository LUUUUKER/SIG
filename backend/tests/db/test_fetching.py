"""
概览 / Overview
---------------
抓取测试 FS1–FS4（阶段 4a；FS1 不需要数据库，其余用 sig_test 库、事务回滚；用 httpx.MockTransport，不联网）：
- FS1：select_recent——7 天内（含边界）、不晚于现在 5 分钟、最多 20 条且最新在前；没有时间的按现在算。
- FS2：连抓两次不重复，只新增新出现的；两个源的相同标识互不影响；条目状态为 pending。
- FS3：404 与意外错误都不影响其他源；停用的和非 RSS 的不抓；信息源的"上次抓取"正确；命令行文字正确。
- FS4：删除信息源后原始条目保留，source_id 置空、source_name 还在。
Fetching tests: recency rules, no duplicates, failure isolation, and items surviving source deletion.

包含 / Contents
- 辅助 / Helpers: entry(...)、rss(items)、add_source(...)、client_for(responses)。
"""

from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import RawItem, Source
from app.pipeline.feed_client import make_client
from app.pipeline.feed_parser import FeedEntry, parse_feed
from app.scripts.fetch_sources import NO_SOURCES_MESSAGE, format_outcomes
from app.services import fetching
from app.services.fetching import MAX_ENTRIES_PER_SOURCE, UNEXPECTED_ERROR_MESSAGE, FetchOutcome, fetch_all, select_recent
from app.services.sources import delete_source

NOW = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)


def entry(external_id: str, published_at: datetime | None) -> FeedEntry:
    """一个条目 / One entry."""
    return FeedEntry(external_id, f"https://example.com/{external_id}", external_id, "", published_at)


def rss(*external_ids: str) -> bytes:
    """一小时前发布的若干条目组成的 RSS / An RSS document whose items were published an hour ago."""
    published = format_datetime(NOW - timedelta(hours=1))
    items = "".join(
        f'<item><title>标题 {external_id}</title><link>https://example.com/{external_id}</link>'
        f'<guid isPermaLink="false">{external_id}</guid><pubDate>{published}</pubDate></item>'
        for external_id in external_ids
    )
    return f'<rss version="2.0"><channel><title>t</title>{items}</channel></rss>'.encode()


def add_source(session: Session, name: str, kind: str = "rss", enabled: bool = True) -> Source:
    """信息源，网址由名称生成 / A source whose URL comes from its name."""
    source = Source(name=name, url=f"https://{name}.example.com/feed", kind=kind, enabled=enabled, is_general=True)
    session.add(source)
    session.commit()
    return source


def client_for(responses: dict[str, bytes | int]) -> httpx.Client:
    """假网络：名称 → 内容或错误状态码；没列出的网址会让测试失败 / Fake network: name → body or status code."""

    def handle(request: httpx.Request) -> httpx.Response:
        response = responses[request.url.host.removesuffix(".example.com")]
        return httpx.Response(response) if isinstance(response, int) else httpx.Response(200, content=response)

    return make_client(httpx.MockTransport(handle))


def test_select_recent_keeps_the_newest_entries_of_the_last_week() -> None:
    """FS1"""
    boundary = [
        entry("too-old", NOW - timedelta(days=7, seconds=1)),
        entry("week-old", NOW - timedelta(days=7)),
        entry("undated", None),
        entry("slightly-future", NOW + timedelta(minutes=5)),
        entry("future", NOW + timedelta(minutes=5, seconds=1)),
    ]
    selected = select_recent(boundary, NOW)
    assert [item.external_id for item in selected] == ["slightly-future", "undated", "week-old"]
    assert selected[1].published_at == NOW

    hourly = [entry(str(hours), NOW - timedelta(hours=hours)) for hours in reversed(range(25))]
    newest = [str(hours) for hours in range(MAX_ENTRIES_PER_SOURCE)]
    assert [item.external_id for item in select_recent(hourly, NOW)] == newest


def test_fetching_twice_adds_only_new_entries(db_session: Session) -> None:
    """FS2"""
    alpha = add_source(db_session, "alpha")
    add_source(db_session, "beta")

    first = fetch_all(db_session, NOW, client_for({"alpha": rss("1", "2"), "beta": rss("1")}))
    second = fetch_all(db_session, NOW, client_for({"alpha": rss("1", "2", "3"), "beta": rss("1")}))

    assert first == [FetchOutcome("alpha", 2, 2), FetchOutcome("beta", 1, 1)]
    assert second == [FetchOutcome("alpha", 3, 1), FetchOutcome("beta", 1, 0)]
    items = db_session.scalars(select(RawItem).where(RawItem.source_id == alpha.id).order_by(RawItem.external_id)).all()
    assert [item.external_id for item in items] == ["1", "2", "3"]
    item = items[0]
    assert (item.source_name, item.url, item.title) == ("alpha", "https://example.com/1", "标题 1")
    assert (item.status, item.reason, item.published_at, item.fetched_at) == ("pending", None, NOW - timedelta(hours=1), NOW)


def test_one_failing_source_does_not_affect_the_others(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """FS3"""
    names = ("a-ok", "b-missing", "c-crash", "d-ok")
    sources = {name: add_source(db_session, name) for name in names}
    skipped = [add_source(db_session, "web", kind="web"), add_source(db_session, "disabled", enabled=False)]

    def parse_or_crash(data: bytes) -> list[FeedEntry]:
        if data == b"crash":
            raise RuntimeError("意外")
        return parse_feed(data)

    monkeypatch.setattr(fetching, "parse_feed", parse_or_crash)
    client = client_for({"a-ok": rss("1"), "b-missing": 404, "c-crash": b"crash", "d-ok": rss("1", "2")})

    outcomes = fetch_all(db_session, NOW, client)

    assert outcomes == [
        FetchOutcome("a-ok", 1, 1),
        FetchOutcome("b-missing", error="网站返回 404"),
        FetchOutcome("c-crash", error=UNEXPECTED_ERROR_MESSAGE),
        FetchOutcome("d-ok", 2, 2),
    ]
    db_session.expire_all()
    assert [(sources[name].last_fetch_status, sources[name].last_fetch_error) for name in names] == [
        ("ok", None),
        ("failed", "网站返回 404"),
        ("failed", UNEXPECTED_ERROR_MESSAGE),
        ("ok", None),
    ]
    assert all(source.last_fetched_at == NOW for source in sources.values())
    assert all(source.last_fetched_at is None for source in skipped)
    assert len(db_session.scalars(select(RawItem)).all()) == 3

    assert format_outcomes(outcomes).splitlines() == [
        "✓ a-ok：最近 7 天 1 条，新增 1 条",
        "✗ b-missing：网站返回 404",
        f"✗ c-crash：{UNEXPECTED_ERROR_MESSAGE}",
        "✓ d-ok：最近 7 天 2 条，新增 2 条",
        "合计：2 个成功，2 个失败，新增 3 条",
    ]
    assert format_outcomes([]) == NO_SOURCES_MESSAGE


def test_raw_items_survive_deleting_their_source(db_session: Session) -> None:
    """FS4"""
    source = add_source(db_session, "alpha")
    fetch_all(db_session, NOW, client_for({"alpha": rss("1")}))

    delete_source(db_session, source.id)

    db_session.expire_all()
    item = db_session.scalars(select(RawItem)).one()
    assert (item.source_id, item.source_name) == (None, "alpha")
