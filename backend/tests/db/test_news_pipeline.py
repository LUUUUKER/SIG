"""
概览 / Overview
---------------
AI 编辑流水线测试 NP1–NP4（阶段 4b-1，sig_test 库、事务回滚；假模型 + httpx.MockTransport，不联网、不花钱）：
- NP1：完整走一遍——RSS 内容够长的直接写；太短的抓原文再写；原文打不开的只写一句话（要点为空）；不收录的过滤并记原因。
  文章各字段（ID、领域、类型、标题、摘要、要点、发布时间来自 RSS、first_seen_at、重要度、阅读分钟、非演示、事件聚类、
  原文链接全部来自 RSS）与条目状态正确；筛选请求带信息源标签；用量按用途记录。
- NP2：同一网址——库里已有文章 → merged 并指向那篇，不再撰写；本次两个源抓到同一网址 → 只写一篇，另一条 merged。
- NP3：撰写时模型服务出错 → 已发布的保留，其余仍为 pending，汇总写明原因与未处理条数；下次运行继续处理；
  意外错误只让那一条失败；筛选回答被截断 → 那一批标为失败并写明原因。
- NP4：limit 只处理最新的几条；dry_run 调用模型但不写文章、不改条目（同一网址仍识别为合并）；命令行排版与未配置模型时
  的提示；--limit 必须是正整数。
Pipeline tests with fake models and a fake network.

包含 / Contents
- 辅助 / Helpers: FakeWeb（路径 → 网页或状态码，记录请求）、setup_registry(session)、add_item(...)、
  filter_reply(*answers)、keep(...)、drop(...)、written_reply(title)、run(...)。
"""

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.llm.fake_provider import FakeLLMProvider, FakeReply
from app.llm.openai_provider import ERROR_MESSAGES
from app.llm.provider import TRUNCATED_MESSAGE, LLMError
from app.models import Article, ArticleSource, Domain, LLMCall, RawItem, Source
from app.pipeline.feed_client import make_client
from app.scripts import run_pipeline as run_pipeline_script
from app.services import news_pipeline
from app.services.fetching import UNEXPECTED_ERROR_MESSAGE
from app.services.news_pipeline import DUPLICATE_URL_REASON, PipelineSummary, run_pipeline
from app.services.news_writer import BRIEF_RULES
from tests.db.factories import make_article, make_domain

NOW = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
LONG_CONTENT = "Long RSS content about the event. " * 12  # 408 字符，超过 300 / 408 chars
ARTICLE_HTML = (
    "<html><body><nav>Home Menu</nav><article>"
    + "".join(f"<p>Page paragraph {number} reports a separate detail of the match and what the coach said.</p>" for number in range(6))
    + "</article><footer>Copyright</footer></body></html>"
).encode()


@dataclass
class FakeWeb:
    """假网络：路径 → 网页或状态码（没列出的 404），并记录请求的网址 / Fake network that records requested URLs."""

    pages: dict[str, bytes | int] = field(default_factory=dict)
    requested: list[str] = field(default_factory=list)

    def client(self) -> httpx.Client:
        def handle(request: httpx.Request) -> httpx.Response:
            self.requested.append(str(request.url))
            page = self.pages.get(request.url.path, 404)
            return httpx.Response(page) if isinstance(page, int) else httpx.Response(200, content=page)

        return make_client(httpx.MockTransport(handle))


@dataclass
class Registry:
    """测试用的领域与信息源 / Domains and sources for a test."""

    ai: Domain
    sports: Domain
    hacker_news: Source
    espn: Source


def setup_registry(session: Session) -> Registry:
    """
    领域 AI（D1）、体育（D2）；信息源 Hacker News（general）、ESPN（标签：体育）。
    同一排序值时按名称排序，AI 在体育之前。/ Same sort order, so names decide: AI is D1, 体育 is D2.
    """
    ai = make_domain(session, slug="ai-test", name="AI")
    sports = make_domain(session, slug="sports-test", name="体育")
    hacker_news = Source(name="Hacker News", url="https://hn.example.com/rss", kind="rss", is_general=True)
    espn = Source(name="ESPN", url="https://espn.example.com/rss", kind="rss", domains=[sports])
    session.add_all([hacker_news, espn])
    session.commit()
    return Registry(ai, sports, hacker_news, espn)


