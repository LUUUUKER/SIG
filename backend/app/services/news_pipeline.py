"""
概览 / Overview
---------------
AI 编辑流水线（阶段 4b-1）：待处理的原始条目 → 筛选（10 条一批）→ 需要时抓原文 → 撰写 → 存成文章。
- 每一条处理完就单独提交；一条出意外不影响其他条（回滚这一条、标失败、继续）。
- 模型服务出错（超时、额度、密钥……）→ 立即停止，已完成的保留，没处理完的仍是 pending，下次继续。
- 某一条的回答不能用 → 这一条标 failed 并记原因。
- 同一网址已有文章 → 不再撰写，标 merged 并指向那篇文章（4c 起再加"同一事件"的合并）。
- 网址、来源、发布时间直接用 RSS 的数据，不经过模型；文章 is_demo=False。
- dry_run：照常调用模型（用量照常记录），但不写文章、不改条目状态，结果只用于预览。
AI editing pipeline: pending raw items → filter (batches of 10) → fetch the page when needed → write →
publish. Each item commits on its own and unexpected errors stay isolated; a model service error stops the
run and leaves the rest pending; an unusable reply fails only that item; a URL that already has an
article is merged. URLs, publishers and times come from RSS. Dry runs call the models but write nothing.

包含 / Contents
- SHORT_CONTENT_CHARS、READING_CHARS_PER_MINUTE、ARTICLE_ID_PREFIX、DUPLICATE_URL_REASON。
- ArticlePreview、ItemResult、PipelineSummary：结果。/ results.
- reading_minutes(text)、new_article_id()：阅读分钟数与文章 ID。/ reading time and article id.
- to_filter_input(session, item)：原始条目 → 筛选输入（带信息源标签）。/ raw item → filter input.
- source_text(item, client)：RSS 内容够长用 RSS，否则抓原文；返回 (正文, 是否只够写一句)。/ text and brief flag.
- publish(session, item, decision, written, text, now)：写入聚类、文章、原文链接，条目标为 published。
- run_pipeline(session, now, *, filter_provider, writer_provider, client, min_importance, limit, dry_run)。
- 内部 / Internal: _mark(...)、_process_kept(...)。
"""

import logging
import math
import uuid
from dataclasses import dataclass, field
from datetime import datetime

import httpx
from sqlalchemy.orm import Session

from app.llm.provider import InvalidOutputError, LLMError, LLMProvider
from app.models import Article, ArticleSource, EventCluster, RawItem, Source
from app.pipeline.page_text import page_text
from app.repositories import articles as articles_repo
from app.repositories import domains as domains_repo
from app.repositories import raw_items as raw_items_repo
from app.services.fetching import UNEXPECTED_ERROR_MESSAGE
from app.services.news_filter import (
    FILTER_BATCH_SIZE,
    DomainOption,
    FilterDecision,
    FilterInput,
    domain_options,
    filter_items,
)
from app.services.news_writer import WriteInput, WrittenArticle, write_article

SHORT_CONTENT_CHARS = 300
READING_CHARS_PER_MINUTE = 1200
ARTICLE_ID_PREFIX = "n-"
DUPLICATE_URL_REASON = "同一网址已有文章"

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ArticlePreview:
    """
    写好的文章（预览用）/ A written article, for display.
    字段 / Fields: article_id（试跑时为 None）、title、summary、key_points、domain_name、content_type、importance、
    brief（资料太短，只写了一句话）。
    """

    article_id: str | None
    title: str
    summary: str
    key_points: tuple[str, ...]
    domain_name: str
    content_type: str
    importance: int
    brief: bool


@dataclass(frozen=True)
class ItemResult:
    """
    一条的处理结果 / One item's result.
    字段 / Fields: raw_title、source_name、status（published / merged / filtered / failed）、reason、preview（发布时有）。
    """

    raw_title: str
    source_name: str
    status: str
    reason: str | None = None
    preview: ArticlePreview | None = None


@dataclass
class PipelineSummary:
    """
    本次运行汇总 / Run summary.
    字段 / Fields: dry_run、results（按处理顺序）、unprocessed_count（因停止而没处理的条数）、
    stopped_reason（模型服务出错时的中文说明）。/ results in order, items left unprocessed, why it stopped.
    """

    dry_run: bool
    results: list[ItemResult] = field(default_factory=list)
    unprocessed_count: int = 0
    stopped_reason: str | None = None

    def count(self, status: str) -> int:
        """某种结果的条数 / How many results have this status."""
        return sum(result.status == status for result in self.results)


def reading_minutes(text: str) -> int:
    """阅读分钟数：按每分钟 READING_CHARS_PER_MINUTE 字符向上取整，至少 1 / Reading time, at least 1 minute."""
    return max(1, math.ceil(len(text) / READING_CHARS_PER_MINUTE))


def new_article_id() -> str:
    """新文章 ID，例如 n-3f2a9c1b7d4e / A new article id."""
    return f"{ARTICLE_ID_PREFIX}{uuid.uuid4().hex[:12]}"


