"""
概览 / Overview
---------------
真实采集器测试 LC1（阶段 4b-2，sig_test 库、事务回滚；假网络 + 假模型，不联网、不花钱）：
- 抓取 RSS 源 → 筛选 → 撰写 → 发布，返回发布篇数；信息源记下"上次抓取成功"；文章不是演示文章。
- 撰写到第二篇时模型额度用完 → PipelineStoppedError，说明为"原因；已发布 1 篇，其余下次继续"；已发布的保留。
Live collector tests: fetch, filter, write and publish; a service error raises PipelineStoppedError.

包含 / Contents
- 辅助 / Helpers: rss_feed()、add_feed_source(session)、collector(...)；其余复用 test_news_pipeline 的辅助函数。
"""

from datetime import timedelta
from email.utils import format_datetime

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.llm.fake_provider import FakeLLMProvider
from app.llm.openai_provider import ERROR_MESSAGES
from app.llm.provider import LLMError
from app.models import Article, RawItem, Source
from app.services.live_collector import LiveCollector, PipelineStoppedError
from tests.db.factories import make_domain
from tests.db.test_news_pipeline import LONG_CONTENT, NOW, FakeWeb, drop, filter_reply, keep, written_reply


def rss_feed() -> bytes:
    """一小时前发布的两条 RSS，正文够长（不会去抓原文）/ Two items an hour old with long enough content."""
    published = format_datetime(NOW - timedelta(hours=1))
    items = "".join(
        f"<item><title>Story {key}</title><link>https://example.com/{key}</link><guid>{key}</guid>"
        f"<pubDate>{published}</pubDate><description>{LONG_CONTENT}</description></item>"
        for key in ("a", "b")
    )
    return f'<rss version="2.0"><channel><title>t</title>{items}</channel></rss>'.encode()


def add_feed_source(session: Session) -> Source:
    """领域 AI + 一个 general 的 RSS 源（网址路径 /rss）/ An AI domain and a general RSS source at /rss."""
    make_domain(session, slug="ai-test", name="AI")
    source = Source(name="Example Feed", url="https://feed.example.com/rss", kind="rss", is_general=True)
    session.add(source)
    session.commit()
    return source


def collector(web: FakeWeb, filter_provider: FakeLLMProvider, writer_provider: FakeLLMProvider) -> LiveCollector:
    """用假网络的真实采集器 / A live collector on the fake network."""
    return LiveCollector(filter_provider, writer_provider, min_importance=5, client_factory=web.client)


def test_live_collector_fetches_writes_and_counts(db_session: Session) -> None:
    """LC1（成功）"""
    source = add_feed_source(db_session)
    web = FakeWeb(pages={"/rss": rss_feed()})
    live = collector(web, FakeLLMProvider(replies=[filter_reply(keep(1), drop(2))]), FakeLLMProvider(replies=[written_reply("真实")]))

    published = live.collect(db_session, NOW)

    assert published == 1
    assert web.requested == ["https://feed.example.com/rss"]
    db_session.expire_all()
    assert db_session.get(Source, source.id).last_fetch_status == "ok"  # type: ignore[union-attr]
    articles = db_session.scalars(select(Article)).all()
    assert [(article.title, article.is_demo) for article in articles] == [("真实", False)]
    assert sorted(item.status for item in db_session.scalars(select(RawItem))) == ["filtered", "published"]


def test_live_collector_reports_a_stopped_pipeline(db_session: Session) -> None:
    """LC1（中途停下）"""
    add_feed_source(db_session)
    rate_limited = LLMError("rate_limited", ERROR_MESSAGES["rate_limited"])
    live = collector(
        FakeWeb(pages={"/rss": rss_feed()}),
        FakeLLMProvider(replies=[filter_reply(keep(1), keep(2))]),
        FakeLLMProvider(replies=[written_reply("第一篇"), rate_limited]),
    )

    with pytest.raises(PipelineStoppedError) as caught:
        live.collect(db_session, NOW)

    assert caught.value.message == f"{ERROR_MESSAGES['rate_limited']}；已发布 1 篇，其余下次继续"
    db_session.expire_all()
    assert [article.title for article in db_session.scalars(select(Article))] == ["第一篇"]
    assert sorted(item.status for item in db_session.scalars(select(RawItem))) == ["pending", "published"]