def add_item(session: Session, source: Source, key: str, hours_ago: float, content: str = LONG_CONTENT, url: str | None = None) -> RawItem:
    """待处理条目，网址默认 https://example.com/<key> / A pending item."""
    item = RawItem(
        source_id=source.id,
        source_name=source.name,
        external_id=key,
        url=url or f"https://example.com/{key}",
        title=f"Original {key}",
        content=content,
        published_at=NOW - timedelta(hours=hours_ago),
        fetched_at=NOW,
    )
    session.add(item)
    session.commit()
    return item


def keep(index: int, domain: str = "D1", content_type: str = "news", importance: int = 7) -> dict[str, Any]:
    """收录 / A keep answer."""
    return {"item": index, "keep": True, "domain": domain, "content_type": content_type, "importance": importance, "reason": "值得读"}


def drop(index: int, reason: str = "广告") -> dict[str, Any]:
    """不收录 / A drop answer."""
    return {"item": index, "keep": False, "domain": None, "content_type": "news", "importance": 1, "reason": reason}


def filter_reply(*answers: dict[str, Any]) -> str:
    """筛选模型的回答 / The filter model's JSON reply."""
    return json.dumps({"decisions": list(answers)}, ensure_ascii=False)


def written_reply(title: str) -> str:
    """撰写模型的回答 / The writer model's JSON reply."""
    return json.dumps(
        {"title": title, "summary": f"{title}的摘要。", "key_points": [f"{title}要点一", f"{title}要点二", f"{title}要点三"]},
        ensure_ascii=False,
    )


def run(
    session: Session,
    filter_provider: FakeLLMProvider,
    writer_provider: FakeLLMProvider,
    web: FakeWeb | None = None,
    **options: Any,
) -> PipelineSummary:
    """用门槛 5 运行一次 / Run once with threshold 5."""
    with (web or FakeWeb()).client() as client:
        return run_pipeline(
            session,
            NOW,
            filter_provider=filter_provider,
            writer_provider=writer_provider,
            client=client,
            min_importance=5,
            **options,
        )


def statuses(session: Session) -> dict[str, tuple[str, str | None]]:
    """每个条目的（状态、原因），按 external_id / Status and reason per item."""
    session.expire_all()
    return {item.external_id: (item.status, item.reason) for item in session.scalars(select(RawItem))}


def test_pipeline_filters_writes_and_publishes(db_session: Session) -> None:
    """NP1"""
    registry = setup_registry(db_session)
    long_item = add_item(db_session, registry.hacker_news, "long", hours_ago=1)
    add_item(db_session, registry.espn, "short", hours_ago=2, content="Short teaser.")
    add_item(db_session, registry.hacker_news, "brief", hours_ago=3, content="")
    add_item(db_session, registry.hacker_news, "ad", hours_ago=4)
    filter_provider = FakeLLMProvider(
        replies=[filter_reply(keep(1, importance=8), keep(2, domain="D2", importance=6), keep(3, content_type="people", importance=5), drop(4))],
        model="filter-model",
    )
    writer_provider = FakeLLMProvider(
        replies=[written_reply("长文"), written_reply("短讯"), written_reply("一句话")], model="writer-model"
    )
    web = FakeWeb(pages={"/short": ARTICLE_HTML})

    summary = run(db_session, filter_provider, writer_provider, web)

    assert [(result.raw_title, result.status) for result in summary.results] == [
        ("Original long", "published"),
        ("Original short", "published"),
        ("Original brief", "published"),
        ("Original ad", "filtered"),
    ]
    assert summary.stopped_reason is None and summary.unprocessed_count == 0 and summary.dry_run is False
    assert web.requested == ["https://example.com/short", "https://example.com/brief"]

    filter_text = filter_provider.requests[0].messages[2].content
    assert "信息源：Hacker News（标签：general）" in filter_text and "信息源：ESPN（标签：体育）" in filter_text
    writer_texts = [request.messages[-1].content for request in writer_provider.requests]
    assert LONG_CONTENT.strip() in writer_texts[0]
    assert "Page paragraph 0 reports" in writer_texts[1] and "Short teaser." not in writer_texts[1]
    assert "（没有正文，只有标题）" in writer_texts[2]
    assert BRIEF_RULES in [message.content for message in writer_provider.requests[2].messages]

    db_session.expire_all()
    articles = {article.title: article for article in db_session.scalars(select(Article))}
    assert set(articles) == {"长文", "短讯", "一句话"}
    article = articles["长文"]
    assert article.id.startswith("n-") and len(article.id) == 14
    assert (article.domain_id, article.content_type, article.importance_score) == (registry.ai.id, "news", 8)
    assert article.summary == "长文的摘要。" and article.key_points == ["长文要点一", "长文要点二", "长文要点三"]
    assert (article.published_at, article.first_seen_at) == (NOW - timedelta(hours=1), NOW)
    assert article.reading_minutes == 1 and article.is_demo is False
    assert article.event_cluster.latest_development_at == article.published_at
    assert [(link.source_id, link.url, link.publisher, link.title, link.published_at) for link in article.sources] == [
        (registry.hacker_news.id, "https://example.com/long", "Hacker News", "Original long", NOW - timedelta(hours=1))
    ]
    assert (articles["短讯"].domain_id, articles["短讯"].importance_score) == (registry.sports.id, 6)
    assert articles["短讯"].key_points == ["短讯要点一", "短讯要点二", "短讯要点三"]
    assert (articles["一句话"].content_type, articles["一句话"].key_points) == ("people", [])
    assert summary.results[2].preview is not None and summary.results[2].preview.brief is True

    assert statuses(db_session) == {
        "long": ("published", None),
        "short": ("published", None),
        "brief": ("published", None),
        "ad": ("filtered", "AI 判断不收录：广告"),
    }
    assert db_session.get(RawItem, long_item.id).article_id == article.id  # type: ignore[union-attr]
    calls = db_session.scalars(select(LLMCall)).all()
    assert sorted((call.purpose, call.model, call.status) for call in calls) == [
        ("news_filter", "filter-model", "ok"),
        ("news_writer", "writer-model", "ok"),
        ("news_writer", "writer-model", "ok"),
        ("news_writer", "writer-model", "ok"),
    ]