def to_filter_input(session: Session, item: RawItem) -> FilterInput:
    """
    原始条目 → 筛选输入 / Raw item → filter input.
    步骤 / Steps: 1. 取信息源（可能已被删除）。2. 标签：general 在前，再加未归档的领域名；没有源 → 无标签。
    """
    source = session.get(Source, item.source_id) if item.source_id is not None else None  # 步骤 1 / Step 1
    tags: list[str] = []  # 步骤 2 / Step 2
    if source is not None:
        if source.is_general:
            tags.append("general")
        tags.extend(domain.name for domain in source.domains if domain.archived_at is None)
    return FilterInput(item.id, item.title, item.source_name, tuple(tags), item.published_at, item.content)


def source_text(item: RawItem, client: httpx.Client) -> tuple[str, bool]:
    """
    撰写用的资料 / The text to write from.
    输出 / Output: (text, brief)——brief 表示资料太短，只够写一句话。/ brief = too short for a full write-up.
    步骤 / Steps
    1. RSS 内容超过 SHORT_CONTENT_CHARS → 直接用。/ Long enough RSS content is used as is.
    2. 否则抓一次原文；抓到且比 RSS 内容长 → 用原文。/ Otherwise fetch the page once and use it if longer.
    3. 最终资料仍不超过 SHORT_CONTENT_CHARS → brief。/ Still short → brief.
    """
    rss_text = item.content.strip()
    if len(rss_text) > SHORT_CONTENT_CHARS:  # 步骤 1 / Step 1
        return rss_text, False
    fetched = page_text(client, item.url)  # 步骤 2 / Step 2
    text = fetched if fetched is not None and len(fetched) > len(rss_text) else rss_text
    return text, len(text) <= SHORT_CONTENT_CHARS  # 步骤 3 / Step 3


def publish(
    session: Session,
    item: RawItem,
    decision: FilterDecision,
    written: WrittenArticle,
    text: str,
    now: datetime,
) -> Article:
    """
    存成文章 / Publish the article.
    输入 / Input: item、decision（keep，带领域、类型、重要度）、written、text（撰写所用资料，算阅读时间）、now。
    输出 / Output: 新文章（已提交）。/ the committed article.
    步骤 / Steps
    1. 新建事件聚类（最新进展时间 = 发布时间；4c 起改为找相近的旧事件）。/ A new cluster for now (4c clusters).
    2. 新建文章：标题、摘要、要点来自撰写；领域、类型、重要度来自筛选；发布时间来自 RSS；first_seen_at = now。
    3. 原文链接：网址、来源名、原标题、发布时间都来自 RSS。/ The link uses RSS data only.
    4. 先 flush 写入文章，再把条目标为 published 并指向文章；提交。/ Flush the article, mark the item, commit.
    """
    assert decision.domain is not None and decision.content_type is not None and decision.importance is not None
    cluster = EventCluster(latest_development_at=item.published_at)  # 步骤 1 / Step 1
    article = Article(  # 步骤 2 / Step 2
        id=new_article_id(),
        domain_id=decision.domain.id,
        content_type=decision.content_type,
        title=written.title,
        summary=written.summary,
        key_points=list(written.key_points),
        published_at=item.published_at,
        first_seen_at=now,
        event_cluster=cluster,
        importance_score=decision.importance,
        reading_minutes=reading_minutes(text),
        is_demo=False,
        sources=[  # 步骤 3 / Step 3
            ArticleSource(
                source_id=item.source_id,
                url=item.url,
                publisher=item.source_name,
                title=item.title,
                published_at=item.published_at,
            )
        ],
    )
    session.add(article)
    # 先写入文章：RawItem 只有 article_id 列、没有关系，SQLAlchemy 不知道要先插文章，否则外键检查失败。
    # Flush the article first: RawItem has no relationship, so SQLAlchemy cannot order the insert itself.
    session.flush()
    item.status, item.reason, item.article_id = "published", None, article.id  # 步骤 4 / Step 4
    session.commit()
    return article


def _mark(session: Session, item: RawItem, status: str, reason: str | None, dry_run: bool, article_id: str | None = None) -> None:
    """记下条目状态并提交；试跑时不改 / Record the item's status and commit; dry runs change nothing."""
    if dry_run:
        return
    item.status, item.reason, item.article_id = status, reason, article_id
    session.commit()