def test_same_url_is_written_only_once(db_session: Session) -> None:
    """NP2"""
    registry = setup_registry(db_session)
    existing = make_article(db_session, registry.ai, "existing-article")
    db_session.add(ArticleSource(article_id=existing.id, url="https://example.com/known", publisher="X", title="t"))
    db_session.commit()
    add_item(db_session, registry.hacker_news, "known", hours_ago=1)
    add_item(db_session, registry.hacker_news, "shared-hn", hours_ago=2, url="https://example.com/shared")
    add_item(db_session, registry.espn, "shared-espn", hours_ago=3, url="https://example.com/shared")
    writer_provider = FakeLLMProvider(replies=[written_reply("共享")])

    summary = run(db_session, FakeLLMProvider(replies=[filter_reply(keep(1), keep(2), keep(3, domain="D2"))]), writer_provider)

    assert [result.status for result in summary.results] == ["merged", "published", "merged"]
    assert len(writer_provider.requests) == 1
    shared_links = db_session.scalars(select(ArticleSource).where(ArticleSource.url == "https://example.com/shared")).all()
    assert len(shared_links) == 1
    items = {item.external_id: item for item in db_session.scalars(select(RawItem))}
    assert (items["known"].status, items["known"].reason, items["known"].article_id) == ("merged", DUPLICATE_URL_REASON, existing.id)
    assert items["shared-hn"].article_id == shared_links[0].article_id
    assert (items["shared-espn"].status, items["shared-espn"].article_id) == ("merged", shared_links[0].article_id)


def test_service_errors_stop_the_run_and_the_rest_continues_next_time(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """NP3"""
    registry = setup_registry(db_session)
    for number in range(1, 13):
        content = "Short." if number == 3 else LONG_CONTENT
        add_item(db_session, registry.hacker_news, f"item-{number:02d}", hours_ago=number, content=content)
    rate_limited = LLMError("rate_limited", ERROR_MESSAGES["rate_limited"])
    first_filter = FakeLLMProvider(replies=[filter_reply(keep(1), keep(2), keep(3), *(drop(index) for index in range(4, 11)))])

    first = run(db_session, first_filter, FakeLLMProvider(replies=[written_reply("第一篇"), rate_limited]))

    assert [result.status for result in first.results] == ["published"]
    assert first.stopped_reason == ERROR_MESSAGES["rate_limited"] and first.unprocessed_count == 11
    after_first = statuses(db_session)
    assert after_first["item-01"] == ("published", None)
    assert all(after_first[f"item-{number:02d}"] == ("pending", None) for number in range(2, 13))
    failed_calls = db_session.scalars(select(LLMCall).where(LLMCall.status == "failed")).all()
    assert [(call.purpose, call.error_kind) for call in failed_calls] == [("news_writer", "rate_limited")]

    def page_text_that_breaks(client: httpx.Client, url: str) -> str | None:
        raise RuntimeError("意外错误")

    monkeypatch.setattr(news_pipeline, "page_text", page_text_that_breaks)
    second_filter = FakeLLMProvider(
        replies=[
            filter_reply(keep(1), keep(2), *(drop(index) for index in range(3, 11))),
            FakeReply(text='{"decisions": [', truncated=True),
        ]
    )

    second = run(db_session, second_filter, FakeLLMProvider(replies=[written_reply("第二篇")]))

    assert second.stopped_reason is None and second.unprocessed_count == 0
    assert len(second_filter.requests) == 2 and second_filter.requests[0].messages[2].content.count("<item index=") == 10
    after_second = statuses(db_session)
    assert after_second["item-02"] == ("published", None)
    assert after_second["item-03"] == ("failed", UNEXPECTED_ERROR_MESSAGE)
    assert after_second["item-12"] == ("failed", f"筛选失败：{TRUNCATED_MESSAGE}")
    assert all(status != "pending" for status, _ in after_second.values())
    assert {article.title for article in db_session.scalars(select(Article))} == {"第一篇", "第二篇"}


def test_limit_and_dry_run(db_session: Session, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """NP4"""
    registry = setup_registry(db_session)
    add_item(db_session, registry.hacker_news, "newest", hours_ago=1, url="https://example.com/same")
    add_item(db_session, registry.espn, "second", hours_ago=2, url="https://example.com/same")
    add_item(db_session, registry.hacker_news, "oldest", hours_ago=3)
    filter_provider = FakeLLMProvider(replies=[filter_reply(keep(1), keep(2, domain="D2"))])
    writer_provider = FakeLLMProvider(replies=[written_reply("试跑")])

    summary = run(db_session, filter_provider, writer_provider, limit=2, dry_run=True)

    assert filter_provider.requests[0].messages[2].content.count("<item index=") == 2
    assert "Original oldest" not in filter_provider.requests[0].messages[2].content
    assert [result.status for result in summary.results] == ["published", "merged"]
    assert summary.results[0].preview is not None and summary.results[0].preview.article_id is None
    assert db_session.scalars(select(Article)).all() == []
    assert all(value == ("pending", None) for value in statuses(db_session).values())
    assert all(item.article_id is None for item in db_session.scalars(select(RawItem)))
    assert len(db_session.scalars(select(LLMCall)).all()) == 2

    assert run_pipeline_script.format_summary(summary).splitlines() == [
        "（试跑：不写入数据库）",
        "✓ [AI · 新闻 · 7] 试跑",
        "    原文：Original newest（Hacker News）",
        "    摘要：试跑的摘要。",
        "    - 试跑要点一",
        "    - 试跑要点二",
        "    - 试跑要点三",
        f"↺ 合并 Original second（ESPN）：{DUPLICATE_URL_REASON}",
        "合计：可发布 1，合并 1，过滤 0，失败 0",
    ]
    stopped = PipelineSummary(dry_run=False, unprocessed_count=3, stopped_reason=ERROR_MESSAGES["rate_limited"])
    assert run_pipeline_script.format_summary(stopped).splitlines() == [
        "合计：发布 0，合并 0，过滤 0，失败 0",
        f"已停止：{ERROR_MESSAGES['rate_limited']}；还有 3 条未处理，下次继续",
    ]
    assert run_pipeline_script.format_summary(PipelineSummary(dry_run=False)) == run_pipeline_script.NOTHING_PENDING_MESSAGE

    for name in ("OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_FILTER_MODEL", "OPENAI_WRITER_MODEL"):
        monkeypatch.delenv(name, raising=False)
    unconfigured = Settings(_env_file=None, database_url="postgresql+psycopg://sig:secret@db:5432/sig")
    monkeypatch.setattr(run_pipeline_script, "get_settings", lambda: unconfigured)
    assert run_pipeline_script.main(["--limit", "10", "--dry-run"]) == 1
    assert capsys.readouterr().out.strip() == run_pipeline_script.NOT_CONFIGURED_MESSAGE
    with pytest.raises(SystemExit):
        run_pipeline_script.parse_args(["--limit", "0"])