def _process_kept(
    session: Session,
    item: RawItem,
    decision: FilterDecision,
    now: datetime,
    writer_provider: LLMProvider,
    client: httpx.Client,
    dry_run: bool,
    urls_written: dict[str, str | None],
) -> ItemResult:
    """
    处理一条通过筛选的条目 / Handle one kept item.
    输入 / Input: urls_written —— 本次已写过的网址 → 文章 ID（试跑时为 None），用来发现同一次里的重复网址。
    输出 / Output: ItemResult。
    异常 / Raises: LLMError（由 run_pipeline 停止本次运行）。/ propagated to stop the run.
    步骤 / Steps
    1. 同一网址已有文章（库里或本次刚写过）→ merged。/ Duplicate URL → merged.
    2. 取撰写资料（可能抓原文）。/ Get the source text.
    3. 撰写；回答不能用 → failed（撰写失败：原因）。/ Write; unusable reply → failed.
    4. 试跑 → 只返回预览；否则存成文章。/ Dry run previews only; otherwise publish.
    """
    domain: DomainOption | None = decision.domain
    assert domain is not None and decision.content_type is not None and decision.importance is not None
    existing_id = urls_written[item.url] if item.url in urls_written else articles_repo.article_id_for_url(session, item.url)
    if item.url in urls_written or existing_id is not None:  # 步骤 1 / Step 1
        _mark(session, item, "merged", DUPLICATE_URL_REASON, dry_run, existing_id)
        return ItemResult(item.title, item.source_name, "merged", DUPLICATE_URL_REASON)
    text, brief = source_text(item, client)  # 步骤 2 / Step 2
    write_input = WriteInput(item.title, item.source_name, item.url, domain.name, decision.content_type, text, brief)
    try:
        written = write_article(session, writer_provider, write_input)  # 步骤 3 / Step 3
    except InvalidOutputError as error:
        reason = f"撰写失败：{error.message}"
        _mark(session, item, "failed", reason, dry_run)
        return ItemResult(item.title, item.source_name, "failed", reason)
    article_id = None if dry_run else publish(session, item, decision, written, text, now).id  # 步骤 4 / Step 4
    urls_written[item.url] = article_id
    preview = ArticlePreview(
        article_id,
        written.title,
        written.summary,
        written.key_points,
        domain.name,
        decision.content_type,
        decision.importance,
        brief,
    )
    return ItemResult(item.title, item.source_name, "published", preview=preview)


def run_pipeline(
    session: Session,
    now: datetime,
    *,
    filter_provider: LLMProvider,
    writer_provider: LLMProvider,
    client: httpx.Client,
    min_importance: int,
    limit: int | None = None,
    dry_run: bool = False,
) -> PipelineSummary:
    """
    运行一次流水线 / Run the pipeline once.
    输入 / Input: session、now、filter_provider（筛选模型）、writer_provider（撰写模型）、client（抓原文）、
                  min_importance（筛选门槛）、limit（最多处理几条；None 为全部）、dry_run（只预览不写库）。
    输出 / Output: PipelineSummary。
    步骤 / Steps
    1. 取待处理条目（最新在前，最多 limit 条）与启用领域清单。/ Pending items and the domain list.
    2. 每 FILTER_BATCH_SIZE 条一批：筛选。/ Filter batch by batch.
    3. 逐条：过滤 / 失败 → 记原因；通过 → _process_kept。/ Record filtered and failed; process kept items.
    4. 意料之外的错误：记日志、回滚这一条、标 failed，继续。/ Unexpected error: log, roll back, fail the item.
    5. 模型服务出错（LLMError）→ 记下原因并停止；没处理完的条数计入 unprocessed_count，状态保持 pending。
       A service error stops the run; the rest stay pending and are counted.
    """
    summary = PipelineSummary(dry_run=dry_run)
    items = raw_items_repo.list_pending(session, limit)  # 步骤 1 / Step 1
    domains = domain_options(domains_repo.list_active(session))
    urls_written: dict[str, str | None] = {}
    finished_count = 0
    try:
        for start in range(0, len(items), FILTER_BATCH_SIZE):
            batch = items[start : start + FILTER_BATCH_SIZE]
            inputs = [to_filter_input(session, item) for item in batch]
            decisions = filter_items(session, filter_provider, inputs, domains, now, min_importance)  # 步骤 2
            for item, decision in zip(batch, decisions, strict=True):  # 步骤 3 / Step 3
                item_id, raw_title, source_name = item.id, item.title, item.source_name
                if decision.outcome != "keep":
                    _mark(session, item, decision.outcome, decision.reason, dry_run)
                    summary.results.append(ItemResult(raw_title, source_name, decision.outcome, decision.reason))
                    finished_count += 1
                    continue
                try:
                    result = _process_kept(session, item, decision, now, writer_provider, client, dry_run, urls_written)
                except LLMError:
                    raise
                except Exception:  # 步骤 4 / Step 4
                    logger.exception("处理「%s」时出错 / failed to process a raw item", raw_title)
                    session.rollback()
                    reloaded = session.get(RawItem, item_id)
                    if reloaded is not None:
                        _mark(session, reloaded, "failed", UNEXPECTED_ERROR_MESSAGE, dry_run)
                    result = ItemResult(raw_title, source_name, "failed", UNEXPECTED_ERROR_MESSAGE)
                summary.results.append(result)
                finished_count += 1
    except LLMError as error:  # 步骤 5 / Step 5
        summary.stopped_reason = error.message
    summary.unprocessed_count = len(items) - finished_count
    return summary
